"""T-5485 — an act-outcome-observable criterion is not seated on a kind that cannot run commands.

T-5482 lets such a criterion go green only on read-only COMMAND evidence. antigravity's pinned
launch (agy headless --mode plan) cannot run commands (T-5442), so on T-4706 it could only return
not-evaluated, and every fresh run seated it again. The judge now leaves verdict_ledger.NO_SHELL_KINDS
off an outcome run (as T-4944/T-4978/T-5209 leave vision-blind kinds off an image run), and the
ledger accepts that exclusion only for an outcome run and only for such a kind.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
ROOT = _HERE.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(_HERE))

from lib import review_seat_health as rsh  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from t3580_judge_cli_test import TASTE, TID, _mk_task, _produce, repo  # noqa: E402,F401

# Registry order puts antigravity ahead of opencode, as the committed registry does (T-5301).
KINDS = ["claude", "codex", "antigravity", "opencode", "mystery"]
VENDORS = {"claude": "anthropic", "codex": "openai", "antigravity": "google", "opencode": "zai",
           "mystery": "acme"}
VISION = {"claude": True, "codex": True, "antigravity": True, "opencode": False}

OUTCOME_TEXT = ("Install the regenerated crontab so the keep-alive job runs on the live system")
OUTCOME = ("- [ ] [REVIEW] " + OUTCOME_TEXT + "\n"
           "  **Steps:**\n  1. Look at it\n  **Expected:** the job is listed\n  **If not:** say so\n")


def _crit(text: str, cls: str = "unclassified", **flags) -> dict:
    return {"index": 1, "ac_index": 1, "text": text, "body": text, "class": cls,
            "render": False, "page": False, **flags}


def _run(monkeypatch, tmp_path, crit, *, kinds=KINDS, rung=5):
    monkeypatch.setattr(judge_cli, "_backends",
                        lambda root: ([{"id": k, "kind": k} for k in kinds], []))
    monkeypatch.setattr(vl, "kind_vision", lambda root, revision="": dict(VISION))
    monkeypatch.setattr(vl, "_head_sha", lambda root: "0" * 40)
    monkeypatch.setattr(vl, "task_required_strength", lambda *a, **k: (rung, "test"))
    monkeypatch.setattr(judge_cli.review_policy, "ceiling_decision",
                        lambda *a, **k: {"granted": rung, "note": "", "spent": 0, "ceiling": 0})
    monkeypatch.setattr(judge_cli, "_partition", lambda *a, **k: ([crit], []))
    monkeypatch.setattr(judge_cli, "_load_task",
                        lambda *a, **k: {"text": "", "path": tmp_path / "t.md", "frontmatter": {}})
    monkeypatch.setattr(judge_cli, "_impact", lambda *a, **k: {"inputs": {}})
    monkeypatch.setattr(judge_cli, "_gather_evidence",
                        lambda *a, **k: {"needed": False, "shots": [], "error": "", "pages": [],
                                         "partial": [], "captures": []})
    monkeypatch.setattr(judge_cli, "_oversized_evidence", lambda *a, **k: [])
    seen = {}
    real_plan = judge_cli._plan_seats

    def plan(*a, **k):
        seen["plan"] = real_plan(*a, **k)
        return seen["plan"]
    monkeypatch.setattr(judge_cli, "_plan_seats", plan)
    res = judge_cli.judge("T-9", tmp_path, dry_run=True, worker_kinds=set(kinds),
                          kind_vendors={k: VENDORS[k] for k in kinds}, model_preflight=None)
    return res, seen["plan"]


# ── the one decision point ───────────────────────────────────────────────────

def test_no_shell_kinds_is_the_one_source_and_antigravity_is_in_it():
    assert "antigravity" in vl.NO_SHELL_KINDS
    assert set(vl.NO_SHELL_KINDS) <= set(vl.HARNESS_KINDS)
    src = (ROOT / "lib" / "reviewer" / "judge_cli.py").read_text()
    assert 'kind == "antigravity"' not in src      # the brief keys on the constant
    brief = judge_cli._build_brief("T-9", [_crit("x")], kind="antigravity")
    assert judge_cli.ANTIGRAVITY_READ_ONLY_LINES[0] in brief
    assert judge_cli.ANTIGRAVITY_READ_ONLY_LINES[0] not in judge_cli._build_brief(
        "T-9", [_crit("x")], kind="codex")


# ── seat planning ────────────────────────────────────────────────────────────

def test_outcome_criterion_seats_the_next_vendor_instead(monkeypatch, tmp_path):
    res, plan = _run(monkeypatch, tmp_path, _crit(OUTCOME_TEXT, judge_cli.OUTCOME_CLASS))
    seated = [s["kind"] for s in plan["seats"]]
    assert seated == ["claude", "codex", "opencode"]
    assert res["no_shell_kinds"] == ["antigravity"]
    assert res["degraded"] == ""
    assert sorted(res["dispatch_vendors"]) == ["anthropic", "openai", "zai"]


@pytest.mark.parametrize("cls", ["unclassified", "deterministic", "render-surface"])
def test_other_criteria_keep_the_no_shell_kind(monkeypatch, tmp_path, cls):
    res, plan = _run(monkeypatch, tmp_path, _crit("the tone suits consumers", cls))
    assert [s["kind"] for s in plan["seats"]] == ["claude", "codex", "antigravity"]
    assert "no_shell_kinds" not in res


def test_vision_exclusion_still_works(monkeypatch, tmp_path):
    res, plan = _run(monkeypatch, tmp_path, _crit("see docs/screens/x.png", image=True),
                     kinds=["claude", "opencode", "codex", "antigravity", "mystery"])
    assert [s["kind"] for s in plan["seats"]] == ["claude", "codex", "antigravity"]
    assert set(res["blind_kinds"]) == {"opencode", "mystery"}
    assert "no_shell_kinds" not in res


def test_no_vendor_left_is_degraded_and_open(monkeypatch, tmp_path):
    res, plan = _run(monkeypatch, tmp_path, _crit(OUTCOME_TEXT, judge_cli.OUTCOME_CLASS),
                     kinds=["claude", "codex", "antigravity"])
    assert [s["kind"] for s in plan["dispatch"]] == ["claude", "codex"]
    assert len(plan["unfilled"]) == 1
    assert res["degraded"] == judge_cli.DEGRADED_SINGLE_VENDOR
    # An outcome criterion never closes green-degraded (T-5482), so it stays open.
    assert judge_cli.OUTCOME_CLASS in vl.NEVER_DEGRADED_CLASSES


# ── the ledger accepts the exclusion only for class + capability ─────────────

def test_ledger_accepts_no_shell_exclusion_on_an_outcome_run(repo):
    _mk_task(repo, OUTCOME)
    _produce(repo)
    data = judge_cli._load_task(TID, repo)
    assert data is not None
    judged, _op = judge_cli._partition(data, repo, TID)
    assert [c["class"] for c in judged] == [judge_cli.OUTCOME_CLASS]
    assert rsh.exclusion_fault(repo, TID, [1], "antigravity", vl._head_sha(repo)) == ""


def test_ledger_refuses_excluding_a_shell_kind_on_an_outcome_run(repo):
    _mk_task(repo, OUTCOME)
    _produce(repo)
    why = rsh.exclusion_fault(repo, TID, [1], "codex", vl._head_sha(repo))
    assert "no signed record justifies" in why


def test_ledger_refuses_no_shell_exclusion_on_any_other_criterion(repo):
    _mk_task(repo, TASTE)
    _produce(repo)
    why = rsh.exclusion_fault(repo, TID, [1], "antigravity", vl._head_sha(repo))
    assert "no signed record justifies" in why
    assert "act-outcome-observable" in why
