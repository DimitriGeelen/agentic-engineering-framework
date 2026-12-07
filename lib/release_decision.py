#!/usr/bin/env python3
"""Authenticated, commit-bound release decisions (T-5584; T-4364 record).

A release decision row lives in the tracked file `.context/releases/decisions.jsonl`, so the file
alone proves nothing: anything that can change repository content can add a row. A row therefore
counts only when

  1. it carries an HMAC-SHA256 signature (`sig`) made with this host's key
     `.context/secrets/release-decision.key` -- git-ignored, created 0600 by `fw release decide`,
     and refused when it is tracked in git, is a symlink or is too short; and
  2. it is bound (`commit`) to the commit the release starts from: HEAD itself, or an ancestor of
     HEAD where every change since then is to the decisions file only (recording the decision and
     committing it must not void it).

Fail closed: if the key or git cannot be read, no row counts and the caller refuses.

What this does NOT claim (same residual as T-3581): every local agent runs as the same user and
can read the key, so it stops repository content and stale decisions from authorising a release,
not a local process that forges a row. Interactive runs (operator at the terminal) are not gated.

CLI (called from lib/release.sh):
  release_decision.py sign  <root> <version> <decided_by> <ref>   append a signed, HEAD-bound row
  release_decision.py check <root> <version>                      rc 0 + summary, rc 1 + reason
"""
from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

DECISIONS_REL = ".context/releases/decisions.jsonl"
KEY_REL = ".context/secrets/release-decision.key"
DECIDERS = ("operator", "field-evidence")
SIGNED_FIELDS = ("version", "decided_by", "ref", "ts", "commit")
MIN_KEY_BYTES = 32


class DecisionError(Exception):
    pass


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def _key_tracked(root: Path) -> bool:
    """True when the key path is in the index or in HEAD. Raises when git cannot answer."""
    r = _git(root, "rev-parse", "--is-inside-work-tree")
    if r.returncode != 0 or r.stdout.strip() != "true":
        raise DecisionError(f"cannot read git at {root}, so the key's status cannot be checked")
    if _git(root, "ls-files", "--error-unmatch", "--", KEY_REL).returncode == 0:
        return True
    return _git(root, "cat-file", "-e", f"HEAD:{KEY_REL}").returncode == 0


def _ensure_ignored(root: Path) -> None:
    """Keep a new key out of `git add -A` where the project does not ignore .context/secrets/
    (consumer projects): add it to this clone's .git/info/exclude. Best effort; the tracked-key
    check in load_key is the control."""
    if _git(root, "check-ignore", "-q", "--", KEY_REL).returncode == 0:
        return
    r = _git(root, "rev-parse", "--git-path", "info/exclude")
    if r.returncode != 0:
        return
    excl = Path(r.stdout.strip())
    if not excl.is_absolute():
        excl = root / excl
    try:
        excl.parent.mkdir(parents=True, exist_ok=True)
        with open(excl, "a") as fh:
            fh.write(f"\n# T-5584: host-local release-decision key\n/{KEY_REL}\n")
    except OSError:
        pass


def load_key(root: Path, create: bool = False) -> bytes:
    path = root / KEY_REL
    remedy = (f"record the decision on the release host with `fw release decide` (it creates "
              f"{KEY_REL}, git-ignored, mode 0600)")
    if _key_tracked(root):
        raise DecisionError(f"{KEY_REL} is tracked in git; a key in repository content authenticates "
                            f"nothing. Remove it from git (`git rm --cached {KEY_REL}`), delete the "
                            f"file, and record the decision again")
    if os.path.islink(path):
        raise DecisionError(f"{KEY_REL} is a symlink; refusing to use it. Delete it and {remedy}")
    if not path.exists():
        if not create:
            raise DecisionError(f"no release-decision key ({KEY_REL}); {remedy}")
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(os.urandom(32).hex() + "\n")
        _ensure_ignored(root)
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode):
        raise DecisionError(f"{KEY_REL} is not a regular file; delete it and {remedy}")
    key = path.read_bytes().strip()
    if len(key) < MIN_KEY_BYTES:
        raise DecisionError(f"{KEY_REL} is shorter than {MIN_KEY_BYTES} bytes; delete it and {remedy}")
    return key


def _canonical(row: dict) -> bytes:
    return json.dumps({k: row.get(k) for k in SIGNED_FIELDS}, sort_keys=True,
                      separators=(",", ":")).encode()


def signature(row: dict, key: bytes) -> str:
    return hmac.new(key, _canonical(row), hashlib.sha256).hexdigest()


def head(root: Path) -> str:
    r = _git(root, "rev-parse", "--verify", "HEAD^{commit}")
    if r.returncode != 0:
        raise DecisionError("cannot resolve HEAD")
    return r.stdout.strip()


def binding_ok(root: Path, commit: str, at: str) -> tuple[bool, str]:
    """Is a decision bound to `commit` valid for a release starting at `at`?"""
    if not isinstance(commit, str) or len(commit) != 40:
        return False, "the row is not bound to a commit"
    if commit == at:
        return True, ""
    if _git(root, "merge-base", "--is-ancestor", commit, at).returncode != 0:
        return False, f"it is bound to {commit[:12]}, which is not an ancestor of HEAD {at[:12]}"
    r = _git(root, "diff", "--name-only", "--no-renames", commit, at)
    if r.returncode != 0:
        return False, f"cannot compare {commit[:12]} with HEAD"
    changed = [p for p in r.stdout.splitlines() if p]
    others = [p for p in changed if p != DECISIONS_REL]
    if others:
        return False, (f"it is bound to {commit[:12]} and {len(others)} other file(s) changed since "
                       f"(e.g. {others[0]})")
    return True, ""


def sign(root: Path, version: str, decided_by: str, ref: str) -> dict:
    if decided_by not in DECIDERS:
        raise DecisionError(f"decided_by must be one of {DECIDERS}")
    key = load_key(root, create=True)
    row = {"version": version, "decided_by": decided_by, "ref": ref,
           "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "commit": head(root)}
    row["sig"] = signature(row, key)
    path = root / DECISIONS_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as fh:
        fh.write(json.dumps(row) + "\n")
    return row


def check(root: Path, version: str) -> tuple[bool, str]:
    """(True, summary) for the newest valid row for `version`, else (False, why none counts)."""
    path = root / DECISIONS_REL
    rows = []
    if path.is_file():
        for line in path.read_text(errors="replace").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get("version") == version:
                rows.append(row)
    if not rows:
        return False, f"no release decision is recorded for {version}"
    try:
        key = load_key(root)
        at = head(root)
    except DecisionError as e:
        return False, f"{len(rows)} row(s) for {version} cannot be verified: {e}"
    reasons = []
    for row in reversed(rows):
        if row.get("decided_by") not in DECIDERS or not row.get("ref"):
            reasons.append("a row lacks a recognised decided_by or a ref")
            continue
        sig = row.get("sig")
        if not isinstance(sig, str) or not hmac.compare_digest(sig, signature(row, key)):
            reasons.append("a row has no valid signature from this host's key (unsigned, edited, "
                           "or written elsewhere)")
            continue
        ok, why = binding_ok(root, row.get("commit"), at)
        if not ok:
            reasons.append(why)
            continue
        return True, "%s by %s (%s) at %s, bound to %s" % (
            row["version"], row["decided_by"], row["ref"], row.get("ts", "?"), row["commit"][:12])
    return False, f"none of the {len(rows)} row(s) for {version} counts: " + "; ".join(dict.fromkeys(reasons))


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "check":
        ok, msg = check(Path(argv[1]), argv[2])
        print(msg)
        return 0 if ok else 1
    if len(argv) == 5 and argv[0] == "sign":
        try:
            row = sign(Path(argv[1]), argv[2], argv[3], argv[4])
        except (DecisionError, OSError) as e:
            print(f"cannot record the decision: {e}", file=sys.stderr)
            return 1
        print(row["commit"])
        return 0
    print("usage: release_decision.py sign <root> <version> <decided_by> <ref> | check <root> <version>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
