"""Reference-aware sweep of review screenshots of closed tasks (T-5724, slice 1 of T-5723).

    fw evidence sweep [--apply] [--task T-XXX] [--grace-days N] [--json]

Scope: files under `.context/visual/<T-id>/` (raw captures) and
`.context/working/judge-evidence/<T-id>/` (review working copies) only. Nothing under
`.context/reviews/` is ever touched: the ledgers and the evidence store stay as they are.

Dry-run by default; files are deleted only with `--apply`. A file is deleted only when ALL hold:

1. its task file is in `.tasks/completed/` (and not also in `.tasks/active/`) and its
   frontmatter `date_finished` is older than the grace period (config EVIDENCE_SWEEP_GRACE_DAYS,
   default 14; env FW_EVIDENCE_SWEEP_GRACE_DAYS > .framework.yaml > default);
2. no line of any `.context/reviews/**/*.jsonl` cites it: not its path, not a directory above it
   (a directory citation hashes every file under it), and not a glob prefix of it. A scope root
   itself (`.context/visual`) counts as cited only when a row carries it as an exact JSON value;
   mentioned inside prose it would keep every file. A file whose SHA-256 alone appears in a
   ledger is NOT kept (T-5727): no verifier re-opens a raw capture known only by its hash —
   `verdict_ledger._visual_fault` compares hash sets, `_evidence_hash` re-reads only the paths in
   a row's `evidence` list, and migrated originals are read from git blobs — so such a file is a
   duplicate of bytes held elsewhere (reader list: T-5727 task file, "Evidence readers");
3. no review for the task is in flight: no registered review dispatch for the task is without a
   completion while its `complete_by` window (or ts + the default TTL) is open, and no review run
   for the task was registered within the default TTL. When the ledgers cannot be read the task
   counts as in flight;
4. every evidence-store blob the task's ledger rows cite (store paths in those rows, and the store
   blobs the T-5664 migration map names for paths those rows cite) exists and hashes to its name.
   If any does not, the whole task is skipped and reported.

The citation test is a text scan of every ledger line, not a field-by-field parse. That is a
superset of what `lib/verdict_ledger.py` reads (`evidence`, `evidence_sha256`, run `captures` /
`pages`, completion `verdicts`, …) and keeps working when a ledger gains a new field: a false
"cited" keeps a file, a false "uncited" would break a row, so the scan errs toward keeping.

Each deletion is appended to `.context/visual/sweep-log.jsonl` (git-ignored with the rest of
`.context/visual/`; this module only ever appends to it): {path, size, sha256, task, ts}.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

GRACE_KEY = "EVIDENCE_SWEEP_GRACE_DAYS"
GRACE_DEFAULT = 14
SCOPES = (".context/visual", ".context/working/judge-evidence")
REVIEWS_REL = ".context/reviews"
STORE_REL = ".context/reviews/evidence/blobs"
MAP_REL = ".context/reviews/evidence/migration-map.jsonl"
LOG_REL = ".context/visual/sweep-log.jsonl"
#: same default as lib/verdict_ledger.DEFAULT_TTL (seconds a review dispatch may run).
DEFAULT_TTL = 4500

_TASK_DIR_RE = re.compile(r"^T-\d+$")
_PATH_RE = re.compile(r"\.context/(?:visual|working/judge-evidence)(?:/[^\s\"'\\,;)\]}>|]*)?")
_STORE_RE = re.compile(r"\.context/reviews/evidence/blobs/([0-9a-f]{64})\.webp")
_GLOB_CHARS = "*?["


# --- config ---------------------------------------------------------------------------------

def grace_days(root: Path) -> int:
    raw = os.environ.get(f"FW_{GRACE_KEY}") or ""
    if not raw:
        try:
            import yaml
            data = yaml.safe_load((root / ".framework.yaml").read_text()) or {}
            for scope in (data, data.get("config") or {}):
                if isinstance(scope, dict) and scope.get(GRACE_KEY) not in (None, ""):
                    raw = str(scope[GRACE_KEY])
                    break
        except Exception:  # noqa: BLE001 - no or unreadable config: the default
            raw = ""
    try:
        n = int(str(raw).strip())
    except ValueError:
        return GRACE_DEFAULT
    return n if n >= 0 else GRACE_DEFAULT


# --- task state -----------------------------------------------------------------------------

def _parse_ts(s) -> float | None:
    if not s:
        return None
    s = str(s).strip().strip("'\"")
    try:
        d = _dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        try:
            d = _dt.datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=_dt.timezone.utc)
    return d.timestamp()


def closed_at(root: Path, task: str) -> tuple[float | None, str]:
    """(close time, '') when `task` is in .tasks/completed/ only; else (None, why it is not)."""
    if list((root / ".tasks/active").glob(f"{task}-*.md")) + list((root / ".tasks/active").glob(f"{task}.md")):
        return None, "task is active"
    files = list((root / ".tasks/completed").glob(f"{task}-*.md")) + \
        list((root / ".tasks/completed").glob(f"{task}.md"))
    if not files:
        return None, "no task file in .tasks/completed/"
    text = files[0].read_text(encoding="utf-8", errors="replace")
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    fm = m.group(1) if m else ""
    dm = re.search(r"^date_finished:\s*(.*)$", fm, re.M)
    ts = _parse_ts(dm.group(1)) if dm else None
    if ts is None:
        return None, "closed task has no readable date_finished"
    return ts, ""


# --- ledger references ----------------------------------------------------------------------

class Refs:
    def __init__(self) -> None:
        self.paths: set[str] = set()        # cited paths (files or directories), normalised
        self.prefixes: set[str] = set()     # glob citations, cut at the first glob char
        self.task_lines: dict[str, list[str]] = {}   # task id -> raw lines of rows naming it


def _norm(p: str) -> str:
    return os.path.normpath(p).replace("\\", "/")


def _strings(o):
    """Every string value and dict key in a parsed JSON row."""
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield str(k)
            yield from _strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from _strings(v)


def scan_refs(root: Path) -> Refs:
    refs = Refs()
    base = root / REVIEWS_REL
    for f in sorted(base.rglob("*.jsonl")) if base.is_dir() else []:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if not line.strip():
                    continue
                for m in _PATH_RE.finditer(line):
                    tok = m.group(0)
                    cut = min((tok.find(c) for c in _GLOB_CHARS if c in tok), default=-1)
                    if cut >= 0:
                        refs.prefixes.add(tok[:cut])
                        continue
                    n = _norm(tok.rstrip("/.:"))
                    if n not in SCOPES:      # a bare scope root in prose is not a citation
                        refs.paths.add(n)
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                for v in _strings(row):         # a scope root as an exact value IS one
                    n = _norm(v.rstrip("/")) if v else ""
                    if n in SCOPES:
                        refs.paths.add(n)
                if isinstance(row, dict):
                    t = row.get("task") or row.get("task_id")
                    if isinstance(t, str) and _TASK_DIR_RE.match(t):
                        refs.task_lines.setdefault(t, []).append(line)
    return refs


def cited(rel: str, refs: Refs) -> str:
    """Why `rel` is cited ('' when it is not): its path, a directory above it, or a glob prefix.
    A SHA-256 match alone is not a citation (T-5727)."""
    p = rel
    while p and p not in (".", ".context"):
        if p in refs.paths:
            return "path cited" if p == rel else f"directory {p} cited"
        p = os.path.dirname(p)
    for pre in refs.prefixes:
        if rel.startswith(pre):
            return f"glob {pre}* cited"
    return ""


# --- in flight ------------------------------------------------------------------------------

def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


class Flight:
    """Review activity per task, read once from the dispatch, completion and run ledgers."""

    def __init__(self, root: Path, now: float) -> None:
        self.now = now
        self.error = ""
        self.dispatches: dict[str, list[dict]] = {}
        self.runs: dict[str, list[dict]] = {}
        self.completed: set[str] = set()
        try:
            rv = root / REVIEWS_REL
            for r in _read_jsonl(rv / "review-dispatches.jsonl"):
                self.dispatches.setdefault(str(r.get("task")), []).append(r)
            for r in _read_jsonl(rv / "review-completions.jsonl"):
                if r.get("kind", "completion") == "completion" and r.get("dispatch_id"):
                    self.completed.add(str(r["dispatch_id"]))
            for r in _read_jsonl(rv / "review-runs.jsonl"):
                self.runs.setdefault(str(r.get("task")), []).append(r)
        except Exception as e:  # noqa: BLE001 - unreadable ledgers: every task is in flight
            self.error = f"review ledgers unreadable ({e})"

    def in_flight(self, task: str) -> str:
        """Why a review of `task` may still be running ('' when none can be)."""
        if self.error:
            return self.error
        for d in self.dispatches.get(task, []):
            did = str(d.get("dispatch_id") or "")
            if did and did in self.completed:
                continue
            deadline = d.get("complete_by")
            try:
                deadline = float(deadline) if deadline is not None else None
            except (TypeError, ValueError):
                return f"dispatch {did or '?'} has an unreadable complete_by"
            if deadline is None:
                ts = _parse_ts(d.get("ts"))
                if ts is None:
                    return f"dispatch {did or '?'} has no complete_by and no readable ts"
                deadline = ts + DEFAULT_TTL
            if self.now <= deadline:
                return f"dispatch {did} has no completion and its window is open"
        for r in self.runs.get(task, []):
            ts = _parse_ts(r.get("ts"))
            if ts is None or self.now <= ts + DEFAULT_TTL:
                return f"review run {r.get('run_id', '?')} registered within the last {DEFAULT_TTL}s"
        return ""


# --- evidence-store re-verify ---------------------------------------------------------------

def _sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_map(root: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in _read_jsonl(root / MAP_REL):
        if isinstance(r.get("old_path"), str):
            out.setdefault(r["old_path"], r)
    return out


def blob_faults(root: Path, task: str, refs: Refs, mapping: dict[str, dict]) -> list[str]:
    """Store blobs the task's rows cite that are missing or do not hash to their name."""
    want: set[str] = set()
    for line in refs.task_lines.get(task, []):
        want.update(_STORE_RE.findall(line))
        for old, mrow in mapping.items():
            if old in line:
                want.update(s for s in (mrow.get("store") or []) if isinstance(s, str))
    faults = []
    for sha in sorted(want):
        p = root / STORE_REL / f"{sha}.webp"
        if not p.is_file():
            faults.append(f"{STORE_REL}/{sha}.webp missing")
        elif _sha_file(p) != sha:
            faults.append(f"{STORE_REL}/{sha}.webp does not hash to its name")
    return faults


# --- the sweep ------------------------------------------------------------------------------

def sweep(root: Path, *, apply: bool = False, grace: int | None = None,
          only_task: str = "", now: float | None = None) -> dict:
    root = Path(root)
    now = time.time() if now is None else now
    grace = grace_days(root) if grace is None else grace
    refs = scan_refs(root)
    flight = Flight(root, now)
    mapping = _load_map(root)
    rep = {"mode": "apply" if apply else "dry-run", "grace_days": grace,
           "deleted": 0, "deleted_bytes": 0, "kept": 0, "kept_bytes": 0,
           "kept_by_reason": {}, "skipped_tasks": {}, "deletions": [], "log": LOG_REL}

    def keep(n: int, size: int, why: str) -> None:
        rep["kept"] += n
        rep["kept_bytes"] += size
        rep["kept_by_reason"][why] = rep["kept_by_reason"].get(why, 0) + n

    tasks: dict[str, list[Path]] = {}
    for scope in SCOPES:
        sdir = root / scope
        if not sdir.is_dir():
            continue
        for tdir in sorted(sdir.iterdir()):
            if tdir.is_dir() and not tdir.is_symlink() and _TASK_DIR_RE.match(tdir.name):
                if only_task and tdir.name != only_task:
                    continue
                tasks.setdefault(tdir.name, []).append(tdir)

    log_rows = []
    for task, dirs in sorted(tasks.items()):
        files = [f for d in dirs for f in sorted(d.rglob("*")) if f.is_file() and not f.is_symlink()]
        size = sum(f.stat().st_size for f in files)
        closed, why = closed_at(root, task)
        if closed is None:
            keep(len(files), size, why)
            continue
        if now - closed < grace * 86400:
            keep(len(files), size, f"closed less than {grace} days ago")
            continue
        fl = flight.in_flight(task)
        if fl:
            keep(len(files), size, "review in flight")
            rep["skipped_tasks"][task] = fl
            continue
        bf = blob_faults(root, task, refs, mapping)
        if bf:
            keep(len(files), size, "evidence-store blob failed re-verify")
            rep["skipped_tasks"][task] = "; ".join(bf)
            continue
        for f in files:
            rel = _norm(str(f.relative_to(root)))
            fsize = f.stat().st_size
            if cited(rel, refs):
                keep(1, fsize, "cited by a review ledger")
                continue
            sha = _sha_file(f)
            rep["deleted"] += 1
            rep["deleted_bytes"] += fsize
            row = {"path": rel, "size": fsize, "sha256": sha, "task": task,
                   "ts": _dt.datetime.fromtimestamp(now, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            rep["deletions"].append(row)
            if apply:
                f.unlink()
                log_rows.append(row)
        if apply:
            for d in dirs:                         # remove directories the sweep emptied
                for sub in sorted((x for x in d.rglob("*") if x.is_dir()), reverse=True):
                    try:
                        sub.rmdir()
                    except OSError:
                        pass
                try:
                    d.rmdir()
                except OSError:
                    pass
    if log_rows:
        lp = root / LOG_REL
        lp.parent.mkdir(parents=True, exist_ok=True)
        with open(lp, "a", encoding="utf-8") as fh:
            for row in log_rows:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
    return rep


def _mb(n: int) -> str:
    return f"{n / 1_000_000:.1f} MB"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="fw evidence sweep",
                                 description="Delete review screenshots of closed tasks that no "
                                             "review ledger cites (dry-run unless --apply).")
    ap.add_argument("--apply", action="store_true", help="delete (default: dry-run, nothing changes)")
    ap.add_argument("--task", default="", help="only this task's directories")
    ap.add_argument("--grace-days", type=int, default=None,
                    help=f"override {GRACE_KEY} (default from config, {GRACE_DEFAULT})")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", default=os.environ.get("PROJECT_ROOT") or os.getcwd())
    a = ap.parse_args(argv)
    rep = sweep(Path(a.root), apply=a.apply, grace=a.grace_days, only_task=a.task)
    if a.json:
        print(json.dumps(rep, indent=2))
        return 0
    verb = "deleted" if a.apply else "would delete"
    print(f"evidence sweep ({rep['mode']}, grace {rep['grace_days']} days)")
    print(f"  {verb}: {rep['deleted']} files, {_mb(rep['deleted_bytes'])}")
    print(f"  kept: {rep['kept']} files, {_mb(rep['kept_bytes'])}")
    for why, n in sorted(rep["kept_by_reason"].items(), key=lambda kv: -kv[1]):
        print(f"    {n:6d}  {why}")
    for t, why in sorted(rep["skipped_tasks"].items()):
        print(f"  skipped {t}: {why}")
    if a.apply and rep["deleted"]:
        print(f"  logged to {LOG_REL}")
    elif not a.apply and rep["deleted"]:
        print("  dry-run: nothing changed; re-run with --apply to delete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
