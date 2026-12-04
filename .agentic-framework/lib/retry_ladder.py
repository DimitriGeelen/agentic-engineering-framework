"""The universal message retry ladders (D-600, T-3434; urgent and the
quarter/year rungs T-5503, T-4012 GO).

One pair of schedules, shared by every framework message kind — sidecar
consults, pickups, learning publishes, dispatch results. This module is
**pure**: no I/O, no clock of its own, no knowledge of any transport. It
answers two questions and nothing else:

    next_attempt(attempts, last_at, urgent=...) -> (rung, due_at) | None
        when is the next attempt due, and which rung is it on?
        None means the ladder is exhausted — the caller dead-letters.

    verb_for(rung, posted=..., urgent=...) -> "repost" | "escalate:nudge"
                                | "escalate:operator" | "deadletter"
        what should the caller DO on that rung?

Both schedules are the operator's, dictated on 2026-10-09
(docs/reports/T-4012-urgent-ladder.md, Dialogue Log). Units: a month is 30
days, a quarter is three of those months (90 days), a year is 365 days.

**The normal schedule.** Twenty attempts across ten rungs::

    2 x 1min   2 x 5min   2 x 15min   2 x 1h     2 x 4h
    2 x 1d     2 x 1w     2 x 1mo     2 x 1q     2 x 1y

T-3434 built the first eight rungs; T-5503 added the quarter and year rungs
the operator dictated. The counting convention is unchanged from T-3434: the
first attempt is made in-process by the producer (it is attempt 1 and
occupies the first slot of rung 0), and every later attempt is made by
whatever periodic sweep drives the ladder — for the sidecar, the 5-minute
`sidecar-sweep-5m` cron. Keeping that convention is what lets every row
already in flight keep its attempt count (T-5503 migration). A rung that
comes due between sweeps simply fires on the next sweep.

**The urgent schedule.** Dictated as attempt times measured from the first
send (`URGENT_OFFSETS`)::

    1, 2, 3, 4, 5, 10, 15, 30, 45 min
    1, 2, 3, 4, 8, 12, 16, 20 h
    1, 2, 3, 4, 5, 6, 7 d
    2, 3, 4 w
    2, 3 mo
    2, 3, 4 quarters
    second year (two years after the first send)

Thirty-three retries after the first send, so 34 attempts. Each urgent
attempt is its own rung: rung 0 is the first send, rung k is the k-th retry.
The ladder is stored as the gap between consecutive offsets, so the pure
`next_attempt(attempts, last_at)` interface stays the same for both.

**Two failure classes, one schedule, different verbs** (D-600). A message
that never reached the hub is RE-POSTED — the recipient has nothing, so
sending again is the only move. A message the hub holds but nobody read is
ESCALATED, because re-posting the same body into the same unread topic adds
noise, not reach: from the 15-minute point we nudge the recipient's
project-level inbox, from the 1-day point we surface to the operator, and
after the last rung we dead-letter. The urgent ladder uses the same two
points in time (its 15-minute and 1-day retries); the urgent-specific
escalation rules are T-5504's, not this module's. `posted=` selects the
class.

**Why the receiver MUST dedupe.** This ladder deliberately outlives
TermLink's hub-side dedupe window, measured at ~5 minutes (T-3405, where a
re-post at +15m39s appended a duplicate). From the 15-minute rung onward the
hub will happily accept a re-post of an id it has already seen. The
consequence is not optional: **every consumer of this ladder must dedupe on
the message id at the receiving end.**

**Migration of urgent rows (T-5503).** Before T-5503 an urgent message was
retried on the normal ladder. `urgent_attempts_from_normal` maps such a
row's normal attempt count onto the urgent ladder at the elapsed time it had
already reached, so it never goes back to a finer rung it has passed.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

MINUTE = 60
HOUR = 3600
DAY = 86400
WEEK = 7 * DAY
MONTH = 30 * DAY
QUARTER = 3 * MONTH
YEAR = 365 * DAY

#: (attempts_on_this_rung, seconds_between_attempts), coarsening left to right.
LADDER: list[tuple[int, int]] = [
    (2, MINUTE),        # 2 x 1 min
    (2, 5 * MINUTE),    # 2 x 5 min
    (2, 15 * MINUTE),   # 2 x 15 min
    (2, HOUR),          # 2 x 1 h
    (2, 4 * HOUR),      # 2 x 4 h
    (2, DAY),           # 2 x 1 d
    (2, WEEK),          # 2 x 1 w
    (2, MONTH),         # 2 x 1 month
    (2, QUARTER),       # 2 x 1 quarter (T-5503)
    (2, YEAR),          # 2 x 1 year    (T-5503)
]

#: Urgent attempt times, in seconds from the first send (T-5503). The first
#: send itself (offset 0) is not listed: these are the retries.
URGENT_OFFSETS: list[int] = (
    [m * MINUTE for m in (1, 2, 3, 4, 5, 10, 15, 30, 45)]
    + [h * HOUR for h in (1, 2, 3, 4, 8, 12, 16, 20)]
    + [d * DAY for d in (1, 2, 3, 4, 5, 6, 7)]
    + [w * WEEK for w in (2, 3, 4)]
    + [m * MONTH for m in (2, 3)]
    + [q * QUARTER for q in (2, 3, 4)]
    + [2 * YEAR]                       # "second year"
)

#: The urgent ladder in the same (count, gap) shape as LADDER, where a rung's
#: gap is the wait BEFORE an attempt on that rung: rung 0 is the first send
#: (no wait), rung k (k >= 1) is the k-th retry, made URGENT_OFFSETS[k-1]
#: after the first send.
URGENT_LADDER: list[tuple[int, int]] = (
    [(1, 0)]
    + [(1, b - a) for a, b in zip([0] + URGENT_OFFSETS, URGENT_OFFSETS)]
)

#: Total attempts each ladder allows, first (in-process) attempt included.
MAX_ATTEMPTS = sum(count for count, _ in LADDER)            # 20
URGENT_MAX_ATTEMPTS = 1 + len(URGENT_OFFSETS)                # 34

#: Points in time (from the first send) where escalation replaces re-posting
#: for a posted message (D-600), shared by both ladders.
NUDGE_AFTER = 15 * MINUTE
OPERATOR_AFTER = DAY

#: Rung index at which escalation replaces re-posting for a posted message.
NUDGE_RUNG = 2       # the 15-minute rung
#: Rung index at which the operator is surfaced.
OPERATOR_RUNG = 5    # the 1-day rung
#: The same two points on the urgent ladder: the rung whose retry is made at
#: +15 min and at +1 day from the first send.
URGENT_NUDGE_RUNG = URGENT_OFFSETS.index(NUDGE_AFTER) + 1        # 7
URGENT_OPERATOR_RUNG = URGENT_OFFSETS.index(OPERATOR_AFTER) + 1  # 18

#: Value of the ledger row's `ladder` field for a row counted on the urgent
#: ladder. Absent means the normal ladder.
URGENT = "urgent"

REPOST = "repost"
NUDGE = "escalate:nudge"
OPERATOR = "escalate:operator"
DEADLETTER = "deadletter"


def ladder(urgent: bool = False) -> list[tuple[int, int]]:
    return URGENT_LADDER if urgent else LADDER


def max_attempts(urgent: bool = False) -> int:
    return URGENT_MAX_ATTEMPTS if urgent else MAX_ATTEMPTS


def rung_for(attempts: int, *, urgent: bool = False) -> int | None:
    """Which rung the NEXT attempt sits on, given `attempts` already made.

    `attempts` counts attempts already made, so the next attempt is number
    `attempts + 1` and its zero-based index is `attempts`. Returns None once
    the ladder is exhausted.
    """
    if attempts < 0:
        raise ValueError(f"attempts must be >= 0, got {attempts}")
    index = attempts
    for rung, (count, _) in enumerate(ladder(urgent)):
        if index < count:
            return rung
        index -= count
    return None


def delay_for(rung: int, *, urgent: bool = False) -> int:
    """Seconds between attempts on `rung`."""
    return ladder(urgent)[rung][1]


def _parse(value: str | datetime) -> datetime:
    dt = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def next_attempt(attempts: int, last_at: str | datetime,
                 *, urgent: bool = False) -> tuple[int, str] | None:
    """When the next attempt is due, and on which rung.

    Returns `(rung, due_at_iso)`, or None when the ladder is exhausted and
    the caller should dead-letter. `last_at` is when the previous attempt
    was made (ISO-8601 string or datetime); a naive value is read as UTC.
    """
    rung = rung_for(attempts, urgent=urgent)
    if rung is None:
        return None
    due = _parse(last_at) + timedelta(seconds=delay_for(rung, urgent=urgent))
    return rung, due.isoformat()


def is_due(next_retry_at: str | datetime | None,
           now: str | datetime | None = None) -> bool:
    """Has `next_retry_at` arrived? A missing due time is treated as due."""
    if not next_retry_at:
        return True
    now_dt = _parse(now) if now else datetime.now(timezone.utc)
    return now_dt >= _parse(next_retry_at)


def verb_for(rung: int | None, *, posted: bool = True,
             urgent: bool = False) -> str:
    """What to do on `rung`. `rung=None` (exhausted) is always deadletter.

    `posted=True` (the default) is the escalation class: a message the hub
    holds that nobody read. `posted=False` is the re-post class: a message
    that never reached the hub at all, where re-posting stays the right move
    on every rung because the recipient has nothing to be nudged about.
    """
    if rung is None or rung < 0 or rung >= len(ladder(urgent)):
        return DEADLETTER
    if not posted:
        return REPOST
    if rung >= (URGENT_OPERATOR_RUNG if urgent else OPERATOR_RUNG):
        return OPERATOR
    if rung >= (URGENT_NUDGE_RUNG if urgent else NUDGE_RUNG):
        return NUDGE
    return REPOST


def attempt_offsets(*, urgent: bool = False) -> list[int]:
    """Seconds from the first send at which each attempt is made, attempt 1
    (offset 0) included, assuming every attempt fires exactly when due."""
    offsets = [0]
    for attempts in range(1, max_attempts(urgent)):
        rung = rung_for(attempts, urgent=urgent)
        assert rung is not None
        offsets.append(offsets[-1] + delay_for(rung, urgent=urgent))
    return offsets


def urgent_attempts_from_normal(attempts: int) -> tuple[int, int]:
    """Map a row counted on the NORMAL ladder onto the urgent ladder (T-5503).

    Before T-5503 an urgent message was retried on the normal ladder. Its
    `attempts` count therefore says how far along the NORMAL schedule it is.
    Read on the urgent ladder as-is, it would go back to finer rungs it has
    already passed in time (an urgent row two days old would restart hourly).

    Returns `(urgent_attempts, seconds_after_last_attempt)`: the urgent
    attempt count whose next retry is the first urgent offset strictly later
    than the time the row has already reached, and how long after its last
    attempt that retry is due. When no urgent offset is later, the urgent
    ladder is exhausted for this row: `(URGENT_MAX_ATTEMPTS, 0)`.
    """
    normal = attempt_offsets()
    reached = normal[min(max(attempts, 1), len(normal)) - 1]
    for index, offset in enumerate(URGENT_OFFSETS):
        if offset > reached:
            # URGENT_OFFSETS[index] is retry number index+1, i.e. attempt
            # index+2, so index+1 attempts have (in urgent terms) been made.
            return index + 1, offset - reached
    return URGENT_MAX_ATTEMPTS, 0


def describe(*, urgent: bool = False) -> str:
    """One line per rung. For `--help` text and reports, not for parsing."""
    lines = []
    attempts = 0
    for rung, (count, seconds) in enumerate(ladder(urgent)):
        lines.append(
            f"rung {rung}: {count} x {seconds}s  "
            f"(attempts {attempts + 1}-{attempts + count})  "
            f"posted -> {verb_for(rung, urgent=urgent)}   "
            f"un-posted -> {verb_for(rung, posted=False, urgent=urgent)}")
        attempts += count
    lines.append(f"exhausted after attempt {attempts} -> {DEADLETTER}")
    return "\n".join(lines)
