"""T-5524: `dm.stale()` must not report rails this project may never drain.

Origin: 150-skills-manager (their T-540, msg 9362e291). Their identity is host-shared by
4 sessions; `pending()` refuses to drain such rails (T-4252) and `--mark-read` takes only
`inbox:` topics, yet `stale()` counted the 620/65/3/2 unread posts as this project's
backlog: a permanent `fw doctor` / audit WARN with no supported clear. The hub is faked.
"""
import datetime
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.sidecar import dm, inbox  # noqa: E402

HOST_FP = "hostfp"
OWN_FP = "ownfp"
HOST_RAIL = {"name": f"dm:peer:{HOST_FP}", "count": 1, "latest_offset": 0}
OWN_RAIL = {"name": f"dm:peer:{OWN_FP}", "count": 1, "latest_offset": 0}
OLD_MS = 1_700_000_000_000
NOW = datetime.datetime(2026, 12, 4, tzinfo=datetime.timezone.utc)
IDENT_ENV = ("TERMLINK_IDENTITY_FILE", "TERMLINK_AGENT_ID", "TERMLINK_IDENTITY_DIR",
             "FW_SIDECAR_IDENTITY_FP")


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    for k in IDENT_ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(inbox.outbox, "_root", lambda: tmp_path)
    monkeypatch.setattr(dm, "legacy_host_fingerprint", lambda *a, **k: None)
    return tmp_path


def _reader(name, cursor, limit=100):
    return [{"offset": 0, "msg_type": "chat", "sender_id": "peer", "payload_b64": "",
             "ts": OLD_MS}][cursor:]


def _stale(**kw):
    return dm.stale(min_age_hours=24, reader=_reader, now=NOW, **kw)


def test_stale_is_empty_under_host_shared_identity(project, monkeypatch):
    monkeypatch.setattr(dm, "identity_is_host_shared", lambda *a, **k: True)
    monkeypatch.setattr(dm, "identity_fingerprint", lambda *a, **k: HOST_FP)
    assert _stale(lister=lambda: [HOST_RAIL]) == []


def test_stale_and_pending_share_one_decision(project, monkeypatch):
    monkeypatch.setattr(dm, "identity_is_host_shared", lambda *a, **k: True)
    monkeypatch.setattr(dm, "identity_fingerprint", lambda *a, **k: HOST_FP)
    assert dm.drain_key() is None
    monkeypatch.setattr(dm, "identity_is_host_shared", lambda *a, **k: False)
    monkeypatch.setattr(dm, "identity_fingerprint", lambda *a, **k: OWN_FP)
    assert dm.drain_key() == OWN_FP
    assert dm.drain_key("explicit") == "explicit"


def test_stale_still_warns_for_own_identity(project, monkeypatch):
    monkeypatch.setattr(dm, "identity_is_host_shared", lambda *a, **k: False)
    monkeypatch.setattr(dm, "identity_fingerprint", lambda *a, **k: OWN_FP)
    rows = _stale(lister=lambda: [OWN_RAIL])
    assert [r["topic"] for r in rows] == [OWN_RAIL["name"]]


def test_stale_with_explicit_key_still_warns_under_shared_identity(project, monkeypatch):
    monkeypatch.setattr(dm, "identity_is_host_shared", lambda *a, **k: True)
    monkeypatch.setattr(dm, "identity_fingerprint", lambda *a, **k: HOST_FP)
    rows = _stale(key=HOST_FP, lister=lambda: [HOST_RAIL])
    assert [r["topic"] for r in rows] == [HOST_RAIL["name"]]


def test_stale_skips_transition_host_rails_pending_never_drains(project, monkeypatch):
    """T-4531 keeps the old host rails in view but never drains them; stale() agrees."""
    monkeypatch.setattr(dm, "identity_is_host_shared", lambda *a, **k: False)
    monkeypatch.setattr(dm, "identity_fingerprint", lambda *a, **k: OWN_FP)
    monkeypatch.setattr(dm, "legacy_host_fingerprint", lambda *a, **k: HOST_FP)
    rows = _stale(lister=lambda: [HOST_RAIL, OWN_RAIL])
    assert [r["topic"] for r in rows] == [OWN_RAIL["name"]]
