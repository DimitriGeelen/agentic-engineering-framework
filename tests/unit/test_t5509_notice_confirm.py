"""T-5509 — a notice from a sender with no live receiver is not a CONFIRM_FAILED.

010-termlink test six (be.95): every runme notice logged CONFIRM_FAILED on the
receiving side, because a runme script sends `fw sidecar send --notice` from a
short-lived shell that registers no receiver. A notice expects no receipt, so
the receiver ledger records CONFIRM_NOT_EXPECTED instead. A non-notice message
to a dead sender is still a CONFIRM_FAILED; a notice to a live sender still
gets its receipt.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

from lib.sidecar import direct, hooks, lifecycle, receiver  # noqa: E402


@pytest.fixture
def proj(tmp_path, monkeypatch):
    root = tmp_path / "t5509-b"
    (root / ".context").mkdir(parents=True)
    (root / ".framework.yaml").write_text("project_name: t5509-b\n")
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    monkeypatch.setenv("FW_SIDECAR_REGISTRY_DIR", str(tmp_path / "registry"))
    posts: list[tuple] = []
    monkeypatch.setattr(direct, "post_with_token",
                        lambda entry, path, payload: posts.append((path, payload)) or (200, {"recorded": True}))
    return posts


def _events(mid):
    return [e["event"] for e in receiver.read_events(mid)]


def test_notice_from_sender_without_receiver_is_not_a_failure(proj, monkeypatch):
    monkeypatch.setattr(lifecycle, "lookup", lambda sender: None)
    hooks._confirm("m-notice", {"from": "runme-shell", "notice": True}, "t5509-b")
    events = _events("m-notice")
    assert "CONFIRM_FAILED" not in events
    assert events == ["CONFIRM_NOT_EXPECTED"]
    row = receiver.read_events("m-notice")[-1]
    assert "notice" in row["reason"]
    assert proj == []


def test_notice_with_dead_receiver_entry_is_not_a_failure(proj, monkeypatch):
    monkeypatch.setattr(lifecycle, "lookup", lambda sender: {"live": False})
    hooks._confirm("m-notice2", {"from": "runme-shell", "notice": True}, "t5509-b")
    assert _events("m-notice2") == ["CONFIRM_NOT_EXPECTED"]


def test_message_from_sender_without_receiver_still_fails(proj, monkeypatch):
    monkeypatch.setattr(lifecycle, "lookup", lambda sender: None)
    hooks._confirm("m-msg", {"from": "peer-a"}, "t5509-b")
    assert _events("m-msg") == ["CONFIRM_FAILED"]


def test_notice_to_live_sender_still_sends_receipt(proj, monkeypatch):
    monkeypatch.setattr(lifecycle, "lookup", lambda sender: {"live": True, "url": "x"})
    hooks._confirm("m-live", {"from": "peer-a", "notice": True}, "t5509-b")
    assert _events("m-live") == ["CONFIRM_SENT"]
    assert proj and proj[0][0] == "/ack"
