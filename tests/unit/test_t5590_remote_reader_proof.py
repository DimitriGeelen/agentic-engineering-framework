"""T-5590 — a send to a recipient on a REMOTE hub asks THAT hub for a proven reader.

150-skills-manager (T-550) saw every cross-host `fw sidecar send` answer
"accepted, reader unknown: hub X is remote" because `reader_proof` refused to
ask any hub but the local one. termlink 0.12.13+528 (010 T-3913) added
`termlink hub inbox consumers <topic> --hub <profile|host:port>`; an
unreachable or refusing hub exits non-zero and must read as UNKNOWN, never as
"no reader".

Nothing reaches a hub: addressing.resolve and delivery.deliver are stubs and
the consumers call runs through a fake subprocess runner that records argv.
"""
from __future__ import annotations

import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

OWN = "cacc73ea32b121dd"
REMOTE = "ring20-management"
PROVEN = {"actions": ["read"], "agent": "150-skills-manager", "key_fp": "abcdef0123456789ff",
          "last_ms": 2, "strength": "proven"}
UNNAMED = {"actions": ["read"], "agent": "(unnamed)", "instance": "x",
           "last_ms": 1, "strength": "claimed", "why": "no reader named"}


@pytest.fixture()
def cli(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    (proj / ".context" / "sidecar").mkdir(parents=True)
    (proj / ".framework.yaml").write_text("project: x\n")
    monkeypatch.setenv("PROJECT_ROOT", str(proj))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FW_SIDECAR_HUB_ID", OWN)
    monkeypatch.setenv("FW_SIDECAR_AGENT_ID", "sender-t5590")
    monkeypatch.setenv("FW_SIDECAR_REGISTRY_DIR", str(tmp_path / "registry"))
    monkeypatch.setenv("FW_TERMLINK_BIN", "/nonexistent/termlink")
    from lib import sidecar_cli as mod
    importlib.reload(mod)
    monkeypatch.setattr(mod.addressing, "resolve", lambda to, **k: {
        "circuit": f"{OWN}/{to}", "hub": k.get("hub"), "how": "peer directory"})

    class R:
        client_msg_id, state, delivered, reason = "m1", "HUB_ACCEPTED", True, None
    monkeypatch.setattr(mod.delivery, "deliver", lambda *a, **k: R())
    mod._argv = []
    return mod


def _runner(cli, monkeypatch, *, rc=0, out=None, err=""):
    """Route inbox._consumers through a fake subprocess runner."""
    real = cli.inbox._consumers

    def fake_run(argv, **k):
        cli._argv.append(list(argv))
        return subprocess.CompletedProcess(argv, rc, stdout=out or "", stderr=err)

    monkeypatch.setattr(cli.inbox, "_consumers",
                        lambda topic, **k: real(topic, **dict(k, runner=fake_run)))


def _reply(cons):
    return json.dumps({"bound": None, "consumers": cons, "topic": "t", "window_s": 86400})


def _send(cli, capsys, *extra):
    rc = cli.main(["send", "--to", "150-skills-manager", "--body", "consult",
                   "--hub", REMOTE, *extra])
    return rc, capsys.readouterr().out


def test_remote_proven_reader_is_delivered(cli, capsys, monkeypatch):
    _runner(cli, monkeypatch, out=_reply([UNNAMED, PROVEN]))
    rc, out = _send(cli, capsys)
    assert rc == 0 and out.startswith("delivered: HUB_ACCEPTED"), out
    assert "150-skills-manager (key abcdef0123456789)" in out
    argv = cli._argv[0]
    assert argv[1:4] == ["hub", "inbox", "consumers"]
    assert argv[argv.index("--hub") + 1] == REMOTE, argv
    assert argv[4] == f"inbox:{OWN}/150-skills-manager"


def test_remote_unproven_reader_is_not_delivered(cli, capsys, monkeypatch):
    _runner(cli, monkeypatch, out=_reply([UNNAMED]))
    rc, out = _send(cli, capsys, "--json")
    p = json.loads(out.strip().splitlines()[-1])
    assert rc == 0 and p["verdict"] == "accepted, no proven reader"
    assert p["delivered"] is False and p["accepted"] is True
    assert p["hub"] == REMOTE


@pytest.mark.parametrize("err", [
    "error: no secret for hub profile ring20-management",
    "error: connection refused (192.0.2.1:9100)",
    "error: unexpected argument '--hub' found",
])
def test_remote_refusal_is_reader_unknown_with_reason(cli, capsys, monkeypatch, err):
    _runner(cli, monkeypatch, rc=1, err=err)
    rc, out = _send(cli, capsys)
    assert rc == 0 and out.startswith("accepted, reader unknown:"), out
    assert err.split(": ", 1)[1][:20] in out, out
    assert REMOTE in out
    assert "no proven reader" not in out


def test_remote_non_json_is_reader_unknown(cli, capsys, monkeypatch):
    _runner(cli, monkeypatch, out="not json")
    _, out = _send(cli, capsys)
    assert out.startswith("accepted, reader unknown:"), out


def test_local_send_passes_no_hub_flag(cli, capsys, monkeypatch):
    _runner(cli, monkeypatch, out=_reply([PROVEN]))
    rc = cli.main(["send", "--to", "150-skills-manager", "--body", "consult"])
    out = capsys.readouterr().out
    assert rc == 0 and out.startswith("delivered:"), out
    assert "--hub" not in cli._argv[0]
