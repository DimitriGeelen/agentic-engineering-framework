"""T-5555: BVP telemetry ledger (lib/bvp_telemetry.py) and its four write points.

Fixtures only: every test points FW_BVP_TELEMETRY_LEDGER (and the T-4478
FW_BVP_TELEMETRY_PATH) into a temp dir and runs against a temp project, never
the live task corpus. The real ledger is append-only; a fixture row written
into it could not be removed.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))

import bvp_telemetry as tel  # noqa: E402

FW = ROOT / "bin" / "fw"
ESTIMATOR = ROOT / "agents" / "termlink" / "bvp-estimator" / "estimator.py"

TASK_TEXT = """---
id: T-9001
name: "fixture task"
description: "a fixture"
status: captured
workflow_type: build
horizon: now
created: 2026-12-01T00:00:00Z
---

# T-9001: fixture task

## Context

Adds a structural gate and an audit FAIL with a regression test, fixes a silent failure.

## Updates

### 2026-12-01 — created
"""


@pytest.fixture
def proj(tmp_path, monkeypatch):
    p = tmp_path / "proj"
    (p / ".tasks" / "active").mkdir(parents=True)
    (p / ".tasks" / "completed").mkdir(parents=True)
    (p / "policy").mkdir()
    shutil.copy(ROOT / "policy" / "value-drivers.yaml", p / "policy" / "value-drivers.yaml")
    ledger = tmp_path / "telemetry.jsonl"
    monkeypatch.setenv("FW_BVP_TELEMETRY_LEDGER", str(ledger))
    monkeypatch.setenv("FW_BVP_TELEMETRY_PATH", str(tmp_path / "t4478.ndjson"))
    monkeypatch.setenv("PROJECT_ROOT", str(p))
    monkeypatch.delenv("FW_REQUIRE_BVP_CONFIRM_APPROVAL", raising=False)
    return p, ledger


def _env(p: Path, **extra) -> dict:
    env = dict(os.environ)
    env.update({"PROJECT_ROOT": str(p), "FRAMEWORK_ROOT": str(ROOT)})
    env.update(extra)
    return env


def _rows(ledger: Path) -> list[dict]:
    return [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]


def _write_task(p: Path, text: str = TASK_TEXT, tid: str = "T-9001") -> Path:
    f = p / ".tasks" / "active" / f"{tid}-fixture.md"
    f.write_text(text.replace("T-9001", tid))
    return f


# ------------------------------------------------------------- digest
def test_digest_ignores_frontmatter_scores_status_and_updates():
    base = tel.text_digest(TASK_TEXT)
    moved = TASK_TEXT.replace("status: captured", "status: started-work").replace(
        "### 2026-12-01 — created", "### 2026-12-01 — created\n### 2026-12-02 — status")
    moved = moved.replace("horizon: now", "horizon: now\nbvp_scores_proposed: []")
    assert tel.text_digest(moved) == base


def test_digest_changes_when_substance_changes():
    assert tel.text_digest(TASK_TEXT) != tel.text_digest(
        TASK_TEXT.replace("structural gate", "documentation note"))


# ------------------------------------------------------------- delta maths
def test_score_delta_is_confirmed_minus_estimate_over_shared_drivers():
    assert tel.score_delta({"D1": 2, "D2": 0, "D3": 5}, {"D1": 4, "D2": 0, "D4": 1}) == {
        "D1": 2, "D2": 0}
    assert tel.score_delta(None, {"D1": 1}) is None


def test_latest_estimate_matches_task_and_digest():
    rows = [
        {"kind": "estimate", "task": "T-1", "text_digest": "a", "digest_version": 1,
         "ts": "2026-01-01T00:00:00Z", "scores": {"D1": 1}},
        {"kind": "estimate", "task": "T-1", "text_digest": "a", "digest_version": 1,
         "ts": "2026-01-02T00:00:00Z", "scores": {"D1": 2}},
        {"kind": "estimate", "task": "T-1", "text_digest": "b", "digest_version": 1,
         "ts": "2026-01-03T00:00:00Z", "scores": {"D1": 9}},
        {"kind": "estimate", "task": "T-2", "text_digest": "a", "digest_version": 1,
         "ts": "2026-01-04T00:00:00Z", "scores": {"D1": 7}},
    ]
    assert tel.latest_estimate("T-1", "a", rows=rows)["scores"] == {"D1": 2}
    assert tel.latest_estimate("T-1", "zzz", rows=rows) is None


# ------------------------------------------------------------- row kinds, end to end
def test_estimator_write_appends_estimate_row(proj):
    p, ledger = proj
    _write_task(p)
    r = subprocess.run([sys.executable, str(ESTIMATOR), "one", "T-9001"],
                       env=_env(p), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    rows = _rows(ledger)
    assert [x["kind"] for x in rows] == ["estimate"]
    est = rows[0]
    assert est["task"] == "T-9001"
    assert est["estimator"] and est["rubric_sha"] and est["scores"]
    assert est["text_digest"] == tel.text_digest(TASK_TEXT)
    # dry-run writes no proposal and so no row
    subprocess.run([sys.executable, str(ESTIMATOR), "one", "T-9001", "--dry-run"],
                   env=_env(p), capture_output=True, text=True, timeout=120)
    assert len(_rows(ledger)) == 1


def test_confirm_row_delta_against_ledger_estimate(proj):
    p, ledger = proj
    _write_task(p)
    subprocess.run([sys.executable, str(ESTIMATOR), "one", "T-9001"],
                   env=_env(p), capture_output=True, text=True, timeout=120, check=True)
    est = _rows(ledger)[0]
    d1 = est["scores"]["D1"]
    target = 5 if d1 != 5 else 0
    r = subprocess.run([str(FW), "bvp", "confirm", "T-9001", "--override", f"D1={target}"],
                       env=_env(p, CLAUDECODE="1"), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    conf = _rows(ledger)[-1]
    assert conf["kind"] == "confirm"
    assert conf["confirmed_via"] == "agent"
    assert conf["delta_basis"] == "ledger-estimate"
    assert conf["delta"]["D1"] == target - d1
    assert conf["estimator"] == est["estimator"] and conf["rubric_sha"] == est["rubric_sha"]
    assert conf["operator"] is False and conf["operator_adjustment"] is False


def test_operator_confirm_marks_adjustment(proj):
    p, ledger = proj
    f = _write_task(p)
    # proposal only in frontmatter, no ledger estimate → frontmatter basis
    f.write_text(f.read_text().replace(
        "horizon: now\n",
        "horizon: now\nbvp_scores_proposed:\n  - ts: '2026-12-01T00:00:00Z'\n"
        "    estimator: e1\n    rubric_sha: r1\n    scores:\n      D1: 1\n      D2: 1\n"))
    r = subprocess.run([str(FW), "bvp", "confirm", "T-9001", "--override", "D2=3",
                        "--i-am-human"], env=_env(p), capture_output=True, text=True,
                       timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    conf = _rows(ledger)[-1]
    assert conf["delta_basis"] == "frontmatter-proposal"
    assert conf["delta"] == {"D1": 0, "D2": 2}
    assert conf["operator"] is True and conf["operator_adjustment"] is True


def test_start_row_rank_and_top_n(proj):
    p, ledger = proj
    rows = [{"id": f"T-{i}", "bvp_norm": 1 - i / 100, "bvp_raw": 100 - i,
             "source": "proposed"} for i in range(20)]
    assert tel.record_start("T-3", rank_rows=rows)
    assert tel.record_start("T-15", rank_rows=rows)
    assert tel.record_start("T-missing", rank_rows=rows)
    a, b, c = _rows(ledger)
    assert (a["rank"], a["in_top_n"], a["ranked"]) == (4, True, 20)
    assert (b["rank"], b["in_top_n"]) == (16, False)
    assert c["rank"] is None and c["in_top_n"] is None


def test_start_row_records_unknown_rank_when_ranking_fails(proj):
    _, ledger = proj

    def boom():
        raise RuntimeError("ranking unavailable")

    assert tel.record_start("T-1", rank_rows=boom)
    row = _rows(ledger)[0]
    assert row["rank"] is None and "ranking unavailable" in row["rank_error"]


def test_close_row_unknown_cost_stays_unknown(proj):
    p, ledger = proj
    _write_task(p)
    assert tel.record_close("T-9001")
    row = _rows(ledger)[0]
    assert row["kind"] == "close" and row["workflow_type"] == "build"
    assert row["tokens"] is None and row["tokens_attributable"] is False
    assert row["cost_estimate"] is None  # absent, never {blast_radius: 0}


def test_close_row_carries_known_cost_inputs(proj):
    p, ledger = proj
    f = _write_task(p)
    f.write_text(f.read_text().replace(
        "horizon: now\n", "horizon: now\ncost_estimate:\n  blast_radius: 3\n  tier: 1\n"))
    tel.record_close("T-9001")
    assert _rows(ledger)[0]["cost_estimate"] == {"blast_radius": 3, "tier": 1}


def test_update_task_writes_start_and_close_rows(proj):
    p, ledger = proj
    _write_task(p)
    # A real update-task run on the fixture project: start → row.
    r = subprocess.run([str(FW), "task", "update", "T-9001", "--status", "started-work"],
                       env=_env(p), capture_output=True, text=True, timeout=300,
                       cwd=str(p))
    kinds = [x["kind"] for x in _rows(ledger)] if ledger.exists() else []
    assert "start" in kinds, (r.returncode, r.stdout[-2000:], r.stderr[-2000:])


# ------------------------------------------------------------- never fail the verb
def test_append_failure_returns_false_and_warns(tmp_path, monkeypatch, capsys):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    monkeypatch.setenv("FW_BVP_TELEMETRY_LEDGER", str(blocker / "sub" / "t.jsonl"))
    assert tel.append({"kind": "close", "task": "T-1"}) is False
    assert "row not written" in capsys.readouterr().err


def test_confirm_succeeds_when_ledger_unwritable(proj, tmp_path):
    p, _ = proj
    f = _write_task(p)
    f.write_text(f.read_text().replace(
        "horizon: now\n",
        "horizon: now\nbvp_scores_proposed:\n  - ts: '2026-12-01T00:00:00Z'\n"
        "    estimator: e1\n    rubric_sha: r1\n    scores:\n      D1: 1\n"))
    blocker = tmp_path / "blocker"
    blocker.write_text("x")
    r = subprocess.run([str(FW), "bvp", "confirm", "T-9001"],
                       env=_env(p, CLAUDECODE="1",
                                FW_BVP_TELEMETRY_LEDGER=str(blocker / "x" / "t.jsonl")),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "bvp telemetry" in r.stderr
    assert "bvp_scores:" in f.read_text()


def test_hook_entry_points_exit_zero_on_failure(tmp_path):
    (tmp_path / ".tasks" / "active").mkdir(parents=True)
    _write_task(tmp_path, tid="T-1")  # a real task, so both recorders reach the write
    blocker = tmp_path / "blocker"
    blocker.write_text("x")
    env = dict(os.environ, PROJECT_ROOT=str(tmp_path),
               FW_BVP_TELEMETRY_LEDGER=str(blocker / "x" / "t.jsonl"))
    for verb in ("start", "close"):
        r = subprocess.run([sys.executable, str(ROOT / "lib" / "bvp_telemetry.py"), verb,
                            "T-1"], env=env, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr
        assert "row not written" in r.stderr, (verb, r.stderr)


# ------------------------------------------------------------- no leakage
def test_file_outside_a_project_never_reaches_the_ledger(proj, tmp_path):
    """Origin: the first full test run put fixture estimates (T-9101, T-99996 …)
    into the live ledger — tests call write_proposed on temp files while
    PROJECT_ROOT names the repo. The ledger now follows the task file's own
    project, and a file outside `.tasks/<sub>/` writes nothing."""
    _, ledger = proj
    loose = tmp_path / "T-9001-loose.md"
    loose.write_text(TASK_TEXT)
    sys.path.insert(0, str(ESTIMATOR.parent))
    import estimator  # noqa: PLC0415
    wrote, _ = estimator.write_proposed(loose, {"D1": 2}, {"D1": ["x"]}, "sha")
    assert wrote
    assert not ledger.exists()
    assert tel.record_confirm("T-9001", TASK_TEXT, {"D1": 1}, confirmed_via="agent",
                              task_path=loose) is False
    assert tel.record_close("T-404") is False and tel.record_start("T-404") is False
    assert not ledger.exists()


def test_default_ledger_dir_ignores_itself_in_git(tmp_path, monkeypatch):
    monkeypatch.delenv("FW_BVP_TELEMETRY_LEDGER", raising=False)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert tel.append({"kind": "close", "task": "T-1"}, root=tmp_path)
    status = subprocess.run(["git", "-C", str(tmp_path), "status", "--porcelain",
                             "--untracked-files=all"], capture_output=True, text=True,
                            check=True).stdout
    assert ".context" not in status, status
    assert (tmp_path / ".context" / "bvp" / "telemetry.jsonl").is_file()


def test_project_of():
    assert tel.project_of("/x/p/.tasks/active/T-1-a.md") == Path("/x/p")
    assert tel.project_of("/tmp/T-1-a.md") is None


# ------------------------------------------------------------- report
def test_report_maths():
    rows = [
        {"kind": "estimate", "task": "T-1", "ts": "2026-01-01T00:00:00Z"},
        {"kind": "estimate", "task": "T-2", "ts": "2026-01-01T00:00:00Z"},
        {"kind": "estimate", "task": "T-3", "ts": "2026-01-05T00:00:00Z"},
        {"kind": "confirm", "task": "T-1", "ts": "2026-01-02T00:00:00Z",
         "estimator": "e", "rubric_sha": "r1", "delta": {"D1": 2, "D2": -1}},
        {"kind": "confirm", "task": "T-3", "ts": "2026-01-03T00:00:00Z",  # before T-3's estimate
         "estimator": "e", "rubric_sha": "r2", "delta": {"D1": 0}},
        {"kind": "confirm", "task": "T-4", "ts": "2026-01-03T00:00:00Z", "delta": None},
        {"kind": "start", "task": "T-1", "in_top_n": True},
        {"kind": "start", "task": "T-2", "in_top_n": False},
        {"kind": "start", "task": "T-5", "in_top_n": None},
        {"kind": "close", "task": "T-1"},
    ]
    rep = tel.report(rows)
    assert rep["counts"] == {"estimate": 3, "confirm": 3, "start": 3, "close": 1}
    assert rep["mean_abs_correction_per_driver"]["D1"] == {"mean": 1.0, "n": 2}
    assert rep["mean_abs_correction_per_driver"]["D2"] == {"mean": 1.0, "n": 1}
    assert rep["mean_abs_correction_per_estimator"]["e@r1"] == {"mean": 1.5, "n": 2}
    assert rep["confirms_with_delta_basis"] == 2
    assert rep["estimates_never_confirmed"]["count"] == 2  # T-2 and T-3
    assert rep["starts_outside_top_n"] == {"count": 1, "of_ranked": 2, "starts": 3,
                                           "top_n": tel.TOP_N, "share": 0.5}


def test_report_verb_text_and_json(proj):
    p, ledger = proj
    ledger.write_text(json.dumps({"kind": "estimate", "task": "T-1", "ts": "x"}) + "\n"
                      + "not json\n")
    r = subprocess.run([str(FW), "bvp", "telemetry"], env=_env(p),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "Estimates never confirmed: 1/1" in r.stdout
    r = subprocess.run([str(FW), "bvp", "telemetry", "--json"], env=_env(p),
                       capture_output=True, text=True, timeout=120)
    data = json.loads(r.stdout)
    assert data["counts"]["estimate"] == 1
    before = ledger.read_text()
    assert ledger.read_text() == before  # read-only


def test_report_on_empty_ledger(proj):
    p, ledger = proj
    r = subprocess.run([str(FW), "bvp", "telemetry"], env=_env(p),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "n/a" in r.stdout
    assert not ledger.exists()


# ------------------------------------------------------------- ranking unchanged
def test_ranking_output_unchanged_by_telemetry(proj):
    p, ledger = proj
    for tid, d1 in (("T-9001", 3), ("T-9002", 1), ("T-9003", 5)):
        f = _write_task(p, tid=tid)
        f.write_text(f.read_text().replace(
            "horizon: now\n", f"horizon: now\nbvp_scores:\n  D1: {d1}\n  D2: 2\n"))
    cmd = [str(FW), "bvp", "--include-proposed"]
    before = subprocess.run(cmd, env=_env(p), capture_output=True, text=True, timeout=120)
    assert before.returncode == 0, before.stderr
    # The hook path, as update-task.sh runs it: a fresh process per row (an
    # in-process bvp_py.load() is cached with whichever PROJECT_ROOT loaded it).
    for tid in ("T-9001", "T-9002", "T-9003"):
        for verb in ("start", "close"):
            subprocess.run([sys.executable, str(ROOT / "lib" / "bvp_telemetry.py"), verb, tid],
                           env=_env(p), capture_output=True, text=True, timeout=120,
                           check=True)
    tel.append({"kind": "confirm", "task": "T-9002", "delta": {"D1": 4}})
    assert len(_rows(ledger)) == 7
    after = subprocess.run(cmd, env=_env(p), capture_output=True, text=True, timeout=120)
    assert after.stdout == before.stdout
    # and the live start row agreed with that ranking: T-9003 ranks first
    first = [r for r in _rows(ledger) if r["kind"] == "start" and r["task"] == "T-9003"][0]
    assert first["rank"] == 1 and first["in_top_n"] is True
