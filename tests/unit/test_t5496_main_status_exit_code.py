"""T-5496 — `termlink main status --json` exits with the verdict code, not 0.

termlink main_lease.rs: 0 main, 1 not-main, 2 unknown. While the lease is vacant or lapsed
the caller is not main, so it exits 1 WITH a complete JSON body (010 msg b5699a2d, fourth
idle-wake test). lease_status() must read that body; rc 2, other codes, no JSON or no
"state" stay unreadable. The body is the real T-5474 capture.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

from lib.sidecar import main_session as ms  # noqa: E402

BODY = (Path(__file__).resolve().parent / "fixtures" / "t5474" / "main_status_held_with_start.json").read_text()


def _runner(rc: int, out: str):
    def run(cmd, **_kw):
        return subprocess.CompletedProcess(cmd, rc, stdout=out, stderr="")
    return run


def _lapsed_body() -> str:
    d = json.loads(BODY)
    d["state"] = "lapsed"
    return json.dumps(d)


def test_rc1_not_main_with_body_is_readable():
    s = ms.lease_status(runner=_runner(1, _lapsed_body()))
    assert isinstance(s, dict) and s["state"] == "lapsed"


def test_rc1_lapsed_reaches_the_vacant_lease_rule():
    gen, last, why = ms.vacant_lease(ms.lease_status(runner=_runner(1, _lapsed_body())))
    assert why == "" and gen is not None and last


def test_rc0_still_readable():
    assert ms.lease_status(runner=_runner(0, BODY))["state"]


def test_rc2_unknown_is_unreadable():
    assert ms.lease_status(runner=_runner(2, _lapsed_body())) is None


def test_other_rc_is_unreadable():
    assert ms.lease_status(runner=_runner(3, _lapsed_body())) is None


def test_bad_json_is_unreadable():
    assert ms.lease_status(runner=_runner(1, "not json")) is None


def test_json_without_state_is_unreadable():
    assert ms.lease_status(runner=_runner(1, json.dumps({"holder": {}}))) is None
