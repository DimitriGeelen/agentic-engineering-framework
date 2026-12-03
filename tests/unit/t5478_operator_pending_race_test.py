"""T-5478: a task file that moves away between the listing and the read must not crash
`fw operator pending`; the list completes and omits the task that is no longer active."""
import importlib.util
import json
import os
import subprocess
from pathlib import Path

FW = Path(__file__).resolve().parents[2]

_spec = importlib.util.spec_from_file_location("t4095", FW / "tests/unit/t4095_operator_pending_test.py")
t4095 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t4095)

# Driver: list the active tasks as the real code does, then close (move to completed/) the
# named ones before any of them is read, exactly the window another worker's close hits.
DRIVER = r"""
import sys, shutil
from pathlib import Path
sys.path.insert(0, sys.argv[1] + "/lib")
import operator_pending as op
movers = sys.argv[2].split(",")
mode = sys.argv[3]
real = op._active_tasks
def racing():
    files = real()
    done = op.PROJECT / ".tasks" / "completed"
    done.mkdir(parents=True, exist_ok=True)
    for p in files:
        if any(p.name.startswith(m + "-") for m in movers):
            if mode == "delete":
                p.unlink()
            else:
                shutil.move(str(p), str(done / p.name))
    return files
op._active_tasks = racing
sys.exit(op.main(["pending", "--json"]))
"""


def _race(root, movers, mode="move"):
    env = {**os.environ, "PROJECT_ROOT": str(root), "FRAMEWORK_ROOT": str(FW)}
    return subprocess.run(["python3", "-I", "-c", DRIVER, str(FW), ",".join(movers), mode],
                          capture_output=True, text=True, env=env, cwd=root)


def test_task_closed_mid_scan_is_skipped_not_fatal(tmp_path):
    root = t4095._project(tmp_path)
    # T-9002: undecided inception (undecided_inceptions); T-9004: ready review (partial_complete)
    r = _race(root, ["T-9002", "T-9004"])
    assert r.returncode == 0, r.stderr
    assert "FileNotFoundError" not in r.stderr
    d = json.loads(r.stdout)
    assert d["inceptions"] == []
    assert d["reviews"] == []
    assert d["waiting_on_agent"] == 1          # T-9005 still counted, untouched by the race


def test_task_deleted_mid_scan_is_skipped_not_fatal(tmp_path):
    root = t4095._project(tmp_path)
    r = _race(root, ["T-9002", "T-9004"], mode="delete")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["inceptions"] == [] and d["reviews"] == []


def test_no_race_output_unchanged(tmp_path):
    root = t4095._project(tmp_path)
    r = _race(root, [])
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert {i["id"] for i in d["inceptions"]} == {"T-9002"}
    assert {x["id"] for x in d["reviews"]} == {"T-9004"}
