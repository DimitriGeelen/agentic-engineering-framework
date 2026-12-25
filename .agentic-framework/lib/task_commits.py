#!/usr/bin/env python3
"""lib/task_commits.py — which commits BELONG to a task (T-3189).

A commit belongs to T-XXX only when its SUBJECT opens with a task-id list naming it:
P-002's convention `T-XXX: …`, or a list such as `T-1, T-2: close` / `T-1/T-2: …`, which
belongs to each id listed. A commit that names the task anywhere else — a body
`Ref: T-XXX`, `unblocks T-XXX`, a mid-subject `… T-XXX filed` — is a cross-reference, and
the framework asks for those; reading them as authorship donates the referencing commit's
files to the referenced task (measured on T-3179: a T-3180 commit's `Ref: T-3179` fired the
render-surface gate on a task that touched no render surface).

`git log --grep` cannot answer this: its `^` anchors at every line of the message, not at the
subject, so `--grep "^T-X:"` still matches a body line. Commits are read with
lib/commit_records.py (T-5892) and ownership is decided on the subject by `owns()`.

Single definition for every gate that resolves task -> commits/files: the render-surface gate
(lib/render_surface.sh), close-time component resolution and the T-4024 servicing ledger
(agents/task-create/update-task.sh), the judge's changed web files (lib/reviewer/judge_cli.py)
and the review-rung component count (lib/verdict_ledger.py `_owns`).

`mentions()` is the other relation, and just as single: the commit's message names the task
anywhere. `names()`, either relation, decides who counts as a producer (lib/verdict_ledger.py),
where leaving one out is the unsafe error. Task ids are ASCII digits everywhere, and both relations
read the message as the bytes git stores: one that is not valid text still says which task it names.
Whoever selects commits with them asks `commit_records.require_matchable` first (T-5892 round 5).

CLI:
    task_commits.py files <T-XXX> [--root DIR] [-z]   the paths, unique, sorted
    task_commits.py shas  <T-XXX> [--root DIR]        one sha per line, newest first
`-z` ends each path with NUL and prints its exact bytes; scripts use it. Without it there is one
path per line, and a path that a line cannot carry (a newline, bytes that are not UTF-8) refuses.
Exit 0 with empty output when nothing belongs to the task or the project never was in a git repository
(`commit_records.no_repository`); exit 3,
with the reason on stderr and nothing on stdout, whenever the answer could not be determined
(T-5892). A caller must not read exit 3 as "no files".
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import commit_records  # noqa: E402

#: The subject opens with a task-id list: "T-3580: ...", "T-3598, T-3601: ...", "T-1/T-2: ...".
OWN_SUBJECT_RE = re.compile(rb"^\s*(T-[0-9]+(?:\s*(?:,|&|/|\+|and)\s*T-[0-9]+)*)\s*:")
TASK_ID_RE = re.compile(r"T-[0-9]+\Z")
_ANY_TASK_RE = re.compile(rb"T-[0-9]+")


def _raw(text: str | bytes) -> bytes:
    return text if isinstance(text, bytes) else text.encode("utf-8", "surrogateescape")


def owns(subject: str | bytes, task_id: str) -> bool:
    """True when `subject` opens with a task-id list that names `task_id` exactly. `subject` is the
    commit's subject as git defines it (`commit_records.Commit.subject_bytes`), not its first line."""
    m = OWN_SUBJECT_RE.match(_raw(subject or b""))
    return bool(m) and _raw(task_id) in _ANY_TASK_RE.findall(m.group(1))


def mentions(message: str | bytes, task_id: str) -> bool:
    """True when `message` names `task_id` anywhere, a branch name included, and not as part of a longer
    id. A letter or digit straight after a non-ASCII byte may be the second half of a character (GBK,
    Shift_JIS), so it does not make the id longer: when in doubt the task is named."""
    return re.search(rb"(?:(?<![A-Za-z0-9])|(?<=[\x80-\xff][A-Za-z0-9]))" + re.escape(_raw(task_id))
                     + rb"(?![0-9])", _raw(message)) is not None


def names(commit: commit_records.Commit, task_id: str) -> bool:
    """True when `commit` mentions the task or belongs to it. Whoever made it is a producer of the task."""
    return mentions(commit.body, task_id) or owns(commit.subject_bytes, task_id)


def ids_in(message: str | bytes) -> set[str]:
    """Every task id in `message`: each one that `mentions` or `owns` could name is among them."""
    return {t.decode("ascii") for t in _ANY_TASK_RE.findall(_raw(message))}


def owned_commits(root: str | Path, task_id: str, *, all_refs: bool = True,
                  rev_range: str | None = None, timeout: int = 60
                  ) -> list[tuple[str, str, list[str]]]:
    """[(sha, subject, paths)] of the commits that belong to `task_id`, newest first; the subject is for
    printing (`Commit.shown_subject`).

    Raises subprocess.CalledProcessError / OSError / TimeoutExpired when git cannot answer, and
    commit_records.HistoryRecordError (a SubprocessError) when a record cannot be read (T-5892);
    callers that must fail closed can tell that apart from "no commits". So does a repository that
    does not hold its whole history, or a commit in an encoding that can hide a task id
    (`commit_records.require_matchable`): neither can say that nothing belongs to the task."""
    if not TASK_ID_RE.match(task_id or ""):
        return []
    if rev_range or not all_refs:
        commit_records.require_complete_history(root)
        listed = commit_records.commits(root, rev_range or "HEAD", timeout=timeout, decode=False)
    else:
        listed = commit_records.whole_history(root, timeout=timeout)
    commit_records.require_matchable(listed)
    mine = [c for c in listed if owns(c.subject_bytes, task_id)]
    paths = commit_records.paths(root, mine, timeout=timeout)
    return [(c.sha, c.shown_subject, p) for c, p in zip(mine, paths)]


def owned_files(root: str | Path, task_id: str, **kw) -> list[str]:
    """Unique, sorted paths changed by the commits that belong to `task_id`."""
    return sorted({p for _, _, paths in owned_commits(root, task_id, **kw) for p in paths})


def _refuse(why: object) -> int:
    print(f"task_commits: {why}", file=sys.stderr)
    return 3


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Commits that belong to a task (subject prefix).")
    ap.add_argument("what", choices=["files", "shas"])
    ap.add_argument("task_id")
    ap.add_argument("--root", default=".")
    ap.add_argument("-z", action="store_true", dest="nul", help="end each item with NUL, exact bytes")
    a = ap.parse_args(argv)
    try:
        if commit_records.no_repository(a.root):
            return 0
        commits = owned_commits(a.root, a.task_id)
    except (OSError, subprocess.SubprocessError) as e:
        err = getattr(e, "stderr", None)
        return _refuse(f"{e} {err.decode('utf-8', 'replace').strip()[:300] if err else ''}".strip())
    if a.what == "shas":
        items = [sha.encode() for sha, _, _ in commits]
    else:
        items = [os.fsencode(p) for p in sorted({p for _, _, paths in commits for p in paths})]
    if not a.nul:
        for item in items:
            try:
                item.decode("utf-8")
            except UnicodeDecodeError:
                return _refuse(f"path {item!r} is not UTF-8; use -z")
            if b"\n" in item:
                return _refuse(f"path {item!r} holds a newline; use -z")
    sys.stdout.flush()
    sys.stdout.buffer.write(b"".join(i + (b"\0" if a.nul else b"\n") for i in items))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
