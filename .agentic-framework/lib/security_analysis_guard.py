#!/usr/bin/env python3
"""Security analyses stay out of the public repository until fixed (T-5578, D-1143).

Operator ruling 2026-12-05 (T-5577): threat models, lists of uncontrolled attack paths and
exploit reproductions are kept in the git-ignored location `.context/private/security/` until
their fixes land. This check refuses to PUBLISH one. A file counts as a security analysis when:

  - it sits under `.context/private/` (force-added past the .gitignore rule), or
  - its file name says so: "threat model" or "attack path" (any of `-`, `_`, space or nothing
    between the words; "threat-modeler" is a role, not an analysis), or
  - its YAML front matter (the file opens with `---`) carries `visibility: private-until-fixed`.

  security_analysis_guard.py audit [--push-range "A..B C..D"]

With a push range (the flag, or FW_PUSH_RANGE exported by the pre-push hook) every file a
pushed commit adds or changes is judged, in the content of that commit. Deletions pass: removing
an analysis is what the rule wants. Without a range the tracked tree at HEAD is judged by
location and marker only; a name match alone is not judged there, because the T-5006 model the
ruling left in place would fail every audit.

Exit: 0 clean, 2 a security analysis would be published (or is tracked), 3 could not decide
(git error, bad range): the audit maps 3 to FAIL, so a push the check cannot judge is refused.

Bypass, operator only: FW_ALLOW_SECURITY_ANALYSIS_PUSH=1 (with FW_BYPASS_RATIONALE). Refused
when CLAUDECODE=1. Each honoured use is logged Tier-2 to .context/working/.gate-bypass-log.yaml.
Releasing an analysis after its fix lands is that operator step.

Env: PROJECT_ROOT, FW_PUSH_RANGE, FW_ALLOW_SECURITY_ANALYSIS_PUSH, FW_BYPASS_RATIONALE,
CLAUDECODE. Stdlib only.
"""
from __future__ import annotations

import datetime
import os
import re
import subprocess
import sys
from pathlib import Path

PROJECT = Path(os.environ.get("PROJECT_ROOT") or Path.cwd())
PRIVATE_DIR = ".context/private/"
SECURITY_DIR = ".context/private/security/"
MARKER = "visibility: private-until-fixed"
BYPASS_ENV = "FW_ALLOW_SECURITY_ANALYSIS_PUSH"

_NAME = re.compile(r"threat[-_ ]?model(?!l?er)|attack[-_ ]?paths?", re.IGNORECASE)
_MARKER_LINE = re.compile(r"""^visibility:\s*["']?private-until-fixed["']?\s*(#.*)?$""")
_TEXT_EXT = {"md", "markdown", "txt", "rst", "adoc", "yaml", "yml"}
_HEAD_BYTES = 16384
_ZERO = "0" * 40


class CheckError(Exception):
    pass


def _git_bytes(*args: str) -> bytes:
    try:
        p = subprocess.run(["git", "-C", str(PROJECT), *args], capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        raise CheckError(f"git {' '.join(args[:2])} could not run: {e}")
    if p.returncode != 0:
        raise CheckError(f"git {' '.join(args[:3])} failed: "
                         f"{p.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return p.stdout


def _git(*args: str) -> str:
    return _git_bytes(*args).decode("utf-8", "replace")


def has_marker(text: str) -> bool:
    """True when YAML front matter (file opens with ---) declares the private marker."""
    lines = text.lstrip("﻿").splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:200]:
        if line.strip() in ("---", "..."):
            return False
        if _MARKER_LINE.match(line.strip()):
            return True
    return False


def reasons(path: str, head: str | None) -> list[str]:
    """Why PATH (with leading content HEAD, or None when not read) is a security analysis."""
    out = []
    if path.startswith(PRIVATE_DIR):
        out.append(f"it is under {PRIVATE_DIR} (the private location)")
    if _NAME.search(os.path.basename(path)):
        out.append("its name says threat model / attack path")
    if head is not None and has_marker(head):
        out.append(f"its front matter says '{MARKER}'")
    return out


def _blob_head(spec: str) -> str:
    data = _git_bytes("cat-file", "blob", spec)[:_HEAD_BYTES]
    return data.decode("utf-8", "replace")


def _commits(rng: str) -> list[str]:
    if not re.fullmatch(r"[0-9A-Za-z^~@{}/._-]+\.\.[0-9A-Za-z^~@{}/._-]+", rng):
        raise CheckError(f"bad push range '{rng}' (want A..B)")
    return [c for c in _git("rev-list", rng).split() if c]


def _changed(commit: str) -> list[str]:
    """Files COMMIT adds or changes, against its first parent (or the empty tree)."""
    parents = _git("rev-list", "--parents", "-n", "1", commit).split()[1:]
    base = parents[0] if parents else _git("hash-object", "-t", "tree", "/dev/null").strip()
    out = _git("diff-tree", "-r", "-z", "--no-renames", "--name-only",
               "--diff-filter=ACMRT", base, commit)
    return [p for p in out.split("\0") if p]


def check_range(push_range: str) -> list[tuple[str, str, list[str]]]:
    hits = []
    seen = set()
    for rng in push_range.split():
        for c in _commits(rng):
            for path in _changed(c):
                if (c, path) in seen:
                    continue
                seen.add((c, path))
                why = reasons(path, _blob_head(f"{c}:{path}"))
                if why:
                    hits.append((c[:12], path, why))
    return hits


def check_tree() -> list[tuple[str, str, list[str]]]:
    hits = []
    for path in [p for p in _git("ls-files", "-z").split("\0") if p]:
        head = None
        ext = path.rsplit(".", 1)[-1].lower() if "." in os.path.basename(path) else ""
        if ext in _TEXT_EXT:
            try:
                with open(PROJECT / path, "rb") as fh:
                    head = fh.read(_HEAD_BYTES).decode("utf-8", "replace")
            except OSError:
                head = None  # deleted in the work tree; nothing left to publish from here
        why = [r for r in reasons(path, head) if "name says" not in r]
        if why:
            hits.append(("HEAD", path, why))
    return hits


def _log_bypass(hits) -> None:
    log = PROJECT / ".context" / "working" / ".gate-bypass-log.yaml"
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rationale = os.environ.get("FW_BYPASS_RATIONALE", "unspecified").replace("\n", " ")
    files = ", ".join(sorted({p for _, p, _ in hits}))[:1000]
    entry = (f"- ts: '{ts}'\n"
             f"  gate: security-analysis-push\n"
             f"  task: T-5578\n"
             f"  mechanism: {BYPASS_ENV}=1\n"
             f"  files: {files!r}\n"
             f"  rationale: {rationale!r}\n")
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(entry)


def run(push_range: str) -> int:
    try:
        hits = check_range(push_range) if push_range.strip() else check_tree()
    except CheckError as e:
        print(f"FAIL could not decide: {e}")
        print("Security analyses: check could not run — the push is refused until it can "
              "(run: python3 lib/security_analysis_guard.py audit)")
        return 3
    scope = "pushed commits" if push_range.strip() else "tracked tree"
    if not hits:
        print(f"Security analyses: none in the {scope} (T-5578)")
        return 0
    for c, path, why in hits:
        print(f"FAIL {path} ({c}): {'; '.join(why)}")
    if os.environ.get(BYPASS_ENV) == "1":
        if os.environ.get("CLAUDECODE") == "1":
            print(f"FAIL {BYPASS_ENV}=1 refused under agent control (CLAUDECODE=1): only the "
                  "operator releases a security analysis")
        else:
            try:
                _log_bypass(hits)
            except OSError as e:
                print(f"FAIL bypass could not be logged ({e}); refused")
                return 3
            print(f"Security analyses: {len(hits)} file(s) released by the operator "
                  f"({BYPASS_ENV}=1, logged Tier-2)")
            return 0
    print(f"Security analyses: {len(hits)} file(s) in the {scope} would be published. Keep them in "
          f"{SECURITY_DIR} (git-ignored, served by Watchtower) until the fix lands; "
          f"operator release: {BYPASS_ENV}=1 FW_BYPASS_RATIONALE=\"...\" git push (logged Tier-2)")
    return 2


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "audit":
        print(__doc__.strip().splitlines()[0])
        print("usage: security_analysis_guard.py audit [--push-range \"A..B ...\"]", file=sys.stderr)
        return 3
    push_range = os.environ.get("FW_PUSH_RANGE", "")
    if "--push-range" in argv:
        i = argv.index("--push-range")
        if i + 1 >= len(argv):
            print("FAIL --push-range needs a value")
            return 3
        push_range = argv[i + 1]
    return run(push_range)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
