#!/usr/bin/env python3
"""scripts/node1/node1_nightly.py — T-5392: the nightly unit-suite run on node1.

This project's ring20 adapter: it lives under scripts/, which `fw vendor` does not ship,
so nothing here reaches a consumer. Wrapped by scripts/node1/node1-nightly.sh (overlap lock, cron entry
`node1-unit-suite-nightly`). Contract: docs/reports/T-5069-node1-unit-suite-spec.md §7;
trial and full run: §8, §9.

One run:
  1. list the unit test files exactly as agents/audit/unit-suite.sh does (tests/unit/*.bats
     plus its pytest discovery) and drop the ones in scripts/node1/node1-incompatible.txt (or --exclude-file);
  2. read node1's feed health (pool:feed on node1's hub, field health.state). Nothing is
     sent while it is not `healthy` or the feed is stale: hold, re-check every
     NODE1_HOLD_POLL_S, and give up for the night after NODE1_HOLD_MAX_S with the reason
     written to the report;
  3. build the bundle of HEAD (`bin/fw test bundle`, lib/test-bundle.sh) into
     .context/scratch/node1-bundles/ with node1's 64 MB stage cap, and stage it once
     through the relay (pool:stage; falls back to `pool-client ref-put`, as in the trial);
  4. T-5401: batch the files per job (ring20 T-2946 contract, entries aef2.bats / aef2.pytest,
     runner aef-run-unit): one kind per job, at most 40 paths, each checked locally against the
     contract (pattern, no `..`, no duplicates, present in the bundle's commit) so a target.txt
     node1 would refuse is never sent; batches are sized from the per-file durations of earlier
     runs (durations.json in the report folder, seeded from the last single-file run) to about
     NODE1_BATCH_TARGET_S, NODE1_BATCH_FALLBACK files when a file has no history.
     NODE1_BATCH=0 falls back to one file per job (NODE1_SINGLE_ENTRY_* / NODE1_SINGLE_ENV).
     Submit with `pool-client submit-cmd` (env aef-unit-2, ref repo.bundle=<sha>), never more
     than NODE1_MAX_OPEN jobs open (default 3, T-5600: room for ring20's canary). The feed
     health is read again before EVERY submission; not healthy = pause sending (same hold loop
     and limits), each pause in health_holds. Files the previous run left unsent or did not
     get a result for (LATEST.yaml not_sent, not_collected) are sent first, so the wall-clock
     cap does not leave the same tail untested every night;
  5. collect every result (`pool-client wait`, which unpacks unit.log) or name its absence.
     A batch's unit.log is read per file (`aef-run-unit: result PATH rc=RC s=SECONDS`): one
     verdict per file; rc=not-run is not collected (carried over), never passed; a log that
     cannot be read in full (a file without its result line, no summary, counts or exit that
     do not agree) makes every file of the batch not collected — never green;
  T-5633: jobs of EARLIER runs still open in pool-client's state were delayed by ring20's relay,
     not lost (ring20: collect again, never withdraw). At run start they are listed (`pool-client
     status`, plus recent reports' not_collected jobs whose result has since reached the state
     folder) and collected with a short wait (NODE1_EARLIER_WAIT_S); each result is written
     into the report of the run that sent it (late_results; counts and status updated). Those
     still open count against NODE1_MAX_OPEN and are re-collected every round. A window kept
     full by them, or a submit the client refuses (exit 3), for NODE1_WINDOW_FULL_MIN minutes is
     a window_holds entry with the reason and job names, printed in the summary; files left
     unsent at the wall cap name that reason. Nothing is ever withdrawn;
  6. write .context/audits/unit-suite/node1/<UTC date>.yaml and LATEST.yaml: counts
     (discovered, excluded, submitted, passed, failed, timed out, not collected, not sent)
     and the failing files, each marked NEW unless it is on the exclusion list; the run
     status (complete | incomplete) and the exclusion file used, with its sha256.

Before anything is staged or submitted (T-5410) the pool client is hashed and compared
with the pin in scripts/node1/pool-client.sha256: ring20 republishes its pool software on
this host, and this runner executes it with this project's identity. A mismatch, a missing
client or a missing pin stops the run with exit 2, nothing sent; the client is re-hashed
before every pool-client call, so a mid-run republish stops the rest of the run too. Only
the operator re-pins (`--repin`, refused under agent control). The report records
pool_client_sha256. T-5417: the pin lists every file the client loads (ring20's poold.py),
one `<sha256>  <absolute path>` per line, client first; each is checked the same way and
the report records pinned_files_sha256 (file → sha256).

--dry-run lists what would be sent and the pin state, and touches nothing on the network.

Exit: 0 run complete, no NEW failure; 1 run complete with NEW failures; 2 setup error
(nothing sent); 3 run incomplete: some file was not sent or its result not collected
(an unhealthy feed, the wall-clock cap, a refused submit). An incomplete run is never
green, whatever its failures. The report is written for 1, 3 and setup errors after
selection.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
DEFAULT_EXCLUDE = HERE / "node1-incompatible.txt"

CFG_DEFAULTS = {
    "NODE1_POOL_HUB": "ring20-management",      # termlink hub profile of ring20's relay (pool:in/out/stage)
    "NODE1_FEED_HUB": "node1-pool",             # termlink hub profile of node1 itself (pool:feed)
    "NODE1_CLIENT": "999-Agentic-Engineering-Framework",
    "NODE1_ENTRY_BATS": "aef2.bats",
    "NODE1_ENTRY_PYTEST": "aef2.pytest",
    "NODE1_ENV": "aef-unit-2",
    # T-5401: several files per job (ring20 T-2946). 0 = one file per job on the single entries.
    "NODE1_BATCH": "1",
    "NODE1_BATCH_MAX": "40",                    # contract maximum of paths per target.txt
    "NODE1_BATCH_TARGET_S": "1500",             # about 25 min per job (job budget 1680 s)
    "NODE1_JOB_OVERHEAD_S": "120",              # clone + install-hooks per job, kept out of the target
    "NODE1_BATCH_FALLBACK": "10",               # files per job when they have no recorded duration
    "NODE1_SINGLE_ENTRY_BATS": "aef2.bats",     # what this runner sent before T-5401: one path per
    "NODE1_SINGLE_ENTRY_PYTEST": "aef2.pytest", # target.txt (ring20: a one-line target behaves
    "NODE1_SINGLE_ENV": "aef-unit-2",           # exactly as before)
    # T-5600: our jobs open on node1 at once. Was 10 (ring20 msg 1c9ce548, node1's own limit is 12),
    # which left a canary 2 slots and queued it behind our batch (ring20 T-2901). 3 leaves node1 9.
    "NODE1_MAX_OPEN": "3",
    # T-5633: jobs of an earlier run still open in pool-client's state (delayed by ring20's relay,
    # not lost: collect again, never withdraw). Each is awaited this long at run start, and a
    # window kept full by them longer than NODE1_WINDOW_FULL_MIN minutes is reported by name.
    "NODE1_EARLIER_WAIT_S": "20",
    "NODE1_WINDOW_FULL_MIN": "30",
    "NODE1_EARLIER_DAYS": "7",                  # reports this recent are searched for late results
    "NODE1_HOLD_POLL_S": "300",
    "NODE1_HOLD_MAX_S": "10800",
    "NODE1_POLL_S": "30",
    "NODE1_MAX_WALL_S": "72000",                # the whole run; then remaining jobs are "not collected"
    "NODE1_STAGE_TIMEOUT_S": "1200",
    "NODE1_BUNDLE_MAX_MB": "64",                # node1's stage limit (T-5069)
    "POOL_CLIENT": "/usr/local/bin/pool-client",
    "NODE1_POOL_CLIENT_PIN": str(HERE / "pool-client.sha256"),   # T-5410: the operator's pin
    "TERMLINK": "termlink",
}


def cfg(name: str) -> str:
    return os.environ.get(name) or CFG_DEFAULTS[name]


# ── pure parts (tests/unit/test_t5392_node1_nightly.py) ─────────────────────────────

PYTEST_DEF = re.compile(r"^[ \t]*(async[ \t]+)?def[ \t]+test|^class[ \t]+Test", re.M)


def discover(suite_dir: Path, root: Path) -> List[str]:
    """The files unit-suite.sh runs when untiered: *.bats, plus pytest's own names
    (test_*.py, *_test.py) and any other module defining a test; never conftest.py or _*.py."""
    out = [p for p in sorted(suite_dir.glob("*.bats")) if p.is_file()]
    for p in sorted(suite_dir.glob("*.py")):
        b = p.name
        if not p.is_file() or b == "conftest.py" or b.startswith("_"):
            continue
        if b.startswith("test_") or b.endswith("_test.py"):
            out.append(p)
        else:
            try:
                if PYTEST_DEF.search(p.read_text(errors="replace")):
                    out.append(p)
            except OSError:
                continue
    return sorted(str(p.relative_to(root)) for p in out)


def load_exclusions(path: Path) -> List[str]:
    """One repo-relative path per line; `#` starts a comment; blank lines ignored."""
    items: List[str] = []
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line and line not in items:
            items.append(line)
    return items


def select(files: Sequence[str], excluded: Iterable[str], only: Optional[Sequence[str]] = None,
           limit: Optional[int] = None, include_excluded: bool = False) -> Tuple[List[str], List[str]]:
    """(to_send, excluded_hits). `only` narrows to the named files (in corpus order);
    `limit` keeps the first N. Excluded files are counted even when --files names them."""
    ex = set(excluded)
    pool = list(files)
    if only:
        want = set(only)
        pool = [f for f in pool if f in want]
    hits = [f for f in pool if f in ex]
    send = pool if include_excluded else [f for f in pool if f not in ex]
    if limit is not None:
        send = send[:limit]
    return send, hits


def carry_over_first(to_send: Sequence[str], previous_not_sent: Iterable[str]) -> List[str]:
    """T-5600: files the previous run did not send go first (in corpus order), then the rest.
    With few jobs open a full run may not drain inside NODE1_MAX_WALL_S; without this the
    same tail of the sorted list would go untested every night. Same set, new order."""
    prev = set(previous_not_sent)
    return [f for f in to_send if f in prev] + [f for f in to_send if f not in prev]


def previous_not_sent(report_path: Path) -> List[str]:
    """The files of the last report (LATEST.yaml) that got no verdict: not_sent, then (T-5401)
    not_collected, which holds a batch's not-run files and a batch whose log could not be read.
    [] when absent or unreadable: an unreadable report only loses the reordering, never sends
    anything extra."""
    try:
        text = report_path.read_text()
        try:
            import yaml  # type: ignore
            doc = yaml.safe_load(text)
        except ImportError:
            doc = json.loads(text)
        out: List[str] = []
        for key in ("not_sent", "not_collected"):
            for x in (doc.get(key) or []):
                if isinstance(x, dict) and x.get("file") and str(x["file"]) not in out:
                    out.append(str(x["file"]))
        return out
    except Exception:                          # noqa: BLE001 — any unreadable report = no carry-over
        return []


# ── T-5401: several files per job (ring20 T-2946 contract) ──────────────────────────

CONTRACT_PATH = re.compile(r"^tests/unit/[A-Za-z0-9_][A-Za-z0-9._/-]*$")
CONTRACT_MAX = 40                               # ring20: 1-40 paths per target.txt
KIND_SUFFIX = {"bats": ".bats", "pytest": ".py"}


def kind_of(path: str) -> Optional[str]:
    """bats for .bats, pytest for .py, else None (node1 has no entry for it)."""
    for k, suf in KIND_SUFFIX.items():
        if path.endswith(suf):
            return k
    return None


def contract_problem(path: str, kind: Optional[str] = None,
                     bundle_files: Optional[Iterable[str]] = None) -> Optional[str]:
    """Why node1 would refuse this path in a target.txt; None when it is acceptable.
    bundle_files None = membership not checked (callers that send always pass it)."""
    if not CONTRACT_PATH.match(path):
        return "does not match tests/unit/[A-Za-z0-9_][A-Za-z0-9._/-]*"
    if ".." in path.split("/") or ".." in path:
        return "contains '..'"
    k = kind_of(path)
    if k is None:
        return "neither .bats nor .py"
    if kind is not None and k != kind:
        return f"is {k}, the job is {kind}"
    if bundle_files is not None and path not in bundle_files:
        return "not in the bundle's commit"
    return None


def batch_problems(paths: Sequence[str], kind: str, bundle_files: Optional[Iterable[str]]) -> List[str]:
    """Every reason node1 would refuse this target.txt; [] = it may be sent."""
    probs: List[str] = []
    if not paths:
        probs.append("empty batch")
    if len(paths) > min(CONTRACT_MAX, max(1, int(cfg("NODE1_BATCH_MAX")))):
        probs.append(f"{len(paths)} paths, more than {CONTRACT_MAX}")
    seen = set()
    for p in paths:
        if p in seen:
            probs.append(f"{p}: duplicate")
        seen.add(p)
        why = contract_problem(p, kind, bundle_files)
        if why:
            probs.append(f"{p}: {why}")
    return probs


def target_text(paths: Sequence[str]) -> str:
    return "".join(f"{p}\n" for p in paths)


def plan_batches(files: Sequence[str], durations: Dict[str, float], *, batch: bool = True,
                 target_s: Optional[float] = None, overhead_s: Optional[float] = None,
                 max_files: Optional[int] = None, fallback: Optional[int] = None
                 ) -> List[Tuple[str, List[str]]]:
    """[(kind, files)] in the order the files came (carry-over first stays first): one kind per
    batch, at most max_files (<= 40), the files' estimated seconds summing to at most
    target_s - overhead_s. A file with no recorded duration is estimated at that budget over
    `fallback`, so with no history at all a batch holds `fallback` files; a file estimated over
    the budget goes alone. batch False = one file per job. Files with no kind are left out
    (contract_problem names them)."""
    target_s = float(target_s if target_s is not None else cfg("NODE1_BATCH_TARGET_S"))
    overhead_s = float(overhead_s if overhead_s is not None else cfg("NODE1_JOB_OVERHEAD_S"))
    max_files = min(CONTRACT_MAX, max(1, int(max_files if max_files is not None else cfg("NODE1_BATCH_MAX"))))
    fallback = max(1, int(fallback if fallback is not None else cfg("NODE1_BATCH_FALLBACK")))
    budget = max(1.0, target_s - overhead_s)
    unknown = budget / fallback
    if not batch:
        return [(k, [f]) for f in files for k in [kind_of(f)] if k]
    out: List[Tuple[int, str, List[str]]] = []          # (first index, kind, files)
    cur: Dict[str, Tuple[int, List[str], float]] = {}
    for i, f in enumerate(files):
        k = kind_of(f)
        if k is None:
            continue
        est = float(durations.get(f, unknown))
        if k in cur:
            first, fl, tot = cur[k]
            if len(fl) < max_files and tot + est <= budget + 1e-9:
                fl.append(f)
                cur[k] = (first, fl, tot + est)
                continue
            out.append((first, k, fl))
        cur[k] = (i, [f], est)
    out.extend((first, k, fl) for k, (first, fl, _t) in cur.items())
    out.sort(key=lambda t: t[0])
    return [(k, fl) for _i, k, fl in out]


def estimate_s(files: Sequence[str], durations: Dict[str, float]) -> float:
    budget = max(1.0, float(cfg("NODE1_BATCH_TARGET_S")) - float(cfg("NODE1_JOB_OVERHEAD_S")))
    unknown = budget / max(1, int(cfg("NODE1_BATCH_FALLBACK")))
    return sum(float(durations.get(f, unknown)) for f in files)


RESULT_LINE = re.compile(r"^aef-run-unit: result (\S+) rc=(\S+) s=(\S+)\s*$", re.M)
FILE_LINE = re.compile(r"^aef-run-unit: file (\d+)/(\d+) (\S+)\s*$", re.M)
SUMMARY_LINE = re.compile(r"^aef-run-unit: summary files=(\d+) pass=(\d+) fail=(\d+) not-run=(\d+)\s*$", re.M)
EXIT_LINE = re.compile(r"^aef-run-unit: exit (\d+)\s*$", re.M)


def parse_batch_log(log: str, files: Sequence[str]) -> Tuple[Optional[Dict[str, dict]], str]:
    """A batch job's unit.log → ({file: {status, detail, seconds}}, "") or (None, why) when it
    cannot be read in full. status: passed | failed | timeout | not-run. Fail closed: every file
    of the batch needs exactly one result line, the summary must be present and agree, and the
    job's exit line must agree with the per-file verdicts."""
    results = RESULT_LINE.findall(log)
    seen: Dict[str, Tuple[str, str]] = {}
    for path, rc, secs in results:
        if path not in files:
            return None, f"result for a file not in this job: {path}"
        if path in seen:
            return None, f"two result lines for {path}"
        seen[path] = (rc, secs)
    missing = [f for f in files if f not in seen]
    if missing:
        return None, f"no result line for {len(missing)} file(s), first {missing[0]} (log truncated?)"
    sm = SUMMARY_LINE.search(log)
    if not sm:
        return None, "no summary line (log truncated?)"
    ex = EXIT_LINE.findall(log)
    if not ex:
        return None, "no exit line (log truncated?)"
    # per-file sections: from `file I/N PATH` to that file's result line
    starts = {m.group(3): m.end() for m in FILE_LINE.finditer(log)}
    ends = {m.group(1): m.start() for m in RESULT_LINE.finditer(log)}
    out: Dict[str, dict] = {}
    for f in files:
        rc, secs = seen[f]
        try:
            seconds: Optional[float] = float(secs)
        except ValueError:
            seconds = None
        if rc == "not-run":
            out[f] = {"status": "not-run", "detail": "not run on node1 (job time budget)", "seconds": None}
            continue
        if not rc.lstrip("-").isdigit():
            return None, f"unreadable rc={rc} for {f}"
        section = log[starts.get(f, 0):ends.get(f, 0)] if f in starts else ""
        notok = len(re.findall(r"^not ok ", section, re.M))
        failed = len(re.findall(r"^FAILED ", section, re.M))
        code = int(rc)
        if code == 124:
            out[f] = {"status": "timeout", "detail": "per-file cap hit (rc 124)", "seconds": seconds}
        elif code == 0 and not notok and not failed:
            out[f] = {"status": "passed", "detail": "", "seconds": seconds}
        else:
            parts = [f"rc {code}"] + ([f"{notok} not ok"] if notok else []) + ([f"{failed} FAILED"] if failed else [])
            out[f] = {"status": "failed", "detail": ", ".join(parts), "seconds": seconds}
    n, npass, nfail, nrun = (int(x) for x in sm.groups())
    got = {s: sum(1 for o in out.values() if o["status"] == s) for s in ("passed", "not-run")}
    if (n != len(files) or npass != got["passed"] or nrun != got["not-run"]
            or nfail != len(files) - got["passed"] - got["not-run"]):
        return None, (f"summary files={n} pass={npass} fail={nfail} not-run={nrun} does not agree "
                      f"with the result lines")
    code = int(ex[-1])
    if (code == 0) != all(o["status"] == "passed" for o in out.values()):
        return None, f"exit {code} does not agree with the per-file results"
    return out, ""


def load_durations(report_dir: Path, scratch_dir: Optional[Path] = None) -> Dict[str, float]:
    """file → seconds of its last recorded run on node1 (report_dir/durations.json). With no
    such file, seeded from the single-file runs under scratch_dir, newest run first per file
    (node_times.run_s of each job: clone included, so an over-estimate, which only makes
    batches smaller)."""
    try:
        d = json.loads((report_dir / "durations.json").read_text())
        if isinstance(d, dict) and d:
            return {str(k): float(v) for k, v in d.items() if isinstance(v, (int, float))}
    except (OSError, ValueError):
        pass
    out: Dict[str, float] = {}
    if scratch_dir is None or not scratch_dir.is_dir():
        return out
    for run in sorted((p for p in scratch_dir.iterdir() if p.is_dir()), reverse=True):
        for res in sorted((run / "results").glob("*/pool-result.json")):
            try:
                target = (run / "jobs" / res.parent.name / "target.txt").read_text().split()
                secs = json.loads(res.read_text())["node_times"]["run_s"]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if len(target) == 1 and isinstance(secs, (int, float)):
                out.setdefault(target[0], float(secs))      # newest run wins
    return out


def save_durations(report_dir: Path, old: Dict[str, float], outcomes: Dict[str, dict]) -> Dict[str, float]:
    """Merge this run's per-file seconds into durations.json (only files that ran)."""
    new = dict(old)
    for f, o in outcomes.items():
        s = o.get("seconds")
        if isinstance(s, (int, float)) and o.get("status") in ("passed", "failed", "timeout"):
            new[f] = float(s)
    report_dir.mkdir(parents=True, exist_ok=True)
    write_atomic(report_dir / "durations.json", json.dumps(dict(sorted(new.items())), indent=0) + "\n")
    return new


def parse_ts(s: str) -> Optional[float]:
    try:
        return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def feed_health(doc: Optional[dict], now: float) -> Tuple[bool, str]:
    """node1's pool:feed document → (healthy, reason). Healthy only when health.state is
    `healthy` AND the document is no older than its own stale_after_s (default 180)."""
    if not isinstance(doc, dict):
        return False, "no feed document"
    gen = parse_ts(doc.get("generated_at", ""))
    stale = doc.get("stale_after_s") or 180
    if gen is None:
        return False, "feed has no generated_at"
    age = now - gen
    if age > float(stale):
        return False, f"feed stale: generated {int(age)}s ago (stale after {stale}s)"
    h = doc.get("health")
    if not isinstance(h, dict):
        h = {}
    state = h.get("state")
    if state != "healthy":
        reasons = "; ".join(str(r) for r in (h.get("reasons") or []))[:300]
        return False, f"health.state={state}" + (f" ({reasons})" if reasons else "")
    return True, "healthy"


def grade(exit_code: Optional[int], log: Optional[str]) -> Tuple[str, str]:
    """A collected job → (passed|failed|timeout, detail), graded as unit-suite.sh grades:
    bats `not ok` lines, pytest `FAILED` lines; exit 124 = per-file cap hit (not green)."""
    log = log or ""
    notok = len(re.findall(r"^not ok ", log, re.M))
    failed = len(re.findall(r"^FAILED ", log, re.M))
    m = re.findall(r"^aef-run-unit: exit (\d+)\s*$", log, re.M)
    ec = int(m[-1]) if m else exit_code
    if ec == 124:
        return "timeout", "per-file cap hit (exit 124)"
    if ec == 0 and not notok and not failed:
        return "passed", ""
    parts = [f"exit {ec}"]
    if notok:
        parts.append(f"{notok} not ok")
    if failed:
        parts.append(f"{failed} FAILED")
    return "failed", ", ".join(parts)


def slug(path: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", Path(path).name.lower()).strip("-")


def job_name(run_id: str, path: str) -> str:
    return f"aef-n1-{run_id}-{slug(path)}"[:100]


def batch_job_name(run_id: str, index: int, kind: str) -> str:
    """T-5401: a job of several files is named by its place in the run and its kind."""
    return f"aef-n1-{run_id}-b{index:04d}-{kind}"


def build_report(*, run_id: str, commit: str, bundle_sha: str, discovered: int,
                 excluded: Sequence[str], exclusions: Iterable[str], to_send: Sequence[str],
                 outcomes: Dict[str, dict], not_sent: Dict[str, str], holds: List[dict],
                 started: str, finished: str, gave_up: Optional[str],
                 exclude_file: str = "", exclude_sha256: str = "",
                 pool_client_sha256: str = "",
                 pinned_files_sha256: Optional[Dict[str, str]] = None,
                 window_holds: Optional[List[dict]] = None,
                 earlier_jobs: Optional[dict] = None) -> dict:
    """outcomes: file → {status: passed|failed|timeout|not-collected|not-run, detail, name}.
    not-run (T-5401: a batch ran out of job time before the file) counts as not collected.
    A failed or timed-out file not on the exclusion list is NEW. status is `incomplete`
    when any file was not sent or not collected: such a run is never green."""
    ex = set(exclusions)
    failures = []
    counts = {"discovered": discovered, "excluded": len(excluded), "submitted": 0, "passed": 0,
              "failed": 0, "timeout": 0, "not_collected": 0, "not_run": 0, "not_sent": len(not_sent),
              "new_failures": 0}
    not_collected = []
    for f in to_send:
        if f in not_sent:
            continue
        counts["submitted"] += 1
        o = outcomes.get(f) or {"status": "not-collected", "detail": "no result"}
        st = o["status"]
        if st == "passed":
            counts["passed"] += 1
        elif st in ("failed", "timeout"):
            counts[st] += 1
            new = f not in ex
            counts["new_failures"] += int(new)
            failures.append({"file": f, "status": st, "detail": o.get("detail", ""), "new": new,
                             "job": o.get("name", "")})
        else:                                   # not-collected, and (T-5401) not-run: never passed
            counts["not_collected"] += 1
            counts["not_run"] += int(st == "not-run")
            not_collected.append({"file": f, "reason": o.get("detail", "no result"), "job": o.get("name", "")})
    incomplete = bool(counts["not_sent"] or counts["not_collected"])
    return {
        "schema": "aef.node1-unit-suite/1",
        "task": "T-5392",
        "status": "incomplete" if incomplete else "complete",
        "run_id": run_id,
        "started": started,
        "finished": finished,
        "commit": commit,
        "bundle_sha256": bundle_sha,
        "counts": counts,
        "failures": failures,
        "not_collected": not_collected,
        "not_sent": [{"file": f, "reason": r} for f, r in not_sent.items()],
        "health_holds": holds,
        "gave_up": gave_up,
        "excluded_list": exclude_file,
        "excluded_list_sha256": exclude_sha256,
        "pool_client_sha256": pool_client_sha256,
        "pinned_files_sha256": dict(pinned_files_sha256 or {}),   # T-5417: file → sha256 found
        # T-5633: pool-client's window kept full by earlier runs' jobs, and those jobs' fate
        "window_holds": list(window_holds or []),
        "earlier_jobs": dict(earlier_jobs or {"collected": [], "still_open": []}),
    }


# ── T-5633: earlier runs' jobs still open in pool-client's state ────────────────────

EARLIER_NAME = re.compile(r"^aef-n1-(\d{12})-")


def run_of(name: str) -> Optional[str]:
    """The run_id a nightly job name carries (aef-n1-<run_id>-…); None for any other name."""
    m = EARLIER_NAME.match(name)
    return m.group(1) if m else None


def open_jobs_local(state: Path) -> List[str]:
    """pool-client's own count, read from its state folder: submitted names with no result file
    (Client.open_jobs). The fallback when `pool-client status` prints nothing readable."""
    p = state / "submitted.jsonl"
    names: List[str] = []
    try:
        for line in p.read_text().splitlines():
            try:
                n = json.loads(line).get("name")
            except (ValueError, AttributeError):
                continue
            if n and n not in names:
                names.append(str(n))
    except OSError:
        return []
    return [n for n in names if not (state / "results" / f"{n}.json").exists()]


def apply_late_result(doc: dict, name: str, outcomes: Dict[str, dict], exclusions: Iterable[str],
                      at: str, by_run: str) -> bool:
    """Record a late job's per-file outcomes in the report of the run that sent it: a file in
    not_collected with a verdict moves to passed / failed / timeout (counts, failures, status
    updated); a file still without a verdict keeps its place with the new reason. Every file is
    listed under late_results. True when the report changed."""
    if not isinstance(doc, dict):
        return False
    ex = set(exclusions)
    counts = doc.setdefault("counts", {})
    nc = doc.get("not_collected") or []
    late = doc.setdefault("late_results", [])
    changed = False
    for f, o in outcomes.items():
        st = o.get("status")
        hit = next((e for e in nc if isinstance(e, dict) and e.get("file") == f
                    and e.get("job") in (name, "", None)), None)
        late.append({"file": f, "job": name, "status": st, "detail": o.get("detail", ""),
                     "collected_at": at, "by_run": by_run, "was_not_collected": hit is not None})
        changed = True
        if hit is None:
            continue
        if st in ("passed", "failed", "timeout"):
            nc.remove(hit)
            counts["not_collected"] = max(0, int(counts.get("not_collected", 0)) - 1)
            counts[st] = int(counts.get(st, 0)) + 1
            if st != "passed":
                new = f not in ex
                counts["new_failures"] = int(counts.get("new_failures", 0)) + int(new)
                doc.setdefault("failures", []).append({"file": f, "status": st, "detail": o.get("detail", ""),
                                                       "new": new, "job": name, "late": True})
        else:
            hit["reason"] = f"late result unreadable: {o.get('detail', '')}"[:300]
    doc["not_collected"] = nc
    if not counts.get("not_sent") and not counts.get("not_collected"):
        doc["status"] = "complete"
    return changed


def _load_report(p: Path) -> Optional[dict]:
    try:
        text = p.read_text()
        try:
            import yaml  # type: ignore
            d = yaml.safe_load(text)
        except ImportError:
            d = json.loads(text)
        return d if isinstance(d, dict) else None
    except Exception:                          # noqa: BLE001 — an unreadable report is skipped
        return None


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def display_path(path: Path, root: Path) -> str:
    """Repo-relative when the file is inside the repo, else absolute."""
    p = path.resolve()
    try:
        return str(p.relative_to(root.resolve()))
    except ValueError:
        return str(p)


def exit_code(report: dict, setup_error: bool) -> int:
    """2 setup error; 3 incomplete (never green); 1 NEW failures; 0 complete and clean."""
    if setup_error:
        return 2
    if report["status"] == "incomplete":
        return 3
    return 1 if report["counts"]["new_failures"] else 0


def write_atomic(path: Path, text: str) -> None:
    """Same-dir temp + os.replace: a reader never sees a half-written report (L-493)."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}-{os.urandom(4).hex()}.tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def to_yaml(doc: dict) -> str:
    try:
        import yaml  # type: ignore
        return yaml.safe_dump(doc, sort_keys=False, default_flow_style=False, allow_unicode=True)
    except ImportError:                         # JSON is valid YAML
        return json.dumps(doc, indent=1) + "\n"


# ── T-5410: the pool client is pinned ───────────────────────────────────────────────

HEX64 = re.compile(r"^[0-9a-f]{64}$")
REPIN_CMD = "scripts/node1/node1-nightly.sh --repin"


def resolve_client(client: str) -> Optional[Path]:
    """The file that actually runs: PATH lookup for a bare name, then symlinks resolved
    (/usr/local/bin/pool-client is a link to ring20's pool-client.py)."""
    import shutil
    found = shutil.which(client) if os.sep not in client else client
    if not found:
        return None
    p = Path(found).resolve()
    return p if p.is_file() else None


def pin_entries(pin_file: Path) -> Optional[List[Tuple[str, str]]]:
    """T-5417: every non-comment line is `<sha256>  <absolute path>`. The first entry is the
    pool client itself (hashed where POOL_CLIENT resolves; its path may be omitted, the T-5410
    one-line form); every later entry is a file the client loads (ring20's poold.py), hashed
    at its listed path. None when the file is unreadable, empty, or any line is malformed: a
    pin that cannot be read in full checks nothing."""
    try:
        text = pin_file.read_text()
    except OSError:
        return None
    out: List[Tuple[str, str]] = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split(None, 1)
        sha = parts[0].lower()
        path = parts[1].strip() if len(parts) > 1 else ""
        if not HEX64.match(sha) or (out and not os.path.isabs(path)) or (path and not os.path.isabs(path)):
            return None
        out.append((sha, path))
    return out or None


def read_pin(pin_file: Path) -> Optional[str]:
    """The pool client's pinned sha256 (the first entry); else None."""
    e = pin_entries(pin_file)
    return e[0][0] if e else None


def _hash_or_none(path: Optional[Path]) -> Optional[str]:
    if path is None:
        return None
    try:
        return file_sha256(path) if path.is_file() else None
    except OSError:
        return None


def check_pool_client(client: Optional[str] = None, pin_file: Optional[Path] = None) -> dict:
    """state: match | mismatch | missing (a pinned file is absent) | no-pin (pin file absent,
    unreadable or malformed). `files` holds each pinned file's own state; `bad` the first one
    that is not a match. found/pinned/path at the top level are the pool client's (T-5410)."""
    client = client or cfg("POOL_CLIENT")
    pin_file = Path(pin_file or cfg("NODE1_POOL_CLIENT_PIN"))
    path = resolve_client(client)
    entries = pin_entries(pin_file)
    files: List[dict] = []
    if entries is None:
        found = _hash_or_none(path)
        files.append({"file": str(path) if path else client, "found": found or "", "pinned": "",
                      "state": "no-pin"})
    else:
        for i, (sha, p) in enumerate(entries):
            target = path if i == 0 else Path(p)
            found = _hash_or_none(target)
            label = (str(path) if path else client) if i == 0 else p
            files.append({"file": label, "found": found or "", "pinned": sha,
                          "state": "missing" if not found else ("match" if found == sha else "mismatch")})
    bad = next((f for f in files if f["state"] != "match"), None)
    return {"state": bad["state"] if bad else "match", "client": client, "path": str(path) if path else "",
            "found": files[0]["found"], "pinned": files[0]["pinned"], "pin_file": str(pin_file),
            "files": files, "bad": bad}


def pin_signature(chk: dict) -> Dict[str, str]:
    """file → sha256 found, for every pinned file: what the run verified before it started."""
    return {f["file"]: f["found"] for f in chk.get("files", [])}


def pin_message(chk: dict) -> str:
    bad = chk.get("bad") or {"file": chk["path"] or chk["client"], "found": chk["found"],
                             "pinned": chk["pinned"], "state": chk["state"]}
    what = {"mismatch": "does not match the pin", "missing": "is missing",
            "no-pin": "cannot be checked: the pin file is missing or holds no sha256"}[chk["state"]]
    first = (chk.get("files") or [bad])[0]
    who = "pool client" if bad["file"] == first["file"] else "pool client file (loaded by the pool client)"
    return (f"{who} {bad['file']} {what}. "
            f"found sha256 {bad['found'] or '(none)'}; pinned sha256 {bad['pinned'] or '(none)'} "
            f"in {chk['pin_file']}. Nothing was submitted. If ring20 announced this release, the "
            f"operator re-pins with `{REPIN_CMD}` (operator only; an agent hands it over as a runme: "
            f"bin/fw runme new node1-repin --desc \"re-pin ring20's pool client\" -- "
            f"'cd {HERE.parent.parent} && {REPIN_CMD}').")


def _agent_ancestry() -> bool:
    """A Claude process among this process's ancestors (copy of lib/issues.py, T-4108):
    `env -u CLAUDECODE` clears the variable, not the parent chain."""
    pid = os.getppid()
    for _ in range(64):
        if pid <= 1:
            return False
        try:
            argv = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
            stat = Path(f"/proc/{pid}/stat").read_text()
        except OSError:
            return False
        names = {os.path.basename(x.decode(errors="replace")) for x in argv[:3] if x}
        if names & {"claude", "claude-fw", "claude-code"} or any(
                b"@anthropic-ai/claude-code" in x for x in argv[:3]):
            return True
        try:
            pid = int(stat.rsplit(")", 1)[1].split()[1])
        except (IndexError, ValueError):
            return False
    return False


def is_agent() -> bool:
    e = os.environ
    return (e.get("CLAUDECODE") == "1" or bool(e.get("AI_AGENT"))
            or bool(e.get("CLAUDE_CODE_ENTRYPOINT")) or _agent_ancestry())


def repin(root: Path, confirm: Optional[str], ask: Callable[[str], str] = input,
          commit: bool = True) -> int:
    """Operator only. Shows every pinned file's current sha256 against its pin; re-pins all of
    them only after one operator confirmation (typing `yes`, or --confirm-sha naming the hash
    found now of every changed file, comma-separated)."""
    chk = check_pool_client()
    if is_agent():
        print("node1-nightly: --repin is an operator action and is refused under agent control "
              "(T-5410). Hand it over as one line:\n"
              f"  bin/fw runme new node1-repin --desc \"re-pin ring20's pool client\" -- "
              f"'cd {root} && {REPIN_CMD}'", file=sys.stderr)
        return 2
    print(f"pin file    : {chk['pin_file']}")
    for f in chk["files"]:
        print(f"file        : {f['file']}")
        print(f"  pinned    : {f['pinned'] or '(none)'}")
        print(f"  found now : {f['found'] or '(none: file missing)'}")
        print(f"  state     : {f['state']}")
    gone = [f["file"] for f in chk["files"] if not f["found"]]
    if gone:
        print(f"node1-nightly: nothing to pin: missing {', '.join(gone)}.", file=sys.stderr)
        return 2
    if chk["state"] == "match":
        print("node1-nightly: the pin already matches; nothing to do.")
        return 0
    changed = {f["found"] for f in chk["files"] if f["state"] != "match"}
    if confirm is not None:
        named = {c.strip().lower() for c in confirm.split(",") if c.strip()}
        if named != changed:
            print("node1-nightly: --confirm-sha does not name the hash found now of every changed "
                  "file; pin unchanged.", file=sys.stderr)
            return 2
    else:
        try:
            answer = ask("Pin these sha256 for ring20's pool client? Only if ring20 announced the release. Type yes: ")
        except EOFError:
            answer = ""
        if answer.strip().lower() != "yes":
            print("node1-nightly: not confirmed; pin unchanged.", file=sys.stderr)
            return 1
    pin_file = Path(chk["pin_file"])
    lines = "".join(f"{f['found']}  {f['file']}\n" for f in chk["files"])
    prev = ", ".join(f"{f['pinned'] or '(none)'} ({os.path.basename(f['file'])})" for f in chk["files"])
    write_atomic(pin_file, (
        "# scripts/node1/pool-client.sha256 — T-5410/T-5417: sha256 of ring20's pool client and the\n"
        "# files it loads (`<sha256>  <absolute path>`, the client first), verified by node1_nightly.py\n"
        "# before every run and every pool-client call. Re-pin only by operator action:\n"
        f"#   {REPIN_CMD}\n"
        f"# pinned {iso(time.time())} by operator; previous {prev}\n"
        + lines))
    for f in chk["files"]:
        print(f"node1-nightly: pinned {f['found']}  {f['file']}")
    if commit:
        r = default_runner(["git", "-C", str(root), "commit", "-m",
                            f"T-5417: re-pin ring20 pool client ({len(chk['files'])} files, operator)",
                            "--", str(pin_file)], timeout=120)
        print((r.stdout or r.stderr).strip()[-400:])
        if r.returncode != 0:
            print("node1-nightly: the pin is written but not committed; commit "
                  f"{display_path(pin_file, root)} by hand.", file=sys.stderr)
    return 0


# ── side effects ────────────────────────────────────────────────────────────────────

Runner = Callable[..., subprocess.CompletedProcess]


def default_runner(cmd: Sequence[str], input: Optional[str] = None, timeout: int = 120) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(list(cmd), input=input, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(list(cmd), 124, "", f"timeout after {timeout}s")
    except OSError as e:
        return subprocess.CompletedProcess(list(cmd), 127, "", str(e))


class Node1Run:
    def __init__(self, root: Path, run: Runner = default_runner, sleep=time.sleep, now=time.time,
                 log=lambda m: print(m, flush=True)):
        self.root, self.run, self.sleep, self.now, self.log = root, run, sleep, now, log
        self.state = root / ".context/scratch/node1-pool-state"
        self.bundles = root / ".context/scratch/node1-bundles"
        self.report_dir = root / ".context/audits/unit-suite/node1"
        self.pinned: Optional[str] = None       # T-5410: set once the client matched its pin
        self.pin_broken: Optional[str] = None   # why the client stopped matching mid-run
        self.pinned_files: Optional[Dict[str, str]] = None  # T-5417: every pinned file's sha256

    # -- pool-client / termlink
    def pc(self, *args: str, timeout: int = 180) -> subprocess.CompletedProcess:
        """Every call re-hashes the client first: a client that no longer matches is never run."""
        chk = check_pool_client()
        same = (self.pinned_files is None or pin_signature(chk) == self.pinned_files)
        if self.pinned is None or chk["state"] != "match" or chk["found"] != self.pinned or not same:
            if chk["state"] == "match":     # matches a pin edited mid-run: not what the run verified
                chk = {**chk, "state": "mismatch", "bad": None}
            self.pin_broken = self.pin_broken or pin_message(chk)
            return subprocess.CompletedProcess([cfg("POOL_CLIENT"), *args], 126, "", self.pin_broken)
        return self.run([cfg("POOL_CLIENT"), "--hub", cfg("NODE1_POOL_HUB"), "--state", str(self.state),
                         "--window", cfg("NODE1_MAX_OPEN"), *args], timeout=timeout)

    def read_feed(self) -> Optional[dict]:
        r = self.run([cfg("TERMLINK"), "channel", "subscribe", "pool:feed", "--hub", cfg("NODE1_FEED_HUB"),
                      "--json", "--tail", "1"], timeout=60)
        if r.returncode != 0:
            return None
        for line in reversed((r.stdout or "").splitlines()):
            try:
                return json.loads(base64.b64decode(json.loads(line)["payload_b64"]))
            except (ValueError, KeyError, TypeError):
                continue
        return None

    def health(self) -> Tuple[bool, str]:
        return feed_health(self.read_feed(), self.now())

    def wait_healthy(self, holds: List[dict], deadline: float, phase: str = "before-run") -> Optional[str]:
        """None when healthy; else the reason it gave up. Every hold is logged, with the
        phase it happened in (before-run | mid-run, T-5600)."""
        ok, why = self.health()
        if ok:
            return None
        hold = {"since": iso(self.now()), "phase": phase, "reason": why}
        holds.append(hold)
        self.log(f"node1 feed not healthy ({why}); holding")
        give_up = min(deadline, self.now() + int(cfg("NODE1_HOLD_MAX_S")))
        while self.now() < give_up:
            self.sleep(int(cfg("NODE1_HOLD_POLL_S")))
            ok, why = self.health()
            if ok:
                hold["until"] = iso(self.now())
                self.log("node1 feed healthy again; resuming")
                return None
            hold["reason"] = why
        hold["gave_up"] = iso(self.now())
        return f"feed not healthy for {int(cfg('NODE1_HOLD_MAX_S'))}s: {why}"

    def drain(self) -> None:
        """Read pool:out until the cursor stops moving (pool-client reads 200 per call)."""
        cur_p = self.state / "cursor"
        for _ in range(50):
            before = cur_p.read_text().strip() if cur_p.exists() else ""
            self.pc("status", timeout=180)
            after = cur_p.read_text().strip() if cur_p.exists() else ""
            if after == before:
                return

    def build_bundle(self) -> Tuple[str, Path, str]:
        """Into .context/scratch/node1-bundles/ (the folder the relay copies from), under
        node1's stage cap: both are node1's, so they are passed here, not defaulted in
        lib/test-bundle.sh."""
        head = git_head(self.root)
        if head == "unknown":
            raise SetupError("cannot resolve HEAD")
        out = self.bundles / f"aef-unit-suite-{head[:12]}.bundle"
        r = self.run([str(self.root / "bin/fw"), "test", "bundle", "--ref", head, "--out", str(out),
                      "--max-mb", cfg("NODE1_BUNDLE_MAX_MB")], timeout=900)
        if r.returncode != 0:
            raise SetupError(f"bundle build failed: {(r.stderr or r.stdout).strip()[:300]}")
        f = dict(re.findall(r"^(\w+):\s+(\S+)", r.stdout, re.M))
        if not f.get("sha256") or not f.get("file"):
            raise SetupError(f"bundle build printed no sha256/file: {r.stdout[:300]}")
        return f["sha256"], Path(f["file"]), f.get("source_ref", "")

    def bundle_files(self, commit: str) -> List[str]:
        return bundle_files_at(self.root, commit)

    def prune_bundles(self, keep: Path, n: int = 3) -> None:
        olds = sorted(self.bundles.glob("aef-unit-suite-*.bundle"), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in [p for p in olds if p != keep][n - 1:]:
            p.unlink(missing_ok=True)

    def stage(self, path: Path, sha: str) -> str:
        """pool:stage through the relay (it copies from .context/scratch/node1-bundles/);
        on refusal or no answer, ref-put as in the trial. Returns how it was staged."""
        req = f"aef-{sha[:12]}-{int(self.now())}"
        doc = {"schema": "ring20.pool.stage/1", "path": str(path), "size": path.stat().st_size,
               "sha256": sha, "request": req, "client": cfg("NODE1_CLIENT")}
        r = self.run([cfg("TERMLINK"), "channel", "post", "pool:stage", "--hub", cfg("NODE1_POOL_HUB"),
                      "--msg-type", "stage", "--json"], input=json.dumps(doc), timeout=120)
        why = f"post failed: {(r.stderr or r.stdout).strip()[:200]}" if r.returncode != 0 else ""
        deadline = self.now() + int(cfg("NODE1_STAGE_TIMEOUT_S"))
        while not why and self.now() < deadline:
            res = self._stage_result(req)
            if res is not None:
                if res.get("ok") and res.get("sha256") == sha:
                    return "pool:stage"
                why = f"stage refused: {str(res.get('detail') or res)[:200]}"
                break
            self.sleep(15)
        else:
            why = why or "no pool:stage-out answer"
        self.log(f"pool:stage did not stage the bundle ({why}); falling back to ref-put")
        r = self.pc("ref-put", str(path), timeout=3600)
        if r.returncode != 0:
            raise SetupError(f"staging failed: {why}; ref-put: {(r.stderr or r.stdout).strip()[:200]}")
        return "ref-put"

    def _stage_result(self, req: str) -> Optional[dict]:
        r = self.run([cfg("TERMLINK"), "channel", "subscribe", "pool:stage-out", "--hub", cfg("NODE1_POOL_HUB"),
                      "--json", "--tail", "200"], timeout=60)
        for line in (r.stdout or "").splitlines():
            try:
                d = json.loads(base64.b64decode(json.loads(line)["payload_b64"]))
            except (ValueError, KeyError, TypeError):
                continue
            if isinstance(d, dict) and d.get("request") == req:
                return d
        return None

    def collect_batch(self, name: str, files: Sequence[str], out_dir: Path) -> Optional[Dict[str, dict]]:
        """T-5401: None while the result has not arrived; else {file: {status, detail, name,
        seconds}} for every file of the job. A one-file job whose log has no per-file result
        line is graded as before (grade); any other log that cannot be read in full makes every
        file not-collected — never passed."""
        if len(files) == 1:
            one = self.collect_one(name, out_dir, batch_file=files[0])
            return None if one is None else {files[0]: one}
        if not (self.state / "results" / f"{name}.json").exists():
            return None
        self.pc("wait", name, "--timeout", "5", "--dir", str(out_dir), timeout=60)
        log_p = out_dir / name / "unit.log"
        try:
            log = log_p.read_text(errors="replace")
        except OSError:
            log = None
        per, why = (None, "no unit.log") if log is None else parse_batch_log(log, files)
        if per is None:
            return {f: {"status": "not-collected", "name": name, "detail": f"batch log unreadable: {why}"}
                    for f in files}
        return {f: {**o, "name": name} for f, o in per.items()}

    # -- T-5633: earlier runs' jobs
    def open_jobs(self) -> List[str]:
        """The jobs pool-client counts as open (its `status` prints {"open": [...]} after
        reading pool:out); its state folder when that output cannot be read."""
        r = self.pc("status", timeout=180)
        for line in reversed((r.stdout or "").splitlines()):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict) and isinstance(d.get("open"), list):
                return [str(n) for n in d["open"]]
        return open_jobs_local(self.state)

    def earlier_open(self, run_id: str) -> Dict[str, dict]:
        """name → {run, files, out_dir} for every open job that is not this run's. Files come
        from the earlier run's jobs/<name>/target.txt ([] when it is gone or not ours)."""
        out: Dict[str, dict] = {}
        for name in self.open_jobs():
            run = run_of(name)
            if run == run_id:
                continue
            work = self.root / ".context/scratch/node1-nightly" / (run or "_other")
            try:
                files = (work / "jobs" / name / "target.txt").read_text().split() if run else []
            except OSError:
                files = []
            out[name] = {"run": run, "files": files, "out_dir": work / "results"}
        # A late result that some `status` call has already read into the state folder is no
        # longer open, yet its run never unpacked it: take the not_collected jobs of recent
        # reports whose result is now there and that no late_results entry names yet.
        horizon = self.now() - float(cfg("NODE1_EARLIER_DAYS")) * 86400
        for p in sorted(self.report_dir.glob("*.yaml")):
            if p.name == "LATEST.yaml":
                continue
            doc = _load_report(p)
            run = str((doc or {}).get("run_id") or "")
            started = parse_ts(str((doc or {}).get("started") or ""))
            if not doc or run == run_id or started is None or started < horizon:
                continue
            done = {x.get("job") for x in (doc.get("late_results") or []) if isinstance(x, dict)}
            for e in doc.get("not_collected") or []:
                name = e.get("job") if isinstance(e, dict) else None
                if (not name or name in out or name in done or run_of(name) != run
                        or not (self.state / "results" / f"{name}.json").exists()):
                    continue
                work = self.root / ".context/scratch/node1-nightly" / run
                try:
                    files = (work / "jobs" / name / "target.txt").read_text().split()
                except OSError:
                    files = [str(x.get("file")) for x in doc.get("not_collected") or []
                             if isinstance(x, dict) and x.get("job") == name]
                out[name] = {"run": run, "files": files, "out_dir": work / "results"}
        return out

    def collect_earlier(self, name: str, info: dict, wait_s: int = 0) -> Optional[Dict[str, dict]]:
        """None while the earlier job's result has not arrived; else its per-file outcomes
        ({} when the files are unknown: collected, nothing to attribute). wait_s > 0 waits that
        long first (`pool-client wait`, run start). Never withdraws (ring20: collect again)."""
        out_dir = Path(info["out_dir"])
        out_dir.mkdir(parents=True, exist_ok=True)
        if wait_s > 0 and not (self.state / "results" / f"{name}.json").exists():
            self.pc("wait", name, "--timeout", str(int(wait_s)), "--dir", str(out_dir),
                    timeout=int(wait_s) + 60)
        if not (self.state / "results" / f"{name}.json").exists():
            return None
        if not info.get("files"):
            self.pc("wait", name, "--timeout", "5", "--dir", str(out_dir), timeout=60)
            return {}
        return self.collect_batch(name, info["files"], out_dir)

    def record_late(self, run: Optional[str], name: str, outcomes: Dict[str, dict],
                    exclusions: Iterable[str], by_run: str) -> List[str]:
        """Write a late result into every report of the run that sent it (its dated report and
        LATEST.yaml when that is the same run). Returns the report files changed."""
        if not run or not outcomes:
            return []
        changed: List[str] = []
        excl = list(exclusions)
        for p in sorted(self.report_dir.glob("*.yaml")):
            doc = _load_report(p)
            if not doc or str(doc.get("run_id")) != run:
                continue
            if apply_late_result(doc, name, outcomes, excl, iso(self.now()), by_run):
                write_atomic(p, to_yaml(doc))
                changed.append(p.name)
        return changed

    def collect_one(self, name: str, out_dir: Path, batch_file: Optional[str] = None) -> Optional[dict]:
        """None while the result has not arrived; else {status, detail, name}. With
        batch_file (T-5401) a log carrying the per-file result line is read strictly."""
        if not (self.state / "results" / f"{name}.json").exists():
            return None
        self.pc("wait", name, "--timeout", "5", "--dir", str(out_dir), timeout=60)
        d = out_dir / name
        try:
            doc = json.loads((d / "pool-result.json").read_text())
        except (OSError, ValueError):
            doc = {}
        log_p = d / "unit.log"
        if not log_p.exists():
            return {"status": "not-collected", "name": name,
                    "detail": f"no unit.log (outcome={doc.get('outcome')}, exit_code={doc.get('exit_code')})"}
        try:
            ec = int((d / "exit_code").read_text().strip())
        except (OSError, ValueError):
            ec = None
        text = log_p.read_text(errors="replace")
        if batch_file is not None and RESULT_LINE.search(text):
            per, why = parse_batch_log(text, [batch_file])
            if per is None:
                return {"status": "not-collected", "name": name, "detail": f"log unreadable: {why}"}
            return {**per[batch_file], "name": name}
        st, detail = grade(ec, text)
        return {"status": st, "detail": detail, "name": name}


class SetupError(RuntimeError):
    pass


def iso(t: float) -> str:
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git_head(root: Path) -> str:
    r = default_runner(["git", "-C", str(root), "rev-parse", "HEAD"], timeout=30)
    return r.stdout.strip() if r.returncode == 0 else "unknown"


Batch = Tuple[str, List[str]]                   # (kind, files) — one pool job


def entries_for(kind: str) -> Tuple[str, str]:
    """(entry, env) for a job of this kind: the aef2 batch entries, or with NODE1_BATCH=0 the
    single-file ones (T-5401 fallback)."""
    if cfg("NODE1_BATCH") == "0":
        return (cfg("NODE1_SINGLE_ENTRY_BATS") if kind == "bats" else cfg("NODE1_SINGLE_ENTRY_PYTEST"),
                cfg("NODE1_SINGLE_ENV"))
    return (cfg("NODE1_ENTRY_BATS") if kind == "bats" else cfg("NODE1_ENTRY_PYTEST"), cfg("NODE1_ENV"))


def as_batches(items: Sequence) -> List[Batch]:
    """A plain list of paths = one file per job (the pre-T-5401 call); (kind, files) as given."""
    out: List[Batch] = []
    for it in items:
        if isinstance(it, str):
            out.append((kind_of(it) or "pytest", [it]))
        else:
            k, fl = it
            out.append((k, list(fl)))
    return out


def submit_and_collect(nr: Node1Run, to_send: Sequence, run_id: str, sha: str, jobs_dir: Path,
                       out_dir: Path, holds: List[dict], deadline: float,
                       bundle_files: Optional[Iterable[str]] = None,
                       earlier: Optional[Dict[str, dict]] = None,
                       window_holds: Optional[List[dict]] = None,
                       on_late: Optional[Callable[[str, dict, Dict[str, dict]], None]] = None,
                       ) -> Tuple[Dict[str, dict], Dict[str, str], Optional[str]]:
    """to_send: [(kind, files)] — one pool job each — or a plain list of paths (one per job).
    Outcomes and not_sent are per file. Every target.txt is checked against ring20's contract
    right before it is written; one that would be refused is not sent (its files not_sent).

    T-5633: `earlier` (name → info, Node1Run.earlier_open) are earlier runs' jobs still open in
    pool-client's state. They hold slots of its window, so they count against NODE1_MAX_OPEN
    while open; they are re-collected every round and each arrival goes to on_late. A window
    kept full by them (or a submit the client refuses with exit 3) for NODE1_WINDOW_FULL_MIN
    minutes is appended to window_holds with the reason and names, never a silent hold."""
    outcomes: Dict[str, dict] = {}
    not_sent: Dict[str, str] = {}
    open_: Dict[str, List[str]] = {}           # name → files
    queue: List[Tuple[int, Batch]] = list(enumerate(as_batches(to_send), 1))
    bundle = set(bundle_files) if bundle_files is not None else None
    gave_up: Optional[str] = None
    max_open = int(cfg("NODE1_MAX_OPEN"))
    earlier = earlier if earlier is not None else {}
    window_holds = window_holds if window_holds is not None else []
    full_after = float(cfg("NODE1_WINDOW_FULL_MIN")) * 60
    blocked_since: Optional[float] = None
    hold: Optional[dict] = None

    def window_reason(refused: bool) -> str:
        names = sorted(earlier)
        what = (f"{len(names)} job(s) of earlier runs still open in pool-client's window "
                f"({', '.join(names)[:400]})" if names else "pool-client refused the submit (exit 3)")
        return (f"window full: {what}; {len(open_)} of this run's job(s) open, "
                f"NODE1_MAX_OPEN={max_open}" + ("; client refused a submit (exit 3)" if refused and names else ""))

    def collect_earlier_round():
        for name in list(earlier):
            o = nr.collect_earlier(name, earlier[name])
            if o is not None:
                info = earlier.pop(name)
                if on_late:
                    on_late(name, info, o)

    def unsend(items, why):
        for _i, (_k, fl) in items:
            for f in fl:
                not_sent[f] = why

    def uncollect(why):
        for name, fl in open_.items():
            for f in fl:
                outcomes[f] = {"status": "not-collected", "name": name, "detail": why}

    while queue or open_:
        if nr.pin_broken:                       # T-5410: the client changed mid-run; run nothing more
            gave_up = f"pool client changed mid-run: {nr.pin_broken}"
            unsend(queue, gave_up)
            uncollect(gave_up)
            break
        if nr.now() >= deadline:
            capped = "run wall-clock cap reached before sending"
            if hold is not None:                # T-5633: name why nothing could be sent
                hold["gave_up"] = iso(nr.now())
                gave_up = f"{hold['reason']} since {hold['since']}; {capped}"
                capped = gave_up
            unsend(queue, capped)
            uncollect("no result before the run's wall-clock cap")
            break
        refused = False
        while queue and len(open_) + len(earlier) < max_open and not gave_up:
            # T-5600: the feed is read before every submission, not once per refill; not
            # healthy pauses sending (jobs already open are still collected afterwards).
            gave_up = nr.wait_healthy(holds, deadline, phase="mid-run")
            if gave_up:
                unsend(queue, gave_up)
                queue = []
                break
            idx, (kind, files) = queue.pop(0)
            probs = batch_problems(files, kind, bundle)
            if probs:                           # T-5401: never send what node1 would refuse
                why = "refused locally (node1 contract): " + "; ".join(probs)[:300]
                for f in files:
                    not_sent[f] = why
                continue
            name = job_name(run_id, files[0]) if len(files) == 1 else batch_job_name(run_id, idx, kind)
            jd = jobs_dir / name
            jd.mkdir(parents=True, exist_ok=True)
            (jd / "target.txt").write_text(target_text(files))
            entry, env = entries_for(kind)
            r = nr.pc("submit-cmd", str(jd), "--client", cfg("NODE1_CLIENT"), "--entry", entry,
                      "--env", env, "--name", name, "--unit", f"aef-nightly-{sha[:12]}",
                      "--step", "n1", "--task", "T-5392", "--ref", f"repo.bundle={sha}", timeout=180)
            if r.returncode == 3:                # window full (pool-client's own count): retry later
                queue.insert(0, (idx, (kind, files)))
                refused = True
                break
            if r.returncode == 126 and nr.pin_broken:
                queue.insert(0, (idx, (kind, files)))
                break
            if r.returncode != 0:
                why = f"submit-cmd exit {r.returncode}: {(r.stderr or r.stdout).strip()[:200]}"
                for f in files:
                    not_sent[f] = why
                continue
            open_[name] = files
        # T-5633: sending is blocked by the window while earlier jobs hold part of it, or the
        # client counts more open than we know of (exit 3). Not a silent hold: past the
        # configured minutes it is reported with the names.
        blocked = bool(queue and not gave_up and (refused or (earlier and len(open_) + len(earlier) >= max_open)))
        if blocked:
            blocked_since = blocked_since if blocked_since is not None else nr.now()
            if hold is None and nr.now() - blocked_since >= full_after:
                hold = {"since": iso(blocked_since), "phase": "window-full", "reason": window_reason(refused),
                        "earlier_jobs": sorted(earlier)}
                window_holds.append(hold)
                nr.log(f"node1-nightly: {hold['reason']} since {hold['since']}; still collecting them, "
                       f"never withdrawing")
            elif hold is not None:
                hold["reason"], hold["earlier_jobs"] = window_reason(refused), sorted(earlier)
        else:
            if hold is not None and "gave_up" not in hold:
                hold["until"] = iso(nr.now())
                nr.log("node1-nightly: window has room again; sending")
            blocked_since, hold = None, None
        if open_ or earlier:
            nr.drain()
            for name in list(open_):
                o = nr.collect_batch(name, open_[name], out_dir)
                if o is not None:
                    open_.pop(name)
                    outcomes.update(o)
            collect_earlier_round()
        if open_ or (queue and not gave_up):
            nr.sleep(int(cfg("NODE1_POLL_S")))
    return outcomes, not_sent, gave_up


def bundle_files_at(root: Path, commit: str) -> List[str]:
    """tests/unit paths in the commit the bundle carries (the contract's `in the bundle`)."""
    r = default_runner(["git", "-C", str(root), "ls-tree", "-r", "--name-only", commit, "--", "tests/unit"],
                       timeout=60)
    if r.returncode != 0:
        raise SetupError(f"cannot list tests/unit at {commit[:12]}: {(r.stderr or r.stdout).strip()[:200]}")
    return [ln for ln in r.stdout.splitlines() if ln]


def prepare_batches(to_send: Sequence[str], bundle_files: Iterable[str], durations: Dict[str, float]
                    ) -> Tuple[List[Batch], Dict[str, str]]:
    """(batches, refused): files node1 would refuse are left out, with the reason; the rest
    are planned into jobs (several files each unless NODE1_BATCH=0)."""
    bundle = set(bundle_files)
    refused: Dict[str, str] = {}
    ok: List[str] = []
    for f in to_send:
        why = contract_problem(f, None, bundle)
        if why:
            refused[f] = f"refused locally (node1 contract): {f} {why}"
        elif f not in ok:
            ok.append(f)
    return plan_batches(ok, durations, batch=cfg("NODE1_BATCH") != "0"), refused


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="list what would be sent; no network, no writes")
    ap.add_argument("--files", help="comma-separated repo paths: send only these")
    ap.add_argument("--limit", type=int, help="send at most N files (e.g. a small proof run)")
    ap.add_argument("--include-excluded", action="store_true", help="also send files on the exclusion list")
    ap.add_argument("--exclude-file", default=str(DEFAULT_EXCLUDE))
    ap.add_argument("--health", action="store_true", help="print node1's feed health and exit (0 healthy, 1 not)")
    ap.add_argument("--repin", action="store_true",
                    help="operator only: pin the pool client's current sha256 (shown first, confirmed)")
    ap.add_argument("--confirm-sha", help="with --repin: confirm without a prompt by naming the hash shown")
    ap.add_argument("--no-commit", action="store_true", help="with --repin: write the pin, do not commit it")
    o = ap.parse_args(argv)
    root = Path(os.environ.get("PROJECT_ROOT") or HERE.parent.parent).resolve()
    if o.repin:
        return repin(root, o.confirm_sha, commit=not o.no_commit)

    nr = Node1Run(root)
    if o.health:
        ok, why = nr.health()
        print(f"node1 feed: {why}")
        return 0 if ok else 1

    exclude_path = Path(o.exclude_file)
    try:
        exclusions = load_exclusions(exclude_path)
        exclude_sha = file_sha256(exclude_path)
    except OSError as e:
        print(f"node1-nightly: cannot read the exclusion list {o.exclude_file}: {e}", file=sys.stderr)
        return 2
    files = discover(root / "tests/unit", root)
    only = [s.strip() for s in o.files.split(",")] if o.files else None
    to_send, excluded = select(files, exclusions, only, o.limit, o.include_excluded)
    if only:
        missing = sorted(set(only) - set(files))
        if missing:
            print(f"node1-nightly: not unit test files: {', '.join(missing)}", file=sys.stderr)
            return 2
    carried = previous_not_sent(nr.report_dir / "LATEST.yaml")
    to_send = carry_over_first(to_send, carried)
    nb = sum(f.endswith(".bats") for f in to_send)
    print(f"node1-nightly: discovered={len(files)} excluded={len(excluded)} to_send={len(to_send)} "
          f"(bats={nb} pytest={len(to_send) - nb})")
    print(f"node1-nightly: exclusion list {display_path(exclude_path, root)} sha256 {exclude_sha[:12]}")
    n_first = len(set(carried) & set(to_send))
    print(f"node1-nightly: at most {cfg('NODE1_MAX_OPEN')} jobs open on node1; "
          f"{n_first} file(s) left unsent by the last run go first")
    durations = load_durations(nr.report_dir, root / ".context/scratch/node1-nightly")
    print(f"node1-nightly: {'several files per job (aef2 batch entries)' if cfg('NODE1_BATCH') != '0' else 'one file per job (NODE1_BATCH=0)'}; "
          f"recorded durations for {len(set(durations) & set(to_send))} of {len(to_send)} file(s)")
    pin = check_pool_client()
    print(f"node1-nightly: pool client pin {pin['state']}: {pin['path'] or pin['client']} "
          f"found {pin['found'] or '(none)'} pinned {pin['pinned'] or '(none)'}")
    for f in pin["files"]:                     # T-5417: the state of every pinned file
        print(f"node1-nightly: pinned file {f['state']}: {f['file']} "
              f"found {f['found'] or '(none)'} pinned {f['pinned'] or '(none)'}")
    if o.dry_run:
        if pin["state"] != "match":
            print(f"node1-nightly: a real run would stop here (exit 2): {pin_message(pin)}")
        head = git_head(root)
        try:
            bundle = nr.bundle_files(head)
        except SetupError as e:
            print(f"node1-nightly: {e}; bundle membership not checked in this dry run")
            bundle = list(to_send)
        batches, refused = prepare_batches(to_send, bundle, durations)
        for f, why in refused.items():
            print(f"  would NOT send  {f}  ({why})")
        total = 0.0
        for i, (kind, fl) in enumerate(batches, 1):
            est = estimate_s(fl, durations)
            total += est + float(cfg("NODE1_JOB_OVERHEAD_S"))
            entry, env = entries_for(kind)
            print(f"  job {i:4d}  {entry} {env}  {len(fl)} file(s)  ~{int(est)}s")
            for f in fl:
                print(f"      would send  {f}")
        mo = max(1, int(cfg("NODE1_MAX_OPEN")))
        print(f"node1-nightly: {len(batches)} job(s) for {sum(len(b) for _k, b in batches)} file(s); "
              f"estimated ~{total / 3600:.1f} h of node1 time, ~{total / mo / 3600:.1f} h with {mo} open "
              f"(queue waits not included); nothing contacted")
        return 0

    started_t = nr.now()
    started = iso(started_t)
    run_id = dt.datetime.fromtimestamp(started_t, dt.timezone.utc).strftime("%Y%m%d%H%M")
    deadline = started_t + int(cfg("NODE1_MAX_WALL_S"))
    work = root / ".context/scratch/node1-nightly" / run_id
    holds: List[dict] = []
    commit = git_head(root)
    sha = ""
    outcomes: Dict[str, dict] = {}
    not_sent: Dict[str, str] = {}
    gave_up: Optional[str] = None
    setup_error = False
    window_holds: List[dict] = []
    earlier: Dict[str, dict] = {}
    late_collected: List[dict] = []

    def on_late(name: str, info: dict, o: Dict[str, dict]) -> None:
        """T-5633: an earlier run's job arrived: its verdicts go into that run's report."""
        changed = nr.record_late(info.get("run"), name, o, exclusions, run_id)
        late_collected.append({"job": name, "run": info.get("run"), "files": len(info.get("files") or []),
                               "statuses": {s: sum(1 for x in o.values() if x.get("status") == s)
                                            for s in sorted({str(x.get("status")) for x in o.values()})},
                               "collected_at": iso(nr.now()), "reports_updated": changed})
        nr.log(f"earlier job {name} collected; recorded in {', '.join(changed) or 'no report (none found)'}")

    try:
        if pin["state"] != "match":
            raise SetupError(pin_message(pin))
        nr.pinned = pin["found"]
        nr.pinned_files = pin_signature(pin)
        # T-5633: earlier runs' jobs still open in pool-client's state were delayed, not lost
        # (ring20: collect again, never withdraw). Collect them with a short wait each; the
        # rest stay counted against the window and are re-collected during the run.
        earlier = nr.earlier_open(run_id)
        for name in list(earlier):
            o = nr.collect_earlier(name, earlier[name], wait_s=int(cfg("NODE1_EARLIER_WAIT_S")))
            if o is not None:
                on_late(name, earlier.pop(name), o)
        print(f"node1-nightly: earlier runs' jobs open at start: {len(earlier) + len(late_collected)}; "
              f"collected now: {len(late_collected)}; still open (counted against the window, "
              f"re-collected during the run): {len(earlier)}" + (f" ({', '.join(sorted(earlier))})" if earlier else ""))
        if late_collected:                      # the carry-over order follows the updated report
            to_send = carry_over_first(to_send, previous_not_sent(nr.report_dir / "LATEST.yaml"))
        gave_up = nr.wait_healthy(holds, deadline)
        if gave_up:
            not_sent = {f: gave_up for f in to_send}
        else:
            sha, path, src = nr.build_bundle()
            commit = src or commit
            nr.prune_bundles(path)
            how = nr.stage(path, sha)
            nr.log(f"bundle {path.name} sha256 {sha[:12]} staged via {how}")
            bundle = nr.bundle_files(commit)
            batches, refused = prepare_batches(to_send, bundle, durations)
            for f, why in refused.items():
                nr.log(f"not sending {f}: {why}")
            nr.log(f"{len(batches)} job(s) for {sum(len(b) for _k, b in batches)} file(s)")
            outcomes, not_sent, gave_up = submit_and_collect(nr, batches, run_id, sha, work / "jobs",
                                                             work / "results", holds, deadline,
                                                             bundle_files=bundle, earlier=earlier,
                                                             window_holds=window_holds, on_late=on_late)
            not_sent.update(refused)
            try:
                save_durations(nr.report_dir, durations, outcomes)
            except OSError as e:
                nr.log(f"durations not saved: {e}")
    except SetupError as e:
        print(f"node1-nightly: SETUP ERROR — {e}", file=sys.stderr)
        not_sent = {f: f"setup error: {e}" for f in to_send}
        gave_up = f"setup error: {e}"
        setup_error = True

    report = build_report(run_id=run_id, commit=commit, bundle_sha=sha, discovered=len(files),
                          excluded=excluded, exclusions=exclusions, to_send=to_send, outcomes=outcomes,
                          not_sent=not_sent, holds=holds, started=started, finished=iso(nr.now()),
                          gave_up=gave_up, exclude_file=display_path(exclude_path, root),
                          exclude_sha256=exclude_sha, pool_client_sha256=pin["found"],
                          pinned_files_sha256=pin_signature(pin), window_holds=window_holds,
                          earlier_jobs={"collected": late_collected, "still_open": sorted(earlier)})
    nr.report_dir.mkdir(parents=True, exist_ok=True)
    text = to_yaml(report)
    dated = nr.report_dir / f"{started[:10]}.yaml"
    if dated.exists():
        dated = nr.report_dir / f"{run_id}.yaml"
    write_atomic(dated, text)
    write_atomic(nr.report_dir / "LATEST.yaml", text)
    c = report["counts"]
    line = (f"{started} run={run_id} status={report['status']} commit={commit[:12]} " + " ".join(f"{k}={v}" for k, v in c.items())
            + (f" gave_up={gave_up!r}" if gave_up else ""))
    with open(nr.report_dir / "runs.log", "a") as fh:
        fh.write(line + "\n")
    print(line)
    print(f"report: {dated.relative_to(root)}")
    for fl in report["failures"]:
        print(f"  {'NEW ' if fl['new'] else 'known'} {fl['status']:7} {fl['file']}  {fl['detail']}")
    for h in window_holds:                     # T-5633: never a silent hold
        print(f"node1-nightly: WINDOW FULL since {h['since']}"
              + (f" until {h['until']}" if h.get("until") else "")
              + (f" (gave up {h['gave_up']})" if h.get("gave_up") else "") + f": {h['reason']}")
    if late_collected or earlier:
        print(f"node1-nightly: earlier runs' jobs collected {len(late_collected)}, still open {len(earlier)}"
              + (f": {', '.join(sorted(earlier))}" if earlier else ""))
    rc = exit_code(report, setup_error)
    if report["status"] == "incomplete":
        print(f"node1-nightly: INCOMPLETE — not_sent={c['not_sent']} not_collected={c['not_collected']}; "
              f"this run is not green (exit {rc})")
    return rc


if __name__ == "__main__":
    sys.exit(main())
