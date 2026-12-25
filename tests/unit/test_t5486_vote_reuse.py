"""T-5486 — a counted seat vote from an EARLIER judge run may stand in a later run's rung-5 panel
for the same criterion, only when nothing reviewed changed, and never selecting only the greens.

Origin: T-4706 took 10 seat dispatches for one criterion; re-dispatching seats that had already
voted green at the same criterion text cost 4 dispatches for nothing.

The four-vendor fixture of T-5449 (claude, codex, opencode, vibe). Green-degraded is switched off
so a seat with no row keeps the panel open, as it did on T-4706 (act-outcome-observable).
"""
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from t3580_judge_cli_test import TID, _git, _ident, _judge, repo  # noqa: E402,F401
from test_t5449_seat_health import KindWorker, four  # noqa: E402,F401
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)


@pytest.fixture(autouse=True)
def _no_degraded(monkeypatch):
    monkeypatch.setenv("FW_REVIEW_GREEN_DEGRADED", "0")


def _crit(root):
    ctx = vl._task_ctx(root, TID)
    return ctx, next(c for c in vl.human_criteria(ctx.text) if c.index == 1)


def _first_run(root, **kw):
    """Run 1: claude and codex vote, opencode leaves no row. The panel stays open."""
    w = KindWorker(**{"absent": {"opencode"}, **kw})
    res = _judge(root, dispatcher=w)
    assert res["outcomes"][1] != vl.GREEN, res
    return res, w


def _kinds(w):
    return [c["vendor"] for c in w.calls]


def test_unchanged_task_reuses_the_greens_and_dispatches_one_seat(four, capsys):
    _first_run(four)
    w = KindWorker()
    res = _judge(four, dispatcher=w)
    assert _kinds(w) == ["opencode"], w.calls                     # one new seat, not three
    assert res["outcomes"] == {1: vl.GREEN}, res.get("why")
    assert {u["seat"] for u in res["reused"]} == {"claude-code", "codex"}
    judge_cli._print_result(res)
    out = capsys.readouterr().out
    assert "reused vote V-" in out and "from run run-t-9200-" in out
    # The ledger accepts the combined panel, and apply records where each counted seat came from.
    ctx, crit = _crit(four)
    good, why = vl.satisfying_verdict(ctx, crit)
    assert good is not None, why
    applied = vl.apply(TID, four)
    src = applied["ticked"][0]["panel_sources"]
    assert {s["seat"]: s["reused"] for s in src} == {"claude-code": True, "codex": True,
                                                     "opencode": False}
    assert {s["run_id"] for s in src if s["reused"]} != {res["run_id"]}
    assert [s["run_id"] for s in src if not s["reused"]] == [res["run_id"]]


def test_a_new_producer_commit_voids_reuse(four):
    _first_run(four)
    (four / "work.txt").write_text("changed after the review\n")
    _git(four, "add", "-A")
    _git(four, "commit", "-q", "-m", f"{TID}: more work", env=_ident("Builder Bot"))
    w = KindWorker()
    res = _judge(four, dispatcher=w)
    assert sorted(_kinds(w)) == ["claude", "codex", "opencode"], w.calls      # the full panel
    assert not res.get("reused")


def test_a_commit_that_only_touches_review_records_keeps_reuse(four):
    _first_run(four)
    with (four / vl.RECORDED).open("a") as fh:             # T-5879: a register, rows only added
        fh.write('{"note":"a review record"}\n')
    _git(four, "add", str(vl.RECORDED))
    _git(four, "commit", "-q", "-m", f"{TID}: reviewer verdict", env=_ident("Builder Bot"))
    w = KindWorker()
    _judge(four, dispatcher=w)
    assert _kinds(w) == ["opencode"]


def test_a_reused_red_stands_and_nothing_is_dispatched(four):
    res1 = _judge(four, dispatcher=KindWorker(outcomes={"codex": "red"}))
    assert res1["outcomes"][1] == vl.RED
    w = KindWorker()
    res = _judge(four, dispatcher=w)
    assert w.calls == [], w.calls
    assert "reuse_blocked" in res and "is red" in res["reuse_blocked"]
    assert res["outcomes"][1] != vl.GREEN


def test_the_ledger_refuses_a_panel_that_skips_a_reusable_red(four, monkeypatch):
    # A judge that hides codex's red and reuses only claude's green: the ledger re-derives the
    # pool itself, so the caller's choice changes nothing.
    _judge(four, dispatcher=KindWorker(outcomes={"codex": "red"}))
    real = vl.reuse_plan

    def lie(root, task_id, run):
        plan = real(root, task_id, run)
        for per in plan.values():
            per["*"] = {}
            per.pop("codex", None)
        return plan
    monkeypatch.setattr(vl, "reuse_plan", lie)
    w = KindWorker(absent={"codex"})                 # codex leaves no row this time
    res = _judge(four, dispatcher=w)
    assert "codex" in _kinds(w)
    assert res["outcomes"][1] != vl.GREEN
    ctx, crit = _crit(four)
    good, why = vl.satisfying_verdict(ctx, crit)
    assert good is None and "red" in why, why


def test_a_newer_vote_of_the_same_kind_replaces_the_reused_one(four, monkeypatch):
    # codex voted red in run 1; in run 2 codex is dispatched again and votes green: the newer vote
    # of that kind replaces the older red, and the reused claude green completes the panel.
    _judge(four, dispatcher=KindWorker(outcomes={"codex": "red"}))
    real = vl.reuse_plan

    def keep_claude(root, task_id, run):
        plan = real(root, task_id, run)
        for per in plan.values():
            per["*"] = {}
            per.pop("codex", None)
        return plan
    monkeypatch.setattr(vl, "reuse_plan", keep_claude)
    w = KindWorker()
    res = _judge(four, dispatcher=w)
    assert sorted(_kinds(w)) == ["codex", "opencode"]
    assert res["outcomes"] == {1: vl.GREEN}, res.get("why")


def test_a_not_evaluated_vote_is_never_reused(four):
    _first_run(four, outcomes={"codex": "not-evaluated"})
    w = KindWorker()
    res = _judge(four, dispatcher=w)
    assert sorted(_kinds(w)) == ["codex", "opencode"], w.calls
    assert {u["seat"] for u in res["reused"]} == {"claude-code"}
    assert res["outcomes"] == {1: vl.GREEN}, res.get("why")


def test_a_reused_vote_cannot_fill_another_kinds_seat(four, monkeypatch):
    # Vendor duplication: claude's green offered for the opencode seat would count anthropic twice.
    _first_run(four)
    real = vl.reusable_votes
    claude = next(r for r in vl._read(vl.VERDICTS, four) if "-claude-code-" in r["dispatch_id"])

    def dup(ctx, crit, run, mine=None):
        pool = dict(real(ctx, crit, run, mine))
        pool["opencode"] = {"row": claude, "run_id": "run-earlier"}
        return pool
    monkeypatch.setattr(vl, "reusable_votes", dup)
    ctx, crit = _crit(four)
    good, why = vl.satisfying_verdict(ctx, crit)
    assert good is None and ("worker kind" in why or "twice" in why), why


def test_a_changed_criterion_digest_voids_reuse(four):
    _first_run(four)
    task = next((four / ".tasks" / "active").glob(f"{TID}-*.md"))
    task.write_text(task.read_text().replace("reads as a peer briefing", "reads as a short peer briefing"))
    _git(four, "add", "-A")
    _git(four, "commit", "-q", "-m", "fixture: reword the criterion", env=_ident("Operator"))
    w = KindWorker()
    res = _judge(four, dispatcher=w)
    assert sorted(_kinds(w)) == ["claude", "codex", "opencode"], w.calls
    assert not res.get("reused")


def test_dry_run_previews_the_reuse(four):
    _first_run(four)
    res = _judge(four, dispatcher=KindWorker(), dry_run=True)
    assert {u["seat"] for u in res["reused"]} == {"claude-code", "codex"}


def test_t4706_replay_needs_one_dispatch_instead_of_three(four):
    """T-4706: run 1 — two greens, third seat no verdict; the reassignment re-seats the panel
    without that kind. Before T-5486 the reassigned run paid all three seats again."""
    w = KindWorker(absent={"opencode"})
    res = judge_cli.judge_with_reassign(TID, four, dispatcher=w, capture=lambda u, p, o: ([], "none"))
    assert res["outcomes"] == {1: vl.GREEN}, res.get("why")
    assert res["reassigned"] and res["reassigned"][0]["excluded"] == ["opencode"], res["reassigned"]
    # run 1 paid claude, codex, opencode; the reassigned run paid only vibe (was claude, codex, vibe)
    assert [c["vendor"] for c in w.calls] == ["claude", "codex", "opencode", "vibe"], w.calls
    reused = [d for d in res["dispatches"] if d.get("reused_from")]
    assert sorted(d["seat"] for d in reused) == ["claude-code", "codex"]
