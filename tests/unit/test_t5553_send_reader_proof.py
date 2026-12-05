"""T-5553 — a hub post is "delivered" only when the hub names a PROVEN reader.

010 T-3903 IW-2 (msg 4c2fe62d): `termlink hub inbox consumers <topic> --json`
shows a reader as proven (signed by the agent's card key) only when the reader
proves itself. Our Python sidecar's reads show `(unnamed)`, strength `claimed`,
"no reader named" — the same as a peek at an unread inbox. `fw sidecar send`
still printed `delivered: HUB_ACCEPTED` for such an inbox.

Nothing reaches a hub: addressing.resolve, delivery.deliver and the consumers
call are stubs; the project is a temp dir.
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

OWN = "cacc73ea32b121dd"
UNNAMED = {"actions": ["read"], "agent": "(unnamed)", "instance": "local",
           "last_ms": 1, "strength": "claimed", "why": "no reader named"}
PROVEN = {"actions": ["read"], "agent": "010-termlink", "key_fp": "abcdef0123456789ff",
          "last_ms": 2, "strength": "proven"}


@pytest.fixture()
def cli(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    (proj / ".context" / "sidecar").mkdir(parents=True)
    (proj / ".framework.yaml").write_text("project: x\n")
    monkeypatch.setenv("PROJECT_ROOT", str(proj))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FW_SIDECAR_HUB_ID", OWN)
    monkeypatch.setenv("FW_SIDECAR_AGENT_ID", "sender-t5553")
    monkeypatch.setenv("FW_SIDECAR_REGISTRY_DIR", str(tmp_path / "registry"))
    from lib import sidecar_cli as mod
    importlib.reload(mod)
    monkeypatch.setattr(mod.addressing, "resolve", lambda to, **k: {
        "circuit": f"{OWN}/{to}", "hub": k.get("hub"), "how": "peer directory"})

    class R:
        client_msg_id, state, delivered, reason = "m1", "HUB_ACCEPTED", True, None
    mod._R = R
    monkeypatch.setattr(mod.delivery, "deliver", lambda *a, **k: R())
    mod._asked = []
    return mod


def _consumers(cli, monkeypatch, cons=None, fail=None):
    def fake(topic, **k):
        cli._asked.append(topic)
        if fail:
            return None, fail
        return {"bound": None, "consumers": cons or [], "topic": topic, "window_s": 86400}, ""
    monkeypatch.setattr(cli.inbox, "_consumers", fake)


def _send(cli, capsys, *extra):
    rc = cli.main(["send", "--to", "010-termlink", "--body", "consult", *extra])
    return rc, capsys.readouterr().out


# ── the reproduction: an unnamed, claimed read is not a delivery ────────────

def test_unnamed_claimed_reader_is_not_delivered(cli, capsys, monkeypatch):
    _consumers(cli, monkeypatch, [UNNAMED])
    rc, out = _send(cli, capsys)
    first = out.splitlines()[0]
    assert rc == 0, "the hub took it: nothing to re-send"
    assert first.startswith("accepted, no proven reader: HUB_ACCEPTED"), out
    assert not any(ln.startswith("delivered") for ln in out.splitlines()), out
    assert "(unnamed) claimed (no reader named)" in out
    assert any(ln.startswith("next: not proven delivered") for ln in out.splitlines())
    assert cli._asked == [f"inbox:{OWN}/010-termlink"]


def test_unnamed_claimed_reader_json(cli, capsys, monkeypatch):
    _consumers(cli, monkeypatch, [UNNAMED])
    rc, out = _send(cli, capsys, "--json")
    p = json.loads(out.strip().splitlines()[-1])
    assert rc == 0
    assert p["verdict"] == "accepted, no proven reader"
    assert p["delivered"] is False and p["accepted"] is True
    assert p["reader"]["state"] == "unproven"


def test_nobody_read_is_not_delivered(cli, capsys, monkeypatch):
    _consumers(cli, monkeypatch, [])
    rc, out = _send(cli, capsys)
    assert out.startswith("accepted, no proven reader:")
    assert "nobody read" in out


# ── a proven reader is a delivery ───────────────────────────────────────────

def test_proven_reader_is_delivered(cli, capsys, monkeypatch):
    _consumers(cli, monkeypatch, [UNNAMED, PROVEN])
    rc, out = _send(cli, capsys)
    assert rc == 0 and out.startswith("delivered: HUB_ACCEPTED"), out
    assert "reader: proven — 010-termlink (key abcdef0123456789)" in out
    assert "next:" not in out


def test_proven_reader_json(cli, capsys, monkeypatch):
    _consumers(cli, monkeypatch, [PROVEN])
    _, out = _send(cli, capsys, "--json")
    p = json.loads(out.strip().splitlines()[-1])
    assert p["verdict"] == "delivered" and p["delivered"] is True and p["accepted"] is True


# ── a hub that cannot be asked is never "delivered" ─────────────────────────

def test_unaskable_hub_is_reader_unknown(cli, capsys, monkeypatch):
    _consumers(cli, monkeypatch, fail="termlink hub inbox consumers timed out on x")
    rc, out = _send(cli, capsys)
    assert rc == 0 and out.startswith("accepted, reader unknown:"), out
    assert "timed out" in out


def test_remote_hub_is_asked(cli, capsys, monkeypatch):
    # T-5590 superseded "remote = unknown without asking": termlink 0.12.13+528
    # asks the recipient's hub (--hub); see test_t5590_remote_reader_proof.py.
    _consumers(cli, monkeypatch, [PROVEN])
    rc, out = _send(cli, capsys, "--hub", "ring20-management")
    assert out.startswith("delivered:"), out
    assert cli._asked == [f"inbox:{OWN}/010-termlink"]


# ── untouched paths ─────────────────────────────────────────────────────────

def test_refused_post_does_not_ask_for_readers(cli, capsys, monkeypatch):
    _consumers(cli, monkeypatch, [PROVEN])

    class Refused:
        client_msg_id, state, delivered, reason = "m2", "REFUSED", False, "hub-refused"
    monkeypatch.setattr(cli.delivery, "deliver", lambda *a, **k: Refused())
    rc, out = _send(cli, capsys)
    assert rc == 1 and out.startswith("NOT delivered: REFUSED"), out
    assert cli._asked == []


def test_reader_proof_parses_real_consumers_output():
    from lib import sidecar_cli as mod

    class P:
        returncode, stderr = 0, ""
        stdout = json.dumps({"bound": None, "consumers": [UNNAMED], "topic": "t",
                             "window_s": 86400})
    state, detail = mod.reader_proof(f"inbox:{OWN}/x", None, runner=lambda argv, **k: P())
    assert state == "unproven" and "in the last 86400s" in detail
    assert mod.reader_proof(f"dm:{OWN}:abc", None)[0] == "n/a"
    assert mod.verdict_word(True, "n/a") == "delivered"
    assert mod.verdict_word(True) == "delivered" and mod.verdict_word(False) == "NOT delivered"


# ── the watcher says its own drain is anonymous ─────────────────────────────

def test_watcher_drain_reports_anonymous_reader(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    (proj / ".context" / "sidecar").mkdir(parents=True)
    (proj / ".framework.yaml").write_text("project: x\n")
    monkeypatch.setenv("PROJECT_ROOT", str(proj))
    monkeypatch.setenv("FW_SIDECAR_HUB_ID", OWN)
    monkeypatch.setenv("FW_SIDECAR_AGENT_ID", "reader-t5553")
    from lib.sidecar import watcher
    importlib.reload(watcher)
    monkeypatch.setattr(watcher.inbox, "pending", lambda **k: [])
    rep = watcher.ingest_hub(reader=lambda *a, **k: [])
    assert rep["reader_proof"] == "anonymous"
    assert "(unnamed)/claimed" in rep["reader_proof_why"]
