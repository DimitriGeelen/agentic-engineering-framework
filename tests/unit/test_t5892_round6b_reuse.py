"""T-5892 round 6b — a panel beside a real red vote of an earlier run: whatever cannot be read about that vote,
its run, its dispatch or the operator's resolution, the red is not left out."""
from __future__ import annotations

from pathlib import Path

import pytest

from lib import verdict_ledger as vl
from lib.reviewer import judge_cli
from t3580_judge_cli_test import TID, _judge, repo  # noqa: F401
from test_t5449_seat_health import KindWorker, four  # noqa: F401
from test_t5486_vote_reuse import _crit, _no_degraded  # noqa: F401  (autouse)
from _review_runtime import hermetic_review_env  # noqa: F401  (autouse)
from test_t5892_round6_reuse import files, reused, runs  # noqa: F401
from test_t5892_round6_unread import fresh, git_fails
from test_t5892_round6b_answers import KINDS, RAISED, after_the_first_look, git_raises


@pytest.fixture()
def red(four, monkeypatch):  # noqa: F811
    """Run 1: codex votes red. Run 2: codex leaves no row, the others are green. Only the red of run 1 keeps
    the panel of run 2 from closing without that seat. (root, revision of run 1, of run 2)."""
    monkeypatch.setenv("FW_REVIEW_GREEN_DEGRADED", "1")
    _judge(four, dispatcher=KindWorker(outcomes={"codex": "red"}))
    real = vl.reuse_plan

    def hide(root, task_id, run):
        plan = real(root, task_id, run)
        for per in plan.values():
            per["*"] = {}
            per.pop("codex", None)
        return plan
    with monkeypatch.context() as m:
        m.setattr(vl, "reuse_plan", hide)
        _judge(four, dispatcher=KindWorker(absent={"codex"}))
    fresh()
    old, new = runs(four)[0]["revision"], runs(four)[-1]["revision"]
    assert len(runs(four)) == 2 and old != new
    return four, old, new


def test_the_red_is_what_keeps_the_criterion_open(red, monkeypatch):
    root, *_ = red
    res = vl.apply(TID, root)
    assert not res["ticked"] and "red" in res["not_applied"][0]["why"] and "unreadable" not in res
    real = vl.reusable_votes
    monkeypatch.setattr(vl, "reusable_votes", lambda *a: {k: v for k, v in real(*a).items() if k != "codex"})
    assert vl.apply(TID, root)["ticked"]


def no_range(m, old, new):
    return git_fails(m, "rev-list", asked=f"{old}..{new}")


def no_comparison(m, old, new):
    return git_fails(m, "merge-base", "--is-ancestor", old, new)


@pytest.mark.parametrize("late", [False, True], ids=["first-look", "second-look"])
@pytest.mark.parametrize("fails", [no_range, no_comparison, *RAISED], ids=["range", "ancestry", *KINDS])
def test_a_red_that_cannot_be_checked_is_not_left_out(red, monkeypatch, fails, late):
    root, old, new = red
    before, hit = files(root), []

    def fail():
        hit.append(fails(monkeypatch, old, new) if callable(fails)
                   else git_raises(monkeypatch, fails, "rev-list", asked=f"{old}..{new}"))
    after_the_first_look(monkeypatch, fail) if late else fail()
    res = vl.apply(TID, root)
    assert hit[0] and isinstance(res["unreadable"], vl.Unreadable), res
    assert not res["ticked"] and not res["withdrawn"] and files(root) == before


@pytest.mark.parametrize("name", [vl.DISPATCHES, vl.RUNS, vl.COMPLETIONS, vl.DISPATCH_KEY], ids=lambda p: Path(p).name)
@pytest.mark.parametrize("exc", [PermissionError(13, "Permission denied"), OSError(24, "Too many open files")],
                         ids=["denied", "descriptors"])
def test_a_register_or_key_that_cannot_be_read_raises(red, monkeypatch, name, exc):
    """`dispatch_record` and `_signed_ok` answer "not registered" and "not signed" only from what they read."""
    root, *_ = red
    ctx, crit = _crit(root)
    run, did = runs(root)[-1], next(iter(ctx.ledger.entries()))[0]["dispatch_id"]
    before, real, hit = files(root), Path.read_bytes, []

    def read(self):
        if self == root / name:
            hit.append(self)
            raise exc
        return real(self)
    monkeypatch.setattr(Path, "read_bytes", read)
    if name in (vl.DISPATCHES, vl.DISPATCH_KEY):
        with pytest.raises(OSError):
            vl.dispatch_record(root, did)
    if name == vl.DISPATCH_KEY:
        with pytest.raises(OSError):
            vl._signed_ok(root, run)
    if name != vl.COMPLETIONS:
        with pytest.raises(vl.RUN_ERRORS):
            vl.reusable_votes(ctx, crit, run)
    fresh()
    res = vl.apply(TID, root)
    assert hit and isinstance(res["unreadable"], vl.Unreadable) and files(root) == before


@pytest.mark.parametrize("exc", RAISED, ids=KINDS)
def test_the_judge_plans_without_reuse_and_says_why(reused, monkeypatch, exc):  # noqa: F811
    root, old, new = reused
    run = runs(root)[-1]
    with pytest.raises(vl.HistoryUnreadable):
        with monkeypatch.context() as m:
            git_raises(m, exc, "rev-list", asked=f"{old}..{new}")
            vl.reuse_plan(root, TID, run)
    hit, res = git_raises(monkeypatch, exc, "rev-list", asked=f"{old}..{new}"), {}
    assert judge_cli._note_reuse(res, root, TID, run, [{"ac_index": 1}]) == {} and hit
    assert res["reuse_error"] and "reused" not in res
