"""T-5637: the Watchtower terminal is off unless TERMINAL_ENABLED is 1.

Off (the default): the socket handlers spawn and attach nothing, the terminal
socket connection is refused, every /api/sessions and /api/termlink/sessions
route answers 403 naming the setting, /terminal renders a disabled page with the
enable command, and the menu has no Terminal entry. On: behaviour as before.

No real shell is opened: spawn_pty, attach_termlink and the session adapters are
replaced by stubs that only record the call.
"""
import os
from pathlib import Path

import pytest

os.environ.setdefault("PROJECT_ROOT", str(Path(__file__).resolve().parents[2]))

from web.app import app  # noqa: E402
from web import terminal as term_mgr  # noqa: E402
from web.blueprints import terminal as term_bp  # noqa: E402

TOKEN = "t5637-csrf"


@pytest.fixture
def calls(monkeypatch):
    rec = []
    monkeypatch.setattr(term_mgr, "spawn_pty", lambda sid: rec.append(("spawn", sid)))
    monkeypatch.setattr(term_mgr, "attach_termlink",
                        lambda sid, name: rec.append(("attach", sid, name)))

    class _Stub:
        name = "local"

        def capabilities(self):
            return {}

        def spawn(self, config):
            rec.append(("adapter-spawn",))
            return {"pid": 4242, "fd": None}

        def kill(self, handle):
            rec.append(("adapter-kill",))

    monkeypatch.setattr(term_bp, "_get_adapter", lambda name: _Stub())
    return rec


def _set(monkeypatch, value):
    monkeypatch.setenv("FW_TERMINAL_ENABLED", value)


def _socket():
    return app.extensions["socketio"].test_client(app)


def _http():
    c = app.test_client()
    with c.session_transaction() as s:
        s["_csrf_token"] = TOKEN
    return c


# ---------------------------------------------------------------- off (default)

def test_default_is_off(monkeypatch):
    monkeypatch.delenv("FW_TERMINAL_ENABLED", raising=False)
    from web import terminal_gate
    monkeypatch.setattr(terminal_gate, "_project_root", lambda: Path("/nonexistent-t5637"))
    assert terminal_gate.terminal_enabled() is False


def test_off_socket_connect_refused_and_nothing_spawned(monkeypatch, calls):
    _set(monkeypatch, "0")
    client = _socket()
    assert not client.is_connected()
    assert calls == []


def test_off_socket_handlers_spawn_and_attach_nothing(monkeypatch, calls):
    # Even a client that connected while the setting was 1 gets nothing once it is 0.
    _set(monkeypatch, "1")
    client = _socket()
    assert client.is_connected()
    _set(monkeypatch, "0")
    client.emit("create_session", {"session_id": "s-off"})
    client.emit("attach_termlink", {"session_id": "s-off2", "tl_name": "x"})
    client.emit("pty_input", {"session_id": "s-off", "input": "id\n"})
    assert calls == []
    client.disconnect()


def test_off_api_routes_answer_403_naming_the_setting(monkeypatch, calls):
    _set(monkeypatch, "0")
    c = _http()
    h = {"X-CSRF-Token": TOKEN}
    responses = [
        c.post("/api/sessions", json={"profile": "local-bash"}, headers=h),
        c.get("/api/sessions"),
        c.get("/api/sessions/abc"),
        c.delete("/api/sessions/abc", headers=h),
        c.get("/api/sessions/profiles"),
        c.get("/api/termlink/sessions"),
    ]
    for r in responses:
        assert r.status_code == 403, r.request.path
        assert "TERMINAL_ENABLED" in r.get_json()["error"]
    assert calls == []


def test_off_terminal_page_is_disabled_page_with_enable_command(monkeypatch):
    _set(monkeypatch, "0")
    html = app.test_client().get("/terminal").get_data(as_text=True)
    assert "config set TERMINAL_ENABLED 1" in html
    assert "bin/fw config set TERMINAL_ENABLED 1" in html  # framework repo path, never bare fw
    assert "xterm" not in html.lower()
    assert "socket.io" not in html


def test_off_nav_has_no_terminal_entry(monkeypatch):
    _set(monkeypatch, "0")
    html = app.test_client().get("/project").get_data(as_text=True)
    assert 'href="/terminal"' not in html
    with app.test_request_context("/"):
        from web.shared import palette_destinations
        assert "/terminal" not in [d["url"] for d in palette_destinations()]


# ---------------------------------------------------------------- on

def test_on_socket_create_and_attach_work_as_before(monkeypatch, calls):
    _set(monkeypatch, "1")
    client = _socket()
    assert client.is_connected()
    client.emit("create_session", {"session_id": "s-on"})
    client.emit("attach_termlink", {"session_id": "s-on2", "tl_name": "tl"})
    assert ("spawn", "s-on") in calls
    assert ("attach", "s-on2", "tl") in calls
    monkeypatch.setattr(term_mgr, "kill_pty", lambda sid: None)
    client.disconnect()


def test_on_api_post_sessions_creates(monkeypatch, calls):
    _set(monkeypatch, "1")
    c = _http()
    r = c.post("/api/sessions", json={"profile": "local-bash"},
               headers={"X-CSRF-Token": TOKEN})
    assert r.status_code == 201
    assert ("adapter-spawn",) in calls
    term_bp._get_registry().delete(r.get_json()["id"])
    assert c.get("/api/sessions").status_code == 200


def test_on_terminal_page_and_nav(monkeypatch):
    _set(monkeypatch, "1")
    c = app.test_client()
    html = c.get("/terminal").get_data(as_text=True)
    assert "socket.io" in html
    assert 'href="/terminal"' in c.get("/project").get_data(as_text=True)
