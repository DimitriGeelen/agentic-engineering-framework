"""T-5502 (T-3932 GO): the review-round cap.

The verdict ledger showed criteria judged 12-13 times on one text (T-4475, T-5136, T-5236). Now,
once REVIEW_ROUND_CAP rounds (runs) on a criterion's CURRENT digest have ended without a green,
`fw reviewer judge` dispatches nothing more for it, reports "round cap reached (N rounds without
green)", and `fw operator pending` lists it with each round's seats, outcomes and guidance.
A restated criterion (new digest) restarts the count; a green ends it; a format-correction
dispatch (T-5448) and a reassigned run (T-3852) belong to the round that started them; a reused
vote (T-5486) is not a round. Fakes only: FakeWorker plays the dispatched reviewer.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

import _review_runtime as rt  # noqa: E402
from lib import operator_pending  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from t3580_judge_cli_test import (  # noqa: E402,F401
    TASTE,
    TID,
    FakeWorker,
    _judge,
    _mk_task,
    _produce,
    repo,
)

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _unbound_spend(monkeypatch):
    rt.unbound_spend(monkeypatch)


def _rounds(repo, n, behaviour="amber"):
    w = FakeWorker(behaviour)
    for _ in range(n):
        res = _judge(repo, dispatcher=w)
        assert not res.get("round_capped"), res.get("round_capped")
    return w


# ── integration: the judge and the operator listing ──────────────────────────


def test_five_non_green_rounds_dispatch_nothing_and_list_for_operator(repo, monkeypatch):
    monkeypatch.delenv("FW_REVIEW_ROUND_CAP", raising=False)
    assert vl.round_cap(repo) == 5
    _mk_task(repo, TASTE)
    _produce(repo)
    w = _rounds(repo, 5)
    assert len(w.calls) == 5                      # one seat per round at this rung
    res = _judge(repo, dispatcher=w)
    assert len(w.calls) == 5                      # the sixth judge dispatched nothing
    assert res["code"] == 1 and "round cap reached (5 rounds without green)" in res["error"]
    [cap] = res["round_capped"]
    assert cap["ac"] == 1 and cap["rounds"] == 5 and len(cap["history"]) == 5
    assert res["not_dispatched"] == [{"ac": 1, "reason": "round cap reached (5 rounds without green)"}]
    # the dry run says the same and dispatches nothing either
    dry = _judge(repo, dry_run=True)
    assert dry["round_capped"][0]["rounds"] == 5

    monkeypatch.setattr(operator_pending, "PROJECT", repo)
    listed = operator_pending.round_capped_reviews()
    assert [(x["task"], x["ac"], x["rounds"]) for x in listed] == [(TID, 1, 5)]
    seats = [s for r in listed[0]["history"] for s in r["seats"]]
    assert [s["outcome"] for s in seats] == ["amber"] * 5
    assert all(s["guidance"] == "needs work" and s["seat"] and s["verdict_id"] for s in seats)
    text = operator_pending.render({**{k: [] for k in (
        "inceptions", "reviews", "runmes", "paid_proposals")}, "waiting_on_agent": 0,
        "round_capped": listed})
    assert "Review round cap reached" in text and f"{TID} AC#1" in text
    assert "5 rounds without green (cap 5)" in text and "amber — needs work" in text


def test_changed_digest_dispatches_again(repo, monkeypatch):
    monkeypatch.setenv("FW_REVIEW_ROUND_CAP", "2")
    f = _mk_task(repo, TASTE)
    _produce(repo)
    w = _rounds(repo, 2)
    assert _judge(repo, dispatcher=w)["round_capped"][0]["rounds"] == 2
    # a real restatement: the criterion text changes, so its digest does
    f.write_text(f.read_text().replace("reads as a peer briefing", "reads as a peer briefing in 3 lines"))
    _produce(repo)
    res = _judge(repo, dispatcher=w)
    assert not res.get("round_capped") and len(w.calls) == 3


def test_green_round_ends_the_count(repo, monkeypatch):
    monkeypatch.setenv("FW_REVIEW_ROUND_CAP", "2")
    _mk_task(repo, TASTE)
    _produce(repo)
    w = FakeWorker(["amber", "green", "amber"])
    for _ in range(3):
        assert not _judge(repo, dispatcher=w).get("round_capped")
    crit = vl.human_criteria(next((repo / ".tasks/active").glob(f"{TID}-*.md")).read_text())[0]
    got = vl.criterion_rounds(repo, TID, 1, vl.criterion_digest(crit))
    assert [r["green"] for r in got["rounds"]] == [False, True, False]
    assert got["without_green"] == 1
    res = _judge(repo, dispatcher=w)                 # 1 < 2: still dispatched
    assert not res.get("round_capped") and len(w.calls) == 4


def test_uncapped_criterion_in_same_task_still_goes_out(repo, monkeypatch):
    other = TASTE.replace("summary paragraph", "closing paragraph")
    _mk_task(repo, TASTE + other)
    _produce(repo)
    hist = [{"round": "run-x", "runs": ["run-x"], "ts": "", "green": False, "seats": []}]
    monkeypatch.setattr(vl, "round_capped", lambda root, tid, crits, cap=None: {
        1: {"rounds": 5, "cap": 5, "digest": "d", "history": hist}} if any(c.index == 1 for c in crits) else {})
    w = FakeWorker("amber")
    res = _judge(repo, dispatcher=w)
    assert len(w.calls) == 1 and [c["ac"] for c in res["criteria"]] == [2]
    assert "Human AC#2" in w.calls[0]["brief"] and "Human AC#1)" not in w.calls[0]["brief"]
    assert res["round_capped"][0]["ac"] == 1 and set(res["outcomes"]) == {2}


def test_reassigned_run_is_registered_with_its_round(repo, monkeypatch):
    """judge_with_reassign passes the first run's id as `round_of`; the sub-run is not capped."""
    seen = []
    real = judge_cli.judge

    def spy(task_id, root, **kw):
        seen.append(kw.get("round_of", ""))
        if kw.get("round_of"):
            return {"outcomes": {1: vl.AMBER}, "dispatches": [], "run_id": "run-sub"}
        return {"outcomes": {1: vl.NOT_EVALUATED}, "run_id": "run-first", "dispatches": [
            {"kind": "claude", "results": [{"ac": 1, "outcome": vl.NOT_EVALUATED}]}]}

    monkeypatch.setattr(judge_cli, "judge", spy)
    judge_cli.judge_with_reassign(TID, repo)
    assert seen == ["", "run-first"]
    monkeypatch.setattr(judge_cli, "judge", real)


# ── the counting rule, on recorded rows ──────────────────────────────────────


def _v(run, did, outcome, ts, digest="d1", ac=1, task=TID, guidance=""):
    return {"task": task, "ac": ac, "ac_digest": digest, "run_id": run, "dispatch_id": did,
            "outcome": outcome, "ts": ts, "id": f"V-{did}", "guidance": guidance}


def _count(verdicts, runs=(), digest="d1"):
    return vl.criterion_rounds(Path("/nonexistent"), TID, 1, digest, verdicts=list(verdicts),
                               runs=list(runs), dispatches=[])


def test_correction_dispatch_counts_with_its_round():
    # T-5448: the correction is a second dispatch in the SAME run
    got = _count([_v("run-a", "d-a", vl.AMBER, "2026-12-01T00:00:00Z"),
                  _v("run-a", "d-a-fix", vl.AMBER, "2026-12-01T00:05:00Z")])
    assert len(got["rounds"]) == 1 and got["without_green"] == 1
    assert len(got["rounds"][0]["seats"]) == 2


def test_reassigned_run_counts_with_its_round():
    runs = [{"kind": "run", "run_id": "run-a"},
            {"kind": "run", "run_id": "run-b", "round_of": "run-a"},
            {"kind": "run", "run_id": "run-c", "round_of": "run-b"}]
    got = _count([_v("run-a", "d1", vl.NOT_EVALUATED, "2026-12-01T00:00:00Z"),
                  _v("run-b", "d2", vl.NOT_EVALUATED, "2026-12-01T00:10:00Z"),
                  _v("run-c", "d3", vl.AMBER, "2026-12-01T00:20:00Z")], runs)
    assert len(got["rounds"]) == 1 and got["rounds"][0]["runs"] == ["run-a", "run-b", "run-c"]
    assert got["without_green"] == 1


def test_reused_vote_adds_no_round():
    # T-5486: a reused vote keeps the run it was cast in; the reusing run writes no row
    rows = [_v("run-a", "d1", vl.AMBER, "2026-12-01T00:00:00Z")]
    got = _count(rows, [{"kind": "run", "run_id": "run-a"}, {"kind": "run", "run_id": "run-b"}])
    assert got["without_green"] == 1


def test_green_ends_and_other_digests_ignored():
    rows = [_v(f"run-{i}", f"d{i}", vl.AMBER, f"2026-12-0{i}T00:00:00Z") for i in range(1, 4)]
    rows.append(_v("run-4", "d4", vl.GREEN, "2026-12-04T00:00:00Z"))
    rows.append(_v("run-5", "d5", vl.RED, "2026-12-05T00:00:00Z"))
    rows.append(_v("run-6", "d6", vl.AMBER, "2026-12-06T00:00:00Z", digest="other"))
    assert _count(rows)["without_green"] == 1
    assert _count(rows, digest="other")["without_green"] == 1
    assert _count(rows, digest="new")["without_green"] == 0
    # a panel round with a green seat and a dissent is not green
    panel = [_v("run-p", "p1", vl.GREEN, "2026-12-07T00:00:00Z"),
             _v("run-p", "p2", vl.AMBER, "2026-12-07T00:01:00Z")]
    assert _count(panel)["without_green"] == 1


def test_cap_config_invalid_falls_back(repo, monkeypatch):
    for bad in ("0", "-3", "x", ""):
        monkeypatch.setenv("FW_REVIEW_ROUND_CAP", bad)
        assert vl.round_cap(repo) == 5
    monkeypatch.setenv("FW_REVIEW_ROUND_CAP", "7")
    assert vl.round_cap(repo) == 7


# ── T-5546: rounds no seat evaluated do not count toward the cap ─────────────


def test_t5546_not_evaluated_rounds_do_not_count():
    # the T-2026 shape: 4 rounds where every seat returned not-evaluated, 1 red round
    rows = [_v(f"run-{i}", f"d{i}", vl.NOT_EVALUATED, f"2026-12-0{i}T00:00:00Z") for i in range(1, 5)]
    rows.append(_v("run-5", "d5", vl.RED, "2026-12-05T00:00:00Z"))
    got = _count(rows)
    assert got["without_green"] == 1 and got["not_evaluated"] == 4
    assert [r["counted"] for r in got["rounds"]] == [False] * 4 + [True]


def test_t5546_not_evaluated_round_does_not_reset_count():
    rows = [_v("run-1", "d1", vl.AMBER, "2026-12-01T00:00:00Z"),
            _v("run-2", "d2", vl.NOT_EVALUATED, "2026-12-02T00:00:00Z"),
            _v("run-3", "d3", vl.RED, "2026-12-03T00:00:00Z")]
    assert _count(rows)["without_green"] == 2


def test_t5546_not_checkable_vote_does_not_count():
    # a verdict/1 amber whose own check fails (T-5294) is no vote either
    row = _v("run-1", "d1", vl.AMBER, "2026-12-01T00:00:00Z")
    row.update(format="verdict/1", check={})
    assert vl.not_checkable_reasons(row)
    got = _count([row])
    assert got["without_green"] == 0 and got["not_evaluated"] == 1


def test_t5546_not_evaluated_rounds_never_cap_and_judge_says_why(repo, monkeypatch):
    monkeypatch.delenv("FW_REVIEW_ROUND_CAP", raising=False)
    _mk_task(repo, TASTE)
    _produce(repo)
    w = FakeWorker("not-evaluated")
    for _ in range(6):
        res = _judge(repo, dispatcher=w)
        assert not res.get("round_capped"), res.get("round_capped")
    assert len(w.calls) == 6
    [unc] = res["uncounted_rounds"]
    assert unc["ac"] == 1 and unc["not_evaluated"] >= 5 and unc["rounds"] == 0
    assert "do not count toward the round cap" in unc["reason"]
