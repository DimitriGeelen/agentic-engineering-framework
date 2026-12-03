"""T-5490: doctor/audit WARN when the BVP sweep is starved by dirty task files.

Ring20 (msg 904e9a20) ran the nightly cost sweep for weeks with
"scored 0, skipped 301, skipped-dirty 115" and nothing told the operator.
Each cron sweep now records its counts; lib/bvp_cost_health.py grades them.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT / "lib"))
import bvp_cost_health as bch  # noqa: E402

_EST = FW_ROOT / "agents" / "termlink" / "bvp-estimator" / "estimator.py"
_spec = importlib.util.spec_from_file_location("_bvp_estimator_t5490", _EST)
est = importlib.util.module_from_spec(_spec)
sys.modules["_bvp_estimator_t5490"] = est
_spec.loader.exec_module(est)


def _write(root, data):
    p = root / bch.SWEEP_RECORD
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data))


def _entry(scored, skipped, dirty, errored=0):
    return {"ts": "2026-12-03T02:00:00Z", "scored": scored, "skipped": skipped,
            "skipped_dirty": dirty, "errored": errored,
            "considered": scored + skipped + dirty + errored}


def test_no_record_is_silent(tmp_path):
    assert bch.check_sweep(tmp_path) == []


def test_healthy_sweep_is_ok(tmp_path):
    _write(tmp_path, {"cost": _entry(40, 200, 3)})
    (row,) = bch.check_sweep(tmp_path)
    assert row[0] == "OK"


def test_clean_sweep_with_nothing_scored_is_ok(tmp_path):
    """scored 0 alone is normal (everything fresh); only dirty skips starve it."""
    _write(tmp_path, {"cost": _entry(0, 300, 0)})
    assert bch.check_sweep(tmp_path)[0][0] == "OK"


def test_ring20_shape_warns_and_names_counts_and_fix(tmp_path):
    _write(tmp_path, {"cost": _entry(0, 301, 115)})
    (row,) = bch.check_sweep(tmp_path)
    level, summary, detail, fix = row
    assert level == "WARN"
    assert "115" in summary and "416" in summary
    assert "skipped-dirty 115" in detail
    assert "commit or clean" in fix and "committed task files" in fix


def test_dirty_majority_warns_even_when_something_scored(tmp_path):
    _write(tmp_path, {"score": _entry(5, 10, 30)})
    assert bch.check_sweep(tmp_path)[0][0] == "WARN"


def test_dirty_minority_with_scores_is_ok(tmp_path):
    _write(tmp_path, {"score": _entry(5, 100, 30)})
    assert bch.check_sweep(tmp_path)[0][0] == "OK"


def test_both_sweeps_graded_independently(tmp_path):
    _write(tmp_path, {"cost": _entry(0, 301, 115), "score": _entry(20, 100, 1)})
    levels = {r[1].split(" (")[0]: r[0] for r in bch.check_sweep(tmp_path)}
    assert sorted(levels.values()) == ["OK", "WARN"]


def test_unreadable_record_warns_not_crashes(tmp_path):
    p = tmp_path / bch.SWEEP_RECORD
    p.parent.mkdir(parents=True)
    p.write_text("{not json")
    (row,) = bch.check_sweep(tmp_path)
    assert row[0] == "WARN" and "unreadable" in row[1]


def test_never_fail_level(tmp_path):
    for e in (_entry(0, 0, 9), _entry(0, 1, 0), _entry(3, 3, 3)):
        _write(tmp_path, {"cost": e})
        assert all(r[0] in ("OK", "WARN") for r in bch.check_sweep(tmp_path))


def test_record_sweep_keeps_other_kind(tmp_path):
    bch.record_sweep(tmp_path, "score", scored=1, skipped=2, skipped_dirty=3, errored=0)
    bch.record_sweep(tmp_path, "cost", scored=0, skipped=301, skipped_dirty=115, errored=0)
    data = json.loads((tmp_path / bch.SWEEP_RECORD).read_text())
    assert data["score"]["considered"] == 6
    assert data["cost"]["skipped_dirty"] == 115 and data["cost"]["considered"] == 416


def test_cli_prints_tab_separated_rows(tmp_path):
    _write(tmp_path, {"cost": _entry(0, 301, 115)})
    out = subprocess.run([sys.executable, str(FW_ROOT / "lib" / "bvp_cost_health.py"),
                          "sweep", str(tmp_path)], capture_output=True, text=True)
    assert out.returncode == 0
    assert out.stdout.split("\t")[0] == "WARN"
    empty = subprocess.run([sys.executable, str(FW_ROOT / "lib" / "bvp_cost_health.py"),
                            "sweep", str(tmp_path / "none")], capture_output=True, text=True)
    assert empty.returncode == 0 and empty.stdout == ""


# ─────────────── the estimator writes the record in cron mode only ───────────────


@pytest.fixture
def fake_project(tmp_path, monkeypatch):
    active = tmp_path / ".tasks" / "active"
    active.mkdir(parents=True)
    (tmp_path / ".tasks" / "completed").mkdir()
    dirty = active / "T-0001-dirty.md"
    dirty.write_text("---\nid: T-0001\nstatus: captured\n---\n")
    monkeypatch.setattr(est, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(est, "_dirty_task_files", lambda: {dirty.resolve()})
    monkeypatch.setattr(est, "_commit_sweep_writes", lambda *a, **k: True)
    monkeypatch.setattr(est, "_load_drivers", lambda: [])
    return tmp_path


def test_cost_sweep_cron_records_dirty_skip(fake_project):
    est.cmd_cost_sweep(cron=True)
    data = json.loads((fake_project / bch.SWEEP_RECORD).read_text())
    assert data["cost"]["skipped_dirty"] == 1 and data["cost"]["scored"] == 0
    assert bch.check_sweep(fake_project)[0][0] == "WARN"


def test_score_sweep_cron_records_dirty_skip(fake_project):
    est.cmd_sweep(cron=True)
    data = json.loads((fake_project / bch.SWEEP_RECORD).read_text())
    assert data["score"]["skipped_dirty"] == 1


def test_non_cron_sweep_writes_no_record(fake_project):
    est.cmd_cost_sweep(cron=False)
    est.cmd_sweep(cron=False)
    assert not (fake_project / bch.SWEEP_RECORD).exists()


# ─────────────── doctor and audit both read the same decision point ───────────────


def test_audit_function_emits_warn_from_module(tmp_path):
    _write(tmp_path, {"cost": _entry(0, 301, 115)})
    script = (
        'warn(){ echo "WARN|$1|$3"; }; pass(){ echo "PASS|$1"; }; '
        f'FRAMEWORK_ROOT={FW_ROOT}; PROJECT_ROOT={tmp_path}; '
        f'eval "$(sed -n "/^check_bvp_cost_health() {{/,/^}}/p" {FW_ROOT}/agents/audit/audit.sh)"; '
        'check_bvp_cost_health')
    out = subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout
    assert out.startswith("WARN|") and "115 of 416" in out and "T-5490" in out
    (tmp_path / bch.SWEEP_RECORD).unlink()
    out = subprocess.run(["bash", "-c", script], capture_output=True, text=True).stdout
    assert out == ""


def test_doctor_calls_the_same_module():
    fw = (FW_ROOT / "bin" / "fw").read_text()
    assert 'lib/bvp_cost_health.py"' in fw and 'for _bch_chk in sweep uncosted' in fw
