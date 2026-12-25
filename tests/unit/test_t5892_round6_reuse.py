"""T-5892 round 6 — a panel that rests on a vote of an earlier run, when git cannot say whether that vote may
still stand: the tick is neither written nor withdrawn, and a standing red is never left out."""
from __future__ import annotations

import pytest

from lib import verdict_ledger as vl
from t3580_judge_cli_test import TID, _judge, repo  # noqa: F401
from test_t5449_seat_health import KindWorker, four  # noqa: F401
from test_t5486_vote_reuse import _crit, _first_run, _no_degraded  # noqa: F401
from _review_runtime import hermetic_review_env  # noqa: F401  (autouse)
from test_t5892_round6_unread import fresh, git_fails


def files(root) -> tuple:
    task = next((root / ".tasks/active").glob(f"{TID}-*.md"))
    log = root / vl.APPLIED
    return task.read_text(), log.read_text() if log.exists() else ""


def runs(root) -> list[dict]:
    return [r for r in vl._read(vl.RUNS, root) if r.get("kind") == "run"]


@pytest.fixture()
def reused(four):  # noqa: F811
    """Two greens of run 1 and one of run 2: a panel that is green by reuse; and the revision of each run."""
    _first_run(four)
    res = _judge(four, dispatcher=KindWorker())
    assert res["outcomes"] == {1: vl.GREEN}, res.get("why")
    old, new = runs(four)[0]["revision"], runs(four)[-1]["revision"]
    assert old != new
    return four, old, new


def no_range(monkeypatch, old, new):
    return git_fails(monkeypatch, "rev-list", asked=f"{old}..{new}")


def no_comparison(monkeypatch, old, new):
    return git_fails(monkeypatch, "merge-base", "--is-ancestor", old, new)


@pytest.mark.parametrize("late", [False, True], ids=["first-look", "second-look"])
@pytest.mark.parametrize("ticked", [False, True], ids=["open", "ticked"])
@pytest.mark.parametrize("fails", [no_range, no_comparison])
def test_a_reuse_that_cannot_be_checked_writes_nothing(reused, monkeypatch, fails, ticked, late):
    root, old, new = reused
    if ticked:
        assert vl.apply(TID, root)["ticked"]
    before, hit = files(root), []
    name = "_unreadable_history" if late else "_task_ctx"
    real = getattr(vl, name)

    def then_fail(*a):
        got = real(*a)
        hit.append(fails(monkeypatch, old, new))
        return got
    monkeypatch.setattr(vl, name, then_fail)
    res = vl.apply(TID, root)
    assert hit[0] and isinstance(res["unreadable"], vl.Unreadable), res
    assert not res["ticked"] and not res["withdrawn"] and files(root) == before


def test_nor_between_the_decision_and_its_sources(reused, monkeypatch):
    """The panel is evaluated once more for what the tick will say."""
    root, old, new = reused
    before, real, hit = files(root), vl._votes_on, []

    def then_fail(*a):
        hit.append(no_range(monkeypatch, old, new))
        return real(*a)
    monkeypatch.setattr(vl, "_votes_on", then_fail)
    res = vl.apply(TID, root)
    assert hit[0] and isinstance(res["unreadable"], vl.Unreadable) and files(root) == before


def test_the_reused_panel_still_ticks(reused):
    root, *_ = reused
    fresh()
    res = vl.apply(TID, root)
    assert "unreadable" not in res and {s["reused"] for s in res["ticked"][0]["panel_sources"]} == {True, False}


def test_a_vote_that_cannot_be_read_is_not_left_out(reused, monkeypatch):
    """Left out, a red one would no longer stand in the way."""
    root, *_ = reused
    ctx, crit = _crit(root)
    assert vl.reusable_votes(ctx, crit, runs(root)[-1])
    monkeypatch.setattr(vl, "_fault", lambda *a, **kw: ("unreadable", vl.Unreadable("no answer")))
    with pytest.raises(vl.HistoryUnreadable):
        vl.reusable_votes(ctx, crit, runs(root)[-1])


@pytest.mark.parametrize("fault, raises", [(vl.Unreadable("no answer"), True), ("a commit modified rows", False)])
def test_a_resolution_that_cannot_be_read_is_not_none(reused, monkeypatch, fault, raises):
    """An escalation the operator settled would stand again. A rewritten log is an answer: none counts."""
    root, *_ = reused
    ctx, crit = _crit(root)
    (root / vl.APPLIED).parent.mkdir(parents=True, exist_ok=True)
    vl._append(vl.APPLIED, {"ts": "2026-01-01T00:00:00Z", "task": TID, "kind": "escalation-resolved", "ac": 1}, root)
    real = vl.history_fault
    monkeypatch.setattr(vl, "history_fault", lambda r, rel: fault if rel == vl.APPLIED else real(r, rel))
    if raises:
        with pytest.raises(vl.HistoryUnreadable):
            vl.reusable_votes(ctx, crit, runs(root)[-1])
    else:
        assert vl.reusable_votes(ctx, crit, runs(root)[-1])
