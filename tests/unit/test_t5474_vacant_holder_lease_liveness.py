"""T-5474 — a vacant main wakes its last holder only if the LEASE says the holder's
harness is alive (termlink 0.12.13+465, 010 T-3888: holder {pid, start}, start =
/proc/<pid>/stat field 22).

Rule, checked before the sidecar `ended` flag:
  start > 0, same host, /proc readable → alive iff /proc/<pid>/stat field 22 == start;
  not alive → blocked with the lease fact named.
  start 0 / other host / no /proc       → today's sidecar check unchanged.
  lease alive                            → still needs s1 == known and idle.

The holder dict comes from a real `termlink main status --json` capture
(fixtures/t5474/main_status_held_with_start.json, state "held"); the test flips it to
vacant, because a vacant lease cannot be produced on demand without releasing a live one.
/proc is a temp directory; no real pid is read.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

from lib.sidecar import main_session  # noqa: E402

FIXTURE = FW_ROOT / "tests/unit/fixtures/t5474/main_status_held_with_start.json"
REAL = json.loads(FIXTURE.read_text())
HOLDER = REAL["holder"]
SID = HOLDER["session"]
HOST = HOLDER["host"]
PID = HOLDER["pid"]
START = HOLDER["start"]


def _stat_line(pid, comm, start):
    # fields 3..52 after comm; field 22 (index 19 after ')') is the start tick
    rest = ["S"] + ["0"] * 18 + [str(start)] + ["0"] * 30
    return f"{pid} ({comm}) " + " ".join(rest) + "\n"


def _proc(tmp_path, pid=PID, comm="claude", start=START):
    root = tmp_path / "proc"
    root.mkdir(exist_ok=True)
    if pid is not None:
        (root / str(pid)).mkdir(exist_ok=True)
        (root / str(pid) / "stat").write_text(_stat_line(pid, comm, start))
    return str(root)


def _vacant(**holder_over):
    st = copy.deepcopy(REAL)
    st["state"] = "vacant"
    st["holder"].update(holder_over)
    return st


REC = [{"session_id": SID, "ready": True}]
IDLE = {"ended": False, "s1": "known", "ready": {"state": "READY"}}


def _call(tmp_path, status, sessions, proc_root=None, hostname=HOST):
    return main_session.vacant_last_holder(
        REC, status=status, sessions=sessions,
        proc_root=proc_root if proc_root is not None else _proc(tmp_path),
        hostname=hostname)


def test_fixture_is_real_new_shape():
    assert isinstance(START, int) and START > 0 and isinstance(PID, int)
    assert REAL["generation"] == HOLDER.get("generation", REAL["generation"])


def test_matching_start_alive_delivers(tmp_path):
    rec, gen, why = _call(tmp_path, _vacant(), {SID: dict(IDLE)})
    assert rec is REC[0] and gen == REAL["generation"], why


def test_lease_alive_replaces_sidecar_ended(tmp_path):
    # sidecar has no `ended` (older sidecar): the lease decides liveness
    a = {"s1": "known", "ready": {"state": "READY"}}
    rec, _gen, why = _call(tmp_path, _vacant(), {SID: a})
    assert rec is not None, why


def test_lease_alive_still_needs_s1_and_idle(tmp_path):
    rec, _g, why = _call(tmp_path, _vacant(), {SID: dict(IDLE, s1="unknown")})
    assert rec is None and "s1 not known" in why
    rec, _g, why = _call(tmp_path, _vacant(), {SID: dict(IDLE, ready={"state": "BUSY"})})
    assert rec is None and "busy" in why


def test_different_start_pid_reused_blocked(tmp_path):
    root = _proc(tmp_path, start=START + 1)
    rec, gen, why = _call(tmp_path, _vacant(), {SID: dict(IDLE)}, proc_root=root)
    assert rec is None and gen is None
    assert "not alive" in why and "reused" in why and str(START) in why


def test_missing_proc_entry_blocked(tmp_path):
    root = _proc(tmp_path, pid=None)
    rec, _g, why = _call(tmp_path, _vacant(), {SID: dict(IDLE)}, proc_root=root)
    assert rec is None and "not running" in why and f"/proc/{PID}/stat" in why


def test_start_zero_falls_back_to_sidecar(tmp_path):
    root = _proc(tmp_path, pid=None)  # /proc says nothing: must not be consulted
    rec, _g, why = _call(tmp_path, _vacant(start=0), {SID: dict(IDLE)}, proc_root=root)
    assert rec is not None, why
    rec, _g, why = _call(tmp_path, _vacant(start=0), {SID: dict(IDLE, ended=True)}, proc_root=root)
    assert rec is None and "ended=True" in why


def test_start_missing_falls_back_to_sidecar(tmp_path):
    st = _vacant()
    del st["holder"]["start"]
    rec, _g, why = _call(tmp_path, st, {SID: dict(IDLE, ended=True)}, proc_root=_proc(tmp_path, pid=None))
    assert rec is None and "ended=True" in why


def test_other_host_falls_back_to_sidecar(tmp_path):
    root = _proc(tmp_path, pid=None)
    rec, _g, why = _call(tmp_path, _vacant(host="elsewhere"), {SID: dict(IDLE)}, proc_root=root)
    assert rec is not None, why
    rec, _g, why = _call(tmp_path, _vacant(host="elsewhere"), {SID: {"s1": "known"}}, proc_root=root)
    assert rec is None and "ended missing" in why


def test_no_proc_falls_back_to_sidecar(tmp_path):
    root = str(tmp_path / "no-proc-here")
    rec, _g, why = _call(tmp_path, _vacant(), {SID: dict(IDLE)}, proc_root=root)
    assert rec is not None, why
    rec, _g, why = _call(tmp_path, _vacant(), {SID: dict(IDLE, ended=True)}, proc_root=root)
    assert rec is None and "ended=True" in why


@pytest.mark.parametrize("comm", ["claude", "a b c", "x) 1 2 (y", "))", "sp ace)(paren"])
def test_comm_with_spaces_and_parens(tmp_path, comm):
    root = _proc(tmp_path, comm=comm)
    assert main_session.proc_start_ticks(PID, root) == START
    alive, why = main_session.lease_liveness(HOLDER, root, HOST)
    assert alive is True, why


def test_lease_liveness_reads_previous_holder(tmp_path):
    st = _vacant()
    st["previous"], st["holder"] = st["holder"], None
    rec, _g, why = _call(tmp_path, st, {SID: dict(IDLE)}, proc_root=_proc(tmp_path, start=1))
    assert rec is None and "reused" in why
