"""T-5456 — a reassigned rung-5 run may exclude a worker kind only on signed evidence that
the kind left no counted vote on THIS criterion in an earlier run of the same task.

T-3852/T-3986: the judge reassigns a criterion no seat could evaluate, excluding the kinds that
left no row (or could not evaluate). T-5449: the ledger decides the panel, so an exclusion is
accepted only when signed records back it — a caller never picks reviewers with exclude_kinds.
These tests pin the refusals; t3852_unavailable_seat_test.py pins the accepted path end to end.
"""
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import verdict_ledger as vl  # noqa: E402
from t3580_judge_cli_test import TASTE, TID, _judge, _mk_task, _produce, repo  # noqa: E402,F401
from test_t5449_seat_health import (  # noqa: E402,F401
    HI, FOUR_KINDS, KindWorker, _registry, four)
from lib.reviewer import judge_cli  # noqa: E402
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)

TASTE2 = ("- [ ] [REVIEW] The closing paragraph reads clearly\n"
          "  **Steps:**\n  1. Read it\n  **Expected:** reads as a peer briefing\n  **If not:** note it\n")
WITHOUT_CODEX = ["claude-code", "opencode", "mistral-vibe"]


@pytest.fixture()
def four2(repo, monkeypatch):
    """The T-5449 four-vendor panel, on a task with two judged criteria (AC1, AC2)."""
    rt.commit_registry(repo, _registry())
    rt.launchable(monkeypatch, FOUR_KINDS)
    monkeypatch.setattr(judge_cli, "_dispatchable_kinds", lambda r: set(FOUR_KINDS))
    monkeypatch.setattr(judge_cli, "_kind_vendors", lambda r: {k: k for k in FOUR_KINDS})
    _mk_task(repo, TASTE + TASTE2, extra_fm=HI)
    _produce(repo)
    return repo


def _reassigned(root, rid, ac, excluded):
    """Register a reassigned rung-5 run for criterion `ac` that leaves `excluded` off the panel."""
    return rt.register_run(rid, TID, acs=[ac], rung="rung-5-panel", required_vendors=3,
                           seats=[{"seat": s, "vendor": s} for s in WITHOUT_CODEX],
                           excluded_kinds=excluded, revision=vl._head_sha(root), root=root,
                           hand_seats=False)


def _codex_left_no_row(root, rid, ac):
    """A healthy rung-5 run on criterion `ac` whose codex seat was dispatched, started (signed)
    and exited without a ledger row — what the judge leaves behind when codex is unavailable."""
    rt.register_run(rid, TID, acs=[ac], rung="rung-5-panel", required_vendors=3,
                    seats=[{"seat": s, "vendor": s} for s in ("claude-code", "codex", "opencode")],
                    revision=vl._head_sha(root), root=root, hand_seats=False)
    did = f"judge-{rid}-codex-000000000001"
    rt.dispatch(root, did, TID, worker_kind="codex", run_id=rid, seat="codex")
    rt.finish(root, did, 1)
    assert not [r for r in vl._read(vl.VERDICTS, root) if r.get("dispatch_id") == did]


def test_control_a_kind_that_left_no_row_on_this_criterion_may_be_excluded(four2):
    _codex_left_no_row(four2, "run-a1", 1)
    run = _reassigned(four2, "run-ok", 1, ["codex"])
    assert run["excluded_kinds"] == ["codex"] and vl._verified_run(four2, "run-ok")[0]


def test_a_no_row_dispatch_from_a_run_on_another_criterion_does_not_justify(four2):
    # codex left no row — but in a run that judged AC2 only. It says nothing about AC1, so it
    # cannot be used to keep codex off an AC1 panel.
    _codex_left_no_row(four2, "run-a2", 2)
    with pytest.raises(ValueError, match="no signed record justifies"):
        _reassigned(four2, "run-other-ac", 1, ["codex"])
    assert _reassigned(four2, "run-same-ac", 2, ["codex"])["excluded_kinds"] == ["codex"]


def test_a_dispatch_that_never_started_does_not_justify(four2):
    rt.register_run("run-g", TID, acs=[1], rung="rung-5-panel", required_vendors=3,
                    seats=[{"seat": s, "vendor": s} for s in ("claude-code", "codex", "opencode")],
                    revision=vl._head_sha(four2), root=four2, hand_seats=False)
    rt.dispatch(four2, "judge-ghost-000000000001", TID, worker_kind="codex", run_id="run-g",
                seat="codex")                                        # registered, never started
    with pytest.raises(ValueError, match="no signed record justifies"):
        _reassigned(four2, "run-ghost", 1, ["codex"])


def test_a_kind_that_voted_on_this_criterion_cannot_be_excluded(four):
    # codex sat the earlier run and voted (green): nothing justifies leaving it off.
    res = _judge(four, dispatcher=KindWorker())
    assert res["outcomes"] == {1: "green"}, res
    assert any(r.get("dispatch_id", "").find("codex") >= 0 and r.get("ac") == 1
               for r in vl._read(vl.VERDICTS, four))
    with pytest.raises(ValueError, match="no signed record justifies"):
        _reassigned(four, "run-voted", 1, ["codex"])


def test_the_judge_cannot_be_handed_an_unbacked_exclusion(four):
    # The judge path itself: a caller-supplied exclude_kinds with no signed backing is refused at
    # registration, before any seat is dispatched.
    w = KindWorker()
    res = _judge(four, dispatcher=w, exclude_kinds={"codex"})
    assert "could not register the review run" in (res.get("error") or ""), res
    assert "no signed record justifies" in res["error"]
    assert w.calls == []
