"""arc-011 sidecar watcher — the per-agent, always-on tick (T-3684, T-3685).

Operator, 2026-10-02: "a watcher … watching if the message flag is up every
30 seconds and when it's up it looks if it is an urgent message and injects
directly, or if it's not urgent it looks if the prompt is free and if it's
free it injects the message and informs the sender."

Design of record: T-3397 §Consumption (30 s tick, configurable; the
guaranteed-delivery fallback behind the write-time fast path), T-3396
Amendment 5 IW-2 (liveness), target architecture §2 steps 7-9, register rows
R3 R5 R7 R14 R15.

One tick, every SIDECAR_TICK seconds (lib/config.sh FW_CONFIG_REGISTRY,
default 30):
  1. hub inbox topic(s): consults posted the pre-receiver way (peers on older
     installs, 1.7.740) are drained from the agent's inbox topics and stored in
     the receiver like any direct message — one delivery path from here on.
     Covered until T-3690 retires the topic.
  2. inject (lib/sidecar/inject.py): urgent → now, whatever the state (R5);
     otherwise only into a session whose OWN ready record says ready (T-3745).
     HANDED_OVER and CONFIRM-2 to the sender stay transcript-evidenced
     (lib/sidecar/hooks.py) — the tick never claims a hand-over.
  3. deadline: our own sent messages whose HANDED_OVER never came are
     ESCALATED (direct.escalate_expired) — the sender sees it within a tick,
     not at the next 5-minute sweep.
  3b. T-3782: messages waiting for a recipient (inbound: no live agent;
     outbound: the peer has not handed ours over) are pushed to the operator
     at the warn and overdue levels, once each (lib/sidecar/waiting.py).
  4. liveness (R7): seq += 1, a loopback self-probe of our own receiver over
     the same authenticated HTTP path a peer uses, and
     .context/sidecar/liveness.yaml {identity, seq, last_probe_at,
     last_probe_ok, last_probe_latency_ms, …}. NOT live = seq stalled for 2
     ticks OR the probe failed (`liveness_verdict`, read by fw doctor and
     fw audit).

Supervision (T-3685): `fw sidecar start` / `fw sidecar receiver start` start a
detached SUPERVISOR (`watcher.py supervise`) which runs the watcher as its
child and restarts it when it exits or when its seq stalls (a hung tick), and
restarts the receiver when its process is gone. The supervisor itself is
restarted by `fw sidecar ensure --all` — the cron job `sidecar-ensure-1m` plus
an @reboot entry, the repo's existing supervision pattern (cron registry →
/etc/cron.d) — for every project whose sidecar was started and not stopped
(the host enabled-registry, ~/.local/state/fw-sidecar/enabled/).

Inert without TermLink, and visibly so: messages are still stored and
confirmed RECEIVED, nothing is injected, and liveness.yaml / `fw sidecar
status` say `termlink: absent`.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    __package__ = "lib.sidecar"

from . import circuit, direct, identity, inbox, inject, lifecycle, receipts, receiver, runtime_dir  # noqa: E402

DEFAULT_TICK_S = 30
STALL_TICKS = 2          # IW-2: seq not advanced for 2 ticks = not live
STALL_GRACE_S = 5        # scheduling slack on top of 2 ticks
HUNG_KILL_TICKS = STALL_TICKS + 1   # supervisor replaces a hung watcher one tick after it reads not-live
SUPERVISE_POLL_S = 1.0
TICK_LOG_CAP = 2000      # ticks.jsonl keeps the newest N non-idle ticks


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ── configuration ───────────────────────────────────────────────────────────

def _framework_yaml_value(key: str) -> str | None:
    try:
        text = (receiver._root() / ".framework.yaml").read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(rf"^{re.escape(key)}:\s*['\"]?([^'\"#\n]+?)['\"]?\s*(#.*)?$", text, re.M)
    return m.group(1).strip() if m else None


def tick_seconds(override: float | None = None) -> float:
    """SIDECAR_TICK, resolved like fw_config: explicit > FW_SIDECAR_TICK env >
    .framework.yaml > registry default (30). Anything unparseable or < 1
    falls back to the default rather than spinning."""
    for raw in (override, os.environ.get("FW_SIDECAR_TICK"),
                _framework_yaml_value("SIDECAR_TICK")):
        if raw in (None, ""):
            continue
        try:
            val = float(raw)
        except (TypeError, ValueError):
            continue
        if val >= 1:
            return val
    return float(DEFAULT_TICK_S)


# ── paths ───────────────────────────────────────────────────────────────────

def _dir() -> Path:
    d = receiver._root() / ".context" / "sidecar" / "watcher"
    if not d.is_dir():
        d.mkdir(parents=True, exist_ok=True)
        lifecycle._ensure_runtime_ignored(d.parent)   # runtime state, never git
    return d


def liveness_path() -> Path:
    return receiver._root() / ".context" / "sidecar" / "liveness.yaml"


def enabled_path() -> Path:
    return _dir() / "enabled.json"


def _pidfile(which: str) -> Path:
    return _dir() / f"{which}.pid"


def _events_path() -> Path:
    return _dir() / "events.jsonl"


def project_gone() -> bool:
    """T-3777: the project this sidecar serves was deleted (a removed worktree, a
    test's tmpdir). Every path below mkdirs <root>/.context/sidecar/watcher, so
    without this check a write recreated the tree, kept the receiver's own
    project-gone check (http_server._watch_project) from ever firing, and left
    teardown 'Directory not empty'."""
    return not (receiver._root() / ".context").is_dir()


def record_event(event: str, **detail) -> None:
    if project_gone():
        return
    row = {"ts": _now().isoformat(), "event": event}
    row.update({k: v for k, v in detail.items() if v is not None})
    with open(_events_path(), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def read_events() -> list[dict]:
    try:
        lines = _events_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def host_enabled_dir() -> Path:
    env = os.environ.get("FW_SIDECAR_ENABLED_DIR")
    if env:
        d = Path(env)
    else:
        base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
        d = Path(base) / "fw-sidecar" / "enabled"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _host_enabled_file(root: Path) -> Path:
    return host_enabled_dir() / (hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:16] + ".json")


def read_pid(which: str) -> int | None:
    try:
        return int(_pidfile(which).read_text().strip())
    except (OSError, ValueError):
        return None


#: T-5267: the cmdline substring each pid file's process carries (`watcher.py run`,
#: `watcher.py supervise`, from _spawn); legacy pid files are checked on it.
PID_MARKERS = {"watcher": "watcher.py run", "supervisor": "watcher.py supervise"}


def _write_pid(which: str, pid: int) -> None:
    _pidfile(which).write_text(str(pid), encoding="utf-8")
    lifecycle.proc_identity.write_identity(_pidfile(which), pid, PID_MARKERS.get(which, ""))


def _remove_pidfile(which: str) -> None:
    try:
        _pidfile(which).unlink()
    except FileNotFoundError:
        pass
    lifecycle.proc_identity.remove_identity(_pidfile(which))


def _agent() -> str:
    try:
        return circuit.agent_name()
    except circuit.CircuitError:
        return receiver._root().name


def project_agent() -> str:
    """The agent id that OWNS this project's sidecar (T-4416): the project id from
    project config (RAIL_PROJECT_LABEL, else the root's basename) — never a
    session's FW_SIDECAR_AGENT_ID."""
    try:
        return circuit.project_id()
    except circuit.CircuitError:
        return receiver._root().name


def foreign_session_reason(environ=None) -> str | None:
    """Why the calling session must not (re)start this project's sidecar, or None
    (T-4416). A dispatched worker, or any session addressed as another agent,
    would otherwise respawn the project's processes under its own pane/id."""
    environ = os.environ if environ is None else environ
    if environ.get("FW_DISPATCHED_WORKER") == "1":
        return "FW_DISPATCHED_WORKER=1 (a dispatched worker never owns the project sidecar)"
    own = environ.get("FW_SIDECAR_AGENT_ID")
    if own and own != project_agent():
        return (f"FW_SIDECAR_AGENT_ID={own!r} is not this project's agent "
                f"{project_agent()!r}")
    return None


def persisted_agent_mismatch(cfg: dict | None) -> str | None:
    """The agent id enabled.json persists when it is NOT this project's agent, else
    None (T-4423). A dispatched worker's `fw sidecar start` once wrote its own id
    there ('w4315'), and every later ensure would have replayed it."""
    agent = str((cfg or {}).get("agent") or "")
    return agent if agent and agent != project_agent() else None


def receiver_agent(cfg: dict | None, via: str) -> str:
    """The agent id an ensure / supervisor restart starts the receiver as (T-4423):
    always the project's own. A persisted foreign id is recorded as
    ENSURE_AGENT_MISMATCH and left in enabled.json for the operator to see
    (doctor/audit WARN) rather than rewritten silently."""
    own = project_agent()
    bad = persisted_agent_mismatch(cfg)
    if bad:
        record_event("ENSURE_AGENT_MISMATCH", persisted=bad, project=own, via=via)
    return own


# ── enable / disable ────────────────────────────────────────────────────────

def enable(agent: str, tick: float | None, inject_on: bool) -> dict:
    root = receiver._root().resolve()
    cfg = {"agent": agent, "tick_s": tick, "inject": bool(inject_on),
           "project_root": str(root), "enabled_at": _now().isoformat()}
    enabled_path().write_text(json.dumps(cfg), encoding="utf-8")
    _host_enabled_file(root).write_text(json.dumps(cfg), encoding="utf-8")
    stopped_marker().unlink(missing_ok=True)
    return cfg


def stopped_marker() -> Path:
    """Written by `fw sidecar stop`: an explicit stop is respected by the
    SessionStart autostart hook (R14) until `fw sidecar start`."""
    return _dir() / "stopped"


def disable() -> None:
    root = receiver._root().resolve()
    for p in (enabled_path(), _host_enabled_file(root)):
        try:
            p.unlink()
        except FileNotFoundError:
            pass


def read_enabled() -> dict | None:
    try:
        return json.loads(enabled_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


# ── 1. legacy hub inbox topics ──────────────────────────────────────────────

_ID_OK = re.compile(r"[A-Za-z0-9_:-]{1,128}")


def _hub_msg_id(msg: dict) -> str:
    cid = str(msg.get("client_msg_id") or "")
    if _ID_OK.fullmatch(cid):
        return cid
    h = hashlib.sha256(f"{msg.get('topic')}|{msg.get('offset')}".encode()).hexdigest()[:16]
    return f"hub-{h}"


#: T-5553 (010 T-3903 IW-2): how the hub sees this drain. `termlink channel
#: subscribe` takes no reader identity, so the hub lists our read as
#: `(unnamed)`, strength `claimed` — the same as a peek. Reported on every
#: drain so nobody reads the watcher's reads as proof of a reader; senders get
#: the matching wording (`fw sidecar send`: "accepted, no proven reader").
READER_PROOF = "anonymous"
READER_PROOF_WHY = ("termlink channel subscribe carries no reader identity: the hub "
                    "lists this drain as (unnamed)/claimed, indistinguishable from a peek "
                    "(proving it needs a signed read from termlink; T-5553)")


def ingest_hub(reader=None) -> dict:
    """Drain this agent's hub inbox topic(s) into the receiver store.

    The cursor advances (inbox.pending), so the topic surface hook
    (sidecar-inbox.sh, which only peeks) does not show these again: from here
    a hub consult travels the receiver path — flag, tick, inject, transcript
    evidence — like any direct message."""
    # T-3782 (codex round 3): replay the retry spool FIRST, whatever happens
    # to the hub read below — a spooled message must not wait on the hub.
    retried = _drain_spool()
    if reader is None and shutil.which("termlink") is None:
        return {"skipped": "termlink absent", "ingested": retried}
    kwargs = {"advance": True}
    if reader is not None:
        kwargs["reader"] = reader
    try:
        msgs = inbox.pending(**kwargs)
    except Exception as e:  # an unreadable hub must not stop the tick
        return {"error": f"{type(e).__name__}: {e}"[:300], "ingested": retried}
    ingested = list(retried)
    # T-3782 (codex round 2): the cursor has already advanced, so a message
    # whose store fails must not be dropped — it goes to a retry spool that
    # every tick replays first, it is listed by the waiting register
    # (lib/sidecar/waiting.py) and its sender is told it is waiting.
    spool = _ingest_spool()
    for m in msgs:
        mid = _hub_msg_id(m)
        envelope = {
            "client_msg_id": mid,
            "from": m.get("from"),
            "from_circuit": m.get("from_circuit"),
            "conversation_id": m.get("conversation_id"),
            "body": m.get("body") or "",
            "urgent": bool(m.get("urgent")),
            "via": "hub-topic",
            "hub_topic": m.get("topic"),
            "hub_offset": m.get("offset"),
            "hub_ts": m.get("ts"),
        }
        if m.get("notice"):
            envelope["notice"] = True   # T-4348; absent otherwise, so old digests hold
        if m.get("urgent") and m.get("urgent_reason"):
            envelope["urgent_reason"] = m["urgent_reason"]   # T-5504; absent otherwise
        ok, err = receiver.store_message(mid, envelope)
        if not ok and err.startswith("conflict"):
            # Same id, DIFFERENT content: a second message, not a duplicate
            # (a same-content dual post is accepted by store_message). Kept
            # under the topic/offset id so it is not lost (T-3782).
            alt = "hub-" + hashlib.sha256(f"{m.get('topic')}|{m.get('offset')}".encode()).hexdigest()[:16]
            receiver.record_event(mid, "HUB_ID_CONFLICT", stored_as=alt,
                                  topic=m.get("topic"), offset=m.get("offset"))
            envelope = dict(envelope, client_msg_id=alt, original_client_msg_id=mid)
            mid = alt
            ok, err = receiver.store_message(mid, envelope)
        if ok:
            receiver.record_event(mid, "INGESTED_FROM_HUB", topic=m.get("topic"),
                                  offset=m.get("offset"), hub_ts=m.get("ts"))
            ingested.append(mid)
            _received_receipt(envelope)
        else:
            _spool(spool, envelope, err)
    return {"ingested": ingested, "reader_proof": READER_PROOF,
            "reader_proof_why": READER_PROOF_WHY}


def _received_receipt(envelope: dict) -> None:
    """RECEIVED back to the sender at once (receipts.py, T-3684)."""
    try:
        receipts.send(envelope, receipts.RECEIVED, by="watcher")
    except Exception as e:  # a receipt failure must not stop ingest
        receiver.record_event(envelope.get("client_msg_id"), "RECEIPT_FAILED", state="RECEIVED",
                              error=f"{type(e).__name__}: {e}"[:200])


def _ingest_spool() -> Path:
    return receiver._receiver_dir() / "ingest-retry.jsonl"


def spooled() -> list[dict]:
    """Hub messages taken off the topic whose store has not succeeded yet."""
    return _read_spool(_ingest_spool())


def _drain_spool() -> list[str]:
    """Retry every spooled message. The spool is rewritten atomically with
    what still fails — never unlinked before the replay, so a crash mid-replay
    loses nothing (a message stored twice is idempotent)."""
    spool = _ingest_spool()
    entries = _read_spool(spool)
    if not entries:
        return []
    stored, keep = [], []
    lock_path = receiver._receiver_dir() / "ingest-retry.lock"
    with open(lock_path, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        entries = _read_spool(spool)
        for env in entries:
            clean = {k: v for k, v in env.items() if not k.startswith("_spool")}
            ok, err = receiver.store_message(env["client_msg_id"], clean)
            if ok:
                receiver.record_event(env["client_msg_id"], "INGESTED_FROM_HUB", retried=True)
                stored.append(env["client_msg_id"])
            else:
                keep.append(dict(env, _spool_error=err))
        tmp = spool.with_suffix(f".jsonl.{os.getpid()}-{os.urandom(4).hex()}.tmp")
        tmp.write_text("".join(json.dumps(e) + "\n" for e in keep), encoding="utf-8")
        os.replace(tmp, spool)
        if not keep:
            spool.unlink(missing_ok=True)
    for mid in stored:
        _received_receipt(receiver.read_message(mid) or {"client_msg_id": mid})
    return stored


def _read_spool(path: Path) -> list[dict]:
    out = []
    try:
        for ln in path.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
    except OSError:
        pass
    return out


def _spool(path: Path, envelope: dict, err: str) -> None:
    """Keep a hub message whose store failed; retried every tick. If even the
    spool cannot be written, the failure is at least an event and a tick-log
    line, never silence."""
    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(envelope, _spool_error=err,
                                     _spooled_at=_now().isoformat())) + "\n")
        receiver.record_event(envelope.get("client_msg_id"), "INGEST_STORE_FAILED_SPOOLED",
                              reason=err)
    except OSError as e:
        receiver.record_event(envelope.get("client_msg_id"), "INGEST_STORE_FAILED_LOST",
                              reason=f"{err}; spool: {e}"[:300])
    # The sender is told it waits (once): it reached us but is not stored.
    try:
        receipts.send(envelope, receipts.WAITING, by="watcher",
                      note=f"received but not stored yet ({err}); retried every tick")
    except Exception:
        pass


# ── 4. loopback self-probe ──────────────────────────────────────────────────

def self_probe(timeout: float = 3.0) -> dict:
    """Probe OUR receiver over the path a peer uses: /health, then an
    authenticated POST /ack for an id we never sent — the handler must answer
    with a well-formed `recorded: false`, proving the token, the handler and
    the ledger read all work. Latency covers both calls."""
    t0 = time.monotonic()
    out = {"at": _now().isoformat()}
    info = lifecycle.read_triple_file()
    if not info or not lifecycle.is_receiver_alive(info):
        return dict(out, ok=False, latency_ms=None, reason="receiver not running")
    url = str(info["url"])
    try:
        with urllib.request.urlopen(f"{url}/health", timeout=timeout) as resp:
            if resp.status != 200 or json.loads(resp.read()).get("status") != "ok":
                return dict(out, ok=False, latency_ms=None, reason="health not ok")
        token = lifecycle.read_token() or ""
        status, body = direct._post(url, "/ack", token, {
            "client_msg_id": f"probe-{os.getpid()}-{int(t0 * 1000)}",
            "state": "PROBE", "peer": "self-probe"}, timeout=timeout)
    except OSError as e:
        return dict(out, ok=False, latency_ms=None, reason=f"receiver unreachable: {e}"[:200])
    ms = round((time.monotonic() - t0) * 1000, 1)
    if status == 404 and body.get("recorded") is False:
        return dict(out, ok=True, latency_ms=ms, reason="")
    return dict(out, ok=False, latency_ms=ms,
                reason=f"authenticated /ack probe answered HTTP {status} {body}"[:200])


# ── liveness.yaml ───────────────────────────────────────────────────────────

_LIVENESS_KEYS = ("identity", "seq", "last_probe_at", "last_probe_ok",
                  "last_probe_latency_ms", "last_probe_reason", "updated_at",
                  "tick_s", "pid", "termlink", "inject_enabled")


def _yaml_scalar(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return json.dumps(str(v))       # a JSON string is a valid YAML scalar


def write_liveness(state: dict) -> None:
    path = liveness_path()
    lines = ["# arc-011 sidecar liveness (T-3685, IW-2). Written every tick by",
             "# lib/sidecar/watcher.py. Not live = seq stalled 2 ticks OR probe failed."]
    for k in _LIVENESS_KEYS:
        lines.append(f"{k}: {_yaml_scalar(state.get(k))}")
    tmp = path.with_suffix(f".yaml.{os.getpid()}-{os.urandom(4).hex()}.tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_liveness() -> dict | None:
    try:
        text = liveness_path().read_text(encoding="utf-8")
    except OSError:
        return None
    out = {}
    for ln in text.splitlines():
        if ln.startswith("#") or ":" not in ln:
            continue
        k, v = ln.split(":", 1)
        v = v.strip()
        if v == "null":
            out[k] = None
        elif v in ("true", "false"):
            out[k] = v == "true"
        else:
            try:
                out[k] = json.loads(v)
            except json.JSONDecodeError:
                out[k] = v
    return out


def has_inbox() -> bool:
    """Does this agent have a sidecar inbox — has it ever read, sent, or been
    started here? (T-3855)

    Not `hub-id` and not a bare `outbox/` directory: read-only checks (fw
    audit's own sidecar sections) write the hub-id cache and create an empty
    outbox, so counting them made every audit FAIL on its own side effects in
    any project that never used the sidecar (T-3747 round 5)."""
    d = receiver._root() / ".context" / "sidecar"
    if (d / "inbox-state.json").exists() or (d / "watcher" / "enabled.json").exists():
        return True
    try:
        return any(p.is_file() for p in (d / "outbox").iterdir())
    except OSError:
        return False


def wake_verdict(verdict: dict | None = None) -> dict:
    """What would wake this agent when a message arrives (T-3855, ring20 §5.6).

    `nothing_wakes` is the FAIL condition doctor and audit share: an inbox
    exists and no live watcher would notice a message on it. The watcher is
    started by claude-fw AND by every plain session's SessionStart hook
    (agents/context/sidecar-autostart.sh), so a FAIL here means it was stopped
    or died and nothing restarted it."""
    v = verdict if verdict is not None else liveness_verdict()
    wakes = []
    if v.get("state") == "live":
        live = v.get("liveness") or {}
        wakes.append(f"watcher tick every {live.get('tick_s') or DEFAULT_TICK_S}s")
        fol = read_follower() or {}
        if fol.get("state") == "following":
            wakes.append(f"inbox.queued follower via {fol.get('via')}")
    inbox_here = has_inbox()
    return {"has_inbox": inbox_here, "wakes": wakes,
            "follower": read_follower(), "nothing_wakes": inbox_here and not wakes}


def liveness_verdict(now: datetime | None = None) -> dict:
    """{state: live | not-live | absent, reasons[], …} — the one predicate
    fw doctor, fw audit, fw sidecar status and the supervisor all read.

    absent   — never started here and not enabled (R14 gap, not a fault)
    not-live — enabled or ticking before, and seq has not advanced for
               STALL_TICKS ticks (+grace), or the last probe failed
    live     — otherwise
    """
    now = now or _now()
    live = read_liveness()
    enabled = read_enabled()
    v = {"enabled": enabled is not None, "liveness": live, "reasons": [], "warnings": []}
    # T-4423: a foreign agent id persisted in enabled.json. ensure and the
    # supervisor start the receiver as the project agent regardless, so this is
    # a WARN (state unaffected), not a deaf sidecar — but the value is wrong.
    bad = persisted_agent_mismatch(enabled)
    if bad:
        v["warnings"].append(
            f"enabled.json persists agent {bad!r}, not this project's agent "
            f"{project_agent()!r} (written by a worker's start, T-4423; ensure uses the "
            f"project agent) — remedy: from the project's own session run "
            f"`fw sidecar stop && fw sidecar start`")
    if live is None:
        if enabled is None:
            v["state"] = "absent"
            v["reasons"].append("no sidecar watcher has run in this project (fw sidecar start)")
        else:
            v["state"] = "not-live"
            v["reasons"].append("enabled but liveness.yaml was never written (watcher never ticked)")
        return v
    tick = float(live.get("tick_s") or DEFAULT_TICK_S)
    try:
        age = (now - datetime.fromisoformat(str(live.get("updated_at")))).total_seconds()
    except ValueError:
        age = float("inf")
    v["age_s"] = round(age, 1)
    v["stall_after_s"] = STALL_TICKS * tick + STALL_GRACE_S
    if age > v["stall_after_s"]:
        v["reasons"].append(f"seq stalled at {live.get('seq')} for {age:.0f}s "
                            f"(> {STALL_TICKS} ticks of {tick:g}s)")
    if live.get("last_probe_ok") is False:
        v["reasons"].append(f"self-probe failed: {live.get('last_probe_reason') or 'unknown'}")
    # T-4416: ticking under another agent's identity is not this project's
    # sidecar — injection targets that agent's (likely gone) session.
    own = project_agent()
    # T-4423: enabled.json alone is a warning (above); a TICKING foreign identity
    # is the deaf case.
    foreign = sorted({str(x) for x in (live.get("identity"),) if x and str(x) != own})
    if foreign:
        v["reasons"].append(
            f"identity {', '.join(foreign)} is not this project's agent {own!r} (a dispatched "
            f"worker restarted it, T-4416) — remedy: from the project's own session run "
            f"`fw sidecar stop && fw sidecar start`")
    if enabled is None:
        # Not started, or stopped on purpose: what liveness.yaml holds is history.
        v["state"] = "absent"
        v["reasons"] = ["sidecar not enabled here (stopped, or never started with fw sidecar start); "
                        "liveness.yaml is history"]
    else:
        v["state"] = "not-live" if v["reasons"] else "live"
    return v


# ── one tick ────────────────────────────────────────────────────────────────

def run_tick(seq: int, tick_s: float, runner=subprocess.run, hub_reader=None) -> dict:
    t0 = time.monotonic()
    report = {"seq": seq, "at": _now().isoformat()}
    report["hub"] = ingest_hub(hub_reader)
    try:
        dr = inject.deliver_pending(trigger="tick", runner=runner)
        report["deliver"] = {k: dr.get(k) for k in ("waiting", "injected", "session",
                                                    "target_session_id", "reason")}
    except Exception as e:
        report["deliver"] = {"error": f"{type(e).__name__}: {e}"[:300]}
    try:
        report["escalated"] = direct.escalate_expired()
    except Exception as e:
        report["escalated_error"] = f"{type(e).__name__}: {e}"[:300]
    # T-3782: a message waiting for a recipient (or not handed over by its
    # peer) is pushed to the operator once per level; the ledger dedupes.
    try:
        from . import waiting
        report["operator_escalations"] = [
            {k: r[k] for k in ("id", "side", "level", "push")} for r in waiting.escalate()]
    except Exception as e:
        report["operator_escalations_error"] = f"{type(e).__name__}: {e}"[:300]
    # T-5695: main.mail_waiting (TermLink's definition) — episode bookkeeping and
    # one out-of-band notice per episode at 30 min, at most one per hour.
    try:
        from . import mail_waiting
        mwv = mail_waiting.tick()
        if mwv is not None:
            report["mail_waiting"] = mwv
    except Exception as e:
        report["mail_waiting_error"] = f"{type(e).__name__}: {e}"[:300]
    probe = self_probe()
    report["probe"] = probe
    write_liveness({
        "identity": _agent(), "seq": seq, "last_probe_at": probe["at"],
        "last_probe_ok": probe["ok"], "last_probe_latency_ms": probe.get("latency_ms"),
        "last_probe_reason": probe.get("reason") or None,
        "updated_at": _now().isoformat(), "tick_s": tick_s, "pid": os.getpid(),
        "termlink": "present" if shutil.which("termlink") else "absent",
        "inject_enabled": lifecycle.inject_enabled(),
    })
    report["elapsed_ms"] = round((time.monotonic() - t0) * 1000, 1)
    if (report["hub"].get("ingested") or report["hub"].get("error")
            or (report.get("deliver") or {}).get("injected") or report.get("escalated")
            or report.get("operator_escalations") or report.get("operator_escalations_error")
            or not probe["ok"] or "error" in (report.get("deliver") or {})):
        _log_tick(report)
    return report


def _log_tick(report: dict) -> None:
    path = _dir() / "ticks.jsonl"
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(report) + "\n")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        if len(lines) > TICK_LOG_CAP * 2:
            path.write_text("\n".join(lines[-TICK_LOG_CAP:]) + "\n", encoding="utf-8")
    except OSError:
        pass


def _single_instance(which: str):
    """Hold <which>.lock for the life of the process; None if another holds it."""
    fh = open(_dir() / f"{which}.lock", "a+")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


# ── wake follower (T-3855) ──────────────────────────────────────────────────
#
# ring20 T-2459 §5 item 6: an idle agent must be woken without claude-fw. The
# tick alone polls every SIDECAR_TICK seconds; the follower makes arrival the
# trigger. The hub emits an `inbox.queued` frame for every post to an
# `inbox:*` topic ({addressee_session_id, channel, message_offset, …}, hub
# channel.rs). It is a PUSH-ONLY aggregator — measured 2026-10-05:
# `channel subscribe inbox.queued` without --push answers "unknown topic" —
# so the follower needs a TCP `--hub` with a secret: the hubs.toml profile
# whose hub id is OUR hub's id. A matching frame (payload.channel is one of
# our read topics) cuts the tick's sleep short. No such profile → the follower
# says so in follower.json and the tick remains the floor.

QUEUED_TOPIC = "inbox.queued"
_PUSH_LINE = re.compile(r"^\[push\]\s+(\S+)\s+seq=\d+:\s*")
FOLLOW_RETRY_S = 5.0
FOLLOW_UNAVAILABLE_RETRY_S = 300.0


def follower_path() -> Path:
    return _dir() / "follower.json"


def _write_follower(state: dict) -> None:
    if project_gone():   # T-3777: never recreate a deleted project
        return
    try:
        tmp = follower_path().with_suffix(f".json.{os.getpid()}-{os.urandom(4).hex()}.tmp")
        tmp.write_text(json.dumps(dict(state, updated_at=_now().isoformat())), encoding="utf-8")
        os.replace(tmp, follower_path())
    except OSError:
        pass


def read_follower() -> dict | None:
    try:
        return json.loads(follower_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def queued_channel(line: str) -> str | None:
    """The inbox topic an `inbox.queued` frame announces, or None.

    Accepts the push render line (`[push] inbox.queued seq=N: {json}`) and a
    bare JSON frame; `channel` is preferred, `addressee_session_id` is the
    fallback (older hubs). A frame for another push topic is None."""
    line = (line or "").strip()
    m = _PUSH_LINE.match(line)
    if m:
        if m.group(1) != QUEUED_TOPIC:
            return None
        line = line[m.end():]
    try:
        obj = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict):
        return None
    payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else obj
    ch = payload.get("channel")
    if not ch and payload.get("addressee_session_id"):
        ch = f"inbox:{payload['addressee_session_id']}"
    return str(ch) if ch else None


def follow_argv(runner=subprocess.run) -> tuple[list[str] | None, str]:
    """(argv, why) for the follower subscribe; argv None = cannot follow."""
    if shutil.which("termlink") is None:
        return None, "termlink absent"
    from . import addressing
    try:
        own = circuit.hub_id()
    except circuit.CircuitError as e:
        return None, f"own hub id unreadable: {e}"
    prof = addressing.profile_for_hub_id(own, runner=runner)
    row = addressing.load_peers()["hubs"].get(prof or "") or {}
    if not prof or not row.get("address"):
        return None, (f"no hubs.toml profile reaches this agent's own hub {own} over TCP — "
                      "inbox.queued is push-only and needs one (`termlink remote profile add "
                      "<name> <host:port> --secret-file <path>`); the tick remains the floor")
    return (["termlink", "channel", "subscribe", QUEUED_TOPIC, "--push",
             "--hub", row["address"]], f"profile {prof} ({row['address']})")


def follow(wake, stop, *, topics=None, popen=subprocess.Popen, runner=subprocess.run,
           retry_s: float = FOLLOW_RETRY_S,
           unavailable_retry_s: float = FOLLOW_UNAVAILABLE_RETRY_S) -> None:
    """Follower body: set `wake` for every `inbox.queued` frame naming one of
    our inbox topics, until `stop` is set. Runs in a daemon thread."""
    topics = set(topics if topics is not None else inbox.read_topics())
    while not stop.is_set():
        argv, why = follow_argv(runner)
        if argv is None:
            _write_follower({"state": "unavailable", "reason": why})
            stop.wait(unavailable_retry_s)
            continue
        try:
            proc = popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, text=True)
        except OSError as e:
            _write_follower({"state": "failed", "reason": f"subscribe failed to start: {e}"})
            stop.wait(retry_s)
            continue
        _write_follower({"state": "following", "via": why, "pid": proc.pid, "frames": 0})
        frames = 0
        try:
            for line in proc.stdout:
                if stop.is_set():
                    break
                ch = queued_channel(line)
                if ch and ch in topics:
                    frames += 1
                    wake.set()
                    _write_follower({"state": "following", "via": why, "pid": proc.pid,
                                     "frames": frames, "last_frame_at": _now().isoformat(),
                                     "last_channel": ch})
        finally:
            try:
                proc.terminate()
            except OSError:
                pass
        if not stop.is_set():
            _write_follower({"state": "reconnecting", "via": why, "frames": frames,
                             "reason": "subscribe stream ended"})
            stop.wait(retry_s)


def _start_follower(wake, stop):
    import threading
    if os.environ.get("FW_SIDECAR_WAKE_FOLLOW", "1") == "0":
        _write_follower({"state": "disabled", "reason": "FW_SIDECAR_WAKE_FOLLOW=0"})
        return None
    t = threading.Thread(target=follow, args=(wake, stop), name="sidecar-wake-follower",
                         daemon=True)
    t.start()
    return t


def run_forever(tick_s: float | None = None) -> int:
    """The watcher process body: tick until SIGTERM."""
    import threading
    if project_gone():   # T-3777
        return 0
    tick = tick_seconds(tick_s)
    lock = _single_instance("watcher")
    if lock is None:
        record_event("WATCHER_REFUSED", pid=os.getpid(), reason="another watcher holds the lock")
        return 3
    stop = {"flag": False}
    wake, stop_follow = threading.Event(), threading.Event()

    def _term(*_):
        stop["flag"] = True
        stop_follow.set()
    signal.signal(signal.SIGTERM, _term)
    signal.signal(signal.SIGINT, _term)
    _write_pid("watcher", os.getpid())
    prev = read_liveness() or {}
    seq = int(prev.get("seq") or 0)
    record_event("WATCHER_STARTED", pid=os.getpid(), tick_s=tick, resumed_seq=seq)
    _start_follower(wake, stop_follow)
    while not stop["flag"]:
        if project_gone():
            print(f"watcher: project gone ({receiver._root()}) — exiting", file=sys.stderr)
            break
        started = time.monotonic()
        seq += 1
        try:
            run_tick(seq, tick)
        except Exception as e:  # a tick that throws must not end the watcher
            record_event("TICK_ERROR", seq=seq, error=f"{type(e).__name__}: {e}"[:300])
        while not stop["flag"] and time.monotonic() - started < tick:
            # T-3855: an inbox.queued frame for us ends the wait — tick now.
            if wake.wait(min(0.5, tick)):
                wake.clear()
                break
    stop_follow.set()
    record_event("WATCHER_STOPPED", pid=os.getpid(), seq=seq)
    return 0


# ── supervisor ──────────────────────────────────────────────────────────────

def _spawn(args: list[str], log_name: str) -> subprocess.Popen:
    root = str(receiver._root().resolve())
    log = open(_dir() / log_name, "ab")
    return subprocess.Popen([sys.executable, os.path.abspath(__file__), *args],
                            stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=root,
                            env=identity.respawn_env(root=root), start_new_session=True)


def _receiver_down() -> bool:
    info = lifecycle.read_triple_file()
    return not (info and lifecycle.is_receiver_alive(info))


def _restart_receiver(cfg: dict) -> None:
    """Restart the receiver the way `fw sidecar receiver start` would, keeping
    its inject setting. Done through the CLI so there is one start path."""
    cli = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sidecar_cli.py")
    argv = [sys.executable, cli, "receiver", "start", "--quiet", "--no-watcher",
            "--agent", receiver_agent(cfg, "supervisor")]   # T-4423
    if not cfg.get("inject", True):
        argv.append("--no-inject")
    root = str(receiver._root().resolve())
    proc = subprocess.run(argv, cwd=root, env=identity.respawn_env(root=root),
                          capture_output=True, text=True, timeout=60)
    record_event("RECEIVER_RESTARTED", rc=proc.returncode,
                 detail=(proc.stdout + proc.stderr).strip()[-300:] or None)


def supervise() -> int:
    """Run the watcher as a child; restart it when it exits or stalls; restart
    the receiver when its process is gone. Exits when disabled or on SIGTERM
    (taking the watcher with it), and when the project is gone (T-3777)."""
    if project_gone():
        return 0
    stop = {"flag": False}

    def _term(*_):
        stop["flag"] = True
    signal.signal(signal.SIGTERM, _term)
    signal.signal(signal.SIGINT, _term)
    lock = _single_instance("supervisor")
    if lock is None:
        return 3
    _write_pid("supervisor", os.getpid())
    record_event("SUPERVISOR_STARTED", pid=os.getpid())
    # A watcher orphaned by a supervisor that died (SIGKILL, OOM) still ticks.
    # Adopt by replacing it: one watcher per project, owned by this supervisor.
    orphan = read_pid("watcher")
    if lifecycle.pid_alive(orphan):
        # T-5267: only when the pid is still the watcher that wrote the pid file.
        res = lifecycle.stop_checked(orphan, site="orphan-watcher", marker=PID_MARKERS["watcher"],
                                     pid_file=_pidfile("watcher"), log=record_event, timeout=10)
        if res == "refused":
            _remove_pidfile("watcher")
        else:
            record_event("ORPHAN_WATCHER_REPLACED", pid=orphan)
    child: subprocess.Popen | None = None
    child_started = 0.0
    last_receiver_check = 0.0
    try:
        while not stop["flag"]:
            if project_gone():
                print(f"supervisor: project gone ({receiver._root()}) — exiting", file=sys.stderr)
                break
            cfg = read_enabled()
            if cfg is None:
                record_event("SUPERVISOR_DISABLED")
                break
            tick = tick_seconds(cfg.get("tick_s"))
            if child is None or child.poll() is not None:
                if child is not None:
                    record_event("WATCHER_DIED", pid=child.pid, rc=child.returncode)
                child = _spawn(["run", "--tick", str(tick)], "watcher.log")
                child_started = time.monotonic()
                record_event("WATCHER_SPAWNED", pid=child.pid)
            elif time.monotonic() - child_started > HUNG_KILL_TICKS * tick + STALL_GRACE_S:
                # Report first, heal second: doctor/audit call the watcher
                # not-live after STALL_TICKS; the supervisor replaces it one
                # tick later, so a hang is both visible and self-healing.
                v = liveness_verdict()
                age = v.get("age_s") or 0
                if (v["state"] == "not-live" and any("stalled" in r for r in v["reasons"])
                        and age > HUNG_KILL_TICKS * tick + STALL_GRACE_S):
                    record_event("WATCHER_HUNG_KILLED", pid=child.pid, reasons=v["reasons"])
                    try:
                        child.kill()
                        child.wait(timeout=10)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                    continue
            if time.monotonic() - last_receiver_check >= min(tick, 5):
                last_receiver_check = time.monotonic()
                if _receiver_down():
                    _restart_receiver(cfg)
            time.sleep(SUPERVISE_POLL_S)
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
        record_event("SUPERVISOR_STOPPED", pid=os.getpid())
        if not project_gone() and read_pid("supervisor") == os.getpid():
            _remove_pidfile("supervisor")
    return 0


def supervisor_alive() -> bool:
    return lifecycle.pid_alive(read_pid("supervisor"))


def start_supervisor(wait_s: float = 15.0) -> dict:
    """Start the supervisor unless one is running; wait for the first tick."""
    if supervisor_alive():
        return {"started": False, "pid": read_pid("supervisor"), "reason": "already running"}
    before = (read_liveness() or {}).get("seq")
    proc = _spawn(["supervise"], "supervisor.log")
    deadline = time.time() + wait_s
    while time.time() < deadline:
        live = read_liveness() or {}
        if live.get("seq") != before and live.get("seq") is not None:
            return {"started": True, "pid": proc.pid, "seq": live.get("seq")}
        if proc.poll() is not None:
            return {"started": False, "pid": proc.pid,
                    "reason": f"supervisor exited rc={proc.returncode} (see {_dir() / 'supervisor.log'})"}
        time.sleep(0.2)
    return {"started": True, "pid": proc.pid, "reason": f"no tick within {wait_s:.0f}s yet"}


def code_mtime() -> float:
    """Newest mtime of the sidecar code a running process may have loaded."""
    here = Path(__file__).resolve().parent
    files = list(here.glob("*.py")) + [here.parent / "sidecar_cli.py"]
    return max((f.stat().st_mtime for f in files if f.exists()), default=0.0)


def process_started_at(pid) -> float | None:
    """Wall-clock start of a process (from /proc), or None."""
    if not lifecycle.pid_alive(pid):
        return None
    try:
        start_ticks = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
        btime = next(int(l.split()[1]) for l in Path("/proc/stat").read_text().splitlines()
                     if l.startswith("btime"))
        return btime + start_ticks / os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, IndexError, StopIteration):
        return None


def is_stale(pid) -> bool:
    """A live process started before the sidecar code on disk last changed —
    it is running old code (the Watchtower-currency class, T-3282)."""
    started = process_started_at(pid)
    return started is not None and started < code_mtime()


def _cmdline(pid: int) -> str | None:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return None
    return raw.replace(b"\0", b" ").decode("utf-8", "replace").strip()[:500] or None


def stop_caller() -> dict:
    """T-4315: who is asking for the stop. WATCHER_STOPPED is written by the
    watcher itself, which never learns who sent the SIGTERM; three explicit
    stops on 2026-10-18 could not be attributed. Recorded with every stop request."""
    ppid = os.getppid()
    return {"caller_pid": os.getpid(), "caller_ppid": ppid,
            "caller_argv": " ".join(sys.argv)[:500],
            "caller_parent": _cmdline(ppid),
            "caller_project_root": os.environ.get("PROJECT_ROOT") or "(unset)",
            "caller_cwd": os.getcwd(),
            "caller_test": os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("BATS_TEST_FILENAME")}


def stop_processes(timeout: float = 10.0, reason: str = "restart") -> dict:
    """Stop supervisor and watcher WITHOUT disabling (a restart)."""
    record_event("STOP_REQUESTED", reason=reason, **stop_caller())
    stopped = {}
    for which in ("supervisor", "watcher"):
        pid = read_pid(which)
        if lifecycle.pid_alive(pid):
            # T-5267: signal only the process that wrote the pid file, never a reused pid.
            res = lifecycle.stop_checked(pid, site=f"stop-{which}", marker=PID_MARKERS[which],
                                         pid_file=_pidfile(which), log=record_event,
                                         timeout=timeout)
            if res == "refused":
                _remove_pidfile(which)
                continue
            stopped[which] = pid
    return stopped


def stop_all(timeout: float = 10.0) -> dict:
    """Disable (and mark explicitly stopped), then stop supervisor and watcher
    (the supervisor's exit takes its child; the watcher pidfile covers an
    orphan)."""
    disable()
    stopped_marker().write_text(_now().isoformat(), encoding="utf-8")
    return stop_processes(timeout, reason="explicit stop")


def project_launcher(root: Path) -> list[str] | None:
    """T-4208: the `fw` a project itself runs its sidecar through. A vendored
    consumer runs its own copy at `.agentic-framework/bin/fw`; a framework repo
    runs `bin/fw` at its root. A project with neither gets None: it is reported,
    never started with some other copy's code."""
    vendored = root / ".agentic-framework" / "bin" / "fw"
    if vendored.is_file():
        return [str(vendored)]
    own = root / "bin" / "fw"
    if own.is_file() and (root / "FRAMEWORK.md").is_file():
        return [str(own)]
    return None


def ensure_all() -> list[dict]:
    """Cron / @reboot entry: for every project on this host whose sidecar is
    enabled, (re)start its supervisor if it is not running. Each project is
    started by ITS OWN launcher (project_launcher), never by this copy's
    sidecar_cli.py: before T-4208 every project ran AEF's code, and a second
    receiver for an inbox was started beside the project's vendored one.
    Projects whose root is gone are dropped from the host registry."""
    out = []
    for f in sorted(host_enabled_dir().glob("*.json")):
        try:
            cfg = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        root = Path(str(cfg.get("project_root") or ""))
        if not (root / ".context").is_dir():
            f.unlink(missing_ok=True)
            out.append({"project_root": str(root), "action": "dropped (project gone)"})
            continue
        launcher = project_launcher(root)
        if launcher is None:
            out.append({"project_root": str(root),
                        "action": "not started: no framework launcher in this project "
                                  "(.agentic-framework/bin/fw or bin/fw)"})
            continue
        # The child must not inherit this copy's framework location: the project's
        # own launcher resolves its own tree from its own location.
        # T-4416: nor the caller's session identity (pane, agent id, worker flags).
        env = {k: v for k, v in identity.respawn_env(root=str(root), signing=False).items()
               if k != "FRAMEWORK_ROOT"}
        proc = subprocess.run([*launcher, "sidecar", "ensure", "--json"], cwd=str(root),
                              env=env, capture_output=True, text=True, timeout=120)
        try:
            row = json.loads(proc.stdout.strip().splitlines()[-1])
        except (IndexError, json.JSONDecodeError):
            row = {"error": (proc.stdout + proc.stderr)[-300:]}
        row["project_root"] = str(root)
        out.append(row)
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    identity.apply()  # T-4311: sign as the project key when configured
    if argv[:1] in (["run"], ["supervise"]):
        rdir, source = runtime_dir.apply()   # T-4482: same dir the hub registers sessions in
        record_event("RUNTIME_DIR", dir=rdir or "(termlink default)", source=source)
    if argv[:1] == ["run"]:
        tick = None
        if len(argv) >= 3 and argv[1] == "--tick":
            tick = float(argv[2])
        return run_forever(tick)
    if argv[:1] == ["supervise"]:
        return supervise()
    print("usage: watcher.py run [--tick N] | supervise", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
