"""T-5549: the judge files a paid-backend proposal only when no internal kind can fill a seat.

2026-12-04: four OpenRouter proposals (T-3843, T-5517) were filed "no internal backend can be
dispatched" while every internal review kind was healthy. Two ways a temporary or evidence-bound
shortfall turned into a spend request:

1. The reassignment ladder (T-3986) excluded the kinds that said not-evaluated; the re-run had too
   few kinds left, so its empty seats went to a paid backend that would judge the same evidence.
2. A full TermLink worker queue (TERMLINK_MAX_WORKERS) is a wait, not a missing backend.

Also: a proposal filed for a criterion that has since closed is withdrawn, not left for approval.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.reviewer import judge_cli  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (T-4205: autouse)
from t3580_judge_cli_test import (  # noqa: E402,F401
    TASTE, TID, FakeWorker, _judge, _mk_task, _produce, repo)
from t3580_round3_test import HI  # noqa: E402
from t3582_harness_kinds_test import hrepo_hi  # noqa: E402,F401
from t3986_not_evaluated_test import _panel  # noqa: E402


def _proposals(root):
    p = root / ".context" / "costs" / "proposals.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _filed(root):
    return [p for p in _proposals(root) if p["event"] == "proposed"]


# ── 1. the reassignment ladder: excluded-for-not-evaluated kinds are not "unavailable" ─────────

class TestReassignedRunFilesNoPaidProposal:
    def test_reproduction_kinds_that_said_not_evaluated_do_not_become_a_paid_seat(
            self, hrepo_hi, monkeypatch):
        """The 2026-12-04 shape: two seats say not-evaluated, the re-run excluding them has one
        kind left — before T-5549 its two empty seats were proposed to openrouter."""
        res, _seen = _panel(hrepo_hi, {"codex": "not-evaluated", "opencode": "not-evaluated"},
                            monkeypatch, reassign=True)
        assert res["reassigned"], res
        assert _filed(hrepo_hi) == [], _filed(hrepo_hi)
        deferred = [d for d in res["dispatches"] if d.get("status") == judge_cli.SEAT_DEFERRED_EVALUATED]
        assert deferred, [d.get("status") for d in res["dispatches"]]
        # the ladder still ends with the operator, as T-3986 says
        assert res["why"][1].startswith("OPERATOR: no seat kind could evaluate"), res["why"]

    def test_control_a_kind_that_is_not_dispatchable_still_gets_a_paid_proposal(self, repo):
        """Genuinely unavailable (no internal worker kind can run the seat): unchanged."""
        _mk_task(repo, TASTE, extra_fm=HI)
        _produce(repo)
        res = _judge(repo, dispatcher=FakeWorker("green"), worker_kinds={"claude"})
        assert [p["backend"] for p in _filed(repo)] == ["openrouter", "openrouter"]
        assert len(res["proposals"]) == 2

    def test_paid_seats_counts_only_the_genuine_shortfall(self, repo, monkeypatch):
        plan = {"unfilled": [{"seat": "s2"}, {"seat": "s3"}]}
        monkeypatch.setattr(judge_cli, "_plan_seats",
                            lambda *a, **k: {"unfilled": [{"seat": "x"}]})
        n = judge_cli._paid_seats(repo, plan, 5, set(), {}, {"codex", "opencode"}, {"codex"},
                                  set(), "")
        assert n == 1
        assert judge_cli._paid_seats(repo, plan, 5, set(), {}, set(), set(), set(), "") == 2


# ── 2. a full worker queue: wait (bounded), then defer — never paid ───────────────────────────

class CapThenWorker(FakeWorker):
    """Refuses the first `full` dispatches with the worker-cap refusal, then behaves normally."""

    def __init__(self, full, *a, **k):
        super().__init__(*a, **k)
        self.full, self.refused = full, 0

    def __call__(self, **kw):
        if self.refused < self.full:
            self.refused += 1
            raise judge_cli.WorkerCapFull("5 of 5 concurrent TermLink workers already running")
        return super().__call__(**kw)


class TestWorkerCap:
    def test_full_queue_defers_the_seat_and_files_no_proposal(self, repo, monkeypatch):
        monkeypatch.setattr(judge_cli, "WORKER_CAP_WAIT", 0)
        _mk_task(repo, TASTE, extra_fm=HI)
        _produce(repo)
        w = CapThenWorker(99, "green")
        res = _judge(repo, dispatcher=w, worker_kinds={"claude"})
        assert _filed(repo) == [] and res["proposals"] == []
        d = res["dispatches"][0]
        assert d["status"] == judge_cli.SEAT_DEFERRED_CAP
        assert all(r["source"] == judge_cli.SEAT_DEFERRED_CAP for r in d["results"])
        assert res["outcomes"] == {1: judge_cli.UNKNOWN}          # pending, not decided
        assert judge_cli.SEAT_DEFERRED_CAP in res["deferred"]
        assert "no_seat_recorded" not in res

    def test_a_slot_that_frees_within_the_wait_is_used(self, repo, monkeypatch):
        clock = [0.0]
        monkeypatch.setattr(judge_cli, "_monotonic", lambda: clock[0])
        monkeypatch.setattr(judge_cli, "_sleep", lambda s: clock.__setitem__(0, clock[0] + s))
        _mk_task(repo, TASTE)
        _produce(repo)
        w = CapThenWorker(2, "green")
        res = _judge(repo, dispatcher=w)
        assert w.refused == 2 and res["outcomes"] == {1: "green"}
        assert 0 < clock[0] <= judge_cli.WORKER_CAP_WAIT

    def test_dispatch_real_maps_the_cap_refusal_to_worker_cap_full(self, repo, monkeypatch):
        class R:
            returncode, stdout = 1, ""
            stderr = ("\x1b[0;31mREFUSED\x1b[0m  dispatch 'x': 5 of 5 concurrent TermLink workers "
                      "already running for this project:\n    w1\n")
        monkeypatch.setattr(judge_cli.subprocess, "run", lambda *a, **k: R())
        try:
            judge_cli._dispatch_real(task_id=TID, brief="b", root=repo, name="x", vendor="claude")
        except judge_cli.WorkerCapFull as e:
            assert "\x1b" not in str(e) and "already running" in str(e)
        else:
            raise AssertionError("WorkerCapFull not raised")

    def test_control_other_dispatch_failures_stay_runtime_errors(self, repo, monkeypatch):
        class R:
            returncode, stdout, stderr = 1, "", "termlink not found"
        monkeypatch.setattr(judge_cli.subprocess, "run", lambda *a, **k: R())
        try:
            judge_cli._dispatch_real(task_id=TID, brief="b", root=repo, name="x", vendor="claude")
        except judge_cli.WorkerCapFull:
            raise AssertionError("a non-cap failure must not read as a full queue")
        except RuntimeError as e:
            assert "dispatch failed" in str(e)


# ── 3. proposals whose criterion has closed are withdrawn ─────────────────────────────────────

class TestWithdrawSettled:
    def _file(self, repo):
        _mk_task(repo, TASTE, extra_fm=HI)
        _produce(repo)
        _judge(repo, dispatcher=FakeWorker("green"), worker_kinds={"claude"})
        assert len(_filed(repo)) == 2

    def _tick(self, repo):
        f = next((repo / ".tasks" / "active").glob(f"{TID}-*.md"))
        f.write_text(f.read_text().replace("- [ ] [REVIEW] The summary", "- [x] [REVIEW] The summary"))

    def test_open_criterion_keeps_its_proposals(self, repo):
        self._file(repo)
        assert judge_cli.withdraw_settled_proposals(repo) == []

    def test_ticked_criterion_withdraws_them_and_they_leave_the_queue(self, repo):
        self._file(repo)
        self._tick(repo)
        out = judge_cli.withdraw_settled_proposals(repo)
        assert len(out) == 2 and all(w["acs"] == [1] for w in out)
        with judge_cli._Env(repo) as rc:
            assert {p["status"] for p in rc.proposals().values()} == {"withdrawn"}
            try:
                rc.approve(pid=out[0]["id"], i_am_human=True, reason="t")
            except rc.CostError as e:
                assert "withdrawn" in str(e)
            else:
                raise AssertionError("a withdrawn proposal must not be approvable")
        assert judge_cli.withdraw_settled_proposals(repo) == []          # idempotent

    def test_completed_task_withdraws_them(self, repo):
        self._file(repo)
        a = next((repo / ".tasks" / "active").glob(f"{TID}-*.md"))
        (repo / ".tasks" / "completed").mkdir()
        a.rename(repo / ".tasks" / "completed" / a.name)
        assert len(judge_cli.withdraw_settled_proposals(repo)) == 2

    def test_control_approved_proposals_are_never_withdrawn(self, repo):
        self._file(repo)
        with judge_cli._Env(repo) as rc:
            for p in list(rc.proposals().values()):
                rc.approve(pid=p["id"], i_am_human=True, reason="t")
        self._tick(repo)
        assert judge_cli.withdraw_settled_proposals(repo) == []
