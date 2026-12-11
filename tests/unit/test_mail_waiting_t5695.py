"""T-5695 — main.mail_waiting per project (TermLink's definition, msg f2c45322).

Pinned here, all with fakes (no termlink, no real notice, no real store):
  - each schema branch: null / {"state":"unknown","why"} / the active episode
  - the 10-minute wait, role mail only, handed-over and dropped mail excluded
  - the reading-main test (held + human prompt within 10 min → null)
  - termlink main status unavailable → unknown form, never null
  - a TermLink-sidecar inbox is READ from its status socket, never recomputed
  - the out-of-band notice: at 30 min, once per episode, at most one per project
    per hour, `sent` only with a receipt, `not confirmed` without, `not available`
    with no channel
  - the negative control: no waiting mail → no signal and no notice
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

from lib.sidecar import mail_waiting as mw  # noqa: E402

PROJECT = "demo-proj"
NOW_MS = 1_800_000_000_000
MIN = 60_000


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


@pytest.fixture
def root(tmp_path):
    r = tmp_path / PROJECT
    (r / ".context" / "sidecar" / "receiver" / "messages").mkdir(parents=True)
    return r


def store(root: Path, mid: str, age_min: float, to=PROJECT, handed=False, dropped=False,
          ready=True):
    d = root / ".context" / "sidecar" / "receiver" / "messages"
    env = {"client_msg_id": mid, "from": "peer", "to": to, "body": "hi",
           "_stored_at": _iso(int(NOW_MS - age_min * MIN))}
    (d / f"{mid}.json").write_text(json.dumps(env))
    if ready:
        (d / f"{mid}.ready").write_text("")
    if handed:
        (d / f"{mid}.pending").write_text(json.dumps({"status": "HANDED_OVER"}))
    if dropped:
        (d / f"{mid}.dropped").write_text("")


def lease(state="held", hha=30, provisional=False, agent=""):
    status = {"state": state, "provisional": provisional, "holder_human_age_s": hha,
              "project": PROJECT, "generation": 3,
              "holder": {"session": "sess-1", "host": "h", "agent": agent}}
    return lambda project: (status, "")


def no_lease(project):
    return None, "termlink not installed"


class Notifier:
    def __init__(self, outcome="sent", receipt="ntfy-abc"):
        self.calls = []
        self.outcome, self.receipt = outcome, receipt

    def __call__(self, title, body):
        self.calls.append((title, body))
        return {"outcome": self.outcome, "receipt": self.receipt}


def tick(root, now_ms=NOW_MS, lease_reader=None, notifier=None):
    return mw.tick(root, PROJECT, now_ms=now_ms, lease_reader=lease_reader or lease("vacant", None),
                   notifier=notifier or Notifier())


# ── schema branches ─────────────────────────────────────────────────────────

def test_null_when_no_mail(root):
    assert mw.compute(root, PROJECT, now_ms=NOW_MS, lease_reader=lease("vacant", None)) is None


def test_null_when_mail_younger_than_10_min(root):
    store(root, "m1", 9.9)
    assert mw.compute(root, PROJECT, now_ms=NOW_MS, lease_reader=lease("vacant", None)) is None


def test_active_after_10_min_with_vacant_lease(root):
    store(root, "m1", 11)
    store(root, "m2", 3)
    v = mw.compute(root, PROJECT, now_ms=NOW_MS, lease_reader=lease("vacant", None))
    assert set(v) == set(mw.ACTIVE_KEYS)
    assert v["count"] == 1 and v["oldest_age_s"] == 660
    assert v["lease_state"] == "vacant" and v["oob"] is None


@pytest.mark.parametrize("state,hha,prov,expect", [
    ("held", 30, False, None),                 # reading main → null
    ("held", 601, False, "held"),              # holder quiet > 10 min
    ("held", None, False, "held"),             # holder's last prompt unknown
    ("held", 30, True, "provisional"),
    ("lapsed", 30, False, "lapsed"),
    ("vacant", None, False, "vacant"),
    ("weird", 30, False, "unknown"),
])
def test_reading_main_test(root, state, hha, prov, expect):
    store(root, "m1", 15)
    v = mw.compute(root, PROJECT, now_ms=NOW_MS, lease_reader=lease(state, hha, prov))
    if expect is None:
        assert v is None
    else:
        assert v["lease_state"] == expect


def test_holder_of_another_agent_is_not_reading(root):
    store(root, "m1", 15)
    v = mw.compute(root, PROJECT, now_ms=NOW_MS, lease_reader=lease("held", 5, agent="other"))
    assert v and v["lease_state"] == "held"


def test_unknown_when_termlink_unavailable(root):
    store(root, "m1", 15)
    v = mw.compute(root, PROJECT, now_ms=NOW_MS, lease_reader=no_lease)
    assert v == {"state": "unknown", "why": "termlink main status unavailable: termlink not installed"}


def test_unknown_when_store_unreadable(tmp_path):
    r = tmp_path / PROJECT
    (r / ".context" / "sidecar" / "receiver").mkdir(parents=True)
    (r / ".context" / "sidecar" / "receiver" / "messages").write_text("not a dir")
    v = mw.compute(r, PROJECT, now_ms=NOW_MS, lease_reader=lease("vacant", None))
    assert v["state"] == "unknown" and "store" in v["why"]


def test_no_store_is_null(tmp_path):
    assert mw.compute(tmp_path, PROJECT, now_ms=NOW_MS, lease_reader=no_lease) is None


@pytest.mark.parametrize("to,role", [
    (PROJECT, True), (None, True), ("", True), ("main", True),
    ("cacc73ea32b121dd/" + PROJECT, True), (PROJECT + "/main", True),
    (PROJECT + "/w-t5695", False), ("cacc73ea32b121dd/" + PROJECT + "/inst", False),
    ("other-project", False),
])
def test_role_address(to, role):
    assert mw.is_role_address(to, PROJECT) is role


def test_instance_handed_dropped_unflagged_excluded(root):
    store(root, "inst", 20, to=PROJECT + "/w-1")
    store(root, "handed", 20, handed=True)
    store(root, "dropped", 20, dropped=True)
    store(root, "torn", 20, ready=False)
    assert mw.compute(root, PROJECT, now_ms=NOW_MS, lease_reader=lease("vacant", None)) is None


# ── episodes ────────────────────────────────────────────────────────────────

def test_episode_persists_through_a_human_prompt_and_clears_on_handover(root):
    store(root, "m1", 15)
    v1 = tick(root, lease_reader=lease("vacant", None))
    assert v1["since_ms"] == NOW_MS and v1["episodes"] == 1
    # The operator prompts: the episode does not clear while the mail waits.
    v2 = tick(root, now_ms=NOW_MS + MIN, lease_reader=lease("held", 5))
    assert v2 and v2["since_ms"] == NOW_MS and v2["lease_state"] == "held"
    # Handed over: clears.
    store(root, "m1", 16, handed=True)
    assert tick(root, now_ms=NOW_MS + 2 * MIN) is None
    assert json.loads(mw.state_path(root).read_text())["episode"] is None


def test_unknown_keeps_episode(root):
    store(root, "m1", 15)
    tick(root)
    v = tick(root, now_ms=NOW_MS + MIN, lease_reader=no_lease)
    # In an episode the lease being unreadable keeps it active with lease_state unknown.
    assert v["lease_state"] == "unknown" and v["since_ms"] == NOW_MS


# ── out-of-band notice ──────────────────────────────────────────────────────

def test_no_notice_before_30_min(root):
    store(root, "m1", 29)
    n = Notifier()
    v = tick(root, notifier=n)
    assert v["oob"] is None and n.calls == []


def test_notice_once_per_episode_with_receipt(root):
    store(root, "m1", 31)
    n = Notifier()
    v = tick(root, notifier=n)
    assert v["oob"] == "sent" and len(n.calls) == 1
    assert PROJECT in n.calls[0][0]
    for i in range(1, 5):
        v = tick(root, now_ms=NOW_MS + i * 20 * MIN, notifier=n)
    assert len(n.calls) == 1 and v["oob"] == "sent"


def test_not_confirmed_without_receipt(root):
    store(root, "m1", 31)
    v = tick(root, notifier=Notifier(outcome="sent", receipt=None))
    assert v["oob"] == "not confirmed"


def test_failed_send_is_not_confirmed(root):
    store(root, "m1", 31)
    v = tick(root, notifier=Notifier(outcome="failed:exit 1", receipt=None))
    assert v["oob"] == "not confirmed"


def test_not_available_without_channel_then_sends_when_configured(root):
    store(root, "m1", 31)
    off = Notifier(outcome="disabled", receipt=None)
    v = tick(root, notifier=off)
    assert v["oob"] == "not available"
    on = Notifier()
    v = tick(root, now_ms=NOW_MS + MIN, notifier=on)
    assert v["oob"] == "sent" and len(on.calls) == 1


def test_hourly_cap_across_episodes(root):
    store(root, "m1", 31)
    n = Notifier()
    tick(root, notifier=n)
    store(root, "m1", 32, handed=True)
    assert tick(root, now_ms=NOW_MS + MIN, notifier=n) is None          # episode 1 ends
    store(root, "m2", 40)
    v = tick(root, now_ms=NOW_MS + 2 * MIN, notifier=n)                # episode 2, 2 min later
    assert v["episodes"] == 2 and v["oob"] is None and len(n.calls) == 1
    v = tick(root, now_ms=NOW_MS + 61 * MIN, notifier=n)               # an hour after notice 1
    assert v["oob"] == "sent" and len(n.calls) == 2


def test_negative_control_no_signal_no_notice(root):
    # Role mail handed over, and fresh mail: nothing waits 10 minutes.
    store(root, "m1", 120, handed=True)
    store(root, "m2", 2)
    n = Notifier()
    for i in range(4):          # m2 stays under 10 minutes old
        assert tick(root, now_ms=NOW_MS + i * 2 * MIN, notifier=n) is None
    assert n.calls == []
    assert not mw.state_path(root).exists() or json.loads(
        mw.state_path(root).read_text())["episode"] is None


def test_negative_control_reading_main_no_notice(root):
    store(root, "m1", 45)
    n = Notifier()
    assert tick(root, lease_reader=lease("held", 60), notifier=n) is None
    assert n.calls == []


# ── TermLink sidecar inbox: read, never recomputed ──────────────────────────

def test_sidecar_missing_socket_is_unknown(tmp_path):
    v = mw.sidecar_value("absent-agent", sock_dir=tmp_path, runner=None)
    assert v["state"] == "unknown" and "socket" in v["why"]


def test_sidecar_value_read_from_status(tmp_path):
    sock = tmp_path / "agent-x.status.sock"
    sock.write_text("")
    seen = {}
    payload = {"count": 2, "oldest_age_s": 900, "holder": None, "holder_human_age_s": None,
               "lease_state": "vacant", "since_ms": 1, "oob": "not available", "episodes": 1}

    def runner(argv, **kw):
        seen["argv"], seen["env"] = argv, kw.get("env")
        out = json.dumps({"main": {"mail_waiting": payload, "lease": {"project": "px"}}})
        return subprocess.CompletedProcess(argv, 0, out, "")

    v, project = mw.sidecar_read("agent-x", sock_dir=tmp_path, runner=runner)
    assert v == payload and project == "px"
    assert seen["argv"][-3:] == ["sidecar", "status", "--json"]
    assert seen["env"]["TERMLINK_SIDECAR_STATUS_SOCKET"] == str(sock)


@pytest.mark.parametrize("rc,out,frag", [
    (1, "", "exit 1"), (0, "not json", "JSON"), (0, json.dumps({"main": {}}), "no main.mail_waiting"),
])
def test_sidecar_unreadable_status_is_unknown(tmp_path, rc, out, frag):
    (tmp_path / "a.status.sock").write_text("")
    runner = lambda argv, **kw: subprocess.CompletedProcess(argv, rc, out, "")  # noqa: E731
    v = mw.sidecar_value("a", sock_dir=tmp_path, runner=runner)
    assert v["state"] == "unknown" and frag in v["why"]


def test_sidecar_null_passes_through(tmp_path):
    (tmp_path / "a.status.sock").write_text("")
    out = json.dumps({"main": {"mail_waiting": None}})
    runner = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, out, "")  # noqa: E731
    assert mw.sidecar_value("a", sock_dir=tmp_path, runner=runner) is None


# ── host snapshot (what Watchtower shows) ───────────────────────────────────

def test_snapshot_lists_registry_projects_read_only(root, tmp_path, monkeypatch):
    reg = tmp_path / "reg"
    reg.mkdir()
    (reg / "demo.json").write_text(json.dumps({"agent": PROJECT, "project_root": str(root)}))
    (reg / "gone.json").write_text(json.dumps({"agent": "x", "project_root": str(tmp_path / "nope")}))
    monkeypatch.setenv("FW_SIDECAR_REGISTRY_DIR", str(reg))
    store(root, "m1", 31)
    snap = mw.host_snapshot(now_ms=NOW_MS, lease_reader=lease("vacant", None),
                            sock_dir=tmp_path / "nosocks", runner=None)
    rows = {r["project"]: r for r in snap["projects"]}
    assert set(rows) == {PROJECT}
    assert rows[PROJECT]["mail_waiting"]["count"] == 1
    assert rows[PROJECT]["mail_waiting"]["oob"] is None      # view never notifies
    assert not mw.state_path(root).exists()                   # and never writes
    assert snap["sidecars"] == []


# ── wired into the watcher's periodic tick ──────────────────────────────────

def test_watcher_tick_runs_mail_waiting(monkeypatch):
    from lib.sidecar import direct, inject, waiting, watcher
    monkeypatch.setattr(watcher, "ingest_hub", lambda *a, **k: {})
    monkeypatch.setattr(inject, "deliver_pending", lambda **k: {})
    monkeypatch.setattr(direct, "escalate_expired", lambda: [])
    monkeypatch.setattr(waiting, "escalate", lambda: [])
    monkeypatch.setattr(watcher, "self_probe", lambda: {"ok": True, "at": "now"})
    monkeypatch.setattr(watcher, "write_liveness", lambda *a, **k: None)
    monkeypatch.setattr(watcher, "_log_tick", lambda *a, **k: None)
    calls = []
    active = {"count": 1, "oldest_age_s": 700}
    monkeypatch.setattr(mw, "tick", lambda: calls.append(1) or active)
    rep = watcher.run_tick(1, 30.0)
    assert calls == [1] and rep["mail_waiting"] == active

    def boom():
        raise RuntimeError("x")
    monkeypatch.setattr(mw, "tick", boom)
    rep = watcher.run_tick(2, 30.0)
    assert "RuntimeError" in rep["mail_waiting_error"]


# ── Watchtower: page + JSON route show the same values ──────────────────────

def test_watchtower_page_and_json(monkeypatch):
    from web.app import app
    from web.blueprints import mail_waiting as bpmod
    active = {"count": 2, "oldest_age_s": 2400, "holder": "s@h", "holder_human_age_s": None,
              "lease_state": "lapsed", "since_ms": NOW_MS, "oob": "not confirmed", "episodes": 1}
    snap = {"generated_at_ms": NOW_MS, "projects": [
        {"project": "p-active", "root": "/x", "source": "framework-receiver", "mail_waiting": active},
        {"project": "p-none", "root": "/y", "source": "framework-receiver", "mail_waiting": None},
        {"project": "p-unk", "root": "/z", "source": "framework-receiver",
         "mail_waiting": {"state": "unknown", "why": "termlink main status unavailable: x"}}],
        "sidecars": [{"agent": "sc", "project": "p9", "source": "termlink-sidecar",
                      "mail_waiting": {"state": "unknown", "why": "not computed yet"}}]}
    monkeypatch.setattr(mw, "host_snapshot", lambda **k: dict(snap))
    bpmod._CACHE.clear()
    c = app.test_client()
    page = c.get("/mail-waiting")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "2 messages" in html and "40 min" in html and "not confirmed" in html
    assert "No mail waiting" in html and "termlink main status unavailable" in html
    data = c.get("/api/mail-waiting").get_json()
    assert data["projects"] == {"p-active": active, "p-none": None,
                                "p-unk": snap["projects"][2]["mail_waiting"]}
    assert data["sidecars"]["sc"]["mail_waiting"]["state"] == "unknown"
    bpmod._CACHE.clear()
