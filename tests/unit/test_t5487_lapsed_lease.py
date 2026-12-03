"""T-5487 — a LAPSED main lease (ran out, no release) means no live holder, like VACANT.

termlink reports state "lapsed" when a lease simply expires (the operator went quiet) and
"vacant" only after a clean release or an expired provisional claim (termlink main_lease.rs).
The idle-wake rule (T-5459, T-5474) is for exactly the lapsed case, so both states must count
(010 msgs 01105293, 00e8f501: JSON state is the contract; vacant or lapsed = no live holder).
Fixtures are the real captures from T-5473/T-5474 with only `state` changed.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

from lib.sidecar import main_session as ms  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"


def _am_i(state: str, generation: int = 3) -> str:
    data = json.loads((FIX / "t5473" / "vacant_never_held.json").read_text())
    data.update(state=state, generation=generation,
                previous={"session": "10c2f139-7c28", "host": "dimitrimintdev"})
    return json.dumps(data)


def _runner(rc: int, out: str):
    def run(cmd, **_kw):
        return subprocess.CompletedProcess(cmd, rc, stdout=out, stderr="")
    return run


def _status(state: str) -> dict:
    data = json.loads((FIX / "t5474" / "main_status_held_with_start.json").read_text())
    data["state"] = state
    return data


def test_no_live_holder_states_are_vacant_and_lapsed():
    assert set(ms.NO_LIVE_HOLDER_STATES) == {"vacant", "lapsed"}


def test_am_i_lapsed_is_vacant_with_generation_and_last_holder():
    d = ms.ask_detail("s", runner=_runner(1, _am_i("lapsed")))
    assert (d["answer"], d["vacant"], d["generation"], d["last_holder"]) == (ms.NOT_MAIN, True, 3, "10c2f139-7c28")


def test_am_i_vacant_unchanged():
    d = ms.ask_detail("s", runner=_runner(1, _am_i("vacant")))
    assert (d["vacant"], d["generation"]) == (True, 3)


def test_am_i_held_is_not_vacant():
    d = ms.ask_detail("s", runner=_runner(1, _am_i("held")))
    assert d["vacant"] is False


def test_am_i_unknown_state_is_not_vacant():
    d = ms.ask_detail("s", runner=_runner(1, _am_i("weird")))
    assert d["vacant"] is False


def test_status_lapsed_passes_the_vacant_lease_check():
    gen, last, why = ms.vacant_lease(_status("lapsed"))
    assert why == "" and gen is not None and last


def test_status_vacant_still_passes():
    gen, last, why = ms.vacant_lease(_status("vacant"))
    assert why == "" and gen is not None and last


def test_status_held_is_refused_with_a_reason():
    gen, last, why = ms.vacant_lease(_status("held"))
    assert (gen, last) == (None, None) and "not vacant or lapsed" in why
