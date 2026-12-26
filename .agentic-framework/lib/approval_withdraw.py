#!/usr/bin/env python3
"""T-5621: withdraw ONE pending Tier 0 request.

A Tier 0 block writes a pending card (`.context/approvals/pending-<id>.yaml`)
plus the hash and action pending files the approve paths read. A requester that
caused a block by mistake (a deliberately refused probe, say) had no way to take
the request back, so the operator was asked to decide on something nobody wanted.

This module only REMOVES a request. It never writes `.tier0-approval` or
`tier0-action-approvals.json`, and it refuses a request that is already approved
or resolved, so it opens no path to approval. Agents may use it (the request is
theirs to withdraw); every withdrawal is logged to
`.context/working/tier0-withdrawals.jsonl`.

CLI: approval_withdraw.py withdraw <card-id|command-hash> --reason "…"
"""
from __future__ import annotations

import datetime
import getpass
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tier0_request  # noqa: E402

ID_RE = re.compile(r"^[0-9a-f]{12}(?:[0-9a-f]{52})?$")


class WithdrawRefused(Exception):
    pass


def _paths(root: str) -> dict:
    w = os.path.join(root, ".context", "working")
    return {
        "approvals": os.path.join(root, ".context", "approvals"),
        "working": w,
        "hash_pending": os.path.join(w, ".tier0-approval.pending"),
        "action_pending": os.path.join(w, ".tier0-action.pending.json"),
        "approval": os.path.join(w, ".tier0-approval"),
        "log": os.path.join(w, "tier0-withdrawals.jsonl"),
    }


def _first_word(path: str) -> str:
    try:
        with open(path) as fh:
            parts = fh.read().split()
        return parts[0] if parts else ""
    except OSError:
        return ""


def _load_yaml(path: str) -> dict:
    import yaml
    with open(path) as fh:
        data = yaml.safe_load(fh)
    return data if isinstance(data, dict) else {}


def withdraw(root: str, ref: str, reason: str, by: str) -> dict:
    """Withdraw the pending card named by `ref` (12-char id or full 64-char hash).

    T-5930: read and changed under the approval lock, so a withdrawal can neither undo a
    decision nor remove an approval given meanwhile.
    """
    ref = (ref or "").strip().lower()
    if not ID_RE.match(ref):
        raise WithdrawRefused(f"not a card id or command hash: {ref!r} (12 or 64 hex characters)")
    if not (reason or "").strip():
        raise WithdrawRefused("a --reason is required")
    try:
        with tier0_request.approval_lock(root):
            return _withdraw_locked(root, ref, reason, by)
    except TimeoutError:
        raise WithdrawRefused("the approval store is busy; nothing was changed. Try again")


def _withdraw_locked(root: str, ref: str, reason: str, by: str) -> dict:
    p = _paths(root)
    cid = ref[:12]
    card = os.path.join(p["approvals"], f"pending-{cid}.yaml")
    resolved = os.path.join(p["approvals"], f"resolved-{cid}.yaml")
    if not os.path.isfile(card):
        if os.path.isfile(resolved):
            try:
                status = _load_yaml(resolved).get("status", "resolved")
            except Exception:
                status = "resolved"
            raise WithdrawRefused(f"request {cid} is already {status}; only a pending request can be withdrawn")
        raise WithdrawRefused(f"no pending request {cid}")
    try:
        data = _load_yaml(card)
    except Exception as exc:
        raise WithdrawRefused(f"cannot read request {cid}: {exc}")
    chash = str(data.get("command_hash", ""))
    if len(ref) == 64 and chash != ref:
        raise WithdrawRefused(f"hash does not match request {cid}")
    if chash and _first_word(p["approval"]) == chash:
        raise WithdrawRefused(f"request {cid} is already approved (.tier0-approval); it cannot be withdrawn")

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        user = getpass.getuser()
    except Exception:
        user = ""
    data["status"] = "withdrawn"
    data["response"] = {"decision": "withdrawn", "feedback": reason, "responded_at": now,
                        "mechanism": "withdraw", "by": by}

    import yaml
    tmp = resolved + ".tmp"
    with open(tmp, "w") as fh:
        yaml.safe_dump(data, fh, default_flow_style=False, sort_keys=False, allow_unicode=True)
    os.replace(tmp, resolved)
    os.unlink(card)

    # The legacy hash request and the action request of the same block go too,
    # so `fw tier0 approve` cannot approve what was withdrawn. Other blocks' are kept.
    if chash and _first_word(p["hash_pending"]) == chash:
        os.unlink(p["hash_pending"])
    try:
        with open(p["action_pending"]) as fh:
            ap = json.load(fh)
        if chash and isinstance(ap, dict) and ap.get("command_hash") == chash:
            os.unlink(p["action_pending"])
    except (OSError, ValueError):
        pass

    rec = {"at": now, "by": by, "user": user, "agent_id": os.environ.get("FW_AGENT_ID", ""),
           "id": cid, "command_hash": chash,
           "command_preview": str(data.get("command_preview", ""))[:200], "reason": reason}
    os.makedirs(p["working"], exist_ok=True)
    with open(p["log"], "a") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")
    return rec


USAGE = ("usage: approval_withdraw.py withdraw <card-id|command-hash> --reason \"why\"\n"
         "  Withdraws one pending Tier 0 request (removes it, approves nothing; logged).")


def _main(argv: list[str]) -> int:
    # T-5630: help is answered before any id parsing, wherever the flag sits.
    if argv[:1] == ["withdraw"] and any(a in ("--help", "-h") for a in argv[1:]):
        print(USAGE)
        return 0
    if len(argv) < 2 or argv[0] != "withdraw":
        print("usage: approval_withdraw.py withdraw <card-id|command-hash> --reason \"…\"", file=sys.stderr)
        return 2
    ref, reason, rest = argv[1], "", argv[2:]
    while rest:
        if rest[0] == "--reason" and len(rest) > 1:
            reason, rest = rest[1], rest[2:]
        else:
            print(f"unknown argument: {rest[0]}", file=sys.stderr)
            return 2
    root = os.environ.get("PROJECT_ROOT") or os.getcwd()
    by = "agent" if os.environ.get("CLAUDECODE") == "1" else "human"
    try:
        rec = withdraw(root, ref, reason, by)
    except WithdrawRefused as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 1
    print(f"Withdrawn: request {rec['id']} ({rec['command_preview'][:80]})")
    print("  Nothing was approved. Logged to .context/working/tier0-withdrawals.jsonl.")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
