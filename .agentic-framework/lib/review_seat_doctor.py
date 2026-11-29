"""T-5450 (T-5444 GO option C, slice 3): `fw doctor` view of reviewer seat health.

Safeguard 4 (docs/reports/T-5444-reviewer-seat-health.md): doctor lists every reviewer kind
that seat health (T-5449, lib/review_seat_health.py) has set aside, with reason and since-when,
and when its recovery probe is due.

Read-only: it calls `seat_health()` and reads the dispatch events, and writes nothing.
WARN-only: a set-aside seat is the rule working, not a broken install.
Fail-soft: a missing module or an exception is one WARN naming the error, never a crash and
never a silent OK. Silent when the project has no review ledger.

Output: one line per finding, `OK<TAB>text`, `WARN<TAB>text` or `INFO<TAB>text` (a detail
line that belongs to the WARN above it). bin/fw do_doctor colours and counts them.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

#: The ledger file whose presence means "this project runs reviews".
LEDGER = Path(".context") / "reviews" / "review-dispatches.jsonl"


def _iso(epoch: int) -> str:
    return datetime.fromtimestamp(int(epoch), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _last_failure(sh, root: Path, kind: str, now: float | None) -> int | None:
    """Epoch of the kind's most recent non-verdict outcome, or None when it cannot be read."""
    try:
        evs = sh._events(root, sh._now(now)).get(kind, [])
        fails = [int(e["epoch"]) for e in evs if e.get("class") == sh.FAIL and e.get("epoch")]
        return max(fails) if fails else None
    except Exception:  # noqa: BLE001 — a missing detail degrades to prose, never crashes
        return None


def report(root: Path, now: float | None = None) -> list[tuple[str, str]]:
    root = Path(root)
    if not (root / LEDGER).is_file():
        return []
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from lib import review_seat_health as sh
    except Exception as exc:  # noqa: BLE001
        return [("WARN", f"Reviewer seat health: cannot load lib/review_seat_health.py "
                         f"({type(exc).__name__}: {exc}) — older vendored copy? run fw upgrade")]
    try:
        health = sh.seat_health(root, now)
        days = sh.recovery_days(root)
    except Exception as exc:  # noqa: BLE001
        return [("WARN", f"Reviewer seat health: seat_health() failed "
                         f"({type(exc).__name__}: {exc}) — seat state unknown")]
    if not health:
        return [("WARN", "Reviewer seat health: no seat kinds in the committed "
                         "policy/review-backends.yaml — seat state unknown")]
    off = [h for h in health if h.get("state") != sh.AVAILABLE]
    if not off:
        return [("OK", f"Reviewer seat health: all {len(health)} review kind(s) available")]
    out: list[tuple[str, str]] = []
    for h in off:
        kind, state = h.get("kind", "?"), h.get("state", "?")
        if state == sh.PROBE:
            head = f"Reviewer seat {kind} ({h.get('vendor') or 'vendor ?'}) is seated for one recovery probe"
        else:
            head = f"Reviewer seat {kind} ({h.get('vendor') or 'vendor ?'}) is unavailable for rung-5 panels"
        out.append(("WARN", f"{head}: {h.get('consecutive', 0)} consecutive non-verdict outcome(s), "
                            f"since {h.get('since') or '?'}"))
        out.append(("INFO", f"reason: {h.get('reason') or '?'}"))
        if state == sh.PROBE:
            out.append(("INFO", "probe: due now (its next rung-5 panel seats it once)"))
        else:
            last = _last_failure(sh, root, kind, now)
            if last is not None:
                out.append(("INFO", f"probe due: {_iso(last + days * 86400)} "
                                    f"(REVIEW_SEAT_RECOVERY_DAYS={days} after last failure "
                                    f"{_iso(last)}), or at once if its registry entry changes"))
            else:
                out.append(("INFO", f"probe due: {days} day(s) after its last failure "
                                    f"(REVIEW_SEAT_RECOVERY_DAYS), or at once if its registry entry changes"))
    out.append(("INFO", f"{len(health) - len(off)} of {len(health)} review kind(s) available; "
                        "a set-aside seat is re-filled by another vendor (T-5449)"))
    return out


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    try:
        rows = report(root)
    except Exception as exc:  # noqa: BLE001 — never crash doctor
        rows = [("WARN", f"Reviewer seat health: check failed ({type(exc).__name__}: {exc})")]
    for level, text in rows:
        print(f"{level}\t{text}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
