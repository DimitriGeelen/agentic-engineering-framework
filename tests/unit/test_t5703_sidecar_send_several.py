"""T-5703 — `fw sidecar send` takes several recipients in one command.

`--to` may be repeated (or given a comma-separated value). Each recipient gets
its own delivery through the existing send path, with the same --conversation
id and body and its own client_msg_id; one result line per recipient; exit 0
only when every recipient succeeded. --in-reply-to and --urgent are refused
with more than one recipient. A single --to behaves exactly as before.

Nothing reaches a hub: addressing.resolve, the transport, the probe and the
reader proof are stubs; the outbox lives in a temp project.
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


@pytest.fixture()
def cli(tmp_path, monkeypatch):
    proj = tmp_path / "proj"
    (proj / ".context" / "sidecar").mkdir(parents=True)
    (proj / ".framework.yaml").write_text("project: x\n")
    monkeypatch.setenv("PROJECT_ROOT", str(proj))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FW_SIDECAR_HUB_ID", OWN)
    monkeypatch.setenv("FW_SIDECAR_AGENT_ID", "sender-t5703")
    monkeypatch.setenv("FW_SIDECAR_REGISTRY_DIR", str(tmp_path / "registry"))
    from lib import sidecar_cli as mod
    importlib.reload(mod)

    resolved = []

    def resolve(to, **k):
        resolved.append(to)
        return {"circuit": f"{OWN}/{to}", "hub": None, "how": "peer directory"}
    monkeypatch.setattr(mod.addressing, "resolve", resolve)
    posted = []
    failing = set()

    def post(msg, **k):
        if any(msg.get("to", "").endswith("/" + f) for f in failing):
            raise mod.delivery.TransportError("hub refused (fixture)")
        posted.append(msg)
        return 7
    monkeypatch.setattr(mod.transport, "termlink_transport", post)
    monkeypatch.setattr(mod.transport, "probe_hub", lambda hub, **k: mod.delivery.ProbeResult(True))
    monkeypatch.setattr(mod, "reader_proof", lambda topic, hub, **k: ("proven", "fixture reader"))
    mod._posted, mod._failing, mod._resolved = posted, failing, resolved
    return mod


def _run(cli, capsys, argv):
    rc = cli.main(["send", *argv])
    return rc, capsys.readouterr()


def test_repeated_to_sends_once_per_recipient(cli, capsys):
    rc, cap = _run(cli, capsys, ["--to", "a", "--to", "b", "--to", "c",
                                 "--conversation", "pkg-1", "--body", "hello all"])
    assert rc == 0, cap
    assert [m["to"] for m in cli._posted] == [f"{OWN}/a", f"{OWN}/b", f"{OWN}/c"]
    assert {m["conversation_id"] for m in cli._posted} == {"pkg-1"}
    assert {m["body"] for m in cli._posted} == {"hello all"}
    assert len({m["client_msg_id"] for m in cli._posted}) == 3
    verdicts = [ln for ln in cap.out.splitlines() if "delivered:" in ln and "->" in ln]
    assert len(verdicts) == 3, cap.out
    for r, ln in zip("abc", verdicts):
        assert ln.startswith(f"[to {r}] delivered:"), ln


def test_comma_separated_and_duplicates(cli, capsys):
    rc, cap = _run(cli, capsys, ["--to", "a,b", "--to", "b", "--to", " a ,c",
                                 "--conversation", "pkg-2", "--body", "x"])
    assert rc == 0, cap
    assert [m["to"] for m in cli._posted] == [f"{OWN}/a", f"{OWN}/b", f"{OWN}/c"]


def test_failing_recipient_nonzero_others_still_sent(cli, capsys):
    cli._failing.add("b")
    rc, cap = _run(cli, capsys, ["--to", "a", "--to", "b", "--to", "c",
                                 "--conversation", "pkg-3", "--body", "x"])
    assert rc != 0
    assert [m["to"] for m in cli._posted] == [f"{OWN}/a", f"{OWN}/c"]
    assert any(ln.startswith("[to b] NOT delivered:") for ln in cap.out.splitlines()), cap.out
    assert "b" in cap.err or "b" in cap.out.splitlines()[-1]


@pytest.mark.parametrize("extra", [["--in-reply-to", "abc123"],
                                   ["--urgent", "--urgent-reason", "outage"]])
def test_group_refuses_per_message_options(cli, capsys, extra):
    rc, cap = _run(cli, capsys, ["--to", "a", "--to", "b", "--body", "x", *extra])
    assert rc == 2
    assert cli._posted == [] and cli._resolved == []
    assert "more than one recipient" in cap.err


def test_json_one_object_per_recipient(cli, capsys):
    rc, cap = _run(cli, capsys, ["--to", "a,b", "--body", "x", "--conversation", "c", "--json"])
    assert rc == 0
    rows = [json.loads(ln) for ln in cap.out.splitlines() if ln.startswith("{")]
    assert [r["to"] for r in rows] == ["a", "b"]
    assert all(r["verdict"] == "delivered" for r in rows)


def test_single_to_unchanged(cli, capsys):
    rc, cap = _run(cli, capsys, ["--to", "a", "--body", "x"])
    assert rc == 0
    assert cap.out.splitlines()[0].startswith("delivered:"), cap.out
    assert "[to " not in cap.out
    assert cli._posted[0]["conversation_id"] == "consult-a"


def test_help_says_repeatable(cli, capsys):
    with pytest.raises(SystemExit):
        cli.main(["send", "--help"])
    assert "more than once" in capsys.readouterr().out
