"""T-5557: judged BVP estimator (lib/bvp_judged.py) — stub model, fixture project.

Covers the Agent ACs:
  - the rubric bundle covers every active driver in the live policy, and its hash is the
    rubric_sha recorded with the estimate
  - prompt assembly carries the rubric, the driver ids and the task text (and not the
    heuristic's scores)
  - parsing accepts the contract and refuses every malformed shape — a failed estimate,
    never a guessed score
  - only bvp_scores_proposed is written; bvp_scores is untouched
  - an operator-adjusted task is skipped and reported
  - dry run writes nothing
  - plain `fw bvp` ranking output is unchanged by a judged proposal
  - a model call is never made for a paid backend
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))

import bvp_judged as bj  # noqa: E402

IDS = ["D1", "D2", "D3", "D4", "F-RECALL"]

POLICY = """\
protected_drivers:
  - {id: D1, name: Antifragility, weight: 9}
  - {id: D2, name: Reliability, weight: 7}
  - {id: D3, name: Usability, weight: 5}
  - {id: D4, name: Portability, weight: 3}
free_drivers:
  - {id: F-RECALL, name: Recall Leverage, weight: 6}
auto_promote:
  enabled: false
"""


def _good(scores=None):
    scores = scores or {"D1": 4, "D2": 3, "D3": 0, "D4": 0, "F-RECALL": 1}
    return json.dumps({"scores": {d: {"score": s, "reason": f"reason for {d}"}
                                  for d, s in scores.items()}})


def _task(tmp: Path, tid: str, extra_fm: str = "", body_extra: str = "") -> Path:
    d = tmp / ".tasks" / "active"
    d.mkdir(parents=True, exist_ok=True)
    (tmp / ".tasks" / "completed").mkdir(exist_ok=True)
    p = d / f"{tid}-fixture.md"
    p.write_text(
        "---\n"
        f"id: {tid}\n"
        f"name: \"Gate the drift class in {tid}\"\n"
        "description: >\n  Adds an audit FAIL for registry drift.\n"
        "status: started-work\nworkflow_type: build\nowner: agent\nhorizon: now\n"
        "bvp_scores_proposed:\n"
        "  - ts: '2026-12-01T00:00:00Z'\n"
        "    estimator: bvp-estimator-v1-heuristic\n"
        "    scores: {D1: 2, D2: 2, D3: 0, D4: 0, F-RECALL: 0}\n"
        "    rationale: HEURISTIC-RATIONALE-MARKER\n"
        "    rubric_sha: aaaaaaaaaaaa\n"
        f"{extra_fm}"
        "---\n\n"
        f"# {tid}\n\n## Context\n\n**Background / trigger:** CONTEXT-MARKER drift went unseen 3 days.\n"
        "Host 10.1.2.3 and box.lan were involved.\n\n"
        "## Acceptance Criteria\n\n### Agent\n- [ ] AC-MARKER audit FAILs on drift\n\n"
        "## Verification\n\nVERIFICATION-MARKER\n"
        f"{body_extra}",
        encoding="utf-8")
    return p


@pytest.fixture()
def proj(tmp_path, monkeypatch):
    (tmp_path / "policy").mkdir()
    (tmp_path / "policy" / "value-drivers.yaml").write_text(POLICY, encoding="utf-8")
    (tmp_path / ".context" / "arcs").mkdir(parents=True)
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("FRAMEWORK_ROOT", str(ROOT))
    return tmp_path


def _fm(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8").split("---\n")[1])


# ── rubric ───────────────────────────────────────────────────────────────────

def test_rubric_covers_every_live_driver():
    live = bj.active_drivers(ROOT / "policy" / "value-drivers.yaml")
    assert live, "live policy has drivers"
    assert bj.uncovered_drivers(live, bj.rubric_text(ROOT)) == []


def test_uncovered_driver_is_refused_by_name():
    assert bj.uncovered_drivers([{"id": "F-NEW", "name": "x", "weight": 1}], "## D1 — A\n") == ["F-NEW"]


def test_rubric_sha_tracks_content(tmp_path, monkeypatch):
    for rel in bj.RUBRIC_RELPATHS:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("v1", encoding="utf-8")
    a = bj.rubric_sha(tmp_path)
    (tmp_path / bj.RUBRIC_RELPATHS[1]).write_text("v2", encoding="utf-8")
    assert bj.rubric_sha(tmp_path) != a and len(a) == 12


# ── prompt ───────────────────────────────────────────────────────────────────

def test_prompt_carries_rubric_drivers_and_task_text(proj):
    p = _task(proj, "T-90001")
    prompt = bj.build_prompt(bj.active_drivers(), bj.rubric_text(), bj.task_inputs(p.read_text()))
    assert "BVP task scoring — judged value estimate" in prompt          # keystone
    assert "## F-RECALL — Recall Leverage" in prompt                     # companion
    for d in IDS:
        assert f"- {d} — " in prompt
    for marker in ("CONTEXT-MARKER", "AC-MARKER", "Adds an audit FAIL for registry drift",
                   "Gate the drift class in T-90001"):
        assert marker in prompt
    # never anchored to the heuristic, never the verification block
    assert "HEURISTIC-RATIONALE-MARKER" not in prompt
    assert "VERIFICATION-MARKER" not in prompt
    # host detail redacted, so the isolated runner does not refuse it
    assert "10.1.2.3" not in prompt and "box.lan" not in prompt
    iso = bj._lib_import("review_isolation")
    task_part = prompt.split("TASK TO SCORE")[1]
    assert not [x for x in iso.find_leaks(task_part) if "ssh" not in x]


# ── parsing ──────────────────────────────────────────────────────────────────

def test_parse_accepts_contract_and_single_fence():
    out = bj.parse_output(_good(), IDS)
    assert out["D1"] == {"score": 4, "reason": "reason for D1"}
    assert bj.parse_output("```json\n" + _good() + "\n```", IDS)["D2"]["score"] == 3


@pytest.mark.parametrize("raw", [
    "",
    "I think D1 is about a 4.",
    "Here you go: " + _good(),                                    # prose around it
    json.dumps({"D1": 4}),                                        # no scores wrapper
    json.dumps({"scores": {}, "note": "x"}),                      # extra top-level key
    _good({"D1": 4, "D2": 3, "D3": 0, "D4": 0}),                  # missing driver
    _good({"D1": 4, "D2": 3, "D3": 0, "D4": 0, "F-RECALL": 1, "F9": 2}),  # unknown driver
    _good({"D1": 6, "D2": 3, "D3": 0, "D4": 0, "F-RECALL": 1}),   # out of range
    _good({"D1": -1, "D2": 3, "D3": 0, "D4": 0, "F-RECALL": 1}),
    _good({"D1": 3.5, "D2": 3, "D3": 0, "D4": 0, "F-RECALL": 1}),  # fraction
    _good({"D1": "4", "D2": 3, "D3": 0, "D4": 0, "F-RECALL": 1}),  # string
    _good({"D1": True, "D2": 3, "D3": 0, "D4": 0, "F-RECALL": 1}),  # bool
    json.dumps({"scores": {d: {"score": 1, "reason": ""} for d in IDS}}),            # empty reason
    json.dumps({"scores": {d: {"score": 1, "reason": "a\nb"} for d in IDS}}),        # two lines
    json.dumps({"scores": {d: 1 for d in IDS}}),                                       # bare ints
])
def test_parse_refuses_malformed(raw):
    with pytest.raises(bj.MalformedOutput):
        bj.parse_output(raw, IDS)


# ── estimate: write path ─────────────────────────────────────────────────────

def test_writes_only_a_proposal_with_own_estimator_id(proj):
    p = _task(proj, "T-90002")
    before = p.read_text()
    r = bj.estimate("T-90002", model_fn=lambda prompt: _good())
    assert r["status"] == "wrote", r
    fm = _fm(p)
    assert "bvp_scores" not in fm
    entries = fm["bvp_scores_proposed"]
    assert len(entries) == 2 and entries[0]["estimator"] == "bvp-estimator-v1-heuristic"
    new = entries[-1]
    assert new["estimator"] == bj.ESTIMATOR_ID != "bvp-estimator-v1-heuristic"
    assert new["scores"] == {"D1": 4, "D2": 3, "D3": 0, "D4": 0, "F-RECALL": 1}
    assert new["rubric_sha"] == bj.rubric_sha() and "reason for D1" in new["rationale"]
    # body untouched
    assert before.split("\n---\n", 1)[1] == p.read_text().split("\n---\n", 1)[1]
    # T-5555 telemetry row for the written proposal
    rows = [json.loads(x) for x in (proj / ".context" / "bvp" / "telemetry.jsonl").read_text().splitlines()]
    assert any(x.get("kind") == "estimate" and x.get("estimator") == bj.ESTIMATOR_ID
               and x.get("task") == "T-90002" for x in rows)


def test_dry_run_writes_nothing(proj):
    p = _task(proj, "T-90003")
    before = p.read_text()
    r = bj.estimate("T-90003", dry_run=True, model_fn=lambda prompt: _good())
    assert r["status"] == "dry-run" and r["scores"]["D1"] == 4
    assert p.read_text() == before
    assert not (proj / ".context" / "bvp" / "telemetry.jsonl").exists()


def test_malformed_output_is_a_failed_estimate_and_writes_nothing(proj):
    p = _task(proj, "T-90004")
    before = p.read_text()
    r = bj.estimate("T-90004", model_fn=lambda prompt: "D1: 4, D2: 3")
    assert r["status"] == "failed" and "scores" not in r
    assert p.read_text() == before


def test_operator_adjusted_task_is_skipped(proj):
    p = _task(proj, "T-90005", extra_fm=(
        "bvp_scores: {D1: 1, D2: 1, D3: 1, D4: 1, F-RECALL: 1}\nconfirmed_via: human\n"))
    before = p.read_text()
    called = []
    r = bj.estimate("T-90005", model_fn=lambda prompt: called.append(1) or _good())
    assert r["status"] == "skipped-operator-adjusted" and "human" in r["reason"]
    assert called == [] and p.read_text() == before


def test_agent_confirmed_unstamped_task_is_not_skipped(proj):
    _task(proj, "T-90006", extra_fm="bvp_scores: {D1: 1, D2: 1, D3: 1, D4: 1, F-RECALL: 1}\n"
                                    "confirmed_via: agent\n")
    r = bj.estimate("T-90006", dry_run=True, model_fn=lambda prompt: _good())
    assert r["status"] == "dry-run"


def test_paid_backend_refused_before_any_call(proj):
    _task(proj, "T-90007")
    with pytest.raises(bj.JudgedError):
        bj.get_backend("openrouter")
    r = bj.estimate("T-90007", dry_run=True, backend="openrouter", log_costs=False)
    assert r["status"] == "failed" and "internal" in r["error"]


# ── plain `fw bvp` ranking unchanged ─────────────────────────────────────────

def test_plain_rank_output_unchanged_by_judged_proposal(proj):
    _task(proj, "T-90008", extra_fm="bvp_scores: {D1: 3, D2: 2, D3: 1, D4: 0, F-RECALL: 0}\n"
                                    "cost_estimate: {blast_radius: 2, tier: 1, effort: 2}\n")
    _task(proj, "T-90009")
    env = {**os.environ, "PROJECT_ROOT": str(proj)}

    def rank():
        return subprocess.run([str(ROOT / "bin" / "fw"), "bvp"], capture_output=True, text=True,
                              env=env, timeout=60).stdout
    before = rank()
    assert "T-90008" in before
    for tid in ("T-90008", "T-90009"):
        assert bj.estimate(tid, model_fn=lambda prompt: _good({"D1": 5, "D2": 5, "D3": 5,
                                                               "D4": 5, "F-RECALL": 5}))["status"] == "wrote"
    assert rank() == before
