"""One Tier 0 request, one answer, one run: the approval lock and the request cards (T-5930).

Every block files a request: a card `.context/approvals/pending-<hash12>.yaml` with an
id that never changes. The card is rewritten in place and renamed to `resolved-…` when it
is answered or used, so its state is one record. A grant given elsewhere (the terminal's
exact-text grant, an action grant) carries the id of the request it answers and is worth
nothing on its own: it counts only while that request is `live`.

Everyone who changes a card or a grant holds `approval_lock` while reading AND writing:
the hook, git pre-push, the terminal verb, the approvals page, withdraw, expiry and
clean-up. Order: the approval lock first, then the action store's own lock.

This module never grants anything; it only closes, revokes, expires and cleans up.
"""

from __future__ import annotations

import contextlib
import datetime
import fcntl
import glob
import json
import os
import re
import sys
import time
import uuid

USAGE = ("usage: tier0_request.py acquire FD | live HASH ID | close HASH ID MECHANISM "
         "| close-approved HASH | expire TTL | cleanup PENDING_AGE RESOLVED_AGE")
LOCK_TIMEOUT = 10.0
# Upper bound for the hook's shared deadline, whatever TIER0_LOCK_TIMEOUT says. The hook
# has no timeout of its own in the settings; 60 s is the lowest default Claude Code has had,
# and a hook stopped by its timeout does not block.
MAX_HOOK_WAIT = 20.0


class RequestClosed(Exception):
    """The request is not open any more: used, rejected, withdrawn, expired or replaced."""


class LockBusy(TimeoutError):
    """A lock was not free in time. Raised before anything is changed."""


def approvals_dir(root: str) -> str:
    return os.path.join(root, ".context", "approvals")


def grant_path(root: str) -> str:
    return os.path.join(root, ".context", "working", ".tier0-approval")


def hash_pending_path(root: str) -> str:
    return grant_path(root) + ".pending"


def card_path(root: str, state: str, command_hash: str) -> str:
    return os.path.join(approvals_dir(root), f"{state}-{command_hash[:12]}.yaml")


def new_id() -> str:
    return "T0R-" + uuid.uuid4().hex


def now_iso(plus: int = 0) -> str:
    at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=plus)
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


def _epoch(stamp) -> float:
    """0 when there is no readable time."""
    try:
        return datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


# ── Waiting for locks ─────────────────────────────────────────────────────────

def hook_wait() -> float:
    """Seconds one hook run may spend waiting for locks, all waits together."""
    try:
        wait = float(os.environ.get("TIER0_LOCK_TIMEOUT") or LOCK_TIMEOUT)
    except ValueError:
        wait = LOCK_TIMEOUT
    return wait if 0 <= wait <= MAX_HOOK_WAIT else MAX_HOOK_WAIT


def deadline(timeout: float) -> float:
    """`timeout` from now, but never past the hook's shared deadline (TIER0_DEADLINE,
    on the monotonic clock, which all processes of one host share)."""
    end = time.monotonic() + timeout
    shared = os.environ.get("TIER0_DEADLINE")
    if shared:
        try:
            end = min(end, float(shared))
        except ValueError:
            pass
    return end


def flock_until(fd, end: float, what: str) -> None:
    """Take the lock or raise LockBusy at `end`. A free lock is taken even after `end`."""
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() >= end:
                raise LockBusy(f"{what} is held by another process") from None
            time.sleep(0.05)


@contextlib.contextmanager
def approval_lock(root: str, timeout: float = LOCK_TIMEOUT):
    """The lock all approvals are given, used and revoked under. Raises LockBusy.

    Under the hook the lock is already held on an inherited descriptor (TIER0_LOCK_FD).
    That is checked, not believed: the descriptor must be the lock file, and locking it
    again succeeds at once only when this process family holds it or nobody does.
    """
    path = grant_path(root) + ".lock"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    inherited = os.environ.get("TIER0_LOCK_FD", "")
    held = False
    if inherited.isdigit():
        try:
            held = os.path.samestat(os.fstat(int(inherited)), os.stat(path))
        except OSError:
            pass  # not our descriptor: take the lock the ordinary way
    if held:
        flock_until(int(inherited), 0, path)
        yield  # an error in the body leaves as it is; the hook releases the lock
        return
    with open(path, "a") as fh:
        flock_until(fh, deadline(timeout), path)
        yield  # released when fh closes


# ── Cards (all callers hold approval_lock) ────────────────────────────────────

def read_card(path: str) -> dict:
    """The card; {} when there is none or it cannot be read (then nothing is live)."""
    import yaml
    try:
        with open(path) as fh:
            data = yaml.safe_load(fh)
    except (OSError, ValueError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def write_card(path: str, data: dict) -> None:
    """Atomic: a reader never sees a half-written card."""
    import yaml
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        yaml.dump(data, fh, default_flow_style=False, sort_keys=False, allow_unicode=True)
    os.replace(tmp, path)


def _find(root: str, command_hash: str, request_id: str) -> tuple[str, dict]:
    """(path, card) of the request while it is live: still open, or approved and unused."""
    for state, status in (("pending", "pending"), ("resolved", "approved")):
        path = card_path(root, state, command_hash)
        card = read_card(path)
        if (request_id and card.get("request_id") == request_id and card.get("status") == status
                and card.get("command_hash") == command_hash):
            return path, card
    raise RequestClosed(why_closed(root, command_hash, request_id))


def why_closed(root: str, command_hash: str, request_id: str) -> str:
    """Why a request is not live, as far as the cards still show it."""
    name = f"request {request_id or '(no id)'}"
    if not any(os.path.exists(card_path(root, state, command_hash)) for state in ("pending", "resolved")):
        return f"{name} has expired or was removed"
    return f"{name} was already used, rejected, withdrawn or replaced, or has expired or was removed"


def mark_granted(root: str, command_hash: str, request_id: str, ttl: int) -> None:
    """Note on the card that the terminal is about to grant this request, and until when, so
    that expiry and clean-up leave it alone. Raises RequestClosed when it is not live."""
    path, card = _find(root, command_hash, request_id)
    card["granted_at"], card["granted_until"] = now_iso(), now_iso(ttl)
    write_card(path, card)


def live(root: str, command_hash: str, request_id: str) -> bool:
    try:
        _find(root, command_hash, request_id)
        return True
    except RequestClosed:
        return False


def _use(root: str, command_hash: str, path: str, card: dict, mechanism: str) -> None:
    resolved = card_path(root, "resolved", command_hash)
    if path == resolved:
        # A request filed since for the same text is closed with it.
        with contextlib.suppress(FileNotFoundError):
            os.unlink(card_path(root, "pending", command_hash))
    else:
        card["response"] = {"decision": "approved", "responded_at": now_iso(), "mechanism": mechanism}
    card["status"] = "consumed"
    card["response"] = {**(card.get("response") or {}), "consumed_at": now_iso()}
    write_card(path, card)
    if path != resolved:
        os.replace(path, resolved)


def close(root: str, command_hash: str, request_id: str, mechanism: str) -> None:
    """The request goes to used, as one record. Raises RequestClosed when it is not live
    and OSError when the record could not be changed; the caller then admits nothing."""
    path, card = _find(root, command_hash, request_id)
    _use(root, command_hash, path, card, mechanism)


def close_text(root: str, command_hash: str, mechanism: str, approved_only: bool = False) -> bool:
    """Close what is live for this command TEXT, whatever its id. False when nothing is.

    `approved_only`: the run is admitted by the page's own approval, which is the card.
    Otherwise the text is about to run on a grant that answered another request.
    """
    for state, status in (("resolved", "approved"), ("pending", "pending"))[:1 if approved_only else 2]:
        path = card_path(root, state, command_hash)
        card = read_card(path)
        if card.get("status") == status and card.get("command_hash") == command_hash:
            _use(root, command_hash, path, card, mechanism)
            return True
    return False


# ── The terminal's exact-text grant: "HASH EPOCH REQUEST_ID" ──────────────────

def read_words(path: str) -> list[str]:
    try:
        with open(path) as fh:
            return fh.read().split()
    except (OSError, ValueError):
        return []


def action_pending_path(root: str) -> str:
    return os.path.join(root, ".context", "working", ".tier0-action.pending.json")


def _question_ids(root: str) -> list[tuple[str, str]]:
    """(path, request id) of what the terminal verb would answer next."""
    words = read_words(hash_pending_path(root))
    try:
        with open(action_pending_path(root)) as fh:
            asked = json.load(fh)
    except (OSError, ValueError):
        asked = None
    return [(hash_pending_path(root), words[3] if len(words) > 3 else ""),
            (action_pending_path(root), asked.get("request_id", "") if isinstance(asked, dict) else "")]


def clear_questions(root: str, request_id: str | None = None) -> None:
    """Remove the terminal's questions; with an id, only those about that request."""
    for path, rid in _question_ids(root):
        if request_id is None or rid == request_id:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(path)


def revoke_grant(root: str, request_id: str) -> None:
    """Remove the exact-text grant and the terminal's questions about this request."""
    words = read_words(grant_path(root))
    if len(words) > 2 and words[2] == request_id:
        os.unlink(grant_path(root))
    clear_questions(root, request_id)


# ── Expiry and clean-up ───────────────────────────────────────────────────────

def _card_or_fields(path: str) -> dict:
    """A card that is not valid YAML is still expired, from the fields that can be read."""
    card = read_card(path)
    if card:
        return card
    try:
        with open(path, errors="replace") as fh:
            raw = fh.read()
    except OSError:
        return {}
    for key in ("timestamp", "status", "command_hash", "risk", "command_preview", "type", "request_id"):
        m = re.search(rf"^{key}:\s*[\"']?(.+?)[\"']?\s*$", raw, re.MULTILINE)
        if m:
            card[key] = m.group(1)
    return card


def _age(card: dict, since: float) -> float:
    """Seconds since the request was filed (`since`) or granted, whichever is later; 0 while
    its grant can still be used."""
    now = time.time()
    if now < _epoch(card.get("granted_until")):
        return 0
    return now - max(since, _epoch(card.get("granted_at")))


def expire(root: str, ttl: int) -> int:
    """Open requests older than `ttl` seconds become expired. Returns how many.

    A request that was granted counts from its grant. An unused approval already on record
    for the same text is never overwritten: the open request is then only removed.
    """
    count = 0
    with approval_lock(root):
        for path in sorted(glob.glob(os.path.join(approvals_dir(root), "pending-*.yaml"))):
            card = _card_or_fields(path)
            filed = _epoch(card.get("timestamp"))
            if not filed or _age(card, filed) <= ttl:
                continue
            resolved = os.path.join(approvals_dir(root), "resolved-" + os.path.basename(path)[len("pending-"):])
            # A card that is there but cannot be read may be an approval too.
            if os.path.exists(resolved) and read_card(resolved).get("status", "approved") == "approved":
                os.unlink(path)
            else:
                card["status"] = "expired"
                write_card(path, card)
                os.replace(path, resolved)
            count += 1
    return count


def cleanup(root: str, pending_age: int, resolved_age: int) -> int:
    """Delete cards whose file, and whose grant, is older than the given ages. Returns how many."""
    count = 0
    with approval_lock(root, timeout=0):  # housekeeping never waits; the next run does it
        for state, age in (("pending", pending_age), ("resolved", resolved_age)):
            for path in glob.glob(os.path.join(approvals_dir(root), f"{state}-*.yaml")):
                with contextlib.suppress(FileNotFoundError):
                    changed = os.stat(path).st_mtime
                    if time.time() - changed > age and _age(read_card(path), changed) > age:
                        os.unlink(path)
                        count += 1
    return count


MAY_BE_USED = ("an approval record could not be changed. The approval may be used up all the same: "
               "if the command is blocked again, a new approval is needed")
FAILED_PARTWAY = {
    "close": MAY_BE_USED,
    "close-approved": MAY_BE_USED,
    "expire": "a request could not be expired; others may have been expired already",
    "cleanup": "a card could not be removed; others may have been removed already",
}


def _main(argv: list[str]) -> int:
    root = os.environ.get("PROJECT_ROOT") or os.getcwd()
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    try:
        if cmd == "acquire" and len(args) == 1:
            # Prints the shared deadline first: it holds whether or not the lock is taken.
            end = time.monotonic() + hook_wait()
            print(end, flush=True)
            flock_until(int(args[0]), end, "the approval lock")
        elif cmd == "live" and len(args) == 2:
            with approval_lock(root):
                _find(root, *args)
        elif cmd == "close" and len(args) == 3:
            with approval_lock(root):
                close(root, *args)
        elif cmd == "close-approved" and len(args) == 1:
            with approval_lock(root):
                if not close_text(root, args[0], "watchtower", approved_only=True):
                    raise RequestClosed("the approval was already used")
        elif cmd == "expire" and len(args) == 1:
            print(expire(root, int(args[0])))
        elif cmd == "cleanup" and len(args) == 2:
            print(cleanup(root, int(args[0]), int(args[1])))
        else:
            print(USAGE, file=sys.stderr)
            return 2
    except RequestClosed as exc:
        print(f"Tier 0: {exc}.", file=sys.stderr)
        return 4
    except LockBusy as exc:
        print(f"Tier 0: the approval store is busy, nothing was changed ({exc}).", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Tier 0: {FAILED_PARTWAY.get(cmd, 'a record could not be read')} "
              f"({type(exc).__name__}: {exc}).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
