"""T-5503 (T-4012 GO) — both retry ladders exactly as the operator dictated.

The schedules are parsed from the report the operator's words were recorded
in (docs/reports/T-4012-urgent-ladder.md, Dialogue Log, 2026-10-09) and
compared with lib/retry_ladder.py, rung by rung, so the code cannot drift
from the text without a red test. Plus: the sidecar sweep picks the urgent
ladder for a message flagged urgent, and an urgent row already in flight on
the normal ladder migrates without going back to a finer rung.

No real sidecar message is sent: the transport is an in-memory recorder.
"""

import importlib
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from lib import retry_ladder as rl

REPORT = Path(__file__).resolve().parents[2] / "docs/reports/T-4012-urgent-ladder.md"
UNIT = {"min": rl.MINUTE, "h": rl.HOUR, "d": rl.DAY, "w": rl.WEEK,
        "mo": rl.MONTH, "quarter": rl.QUARTER, "quarters": rl.QUARTER,
        "year": rl.YEAR}


def _report_text() -> str:
    return REPORT.read_text(encoding="utf-8")


def _normal_from_report() -> list[tuple[int, int]]:
    m = re.search(r"\*\*Normal:\*\*(.*?)\.\n", _report_text(), re.S)
    assert m, "normal schedule line not found in the report"
    text = m.group(1).replace("*", "")
    rungs = []
    for part in text.split(","):
        count, size, unit = re.fullmatch(r"\s*(\d+)×(\d+)\s+(\w+)\s*", part).groups()
        rungs.append((int(count), int(size) * UNIT[unit]))
    return rungs


def _urgent_from_report() -> list[int]:
    m = re.search(r"\*\*Urgent\*\* \(attempt times from the first send\):(.*?)\n\s*\(Open",
                  _report_text(), re.S)
    assert m, "urgent schedule line not found in the report"
    offsets = []
    for segment in m.group(1).strip().rstrip(".").split(";"):
        segment = " ".join(segment.split())
        if segment == "2nd year":
            offsets.append(2 * rl.YEAR)   # "second year": two years after the first send
            continue
        numbers, unit = re.fullmatch(r"([\d, ]+?)\s+(\w+)", segment).groups()
        offsets += [int(n) * UNIT[unit] for n in numbers.split(",")]
    return offsets


# ── the normal ladder ────────────────────────────────────────────────────────

def test_normal_ladder_is_the_report_text():
    assert rl.LADDER == _normal_from_report()
    assert len(rl.LADDER) == 10


def test_normal_ladder_ends_with_two_quarters_and_two_years():
    assert rl.LADDER[-2:] == [(2, 90 * rl.DAY), (2, 365 * rl.DAY)]
    assert rl.MAX_ATTEMPTS == 20


@pytest.mark.parametrize("attempts,seconds", [
    (1, 60), (2, 300), (3, 300), (4, 900), (5, 900), (6, 3600), (7, 3600),
    (8, 14400), (9, 14400), (10, 86400), (11, 86400), (12, 604800), (13, 604800),
    (14, 2592000), (15, 2592000), (16, 7776000), (17, 7776000),
    (18, 31536000), (19, 31536000),
])
def test_every_normal_rung_gap(attempts, seconds):
    base = datetime(2026, 12, 4, tzinfo=timezone.utc)
    _rung, due = rl.next_attempt(attempts, base)
    assert datetime.fromisoformat(due) - base == timedelta(seconds=seconds)


def test_normal_ladder_exhausts_after_attempt_20():
    assert rl.next_attempt(19, "2026-12-04T00:00:00+00:00") is not None
    assert rl.next_attempt(20, "2026-12-04T00:00:00+00:00") is None


# ── the urgent ladder ────────────────────────────────────────────────────────

def test_urgent_offsets_are_the_report_text():
    assert rl.URGENT_OFFSETS == _urgent_from_report()


def test_urgent_offsets_literally():
    m, h, d, w = rl.MINUTE, rl.HOUR, rl.DAY, rl.WEEK
    assert rl.URGENT_OFFSETS == [
        1 * m, 2 * m, 3 * m, 4 * m, 5 * m, 10 * m, 15 * m, 30 * m, 45 * m,
        1 * h, 2 * h, 3 * h, 4 * h, 8 * h, 12 * h, 16 * h, 20 * h,
        1 * d, 2 * d, 3 * d, 4 * d, 5 * d, 6 * d, 7 * d,
        2 * w, 3 * w, 4 * w,
        60 * d, 90 * d,
        180 * d, 270 * d, 360 * d,
        730 * d,
    ]
    assert rl.URGENT_MAX_ATTEMPTS == 34


@pytest.mark.parametrize("retry", range(1, 34))
def test_every_urgent_rung_lands_on_its_offset(retry):
    # Walk the ladder from the first send, each attempt made exactly on time.
    at = datetime(2026, 12, 4, tzinfo=timezone.utc)
    first = at
    for attempts in range(1, retry + 1):
        rung, due = rl.next_attempt(attempts, at, urgent=True)
        assert rung == attempts
        at = datetime.fromisoformat(due)
    assert (at - first).total_seconds() == rl.URGENT_OFFSETS[retry - 1]


def test_urgent_ladder_exhausts_after_the_second_year():
    assert rl.attempt_offsets(urgent=True)[-1] == 2 * rl.YEAR
    assert rl.next_attempt(33, "2026-12-04T00:00:00+00:00", urgent=True) is not None
    assert rl.next_attempt(34, "2026-12-04T00:00:00+00:00", urgent=True) is None
    assert rl.verb_for(None, urgent=True) == rl.DEADLETTER


def test_urgent_escalation_points_are_the_normal_ones_in_time():
    # Escalation rules for urgent are T-5504's; until then the same two
    # points in time (15 min, 1 day) apply on the urgent ladder.
    assert rl.URGENT_OFFSETS[rl.URGENT_NUDGE_RUNG - 1] == 15 * rl.MINUTE
    assert rl.URGENT_OFFSETS[rl.URGENT_OPERATOR_RUNG - 1] == rl.DAY
    assert rl.verb_for(rl.URGENT_NUDGE_RUNG - 1, urgent=True) == rl.REPOST
    assert rl.verb_for(rl.URGENT_NUDGE_RUNG, urgent=True) == rl.NUDGE
    assert rl.verb_for(rl.URGENT_OPERATOR_RUNG - 1, urgent=True) == rl.NUDGE
    assert rl.verb_for(rl.URGENT_OPERATOR_RUNG, urgent=True) == rl.OPERATOR
    assert rl.verb_for(33, posted=False, urgent=True) == rl.REPOST


# ── migration of an urgent row counted on the normal ladder ──────────────────

@pytest.mark.parametrize("normal_attempts", range(1, 21))
def test_migration_never_goes_back_in_time(normal_attempts):
    reached = rl.attempt_offsets()[normal_attempts - 1]
    mapped, wait = rl.urgent_attempts_from_normal(normal_attempts)
    if mapped >= rl.URGENT_MAX_ATTEMPTS:
        assert reached >= rl.URGENT_OFFSETS[-1]
        return
    next_offset = rl.URGENT_OFFSETS[mapped - 1]
    assert next_offset > reached, "next urgent retry must be later than time reached"
    assert wait == next_offset - reached
    if mapped >= 2:
        assert rl.URGENT_OFFSETS[mapped - 2] <= reached, "no later rung skipped"


def test_migration_worked_example():
    # Normal attempt 10 is made at 60+300+300+900+900+3600+3600+14400+14400
    # = 38460 s (10h41m) after the first send. The next urgent offset after that
    # is +12 h (retry 15), so the row resumes there, not at +1 min.
    assert rl.attempt_offsets()[9] == 38460
    assert rl.urgent_attempts_from_normal(10) == (15, 12 * rl.HOUR - 38460)


# ── the sweep picks the ladder by the message's urgent flag ──────────────────

T0 = datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def sc(tmp_path, monkeypatch):
    monkeypatch.setenv("FRAMEWORK_ROOT", str(tmp_path))
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("FW_SIDECAR_AGENT_ID", "sweeper-test")
    monkeypatch.setenv("FW_SIDECAR_HUB_ID", "cacc73ea32b121dd")
    monkeypatch.setenv("FW_SIDECAR_HOST", "host107.ring20.lan")
    import lib.sidecar.outbox as outbox
    import lib.sidecar.delivery as delivery
    import lib.sidecar.inbox as inbox
    import lib.sidecar.retry as retry
    for m in (outbox, delivery, inbox, retry):
        importlib.reload(m)
    return outbox, retry, delivery


def _ok_probe(_hub):
    import lib.sidecar.delivery as delivery
    return delivery.ProbeResult(True)


def _empty_reader(_topic, _cursor, _limit=None):
    return []


def _store_and_fail(outbox, delivery, *, urgent):
    cmid = outbox.write_message(from_id="sweeper-test", to="agentB", body="q",
                                conversation_id="conv-u", urgent=urgent)

    def boom(_msg):
        raise delivery.TransportError("hub down")

    delivery.deliver(cmid, boom, _ok_probe, now=T0)
    return cmid


def test_urgent_message_walks_every_urgent_offset_then_deadletters(sc):
    outbox, retry, delivery = sc
    cmid = _store_and_fail(outbox, delivery, urgent=True)
    row = outbox.latest_ack_state(cmid)
    assert row["ladder"] == "urgent"

    def boom(_msg):
        raise delivery.TransportError("hub down for the whole ladder")

    times = []
    for attempt in range(2, rl.URGENT_MAX_ATTEMPTS + 1):
        now = datetime.fromisoformat(outbox.latest_ack_state(cmid)["next_retry_at"])
        retry.sweep(now=now, transport=boom, probe=_ok_probe, reader=_empty_reader)
        row = outbox.latest_ack_state(cmid)
        assert row["attempts"] == attempt and row["ladder"] == "urgent"
        times.append(int((now - T0).total_seconds()))
    assert times == rl.URGENT_OFFSETS

    report = retry.sweep(now=now + timedelta(days=1), transport=boom,
                         probe=_ok_probe, reader=_empty_reader)
    assert report["deadlettered"] == 1
    assert outbox.latest_ack_state(cmid)["error"] == "ladder-exhausted"


def test_normal_message_stays_on_the_normal_ladder(sc):
    outbox, retry, delivery = sc
    cmid = _store_and_fail(outbox, delivery, urgent=False)
    row = outbox.latest_ack_state(cmid)
    assert "ladder" not in row, "a normal row keeps its pre-T-5503 shape"
    assert datetime.fromisoformat(row["next_retry_at"]) == T0 + timedelta(minutes=1)


def test_in_flight_urgent_row_on_the_normal_ladder_migrates_forward(sc):
    outbox, retry, delivery = sc
    cmid = _store_and_fail(outbox, delivery, urgent=True)
    # A pre-T-5503 row: urgent message, counted on the NORMAL ladder (no
    # `ladder` field), 10 attempts made, the last one at T0.
    outbox.record_ack(cmid, "agentB", None, outbox.STORED, attempts=10, rung=4,
                      next_retry_at=(T0 + timedelta(days=1)).isoformat())
    row = outbox.latest_ack_state(cmid)
    attempts, rung, due = retry.ladder_position(row, urgent=True)
    assert (attempts, rung) == (15, 15)
    ts = datetime.fromisoformat(row["ts"])
    assert datetime.fromisoformat(due) == ts + timedelta(seconds=12 * rl.HOUR - 38460)

    sent = []
    retry.sweep(now=datetime.fromisoformat(due), transport=sent.append,
                probe=_ok_probe, reader=_empty_reader)
    row = outbox.latest_ack_state(cmid)
    assert len(sent) == 1
    assert row["attempts"] == 16 and row["ladder"] == "urgent"
    assert row["rung"] == 15


def test_normal_row_written_at_old_exhaustion_continues_on_the_quarter_rung(sc):
    outbox, retry, delivery = sc
    cmid = _store_and_fail(outbox, delivery, urgent=False)
    # Before T-5503 attempt 16 was the last: its row has no next_retry_at.
    outbox.record_ack(cmid, "agentB", None, outbox.STORED, attempts=16, rung=7,
                      next_retry_at=None)
    row = outbox.latest_ack_state(cmid)
    attempts, rung, due = retry.ladder_position(row)
    assert (attempts, rung) == (16, 8)
    assert datetime.fromisoformat(due) == (datetime.fromisoformat(row["ts"])
                                           + timedelta(days=90))
    report = retry.sweep(now=T0 + timedelta(days=1), transport=lambda m: None,
                         probe=_ok_probe, reader=_empty_reader)
    assert report["due"] == 0 and report["deadlettered"] == 0
