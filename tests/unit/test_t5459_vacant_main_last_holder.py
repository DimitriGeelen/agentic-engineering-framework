"""T-5459 — a vacant main lease may wake its last holder (rule agreed with 010-termlink,
msgs c5a5f4d2 and 3c878a1a).

The main lease lasts 900 s and only a human prompt renews it, so 15 min after the
operator last typed, main is vacant and the main-only rule (T-5014) delivered to
nobody. While main is VACANT the receiver now delivers to the last holder only when:
  (1) `termlink main status --json` is vacant and names that session as the holder
      (or previous holder) of the current generation;
  (2) its sidecar status has activity.sessions[<sid>].ended == false;
  (3) s1 == "known" and it is idle (READY / turn_stopped) with its own record ready.
Never a claim or renew from the injector. Any doubt keeps the block with its reason.

termlink is a stub script (FW_TERMLINK_BIN) answering `main am-i`, `main claim`,
`main status --json` and `sidecar status --json` from a table the test controls;
`discover` / `pty inject` go to the recorded runner (as in the T-5014 tests).
"""

from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

from lib.sidecar import adapter, hooks, inject, lifecycle, main_session, receiver  # noqa: E402

STUB = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["T5459_LOG"], "a") as fh:
    fh.write(" ".join(args) + "\n")
table = json.load(open(os.environ["T5459_MAP"]))
sid = args[args.index("--session") + 1] if "--session" in args else ""
if args[:2] == ["sidecar", "status"]:
    key = "sidecar"
elif args[:2] == ["main", "status"]:
    key = "status"
elif args and args[0] == "main":
    key = args[1] + ":" + sid
    if key not in table:
        key = args[1] + ":*"
else:
    key = "*"
rc, out, err = table.get(key, [2, "", "unexpected\n"])
sys.stdout.write(out)
sys.stderr.write(err)
sys.exit(rc)
'''

# T-5473: the real line shape (fixtures/t5473); the stub used to omit "not-main: " and
# the ", last held by", which is why these tests passed while idle wake failed live.
VACANT_AM_I = "not-main: main of t5459 is vacant (generation 3, last held by op@h); takeover eligible now\n"


@pytest.fixture
def proj(tmp_path, monkeypatch):
    root = tmp_path / "t5459"
    (root / ".context").mkdir(parents=True)
    (root / ".framework.yaml").write_text("project_name: t5459\n")
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    monkeypatch.delenv("FW_TERMLINK_ADAPTER2", raising=False)
    monkeypatch.setenv("TERMLINK_SIDECAR_SOCKET", str(tmp_path / "fake-sidecar.sock"))
    monkeypatch.setenv("FW_SIDECAR_REGISTRY_DIR", str(tmp_path / "registry"))
    for k in ("FW_REVIEW_WORKER", "FW_DISPATCHED_WORKER", "FW_REVIEWER_IN_DISPATCH",
              "TERMLINK_SESSION_ID"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(adapter, "_claude_ancestor_pid", lambda *a, **k: None)
    return root


class Stub:
    def __init__(self, tmp_path, monkeypatch):
        self.bin = tmp_path / "termlink-stub"
        self.bin.write_text(STUB)
        self.bin.chmod(self.bin.stat().st_mode | stat.S_IXUSR)
        self.map = tmp_path / "map.json"
        self.log = tmp_path / "calls.log"
        monkeypatch.setenv("FW_TERMLINK_BIN", str(self.bin))
        monkeypatch.setenv("T5459_MAP", str(self.map))
        monkeypatch.setenv("T5459_LOG", str(self.log))

    def set(self, table):
        self.map.write_text(json.dumps(table))

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def claims(self):
        return [c for c in self.calls() if c.startswith(("main claim", "main release"))]


@pytest.fixture
def tl(proj, tmp_path, monkeypatch):
    return Stub(tmp_path, monkeypatch)


class Termlink:
    def __init__(self, sessions):
        self.sessions, self.injects = sessions, []

    def __call__(self, argv, **_):
        if argv[1] == "discover":
            return subprocess.CompletedProcess(argv, 0, json.dumps({"sessions": self.sessions}), "")
        self.injects.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    def typed_into(self):
        return [a[3] for a in self.injects]


def _sessions(*ids):
    tag = inject.project_tag()
    return [{"id": i, "tags": ["claude", tag], "metadata": {}} for i in ids]


def _hook(monkeypatch, which, sid, tlid):
    monkeypatch.setenv("TERMLINK_SESSION_ID", tlid)
    try:
        if which == "stop":
            hooks.stop({"session_id": sid, "transcript_path": f"/tr/{sid}.jsonl"})
            return None
        buf = io.StringIO()
        ids = hooks.prompt({"session_id": sid, "transcript_path": f"/tr/{sid}.jsonl"},
                           out=buf, spawn=False)
        return ids, buf.getvalue()
    finally:
        monkeypatch.delenv("TERMLINK_SESSION_ID")


def _store(mid):
    env = {"client_msg_id": mid, "from": "peer", "body": f"body-{mid}", "conversation_id": "c"}
    assert receiver.store_message(mid, env)[0]


def _lease(state="vacant", generation=3, holder="op", key="holder", holder_gen=None):
    h = {"session": holder, "host": "h", "pid": 999, "agent": ""}
    if holder_gen is not None:
        h["generation"] = holder_gen
    st = {"state": state, "generation": generation, "holder": None, "previous": None}
    if holder:
        st[key] = h
    return st


def _activity(sid="op", ended=False, s1="known", state="READY", turn_stopped=None):
    return {"activity": {"sessions": {sid: {
        "ended": ended, "s1": s1, "ready": {"state": state}, "turn_stopped": turn_stopped}}}}


def _table(lease=None, activity=None, am_i=VACANT_AM_I, sidecar_rc=0, status_rc=0):
    return {"am-i:*": [1, am_i, ""],
            "claim:*": [1, "quiet period\n", ""],
            "status": [status_rc, json.dumps(_lease() if lease is None else lease), ""],
            "sidecar": [sidecar_rc, json.dumps(_activity() if activity is None else activity), ""]}


def _idle_op(monkeypatch):
    _hook(monkeypatch, "stop", "op", "tl-op")


def _deliver():
    runner = Termlink(_sessions("tl-op"))
    return runner, inject.deliver_pending("test", runner=runner)


def _blocked_reasons(mid):
    return [e["reason"] for e in receiver.read_events(mid) if e["event"] == "INJECT_BLOCKED"]


# ── delivered ──────────────────────────────────────────────────────────────

def test_vacant_live_idle_last_holder_is_woken_without_any_claim(tl, monkeypatch):
    tl.set(_table())
    _idle_op(monkeypatch)
    _store("m1")
    before = len(tl.claims())
    runner, rep = _deliver()
    assert runner.typed_into() == ["tl-op"] and rep["injected"] == ["m1"], rep
    assert main_session.VACANT_DELIVERY in rep["reason"] and "generation 3" in rep["reason"]
    assert len(tl.claims()) == before            # the injector never claims or renews
    att = [e for e in receiver.read_events("m1") if e["event"] == "INJECT_ATTEMPT"]
    assert att and main_session.VACANT_DELIVERY in att[-1]["main_only"]
    assert inject.read_claim("m1")["vacant_main_generation"] == 3
    # the woken prompt surfaces it (still vacant, same generation, same last holder)
    ids, out = _hook(monkeypatch, "prompt", "op", "tl-op")
    assert ids == ["m1"] and "body-m1" in out


def test_previous_field_names_the_last_holder_too(tl, monkeypatch):
    tl.set(_table(lease=_lease(key="previous", holder_gen=3)))
    _idle_op(monkeypatch)
    _store("m1")
    runner, rep = _deliver()
    assert rep["injected"] == ["m1"], rep


def test_turn_stopped_counts_as_idle(tl, monkeypatch):
    tl.set(_table(activity=_activity(state="BUSY", turn_stopped=True)))
    _idle_op(monkeypatch)
    _store("m1")
    assert _deliver()[1]["injected"] == ["m1"]


# ── blocked, each with its reason ──────────────────────────────────────────

@pytest.mark.parametrize("table,needle", [
    (_table(activity=_activity(ended=True)), "ended=True"),
    (_table(activity=_activity(s1="unknown: no TermLink PTY session is bound")), "s1 not known"),
    (_table(activity=_activity(state="BUSY")), "busy"),
    (_table(lease=_lease(holder="other")), "last holder other (generation 3) is not a live candidate"),
    (_table(lease=_lease(key="previous", holder_gen=2)), "generation 2, lease is at generation 3"),
    (_table(lease=_lease(holder=None)), "names no last holder"),
    (_table(status_rc=2), "termlink main status unreadable"),
    (_table(lease=_lease(state="held")), "says held, not vacant"),
    (_table(sidecar_rc=1, activity={}), "sidecar status unreadable"),
    (_table(activity={"activity": {"sessions": {}}}), "no activity for last holder op"),
    (_table(activity={"activity": {"sessions": {"op": {"s1": "known"}}}}), "ended missing"),
])
def test_doubt_keeps_the_block_and_names_why(tl, monkeypatch, table, needle):
    tl.set(table)
    _idle_op(monkeypatch)
    _store("m1")
    before = len(tl.claims())
    runner, rep = _deliver()
    assert runner.injects == [], rep
    assert rep["reason"].startswith(inject.MAIN_ONLY_PREFIX)
    assert needle in rep["reason"], rep["reason"]
    assert any(needle in r for r in _blocked_reasons("m1"))
    assert inject.read_claim("m1") is None
    assert len(tl.claims()) == before


def test_last_holder_without_its_own_ready_record_is_busy(tl, monkeypatch):
    tl.set(_table())
    _idle_op(monkeypatch)
    adapter.clear_session_ready("op")
    _store("m1")
    runner, rep = _deliver()
    assert runner.injects == [] and "busy" in rep["reason"]


def test_sidecar_socket_unknown_is_unreadable(tl, monkeypatch):
    monkeypatch.delenv("TERMLINK_SIDECAR_SOCKET")
    from lib.sidecar import adapter2
    monkeypatch.setattr(adapter2, "socket_path", lambda: "")
    tl.set(_table())
    _idle_op(monkeypatch)
    _store("m1")
    runner, rep = _deliver()
    assert runner.injects == [] and "sidecar status unreadable" in rep["reason"]


# ── prompt hook side ───────────────────────────────────────────────────────

def test_woken_prompt_surfaces_nothing_once_a_newer_generation_claimed(tl, monkeypatch):
    tl.set(_table())
    _idle_op(monkeypatch)
    _store("m1")
    assert _deliver()[1]["injected"] == ["m1"]
    tl.set(_table(lease=_lease(generation=4, holder="op")))   # vacant again, newer generation
    ids, out = _hook(monkeypatch, "prompt", "op", "tl-op")
    assert ids == [] and "body-m1" not in out


def test_vacant_prompt_without_a_vacant_claim_still_surfaces_nothing(tl, monkeypatch):
    lifecycle.write_config(inject=False)
    tl.set(_table())
    _store("m1")
    inject.claim_for("m1", {"session_id": "op", "termlink_session": "tl-op"})  # ordinary claim
    ids, out = _hook(monkeypatch, "prompt", "op", "tl-op")
    assert ids == [] and out and main_session.VACANT_LINE in out


# ── the held-main path is unchanged ────────────────────────────────────────

def test_held_main_path_does_not_read_status(tl, monkeypatch):
    t = _table()
    t["am-i:op"] = [0, "main: this session is main of t5459 (generation 3)\n", ""]
    tl.set(t)
    _idle_op(monkeypatch)
    _store("m1")
    runner, rep = _deliver()
    assert rep["injected"] == ["m1"] and main_session.VACANT_DELIVERY not in rep["reason"]
    assert not [c for c in tl.calls() if c.startswith(("main status", "sidecar status"))]
    assert "vacant_main_generation" not in inject.read_claim("m1")


def test_held_by_another_session_is_still_not_main(tl, monkeypatch):
    tl.set(_table(am_i="not-main: held by main x@h pid 1 (generation 3)\n"))
    _idle_op(monkeypatch)
    _store("m1")
    runner, rep = _deliver()
    assert runner.injects == [] and "no candidate here is the main session" in rep["reason"]
    assert not [c for c in tl.calls() if c.startswith(("main status", "sidecar status"))]
