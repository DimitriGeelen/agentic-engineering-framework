"""T-5504 (T-4012 GO, IW-3..IW-7) — the rules around an urgent peer message.

One test (at least) per rule, plus the cap boundary and the dead-letter -> operator
list path. Every ledger lives in tmp_path; no sidecar message is sent and no push is
made: transports, notifiers and the injector's runner are stubs.
"""

import importlib
import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
T0 = datetime(2026, 12, 4, 9, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def sc(tmp_path, monkeypatch):
    (tmp_path / ".context").mkdir()
    monkeypatch.setenv("FRAMEWORK_ROOT", str(REPO))
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("FW_SIDECAR_AGENT_ID", "urgent-test")
    monkeypatch.setenv("FW_SIDECAR_HUB_ID", "cacc73ea32b121dd")
    monkeypatch.setenv("FW_SIDECAR_HOST", "host107.ring20.lan")
    monkeypatch.delenv("FW_REVIEW_WORKER", raising=False)
    monkeypatch.delenv("FW_SIDECAR_NOTIFY_CMD", raising=False)
    import lib.sidecar.outbox as outbox
    import lib.sidecar.delivery as delivery
    import lib.sidecar.inbox as inbox
    import lib.sidecar.receiver as receiver
    import lib.sidecar.retry as retry
    import lib.sidecar.waiting as waiting
    import lib.sidecar.urgent as urgent
    for m in (outbox, delivery, inbox, receiver, retry, waiting, urgent):
        importlib.reload(m)
    waiting.epoch()
    assert str(urgent._dir()).startswith(str(tmp_path))
    return {"outbox": outbox, "delivery": delivery, "receiver": receiver, "retry": retry,
            "waiting": waiting, "urgent": urgent, "root": tmp_path}


def _agent_env(monkeypatch, on: bool):
    if on:
        monkeypatch.setenv("CLAUDECODE", "1")
    else:
        monkeypatch.delenv("CLAUDECODE", raising=False)
        monkeypatch.delenv("AI_AGENT", raising=False)


# ── IW-4: who may mark urgent ────────────────────────────────────────────────

def test_rule4_urgent_needs_a_named_reason_class(sc):
    u = sc["urgent"]
    with pytest.raises(u.UrgentRefusal, match="--urgent-reason"):
        u.gate_send("a", None)
    with pytest.raises(u.UrgentRefusal):
        u.gate_send("a", "because")
    assert u.gate_send("a", "alarm")["reason"] == "outage"
    for cls in u.REASON_CLASSES:
        assert u.gate_send("a", cls)["urgent"] is True


def test_rule4_cap_boundary_third_ok_fourth_downgraded(sc):
    u = sc["urgent"]
    for n in range(3):
        d = u.gate_send("agentA", "security", now=T0)
        assert d["urgent"] is True and d["warning"] is None, n
        u.record_send("agentA", "peer", f"m{n}", d, now=T0)
    fourth = u.gate_send("agentA", "security", now=T0)
    assert fourth["urgent"] is False and "cap is 3" in fourth["warning"]
    u.record_send("agentA", "peer", "m3", fourth, now=T0)
    # another sender is not affected; the next UTC day resets the count
    assert u.gate_send("agentB", "security", now=T0)["urgent"] is True
    assert u.gate_send("agentA", "security", now=T0 + timedelta(days=1))["urgent"] is True
    lines = u.audit_lines(days=36500)
    assert sum("DOWNGRADED" in ln for ln in lines) == 1 and len(lines) == 4


def test_rule4_cli_refuses_without_reason_and_downgrades_fourth(sc, monkeypatch, capsys):
    import lib.sidecar_cli as cli
    importlib.reload(cli)
    sent = []

    def fake_send(entry, **kw):
        sent.append(kw)
        return {"client_msg_id": f"id{len(sent)}", "state": cli.direct.RECEIVED}
    monkeypatch.setattr(cli.lifecycle, "lookup", lambda name: {"url": "http://stub"})
    monkeypatch.setattr(cli.direct, "send", fake_send)
    assert cli.main(["send", "--to", "peer", "--body", "x", "--urgent"]) == 2
    assert sent == [] and "REFUSED" in capsys.readouterr().err
    for _ in range(4):
        assert cli.main(["send", "--to", "peer", "--body", "x", "--urgent",
                         "--urgent-reason", "operator-waiting"]) == 0
    assert [s["urgent"] for s in sent] == [True, True, True, False]
    assert sent[0]["urgent_reason"] == "operator-waiting"
    assert "sent NORMAL" in capsys.readouterr().err
    rows = sc["urgent"]._read(sc["urgent"].sends_path())
    assert [r["granted"] for r in rows] == [True, True, True, False]


def test_rule4_reason_class_rides_the_hub_metadata(sc):
    # `sc` pins FW_SIDECAR_HUB_ID and an empty project root: no live hub (T-5644)
    from lib.sidecar import termlink_transport as tt
    argv = tt.build_post_command({"client_msg_id": "c1", "from": "a", "to": "b",
                                  "conversation_id": "cv", "body": "hi", "urgent": True,
                                  "urgent_reason": "security"}, binary="termlink")
    assert "urgent=1" in argv and "urgent_reason=security" in argv
    assert any("cacc73ea32b121dd" in a for a in argv), argv


def test_rule4_needs_no_live_hub(tmp_path):
    """T-5644: rule 4 must not depend on this host's TermLink hub or hub-id cache.
    node1 (no hub) failed it with `hub fingerprint unreadable`. Run it with no
    termlink on PATH, no FW_SIDECAR_HUB_ID and an empty project root."""
    import os
    import shutil
    import subprocess
    import sys
    env = {k: v for k, v in os.environ.items() if not k.startswith("FW_SIDECAR_")}
    env["PATH"] = os.pathsep.join(
        d for d in env.get("PATH", "").split(os.pathsep)
        if d and not shutil.which("termlink", path=d))
    env.update(PROJECT_ROOT=str(tmp_path), HOME=str(tmp_path))
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
         f"{__file__}::test_rule4_reason_class_rides_the_hub_metadata"],
        cwd=str(REPO), env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-1000:]


# ── IW-7: incoming urgent mail follows the same rules ────────────────────────

def test_rule7_inbound_cap_at_store_time(sc):
    r = sc["receiver"]
    for n in range(4):
        ok, err = r.store_message(f"in-{n}", {"client_msg_id": f"in-{n}", "from": "loud-peer",
                                              "body": "x", "urgent": True,
                                              "urgent_reason": "outage"})
        assert ok, err
    stored = [r.read_message(f"in-{n}") for n in range(4)]
    assert [m["urgent"] for m in stored] == [True, True, True, False]
    assert "daily urgent cap" in stored[3]["urgent_downgraded"]
    assert stored[0]["urgent_reason"] == "outage"
    # a redelivery of the same message is still idempotent
    ok, _ = r.store_message("in-3", {"client_msg_id": "in-3", "from": "loud-peer", "body": "x",
                                     "urgent": True, "urgent_reason": "outage"})
    assert ok
    # an older sender with no class keeps urgency, recorded unclassified
    r.store_message("old-1", {"client_msg_id": "old-1", "from": "old-peer", "body": "x",
                              "urgent": True})
    assert r.read_message("old-1")["urgent_reason"] == "unclassified"


# ── IW-3: urgent unread 15 min -> one push + operator list ───────────────────

def test_rule3_outbound_urgent_unread_pushed_once_after_15_min(sc):
    ob, w = sc["outbox"], sc["waiting"]
    cid = ob.write_message(from_id="urgent-test", to="peer", body="DNS down",
                           conversation_id="alarm", urgent=True, urgent_reason="outage")
    now = datetime.now(timezone.utc)
    pushes = []
    notifier = lambda title, body, url="": pushes.append((title, body)) or "sent"  # noqa: E731
    assert w.escalate(now + timedelta(minutes=14), notifier=notifier) == []
    assert [i["id"] for i in sc["urgent"].unread_urgent(now + timedelta(minutes=14))] == []
    rows = w.escalate(now + timedelta(minutes=16), notifier=notifier)
    assert [r["level"] for r in rows] == [w.LEVEL_URGENT] and len(pushes) == 1
    assert pushes[0][0].startswith("URGENT message")
    w.escalate(now + timedelta(minutes=30), notifier=notifier)
    w.escalate(now + timedelta(hours=5), notifier=notifier)   # past warn: still no 2nd urgent push
    assert len(pushes) == 1
    listed = sc["urgent"].unread_urgent(now + timedelta(minutes=16))
    assert [i["id"] for i in listed] == [cid]


def test_rule3_rule7_inbound_no_recipient_push_counts_as_the_one_push(sc):
    r, w = sc["receiver"], sc["waiting"]
    r.store_message("in-u", {"client_msg_id": "in-u", "from": "peer", "body": "breach",
                             "urgent": True, "urgent_reason": "security"})
    r.record_event("in-u", w.WAITING, reason="no live recipient")
    pushes = []
    notifier = lambda title, body, url="": pushes.append(title) or "sent"  # noqa: E731
    now = datetime.now(timezone.utc)
    w.escalate(now, notifier=notifier)                       # at once: no recipient
    w.escalate(now + timedelta(minutes=16), notifier=notifier)
    assert len(pushes) == 1
    levels = [x["level"] for x in w._read(w.escalations_path())]
    assert w.LEVEL_URGENT in levels       # recorded, as covered by the warn push


def test_rule3_operator_pending_lists_unread_urgent(sc, monkeypatch):
    import lib.operator_pending as op
    importlib.reload(op)
    monkeypatch.setattr(op, "_base_url", lambda: "")
    sc["outbox"].write_message(from_id="urgent-test", to="peer", body="x",
                               conversation_id="alarm", urgent=True, urgent_reason="outage")
    monkeypatch.setattr(sc["urgent"], "unread_urgent",
                        lambda now=None: [{"side": "outbound", "id": "abc", "peer": "peer",
                                           "conversation_id": "alarm", "age_s": 1000,
                                           "state": "sent", "urgent": True}])
    data = {"inceptions": [], "reviews": [], "runmes": [], "paid_proposals": [],
            "waiting_on_agent": 0, "urgent_unread": op.urgent_unread(), "dead_letters": []}
    text = op.render(data)
    assert "Urgent peer messages unread 15+ min" in text and "abc" in text


# ── IW-5: urgent into a busy session surfaces at the end of the tool call ────

def test_rule5_injector_marks_busy_and_never_interrupts(sc, monkeypatch):
    import lib.sidecar.inject as inject
    import lib.sidecar.lifecycle as lifecycle
    import lib.sidecar.adapter as adapter
    importlib.reload(inject)
    r = sc["receiver"]
    r.store_message("u1", {"client_msg_id": "u1", "from": "peer", "body": "now",
                           "urgent": True, "urgent_reason": "outage"})
    r.store_message("n1", {"client_msg_id": "n1", "from": "peer", "body": "later"})
    monkeypatch.setattr(lifecycle, "inject_enabled", lambda: True)
    monkeypatch.setattr(adapter, "clear_session_ready", lambda sid: None)
    monkeypatch.setattr(inject, "choose_target", lambda urgent, runner=None, input_state=None: (
        {"ready": False, "termlink_session": "tl-1", "session_id": "S1", "route": "termlink"},
        "urgent bypass"))
    calls = []

    class P:
        returncode, stderr, stdout = 0, "", ""
    report = inject.deliver_pending("test", runner=lambda argv, **kw: calls.append(argv) or P())
    assert report["injected"] == ["u1"]            # busy: only the urgent one
    assert sc["urgent"].busy_markers() == ["u1"]
    typed = " ".join(" ".join(a) for a in calls)
    for key in ("Escape", "C-c", "\x1b", "\x03", "signal"):
        assert key not in typed


def test_rule5_post_tool_surfaces_only_in_the_claiming_session(sc, monkeypatch):
    import lib.sidecar.hooks as hooks
    import lib.sidecar.inject as inject
    import lib.sidecar.adapter as adapter
    importlib.reload(inject)
    importlib.reload(hooks)
    r = sc["receiver"]
    r.store_message("u2", {"client_msg_id": "u2", "from": "peer", "conversation_id": "alarm",
                           "body": "OneDev unreachable", "urgent": True,
                           "urgent_reason": "outage"})
    inject._write_claim("u2", datetime.now(timezone.utc),
                        {"session_id": "S1", "termlink_session": "tl-1"})
    sc["urgent"].mark_busy_inject("u2")
    who = {"sid": "OTHER"}
    monkeypatch.setattr(adapter, "session_identity",
                        lambda hi: {"session_id": who["sid"], "termlink_session": None,
                                    "headless": False})
    out = io.StringIO()
    assert hooks.post_tool({"session_id": "x"}, out=out, spawn=False) == []
    assert out.getvalue() == "" and sc["urgent"].busy_markers() == ["u2"]
    who["sid"] = "S1"
    assert hooks.post_tool({"session_id": "x"}, out=out, spawn=False) == ["u2"]
    payload = json.loads(out.getvalue())["hookSpecificOutput"]
    assert payload["hookEventName"] == "PostToolUse"
    assert "OneDev unreachable" in payload["additionalContext"]
    assert "do not abort" in payload["additionalContext"]
    assert sc["urgent"].busy_markers() == []
    # shown once: the prompt hook's predicate now withholds it from a second surface
    out2 = io.StringIO()
    sc["urgent"].mark_busy_inject("u2")
    assert hooks.post_tool({"session_id": "x"}, out=out2, spawn=False) == []


def test_rule5_hook_script_skips_python_when_nothing_marked(sc):
    import subprocess
    script = REPO / "agents" / "context" / "sidecar-adapter2.sh"
    proc = subprocess.run(["bash", str(script), "post-tool"], input="{}", text=True,
                          capture_output=True, timeout=30,
                          env={"PATH": "/usr/bin:/bin", "PROJECT_ROOT": str(sc["root"]),
                               "FRAMEWORK_ROOT": str(REPO)})
    assert proc.returncode == 0 and proc.stdout == ""


# ── IW-6: no silent dead-letter ──────────────────────────────────────────────

def test_rule6_dead_letter_reaches_operator_list_until_ack(sc, monkeypatch):
    ob, retry, u = sc["outbox"], sc["retry"], sc["urgent"]
    cid = ob.write_message(from_id="urgent-test", to="gone-peer", body="?",
                           conversation_id="lost")
    from lib import retry_ladder
    ob.record_ack(cid, "gone-peer", None, ob.HUB_ACCEPTED,
                  attempts=retry_ladder.max_attempts(False), next_retry_at=None)
    rep = retry.sweep(now=datetime.now(timezone.utc), transport=lambda m: None,
                      probe=lambda h: None, reader=lambda *a: [])
    assert rep["deadlettered"] == 1
    assert [d["client_msg_id"] for d in u.open_dead_letters()] == [cid]

    import lib.operator_pending as op
    importlib.reload(op)
    monkeypatch.setattr(op, "_base_url", lambda: "")
    data = {"inceptions": [], "reviews": [], "runmes": [], "paid_proposals": [],
            "waiting_on_agent": 0, "urgent_unread": [], "dead_letters": op.sidecar_dead_letters()}
    text = op.render(data)
    assert "dead-lettered" in text and cid in text and "sidecar dead-letter ack" in text

    # operator-only: refused under agent control, --dry-run allowed and writes nothing
    _agent_env(monkeypatch, True)
    with pytest.raises(u.OperatorOnly):
        u.close_dead_letter(cid, u.ACK)
    assert u.close_dead_letter(cid, u.ACK, dry_run=True)["dry_run"] is True
    assert len(u.open_dead_letters()) == 1
    _agent_env(monkeypatch, False)
    with pytest.raises(u.UrgentRefusal):
        u.close_dead_letter(cid, u.DROP)            # a drop needs a reason
    u.close_dead_letter(cid[:8], u.ACK, note="seen")
    assert u.open_dead_letters() == []
    # idempotent: a second sweep or record does not re-open it
    assert u.record_dead_letter(cid, to="x", conversation_id=None, reason="r",
                                attempts=1, urgent=False) is None


def test_rule6_cli_ack_is_operator_only(sc, monkeypatch, capsys):
    import lib.sidecar_cli as cli
    importlib.reload(cli)
    u = sc["urgent"]
    u.record_dead_letter("dl-1234567890", to="p", conversation_id="c", reason="ladder-exhausted",
                         attempts=20, urgent=True)
    _agent_env(monkeypatch, True)
    assert cli.main(["dead-letter", "ack", "dl-1234567890",
                     "--from-watchtower"]) == 2
    assert "operator-only" in capsys.readouterr().err
    assert cli.main(["dead-letter", "ack", "dl-1234567890", "--dry-run"]) == 0
    assert cli.main(["dead-letter", "list", "--json"]) == 0
    assert "dl-1234567890" in capsys.readouterr().out


def test_rule6_closure_ledger_is_guarded_from_shell_writes():
    from lib import shell_write_scan as s
    assert "dead-letter-closures.jsonl" in s.LEDGER_NAMES
    assert s.MENTION_RE.search("echo x >> .context/sidecar/urgent/dead-letter-closures.jsonl")
