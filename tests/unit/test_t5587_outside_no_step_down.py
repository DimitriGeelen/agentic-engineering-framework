"""T-5587 (R-21): a review of outside work is never stepped down a rung by the weekly spend ceiling.

Fixtures only. Each outside-work case sets up a committed, bound spend that DOES step an internal
task's rung-5 review down to rung 3 (the negative control proves it), then shows the outside task
is held at rung 5 — at registration, in the judge's plan, and at record/apply re-verification.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import review_policy as rp  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from t3580_judge_cli_test import TID, _all_kinds, _judge, repo  # noqa: E402,F401
from t3580_round7_test import CEIL, R3, _git, hi  # noqa: E402,F401
from t3580_round3_test import _record  # noqa: E402

R5 = "rung-5-panel"


def _task(root):
    return next((root / ".tasks" / "active").glob(f"{TID}-*.md"))


def _set_fm(root, line, commit=True):
    f = _task(root)
    f.write_text(f.read_text().replace("\n---", f"\n{line}\n---", 1))
    if commit:
        _git(root, "commit", "-q", "-am", f"{TID}: frontmatter {line.split(':')[0]}")


def _over_ceiling(root, monkeypatch):
    monkeypatch.setenv(CEIL, "100")
    rt.bound_spend(root, 32)                      # 96 of 100: genuinely bound, started seats


def _register(root, run_id="run-o", rung=R3):
    return rt.register_run(run_id, TID, acs=[1], rung=rung, seats=[{"seat": "claude", "vendor": "c"}],
                           rung_due=5, reason="blast_radius=9", root=root)


class TestPolicyUnit:
    @pytest.mark.parametrize("fm,expect", [
        ({"id": "T-1", "name": "n", "tags": ["outside-contributor"]}, True),
        ({"id": "T-1", "name": "n", "tags": "outside-contributor"}, True),
        ({"id": "T-1", "name": "n", "prs": [42]}, True),
        ({"id": "T-1", "name": "n", "tags": ["bug"]}, False),
        ({"id": "T-1", "name": "n"}, False),
        ({"id": "T-1", "name": "n", "tags": {"x": 1}}, None),
        ({"id": "T-1"}, None),
        (None, None),
        ("text", None),
    ])
    def test_outside_status(self, fm, expect):
        assert rp.outside_status(fm)[0] is expect

    def test_hold_keeps_the_due_rung_and_names_r21(self):
        dec = {"due": 5, "granted": 3, "note": "x", "why": "x"}
        held = rp.hold_for_outside(dec, "T-1 is outside work: tagged outside-contributor")
        assert held["granted"] == 5 and "R-21" in held["why"] and not rp.is_step_down(held)
        assert rp.hold_for_outside(dec, "") is dec            # internal: unchanged


class TestRegistration:
    def test_control_internal_task_still_steps_down(self, hi, monkeypatch):
        _over_ceiling(hi, monkeypatch)
        run = _register(hi)
        assert (run["ceiling_decision"]["due"], run["ceiling_decision"]["granted"]) == (5, 3)

    @pytest.mark.parametrize("line", ["tags: [outside-contributor]", "prs: [17]"])
    def test_outside_task_is_never_stepped_down(self, hi, monkeypatch, line):
        _set_fm(hi, line)
        _over_ceiling(hi, monkeypatch)
        with pytest.raises(ValueError, match="R-21"):
            _register(hi)

    def test_dropping_the_tag_later_does_not_reopen_the_step_down(self, hi, monkeypatch):
        _set_fm(hi, "tags: [outside-contributor]")
        f = _task(hi)
        f.write_text(f.read_text().replace("tags: [outside-contributor]\n", "", 1))
        _git(hi, "commit", "-q", "-am", f"{TID}: drop the tag")
        _over_ceiling(hi, monkeypatch)
        with pytest.raises(ValueError, match="committed history"):
            _register(hi)

    def test_unclassifiable_frontmatter_fails_closed(self, hi, monkeypatch):
        _set_fm(hi, "tags: {bad: [", commit=False)        # invalid YAML in the working copy
        _over_ceiling(hi, monkeypatch)
        with pytest.raises(ValueError, match="undecidable"):
            _register(hi)

    def test_unreadable_history_fails_closed(self, hi, monkeypatch):
        _over_ceiling(hi, monkeypatch)

        def boom(root, task_id):
            raise vl.HistoryUnreadable("git log failed")
        monkeypatch.setattr(vl, "_task_history_fms", boom)
        assert "cannot be established" in vl.outside_work_reason(hi, TID, _task(hi).read_text())


class TestReverification:
    def test_step_down_recorded_before_the_task_was_marked_outside_no_longer_counts(self, hi, monkeypatch):
        _over_ceiling(hi, monkeypatch)
        _register(hi)                                       # internal at registration: rung 3
        _set_fm(hi, "tags: [outside-contributor]")
        rt.dispatch(hi, "rv-1", TID, run_id="run-o", seat="claude")
        with pytest.raises(vl.VerdictRefused, match="R-21"):
            _record(hi, "rv-1", rung=R3, run_id="run-o")

    def test_verify_refuses_any_step_down_when_outside(self, hi, monkeypatch):
        _over_ceiling(hi, monkeypatch)
        run = _register(hi)
        dec = run["ceiling_decision"]
        assert rp.verify_ceiling_decision(hi, dec, run["ts"]) == ""          # control
        assert "R-21" in rp.verify_ceiling_decision(hi, dec, run["ts"], outside_why="tagged")


class TestJudgePlan:
    def test_judge_plans_full_rung_for_outside_work(self, hi, monkeypatch):
        _all_kinds(monkeypatch, hi)
        _set_fm(hi, "tags: [outside-contributor]")
        _over_ceiling(hi, monkeypatch)
        res = _judge(hi, dry_run=True)
        assert (res["rung_due"], res["rung"]) == (5, 5), res

    def test_control_judge_steps_internal_work_down(self, hi, monkeypatch):
        _all_kinds(monkeypatch, hi)
        _over_ceiling(hi, monkeypatch)
        res = _judge(hi, dry_run=True)
        assert (res["rung_due"], res["rung"]) == (5, 3), res
