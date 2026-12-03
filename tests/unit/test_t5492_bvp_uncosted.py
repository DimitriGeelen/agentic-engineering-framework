"""T-5492 (T-5489 GO, option A): ranked tasks with no cost, split by reason.

Ring20 (msg 904e9a20): 120 of 128 ranked tasks had no cost and the quadrant view
was nearly empty, with nothing saying why. One classifier
(lib/bvp_cost_health.uncosted_reason) now names the reason; `fw doctor` / the
audit count them, and `fw bvp` and the Watchtower BVP page list them as
UNMEASURED with no quadrant position. No score changes, and no task gets a cost
it did not measure (T-3068).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))
sys.path.insert(0, str(FW_ROOT / "lib"))
import bvp_cost_health as bch  # noqa: E402

TOKEN_NEW = "blast_radius=? (no-components-no-fabric-paths-UNMEASURED-not-zero); tier=2"
TOKEN_OLD = "blast_radius=? (no-components-UNMEASURED-not-zero); tier=2"
SCORES = {"D1": 4, "D2": 3, "D3": 3, "D4": 2}
WEIGHTS = {"D1": 9, "D2": 7, "D3": 5, "D4": 3}


def _proposal(ce, rationale=""):
    return {"cost_estimate_proposed": [{"ts": "2026-12-03T00:00:00Z", "cost_estimate": ce,
                                        "rationale": rationale}]}


# ─────────────────────────────── the classifier ───────────────────────────────


def test_never_scored_when_no_estimate_at_all():
    assert bch.uncosted_reason({}) == bch.REASON_NEVER_SCORED
    assert bch.uncosted_reason({"cost_estimate_proposed": []}) == bch.REASON_NEVER_SCORED


@pytest.mark.parametrize("token", [TOKEN_NEW, TOKEN_OLD])
def test_unmeasured_blast_radius_by_estimator_token(token):
    fm = _proposal({"blast_radius": None, "tier": 2, "effort": 4}, token)
    assert bch.uncosted_reason(fm) == bch.REASON_UNMEASURED


def test_other_when_blast_radius_null_without_the_token():
    fm = _proposal({"blast_radius": None, "tier": 2, "effort": 4}, "hand-written")
    assert bch.uncosted_reason(fm) == bch.REASON_OTHER


def test_other_for_partial_confirmed_estimate():
    assert bch.uncosted_reason({"cost_estimate": {"tier": 2}}) == bch.REASON_OTHER


def test_confirmed_only_ranking_does_not_read_the_proposal():
    fm = _proposal({"blast_radius": None, "tier": 2, "effort": 4}, TOKEN_NEW)
    assert bch.uncosted_reason(fm, include_proposed=False) == bch.REASON_OTHER


# ─────────────────────────────── doctor/audit grading ───────────────────────────────


def test_grade_silent_with_nothing_ranked():
    assert bch.grade_uncosted(0, {}) == []


def test_grade_ok_when_most_have_a_cost():
    (row,) = bch.grade_uncosted(10, {bch.REASON_NEVER_SCORED: 5})
    assert row[0] == "OK" and "5 of 10" in row[1] and "never-scored" in row[1]


def test_grade_warn_names_split_and_next_step_per_reason():
    (row,) = bch.grade_uncosted(128, {bch.REASON_NEVER_SCORED: 115, bch.REASON_UNMEASURED: 5})
    level, summary, _detail, fix = row
    assert level == "WARN"
    assert "120 of 128" in summary and "115 never-scored" in summary
    assert "5 blast-radius-unmeasured" in summary and "other" not in summary
    assert "estimate-cost sweep" in fix and "write_set" in fix


def test_grade_never_fails():
    for counts in ({}, {bch.REASON_OTHER: 9}, {bch.REASON_UNMEASURED: 1}):
        assert all(r[0] in ("OK", "WARN") for r in bch.grade_uncosted(9, counts))


# ─────────────────────────────── fixture project ───────────────────────────────


def _task(root, tid, *, cost_lines=()):
    lines = ["---", f"id: {tid}", f'name: "{tid} fixture"', "status: started-work",
             "workflow_type: build", "owner: agent", "horizon: now",
             "bvp_scores_proposed:", "  - ts: '2026-12-03T00:00:00Z'", "    scores:"]
    lines += [f"      {k}: {v}" for k, v in SCORES.items()]
    lines += list(cost_lines)
    lines += ["---", "body"]
    (root / ".tasks" / "active" / f"{tid}-fixture.md").write_text("\n".join(lines) + "\n")


def _cost(br, rationale):
    return ["cost_estimate_proposed:", "  - ts: '2026-12-03T00:00:00Z'", "    cost_estimate:",
            f"      blast_radius: {br}", "      tier: 2", "      effort: 4",
            f"    rationale: '{rationale}'"]


@pytest.fixture
def project(tmp_path):
    (tmp_path / ".tasks" / "active").mkdir(parents=True)
    (tmp_path / ".tasks" / "completed").mkdir()
    (tmp_path / ".context" / "arcs").mkdir(parents=True)
    (tmp_path / "policy").mkdir()
    (tmp_path / "policy" / "value-drivers.yaml").write_text(
        "weights:\n  D1: 9\n  D2: 7\n  D3: 5\n  D4: 3\n"
        "protected_drivers:\n"
        "  - {id: D1, name: Antifragility, weight: 9}\n"
        "  - {id: D2, name: Reliability, weight: 7}\n"
        "  - {id: D3, name: Usability, weight: 5}\n"
        "  - {id: D4, name: Portability, weight: 3}\n"
        "free_drivers: []\nauto_promote:\n  enabled: false\n")
    _task(tmp_path, "T-95001", cost_lines=_cost(2, "blast_radius=2 (components)"))
    _task(tmp_path, "T-95002", cost_lines=_cost("null", TOKEN_NEW))
    _task(tmp_path, "T-95003")
    _task(tmp_path, "T-95004", cost_lines=_cost("null", "hand-written"))
    return tmp_path


EXPECTED = {"T-95002": bch.REASON_UNMEASURED, "T-95003": bch.REASON_NEVER_SCORED,
            "T-95004": bch.REASON_OTHER}


def _env(project):
    env = os.environ.copy()
    env["PROJECT_ROOT"] = str(project)
    env["FRAMEWORK_ROOT"] = str(FW_ROOT)
    return env


def test_cli_lists_unmeasured_group_with_reason_and_no_position(project):
    r = subprocess.run([str(FW_ROOT / "bin" / "fw"), "bvp", "--include-proposed"],
                       capture_output=True, text=True, env=_env(project), timeout=60)
    assert r.returncode == 0, r.stderr
    out = r.stdout
    table, _, group = out.partition("\nUNMEASURED — ")
    assert "3 task(s) with no cost" in group
    for tid, reason in EXPECTED.items():
        # in the group under its reason, and positionless in the table
        section = group.split(f"  {reason} (")[1].split("\n  ")[0:]
        assert tid in "".join(section)
        row = next(line for line in table.splitlines() if line.startswith(tid))
        assert row.split()[3] == "-" and row.split()[4] == "-", row
    costed = next(line for line in table.splitlines() if line.startswith("T-95001"))
    assert costed.split()[3] == "2.2" and costed.split()[4] != "-"
    assert "T-95001" not in group


def test_cli_scores_unchanged(project):
    """BVP raw/norm per row equal compute_bvp on the same scores: nothing re-scored."""
    r = subprocess.run([str(FW_ROOT / "bin" / "fw"), "bvp", "--include-proposed"],
                       capture_output=True, text=True, env=_env(project), timeout=60)
    raw = sum(SCORES[k] * WEIGHTS[k] for k in SCORES)
    norm = raw / (5 * sum(WEIGHTS.values()))
    rows = [line.split() for line in r.stdout.splitlines() if line.startswith("T-9500")]
    assert len(rows) == 4
    for row in rows:
        assert int(row[1]) == raw and float(row[2]) == pytest.approx(norm, abs=0.005)


def test_doctor_check_counts_by_reason(project):
    r = subprocess.run([sys.executable, str(FW_ROOT / "lib" / "bvp_cost_health.py"),
                        "uncosted", str(project)],
                       capture_output=True, text=True, env=_env(project), timeout=60)
    assert r.returncode == 0, r.stderr
    level, summary, _d, _f = r.stdout.rstrip("\n").split("\t")
    assert level == "WARN"
    assert "3 of 4" in summary
    for reason in EXPECTED.values():
        assert f"1 {reason}" in summary


def test_doctor_check_silent_without_tasks(tmp_path):
    assert bch.check_uncosted(tmp_path) == []


# ─────────────────────────────── Watchtower points ───────────────────────────────


@pytest.fixture
def blueprint(project, monkeypatch):
    import web.blueprints.bvp as bp
    monkeypatch.setattr(bp, "PROJECT_ROOT", project)
    monkeypatch.setattr(bp, "POLICY_PATH", project / "policy/value-drivers.yaml")
    bp._TASK_INDEX_CACHE.clear()
    return bp


def test_watchtower_places_only_measured_costs(blueprint):
    unmeasured = []
    pts = {p["id"]: p for p in blueprint._collect_task_points(WEIGHTS, [], None, unmeasured)}
    assert set(pts) == {"T-95001"}
    assert pts["T-95001"]["cost"] == pytest.approx(0.6 * 2 + 0.3 * 2 + 0.1 * 4)
    assert all(p["cost_source"] != "default-medium" for p in pts.values())
    assert {u["id"]: u["reason"] for u in unmeasured} == EXPECTED
    norm = pts["T-95001"]["bvp_norm"]
    assert all(u["bvp_norm"] == norm for u in unmeasured)  # same scores, same value


def test_watchtower_template_lists_unmeasured():
    html = (FW_ROOT / "web" / "templates" / "bvp.html").read_text()
    assert 'id="bvp-unmeasured"' in html and "unmeasured_points" in html
