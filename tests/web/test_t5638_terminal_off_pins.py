"""T-5638: loose ends of T-5637 (terminal off by default behind TERMINAL_ENABLED).

1. A Terminal pin saved in the top bar before the terminal was turned off is not
   shown while TERMINAL_ENABLED is 0 (same rule as the menu entry), is kept in the
   prefs file, and shows again when the setting is 1. The disabled page offers no
   pin toggle, and the toggle route refuses to pin it while off.
2. The Playwright `require_terminal` probe tells "off" (the T-5637 403) from "on".

No terminal is opened: only the page, the prefs file and the classifier are used.
"""
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PROJECT_ROOT", str(ROOT))

from web.app import app  # noqa: E402
from web.blueprints import settings as S  # noqa: E402
from web.terminal_gate import DISABLED_REASON, ENDPOINT  # noqa: E402
from tests.playwright import terminal_state  # noqa: E402

UID = "b" * 32
TOKEN = "t5638-csrf"


@pytest.fixture
def prefs(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "PREFS_DIR", tmp_path / "user-preferences")
    S._save_prefs(UID, {"pins": ["tasks.tasks", ENDPOINT]})
    return tmp_path


def _client():
    c = app.test_client()
    with c.session_transaction() as s:
        s["wt_uid"] = UID
        s["_csrf_token"] = TOKEN
    return c


def _pin_strip(html):
    m = re.search(r'<span id="wt-pins"[^>]*>(.*?)</li>', html, re.S)
    assert m, "top-bar pin strip #wt-pins not rendered"
    return m.group(1)


def test_saved_terminal_pin_hidden_while_off(prefs, monkeypatch):
    monkeypatch.setenv("FW_TERMINAL_ENABLED", "0")
    html = _client().get("/tasks").get_data(as_text=True)
    strip = _pin_strip(html)
    assert 'href="/tasks"' in strip, "the other pin must still show"
    assert "/terminal" not in strip, "terminal pin shown while TERMINAL_ENABLED=0"
    # kept on disk, so it returns when the terminal is turned on again
    assert ENDPOINT in S._load_prefs(UID)["pins"]


def test_saved_terminal_pin_shown_while_on(prefs, monkeypatch):
    monkeypatch.setenv("FW_TERMINAL_ENABLED", "1")
    strip = _pin_strip(_client().get("/tasks").get_data(as_text=True))
    assert 'href="/terminal"' in strip


def test_toggling_another_pin_while_off_keeps_the_terminal_pin(prefs, monkeypatch):
    monkeypatch.setenv("FW_TERMINAL_ENABLED", "0")
    with app.test_request_context("/"):
        from flask import session

        session["wt_uid"] = UID
        assert S._toggle_pin("arcs.arcs_index") is True
    assert ENDPOINT in S._load_prefs(UID)["pins"]


def test_disabled_page_offers_no_pin_toggle_and_route_refuses(prefs, monkeypatch):
    monkeypatch.setenv("FW_TERMINAL_ENABLED", "0")
    with app.test_request_context("/"):
        from flask import session

        session["wt_uid"] = UID
        assert S.pin_state_for(ENDPOINT) is None
        with pytest.raises(ValueError):
            S._toggle_pin(ENDPOINT)
    monkeypatch.setenv("FW_TERMINAL_ENABLED", "1")
    with app.test_request_context("/"):
        from flask import session

        session["wt_uid"] = UID
        state = S.pin_state_for(ENDPOINT)
        assert state is not None and state["pinned"] is True


def test_disabled_page_breadcrumb_is_architecture_terminal(prefs, monkeypatch):
    """Decision (T-5638): the page keeps its real place, Architecture > Terminal."""
    monkeypatch.setenv("FW_TERMINAL_ENABLED", "0")
    html = _client().get("/terminal").get_data(as_text=True)
    assert "The web terminal is turned off" in html
    crumb = re.search(r'<nav[^>]*breadcrumb[^>]*>(.*?)</nav>', html, re.S | re.I)
    assert crumb, "breadcrumb not rendered"
    text = re.sub(r"<[^>]+>", " ", crumb.group(1))
    assert "Architecture" in text and "Terminal" in text


@pytest.mark.parametrize("status,body,expected", [
    (403, '{"error": "%s"}' % DISABLED_REASON, "off"),
    (200, "[]", "on"),
    (403, '{"error": "CSRF token missing"}', "on"),
    (None, "", "unknown"),
])
def test_playwright_probe_classifies(status, body, expected):
    assert terminal_state.classify(status, body) == expected


def test_playwright_probe_against_a_disabled_app(monkeypatch):
    """The probe path really is refused with the T-5637 reason while off."""
    monkeypatch.setenv("FW_TERMINAL_ENABLED", "0")
    r = app.test_client().get(terminal_state.PROBE_PATH)
    assert terminal_state.classify(r.status_code, r.get_data(as_text=True)) == "off"
