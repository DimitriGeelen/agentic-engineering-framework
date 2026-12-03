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

Usage: python3 lib/bvp_cost_health.py sweep <project_root>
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


def _emit(rows) -> None:
    for row in rows:
        print("\t".join(str(c).replace("\t", " ").replace("\n", " ") for c in row))


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("sweep",):
        print("usage: bvp_cost_health.py sweep <project_root>", file=sys.stderr)
        return 2
    _emit(check_sweep(argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
