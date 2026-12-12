"""T-5746 — an orphan verdict receipt can be accounted for by the operator.

ring20, be.116 (msg 5479965e): recorded.jsonl held the receipt of a first record attempt whose
row never reached any commit of verdicts.jsonl (removed outside the ledger API); a second record
of the same review was committed. The audit FAILed "deleted verdict" on every pre-push, and
nothing could clear it: `discard` needed the uncommitted row itself, `acknowledge` a committed one.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))

from lib import verdict_ledger as vl  # noqa: E402


def _git(root, *a):
    return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, check=True).stdout


def _append(root, rel, obj):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as f:
        f.write(json.dumps(obj) + "\n")


@pytest.fixture()
def ring20(tmp_path, monkeypatch):
    """A committed ledger shaped like ring20's: the second attempt's row + both receipts."""
    monkeypatch.delenv("CLAUDECODE", raising=False)
    root = tmp_path / "proj"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@t")
    _git(root, "config", "user.name", "t")
    _append(root, vl.RECORDED, {"verdict_id": "V-orphan", "task": "T-911", "ac": 1, "outcome": "amber"})
    _append(root, vl.VERDICTS, {"id": "V-second", "task": "T-911", "ac": 1, "dispatch_id": "d-1"})
    _append(root, vl.RECORDED, {"verdict_id": "V-second", "task": "T-911", "ac": 1, "outcome": "amber"})
    _git(root, "add", "-f", str(vl.VERDICTS), str(vl.RECORDED))
    _git(root, "commit", "-qm", "T-911: reviewer verdict")
    return root


def test_the_audit_fails_on_the_orphan_and_names_the_remedy(ring20):
    led = vl.load_ledger(ring20)
    assert ("V-orphan", "T-911") in led.missing
    _code, lines = vl.audit(ring20)
    fail = [ln for ln in lines if "V-orphan" in ln and ln.startswith("FAIL")]
    assert fail and "deleted verdict" in fail[0]
    assert "verdict discard V-orphan" in fail[0]


def test_discard_accounts_for_the_orphan_and_leaves_the_ledger_untouched(ring20):
    before = (ring20 / vl.VERDICTS).read_bytes()
    out = vl.discard("V-orphan", reason="first record attempt; its row was removed before the retry",
                     root=ring20)
    assert out["discarded"] == "V-orphan" and out["orphan_receipt"] is True
    assert (ring20 / vl.VERDICTS).read_bytes() == before
    log = vl._read(vl.DISCARDED, ring20)
    assert log[-1]["orphan_receipt"] is True and log[-1]["receipt"]["verdict_id"] == "V-orphan"
    assert log[-1]["reason"].startswith("first record attempt")
    assert ("V-orphan", "T-911") not in vl.load_ledger(ring20).missing
    _code, lines = vl.audit(ring20)
    assert not any("V-orphan" in ln and ln.startswith("FAIL") for ln in lines)


def test_discard_still_refuses_a_committed_row(ring20):
    with pytest.raises(vl.VerdictRefused, match="committed"):
        vl.discard("V-second", reason="x", root=ring20)


def test_discard_refuses_an_id_with_neither_row_nor_receipt(ring20):
    with pytest.raises(vl.VerdictRefused, match="no orphan receipt"):
        vl.discard("V-unknown", reason="x", root=ring20)
    assert not vl._read(vl.DISCARDED, ring20)


def test_discard_of_an_orphan_is_refused_to_an_agent_without_i_am_human(ring20, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")
    with pytest.raises(vl.VerdictRefused, match="--i-am-human"):
        vl.discard("V-orphan", reason="x", root=ring20)
    assert not vl._read(vl.DISCARDED, ring20)
