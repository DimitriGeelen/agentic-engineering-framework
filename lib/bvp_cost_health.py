#!/usr/bin/env python3
"""lib/bvp_cost_health.py — BVP cost health for `fw doctor` and the audit.

One decision point, two call sites (bin/fw doctor, agents/audit/audit.sh).
Each check prints zero or more tab-separated lines:

    LEVEL<TAB>SUMMARY<TAB>DETAIL<TAB>FIX

LEVEL is OK or WARN. Never FAIL: every remedy here is a housekeeping or
authoring step, not something a push gate should force. No line means there
is nothing measured to report, and the caller stays silent rather than
printing a clean bill of health it never earned.

Checks
------
sweep  (T-5490) — the BVP sweeps (`fw bvp estimate sweep --cron`,
       `fw bvp estimate-cost sweep --cron`) skip task files with uncommitted
       changes (T-4676), so they never overwrite someone else's edit. Where
       sessions commit only their own paths, framework-written task edits pile
       up uncommitted and the sweep scores nothing, night after night (Ring20,
       msg 904e9a20: "scored 0, skipped 301, skipped-dirty 115"). Each cron
       sweep records its counts in SWEEP_RECORD; this grades the last one.
uncosted (T-5492, T-5489 GO option A) — how many RANKED tasks (the
       `fw bvp --include-proposed` ranking) have no cost, split by reason.
       A task without a measured cost has no quadrant position (T-3068); this
       says how many there are and why, and changes no score.

Usage: python3 lib/bvp_cost_health.py sweep|uncosted <project_root>
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SWEEP_RECORD = Path(".context") / "working" / ".bvp-sweep-last.json"

# Key in the record -> how an operator would name the sweep.
SWEEP_LABELS = {
    "score": "BVP score sweep (fw bvp estimate sweep)",
    "cost": "BVP cost sweep (fw bvp estimate-cost sweep)",
}

SWEEP_FIX = ("commit or clean the framework-written task edits under .tasks/ "
             "(git status .tasks/); the sweep scores only committed task files")


def record_sweep(root: Path | str, kind: str, *, scored: int, skipped: int,
                 skipped_dirty: int, errored: int) -> None:
    """Write one sweep's counts under `kind`, keeping the other sweep's entry.

    Best-effort: a sweep must never fail because its health record could not
    be written. Atomic replace so a reader never sees half a file.
    """
    path = Path(root) / SWEEP_RECORD
    try:
        data = json.loads(path.read_text()) if path.is_file() else {}
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[kind] = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scored": int(scored),
        "skipped": int(skipped),
        "skipped_dirty": int(skipped_dirty),
        "errored": int(errored),
        "considered": int(scored) + int(skipped) + int(skipped_dirty) + int(errored),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".bvp-sweep-")
        with os.fdopen(fd, "w") as fh:
            json.dump(data, fh, indent=1, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    except OSError as exc:
        print(f"WARN: could not record sweep result in {path}: {exc}", file=sys.stderr)


def grade_sweep_entry(kind: str, entry: dict) -> tuple[str, str, str, str]:
    """(level, summary, detail, fix) for one recorded sweep."""
    label = SWEEP_LABELS.get(kind, f"BVP {kind} sweep")
    scored = int(entry.get("scored") or 0)
    dirty = int(entry.get("skipped_dirty") or 0)
    considered = int(entry.get("considered") or 0)
    ts = entry.get("ts") or "unknown time"
    counts = (f"scored {scored}, skipped {int(entry.get('skipped') or 0)}, "
              f"skipped-dirty {dirty}, errored {int(entry.get('errored') or 0)} "
              f"of {considered} considered (last run {ts})")
    starved = dirty > 0 and (scored == 0 or dirty * 2 > considered)
    if starved:
        return ("WARN",
                f"{label} skipped {dirty} of {considered} task files because they "
                f"have uncommitted changes, and scored {scored}",
                counts, SWEEP_FIX)
    return ("OK", f"{label}: {counts}", "", "")


def check_sweep(root: Path | str) -> list[tuple[str, str, str, str]]:
    path = Path(root) / SWEEP_RECORD
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text())
        if not isinstance(data, dict):
            raise ValueError("not a JSON object")
    except (OSError, ValueError) as exc:
        return [("WARN", "BVP sweep record unreadable",
                 f"{SWEEP_RECORD}: {exc}",
                 f"delete {SWEEP_RECORD}; the next cron sweep rewrites it")]
    rows = []
    for kind in sorted(data):
        entry = data[kind]
        if isinstance(entry, dict):
            rows.append(grade_sweep_entry(kind, entry))
    return rows


# ─────────────────────────── uncosted ranked tasks (T-5492) ───────────────────────────

# The estimator's evidence for "nothing resolved a blast radius" (estimator.py
# score_blast_radius, T-3068). Since T-3513 it reads
# `no-components-no-fabric-paths-UNMEASURED-not-zero`; proposals written before
# that read `no-components-UNMEASURED-not-zero`. Both end in this suffix.
UNMEASURED_TOKEN = "UNMEASURED-not-zero"

REASON_NEVER_SCORED = "never-scored"
REASON_UNMEASURED = "blast-radius-unmeasured"
REASON_OTHER = "other"
REASONS = (REASON_NEVER_SCORED, REASON_UNMEASURED, REASON_OTHER)

REASON_LABELS = {
    REASON_NEVER_SCORED: "never scored: no cost estimate yet (the cost sweep has not reached it)",
    REASON_UNMEASURED: "blast radius unmeasured: no components, write_set or fabric paths",
    REASON_OTHER: "other: incomplete estimate",
}

REASON_NEXT = {
    REASON_NEVER_SCORED: ("run the cost sweep (fw bvp estimate-cost sweep); if doctor warns that "
                          "the sweep skips dirty task files (T-5490), commit those first"),
    REASON_UNMEASURED: ("name the repo files the task changes in its body (paths with fabric cards) "
                        "or declare write_set:/components:, then fw bvp estimate-cost T-XXX"),
    REASON_OTHER: "fw bvp T-XXX shows which cost field is missing",
}


def _latest_proposed_entry(fm: dict) -> dict | None:
    entries = fm.get("cost_estimate_proposed")
    if not isinstance(entries, list) or not entries:
        return None
    last = entries[-1]
    return last if isinstance(last, dict) else None


def uncosted_reason(fm: dict, include_proposed: bool = True) -> str:
    """Why a ranked task has no cost. Call only for a task whose cost is unknown.

    never-scored            no confirmed `cost_estimate:` and no proposal at all
    blast-radius-unmeasured the estimate in use has blast_radius null and the
                            estimator's evidence says nothing resolved (T-3068)
    other                   anything else: a partial confirmed estimate, or (in a
                            confirmed-only ranking) a proposal the ranking does not read
    """
    confirmed = fm.get("cost_estimate")
    confirmed = confirmed if isinstance(confirmed, dict) and confirmed else None
    entry = _latest_proposed_entry(fm)
    if confirmed is None and entry is None:
        return REASON_NEVER_SCORED
    if confirmed is not None:
        ce = confirmed
    elif include_proposed:
        assert entry is not None
        ce = entry.get("cost_estimate") if isinstance(entry.get("cost_estimate"), dict) else {}
    else:
        return REASON_OTHER
    if ce.get("blast_radius") is None and entry is not None:
        evidence = " ".join(str(entry.get(k) or "") for k in ("rationale", "evidence"))
        if UNMEASURED_TOKEN in evidence:
            return REASON_UNMEASURED
    return REASON_OTHER


def grade_uncosted(total: int, counts: dict) -> list[tuple[str, str, str, str]]:
    """(level, summary, detail, fix) for `total` ranked tasks, `counts` by reason."""
    if total <= 0:
        return []
    n = sum(counts.get(r, 0) for r in REASONS)
    split = ", ".join(f"{counts[r]} {r}" for r in REASONS if counts.get(r))
    if n * 2 <= total:
        tail = f" ({split})" if n else ""
        return [("OK", f"BVP ranking: {total - n} of {total} ranked tasks have a cost; "
                       f"{n} unmeasured{tail}", "", "")]
    fix = "; ".join(f"{r}: {REASON_NEXT[r]}" for r in REASONS if counts.get(r))
    return [("WARN",
             f"BVP ranking: {n} of {total} ranked tasks have no cost ({split}), so they have "
             f"no quadrant position",
             "unmeasured is never scored as zero (T-3068); fw bvp --include-proposed lists "
             "them under UNMEASURED",
             fix)]


def check_uncosted(root: Path | str) -> list[tuple[str, str, str, str]]:
    """Grade the `fw bvp --include-proposed` ranking of the project at `root`."""
    root = Path(root)
    if not (root / ".tasks").is_dir():
        return []
    os.environ["PROJECT_ROOT"] = str(root)
    fw_root = Path(os.environ.get("FRAMEWORK_ROOT") or Path(__file__).resolve().parent.parent)
    os.environ.setdefault("FRAMEWORK_ROOT", str(fw_root))
    lib_dir = str(Path(__file__).resolve().parent)
    if lib_dir not in sys.path:
        sys.path.insert(0, lib_dir)
    try:
        import bvp_py  # type: ignore[import-not-found]
        mod = bvp_py.load(fw_root)
        rows, _refused = mod.rank_rows(include_proposed=True, include_completed=False)
    except Exception as exc:  # noqa: BLE001 - say it could not run, never report zeros
        try:  # T-5497: the printed command comes from the builder (T-5302), never a hand-spelled path
            from fw_command import user_command  # type: ignore[import-not-found]
            hint = f"run {user_command('bvp --include-proposed', root)} and read its error"
        except Exception:  # noqa: BLE001
            hint = "run the fw bvp ranking with --include-proposed and read its error"
        return [("WARN", "BVP uncosted-task count did not run",
                 f"{type(exc).__name__}: {exc}", hint)]
    ranked = [r for r in rows if not r.get("all_no_signal")]
    counts: dict = {}
    for r in ranked:
        if r.get("cost") is None:
            reason = r.get("cost_reason") or REASON_OTHER
            counts[reason] = counts.get(reason, 0) + 1
    return grade_uncosted(len(ranked), counts)


def _emit(rows) -> None:
    for row in rows:
        print("\t".join(str(c).replace("\t", " ").replace("\n", " ") for c in row))


def main(argv: list[str]) -> int:
    checks = {"sweep": check_sweep, "uncosted": check_uncosted}
    if len(argv) != 2 or argv[0] not in checks:
        print("usage: bvp_cost_health.py sweep|uncosted <project_root>", file=sys.stderr)
        return 2
    _emit(checks[argv[0]](argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
