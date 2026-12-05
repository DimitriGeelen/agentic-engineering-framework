"""arc-011 sidecar — inbox: consults addressed to this agent.

T-3406, slice 4. Slices 1-3 could send; nothing could read. This is the
receiving half, and the two decisions in it are both forced by measurements
from earlier slices rather than chosen freely:

**Why we keep our own cursor instead of `channel subscribe --resume`.**
TermLink's persisted cursor lives in `~/.termlink/cursors.json` keyed by
`(topic, identity)`, and the identity is machine-wide — measured in T-3405,
where this project and 832-Workflow-designer both post under fingerprint
`d1993c2c3ec44c94`. Two AEF projects on one host would therefore share and
clobber one cursor. Ours is per-project state under `.context/sidecar/`.

**Why we dedupe on `client_msg_id` here at all.** The hub's own dedupe is
TTL-bounded — measured at ~5 minutes in T-3405, where a re-post at +15m39s
appended a duplicate. So a sender retrying on any deadline longer than that
TTL delivers twice, and only the receiver can collapse it. Slice 3 put the
id into envelope metadata precisely so this side has something to key on.
This does NOT decide OBS-447's open question (bound the retry window vs.
receiver-side dedupe) — receiver-side dedupe is required under either
answer, so building it prejudges nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone

from . import circuit, outbox

DEFAULT_LIMIT = 100

#: How many client_msg_ids to remember per topic for duplicate suppression.
#: Bounded so the state file cannot grow without limit; generous relative to
#: the hub's own 5-minute window, which is what it exists to outlast.
SEEN_CAP = 500


def agent_id() -> str:
    """This agent's addressable name.

    NOT the TermLink identity fingerprint: that is machine-wide (T-3405),
    so it names a host, not an agent, and cannot route a consult.
    """
    return circuit.agent_name()


def inbox_topic(agent: str | None = None) -> str:
    """The `inbox:<circuit-id>` topic a consult for `agent` lands on (T-3433).

    With no argument this is OUR exact circuit — which truncates to the
    durable role address when this session has no agent distinct from the
    project, and that is the right answer rather than a degraded one. With an
    argument it is whatever that name resolves to (circuit.resolve_address).
    """
    if agent is None:
        return circuit.topic_for_circuit(circuit.circuit_id("agent"))
    return circuit.topic_for_name(agent)


def legacy_topics(agent: str | None = None) -> list[str]:
    """The `sidecar:` topics this address used to be, kept as a READ alias for
    one release (T-3433). Senders never write them; `pending()` drains them so
    a consult posted by a peer that has not yet switched still arrives."""
    return [circuit.legacy_topic_for(agent or agent_id())]


def v9_topics(agent: str | None = None) -> list[str]:
    """The V9 spelling of this agent's inbox topic (T-3479).

    READ-SIDE ONLY. Senders still write the T-3433 form; this exists so that a
    peer which has already switched to V9 is heard before we change anything
    they can observe. The write-side cut is a later slice and is gated on
    telling 832, 010-termlink and 1409-sprind first.
    """
    cid = circuit.circuit_id("agent") if agent is None \
        else circuit.resolve_address(agent)
    return [circuit.v9_topic_for_circuit(cid)]


def read_topics(agent: str | None = None) -> list[str]:
    """Every topic a reader for `agent` must consult. THE one definition.

    T-3462 (OBS-529): this list used to be written out at each call site, and
    the two copies drifted the moment the T-3433 transition widened one of
    them. `pending()` was widened to drain circuit + legacy; `retry.
    answered_conversations()` was not, and kept peeking the circuit topic
    alone.

    The consequence was not a missing message — `pending()` still surfaced
    everything — it was that the SWEEP could not see a reply. A peer answering
    on the legacy rail left the ack-ledger row open, so every five minutes the
    retry ladder re-posted, nudged, and eventually fired an operator notice
    for a conversation that had been answered days earlier. Measured
    2026-09-25: the circuit topic held 0 foreign conversations and the legacy
    topic held 8, including all three that had climbed to rung 5.

    So: one function, called by both. A future address change widens this and
    every reader follows. Adding a topic at a call site is the bug.

    T-3479 is that future address change, and this is the whole of its read
    half: the V9 topic joins the list here, and `pending()` plus
    `retry.answered_conversations()` both follow without being touched. That
    the widening is a one-line change in one place is the property T-3462 built
    this function to have, now collected.
    """
    return [inbox_topic(agent)] + v9_topics(agent) + legacy_topics(agent) + alias_topics(agent)


def alias_topics(agent: str | None = None) -> list[str]:
    """T-5148 (010 T-3798): `inbox:<own hub>/<alias>` for each SIDECAR_INBOX_ALIASES name.

    READ-SIDE ONLY. A project's peers addressed it by a nickname (`--to termlink` for
    010-termlink: 54 consults sat in inbox:<hub>/termlink, read by nobody). The project
    declares the names it also answers to; every reader follows through read_topics().
    Only this project's own reader is widened, never a sub-agent's or another agent's.
    """
    if agent is not None and agent != circuit.project_id():
        return []
    if agent is None and circuit.circuit_id("agent") != circuit.circuit_id("project"):
        return []   # a sub-agent session reads its own circuit, not the project's aliases
    from . import identity  # local import: identity imports receiver, which imports us
    raw = identity._config("SIDECAR_INBOX_ALIASES", "")
    hub, own = circuit.hub_id(), circuit.project_id()
    out: list[str] = []
    for name in re.split(r"[,\s]+", raw or ""):
        name = name.strip().strip("'\"")
        if not name or "/" in name or name == own:
            continue
        t = circuit.topic_for_circuit(f"{hub}/{name}")
        if t not in out:
            out.append(t)
    return out


def _state_path():
    path = outbox._root() / ".context" / "sidecar" / "inbox-state.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def load_state() -> dict:
    path = _state_path()
    if not path.exists():
        return {"topics": {}}
    try:
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
    except (json.JSONDecodeError, OSError):
        return {"topics": {}}
    state.setdefault("topics", {})
    return state


def save_state(state: dict) -> None:
    path = _state_path()
    tmp = path.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


class MarkReadError(Exception):
    """The cursor could not be moved; nothing was changed."""


def mark_read(topic: str, *, runner=None) -> dict:
    """T-5157: move this project's cursor on ``topic`` past its latest offset.

    For a topic about to be read for the first time (a new SIDECAR_INBOX_ALIASES name,
    T-5148) whose backlog was already handled another way. Nothing is drained, printed,
    receipted or recorded as shown, and a cursor never moves backwards. A bare name
    (``termlink``) means this hub's ``inbox:<hub>/termlink``.

    Returns ``{"topic", "before", "cursor", "latest_offset"}``; raises MarkReadError when
    the hub cannot be asked or does not list the topic.
    """
    from . import addressing
    name = (topic or "").strip()
    if not name:
        raise MarkReadError("no topic named")
    hub = circuit.hub_id()
    if not name.startswith(circuit.TOPIC_PREFIX):
        if "/" in name:
            raise MarkReadError(f"{name!r}: give a bare inbox name or a full inbox:<hub>/<name> topic")
        name = f"{circuit.TOPIC_PREFIX}{hub}/{name}"
    rows = addressing.hub_inbox_topics(hub, None, runner)
    if rows is None:
        raise MarkReadError("the hub could not be asked for its topics; nothing changed")
    row = next((r for r in rows if r.get("name") == name), None)
    latest = (row or {}).get("latest_offset")
    if row is None:
        raise MarkReadError(f"{name}: the hub does not list this topic; nothing changed")
    state = load_state()
    entry = state["topics"].setdefault(name, {"cursor": 0})
    before = entry.get("cursor", 0) if isinstance(entry.get("cursor"), int) else 0
    target = latest + 1 if isinstance(latest, int) else 0
    entry["cursor"] = max(before, target)
    save_state(state)
    return {"topic": name, "before": before, "cursor": entry["cursor"], "latest_offset": latest}


def _binary() -> str:
    return shutil.which("termlink") or "termlink"


def topic_present(topic: str, *, runner=subprocess.run, binary: str | None = None,
                  timeout: int = 15, hub: str | None = None) -> tuple[bool | None, str]:
    """(present, reason) for one hub topic (T-3803).

    True/False when the hub answered, None when it could not be asked. The
    distinction matters: `default_reader` turns the hub's "unknown topic"
    refusal into an empty list, so a missing inbox and an empty one used to
    read the same — `fw sidecar status` printed 0 either way.
    """
    argv = [binary or _binary(), "channel", "list", "--prefix", topic, "--json"]
    if hub:  # T-3899: ask the RECIPIENT's hub, not ours
        argv += ["--hub", hub]
    try:
        proc = runner(argv, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"termlink channel list failed: {e}"
    if proc.returncode != 0:
        return None, ((proc.stderr or proc.stdout or "").strip()[:200]
                      or f"termlink channel list exited {proc.returncode}")
    try:
        names = {t.get("name") for t in json.loads(proc.stdout or "{}").get("topics", [])}
    except (json.JSONDecodeError, AttributeError):
        return None, "termlink channel list returned unparseable output"
    if topic in names:
        return True, "present"
    return False, f"topic {topic} does not exist on the hub"


def ensure_topic(agent: str | None = None, *, runner=subprocess.run,
                 binary: str | None = None, timeout: int = 15) -> dict:
    """Create this agent's own inbox topic if the hub does not have it (T-3803).

    Until this existed nothing on the RECEIVING side ever created the topic:
    only a sender's `channel post --ensure-topic` did. A fresh project's
    `fw sidecar inbox` therefore read "unknown topic" (swallowed to empty)
    until some peer happened to write first — reported on ring20 .121/.122.

    Idempotent: a present topic is left alone (its retention untouched — the
    hub refuses a re-create that would change it). Returns
    `{topic, ok, action, reason}`; `action` is one of exists/created/failed.
    """
    topic = inbox_topic(agent)
    present, reason = topic_present(topic, runner=runner, binary=binary, timeout=timeout)
    if present:
        return {"topic": topic, "ok": True, "action": "exists", "reason": reason}
    argv = [binary or _binary(), "channel", "create", topic, "--json"]
    try:
        proc = runner(argv, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return {"topic": topic, "ok": False, "action": "failed",
                "reason": f"termlink channel create failed: {e}"}
    out = (proc.stderr or "") + (proc.stdout or "")
    if proc.returncode == 0:
        return {"topic": topic, "ok": True, "action": "created", "reason": "created"}
    if "already exists" in out:  # a peer created it between list and create
        return {"topic": topic, "ok": True, "action": "exists", "reason": "present"}
    return {"topic": topic, "ok": False, "action": "failed",
            "reason": out.strip()[:200] or f"termlink channel create exited {proc.returncode}"}


class Unreadable(RuntimeError):
    """A mail route could not be read; the answer is unknown, not empty."""


class _ReadFailed(list):
    """An empty read that is NOT an empty inbox (T-4452).

    `default_reader` used to return a plain [] when termlink timed out or
    failed, so a slow hub read exactly like "no mail". It now returns this:
    still `== []` and falsy, so the lenient sweep callers (retry, dm, e2e)
    behave as before, but `.reason` says why, and `strict_reader` raises on it.
    """

    def __init__(self, reason: str):
        super().__init__()
        self.reason = reason


# T-4883: keep both classes' identity across importlib.reload(inbox). A reload
# runs this module again in the SAME globals; without this guard it bound new
# classes, while every alias taken at import (alerts.Unreadable, ...) kept the old
# ones, so `except alerts.Unreadable` missed what strict_reader raised. Tests do
# reload this module (4 files), so the order of the suite decided the verdict.
_kept = globals().get("_KEPT_CLASSES")
if _kept:
    Unreadable, ReadFailed = _kept
else:
    ReadFailed = _ReadFailed
    _KEPT_CLASSES = (Unreadable, ReadFailed)
del _kept


#: termlink's refusal for a topic that has never been created: no mail yet.
_NO_TOPIC = ("unknown topic", "no such topic", "topic not found")

#: T-5281: the hub's JSON-RPC code for a read refused because the inbox is bound
#: to its agent's key (010-termlink, INBOX_BOUND). Matched on the code, never on
#: the message text. termlink prints it as "JSON-RPC error -32049: ..." on stderr.
_INBOX_BOUND = re.compile(r"(?<![\d-])-32049(?!\d)")

#: Seconds `termlink hub inbox consumers` may take (T-5281). Short: it is one
#: extra call on the session-start check and on doctor, and must stay cheap.
CONSUMERS_TIMEOUT = 5


def _bound_holder(bound) -> str:
    """Name who an inbox is bound to, from the `bound` object of `hub inbox
    consumers --json`. The object's field names are 010's; read the likely ones
    and fall back to the raw value rather than guess."""
    if isinstance(bound, dict):
        agent = next((str(bound[k]) for k in ("agent", "agent_name", "name", "agent_id")
                      if bound.get(k)), "")
        key = next((str(bound[k]) for k in ("key", "key_fp", "fingerprint", "card_key", "pubkey")
                    if bound.get(k)), "")
        if agent and key:
            return f"{agent} (key {key[:16]})"
        if agent or key:
            return agent or f"key {key[:16]}"
        return json.dumps(bound, sort_keys=True)[:120]
    return str(bound)[:120]


def _consumers(topic: str, *, binary: str | None = None, timeout: float | None = None,
               runner=None, hub: str | None = None) -> tuple[dict | None, str]:
    """`termlink hub inbox consumers <topic> --json` -> (data, "") or (None, why).
    One subprocess, no shell, bounded by CONSUMERS_TIMEOUT (T-5281, T-5296).

    T-5590: `hub` (a hubs.toml profile or host:port) asks THAT hub instead of
    the local one (`--hub`, termlink 0.12.13+528, 010 T-3913). A remote hub that
    is unreachable, refuses, or lacks a credential exits non-zero: (None, why)."""
    binary = binary or _binary()
    if runner is None and not (shutil.which(binary) or binary.startswith("/")):
        return None, f"termlink binary not found ({binary})"
    argv = [binary, "hub", "inbox", "consumers", topic, "--json"]
    if hub:
        argv += ["--hub", hub]
    try:
        proc = (runner or subprocess.run)(
            argv, capture_output=True, text=True,
            timeout=CONSUMERS_TIMEOUT if timeout is None else timeout)
    except subprocess.TimeoutExpired:
        return None, f"termlink hub inbox consumers timed out on {topic}"
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"termlink hub inbox consumers: {type(e).__name__}: {e}"
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip().splitlines()
        return None, (f"termlink hub inbox consumers rc={proc.returncode} "
                      f"{err[-1] if err else ''}").strip()
    try:
        data = json.loads(proc.stdout or "")
    except json.JSONDecodeError:
        return None, "termlink hub inbox consumers: output is not JSON"
    if not isinstance(data, dict):
        return None, "termlink hub inbox consumers: output is not a JSON object"
    return data, ""


UNNAMED_AGENTS = ("", "(unnamed)", "?")


def inbox_readers(topic: str, *, binary: str | None = None, timeout: float | None = None,
                  runner=None) -> tuple[str, str]:
    """Does any real reader hold `topic`? (T-5296, 010 msgs 8db94e3b/ed47e529)

    Returns (state, detail), state one of "read", "unread", "unknown". A reader
    counts when the hub names it or its read is proven (signed). An unnamed
    `claimed` read alone does not: it may be a diagnostic read such as
    `termlink channel info`. "unknown" says why the hub could not be asked.
    """
    try:
        data, why = _consumers(topic, binary=binary, timeout=timeout, runner=runner)
    except Exception as e:  # noqa: BLE001 — any failure is "could not ask"
        data, why = None, f"termlink hub inbox consumers: {type(e).__name__}: {e}"
    if data is None:
        return "unknown", why
    cons = data.get("consumers")
    if not isinstance(cons, list):
        return "unknown", "termlink hub inbox consumers: no 'consumers' list (older termlink?)"
    real = []
    for c in cons:
        if not isinstance(c, dict):
            continue
        agent = str(c.get("agent") or "").strip()
        named = agent not in UNNAMED_AGENTS
        if named or str(c.get("strength") or "") == "proven":
            real.append(f"{agent if named else '(unnamed)'} ({c.get('strength') or '?'})")
    if real:
        return "read", ", ".join(sorted(set(real)))
    return "unread", topic


def inbox_bound(topic: str, *, binary: str | None = None,
                timeout: float | None = None) -> tuple[str, str]:
    """Is `topic` bound to an agent's key? (T-5281)

    Returns (state, detail), state one of "unbound", "bound", "unknown":
    "bound" names the holder in detail; "unknown" says why the hub could not be
    asked. One subprocess, no shell, bounded by CONSUMERS_TIMEOUT.
    """
    data, why = _consumers(topic, binary=binary, timeout=timeout)
    if data is None:
        return "unknown", why
    if not isinstance(data, dict) or "bound" not in data:
        return "unknown", "termlink hub inbox consumers: no 'bound' field (older termlink?)"
    if data["bound"] is None:
        # 010 msg a0e9e80e: an inbox that a SIGNED reader (e.g. the agent's Rust
        # sidecar) already reads, beside an unproven one (our unsigned reads), is the
        # one likely to be bound first: warn before the bind, not after.
        cons = [c for c in (data.get("consumers") or []) if isinstance(c, dict)]
        proven = [c for c in cons if str(c.get("strength") or "") == "proven"]
        unproven = [c for c in cons if str(c.get("strength") or "") != "proven"]
        if proven and unproven:
            names = ", ".join(sorted({str(c.get("agent") or "?") for c in proven}))
            return "at-risk", f"{topic}: signed reader(s) {names} beside an unsigned one"
        return "unbound", topic
    return "bound", _bound_holder(data["bound"])


def own_inbox_bound(**kw) -> tuple[str, str]:
    """`inbox_bound` for our own inbox topic (T-5281). Never raises."""
    try:
        topic = inbox_topic()
    except Exception as e:  # noqa: BLE001 — a circuit error is "could not ask"
        return "unknown", f"own inbox topic: {type(e).__name__}: {e}"
    return inbox_bound(topic, **kw)


def _locked_reason(topic: str, binary: str | None) -> str:
    """The ReadFailed reason for a -32049 refusal (T-5281)."""
    who = ""
    if topic.startswith("inbox:"):
        state, detail = inbox_bound(topic, binary=binary)
        if state == "bound":
            who = f" to {detail}"
    return (f"reading {topic}: inbox locked (bound{who}): AEF's reads are unsigned, "
            f"so the hub refuses them (INBOX_BOUND -32049) — see T-5281")


#: Seconds one `channel subscribe` may take. SIDECAR_READ_TIMEOUT overrides it
#: (a loaded hub, or a test that must not wait 15 s per topic).
READ_TIMEOUT = 15


def _read_timeout() -> float:
    try:
        return float(os.environ.get("SIDECAR_READ_TIMEOUT") or READ_TIMEOUT)
    except ValueError:
        return READ_TIMEOUT


def default_reader(topic: str, cursor: int, limit: int = DEFAULT_LIMIT,
                   *, binary: str | None = None, timeout: float | None = None) -> list[dict]:
    """Drain a topic from `cursor`. Returns raw envelopes, one per line.

    A read that did not happen (timeout, no binary, hub refused) returns a
    `ReadFailed` naming the reason; only a real empty read or a topic that does
    not exist yet returns a plain [] (T-4452).
    """
    if timeout is None:
        timeout = _read_timeout()
    argv = [binary or _binary(), "channel", "subscribe", topic, "--json",
            "--cursor", str(cursor), "--limit", str(limit)]
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return ReadFailed(f"reading {topic}: termlink timed out after {timeout:g}s")
    except (OSError, subprocess.SubprocessError) as e:
        return ReadFailed(f"reading {topic}: {type(e).__name__}: {e}")
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip().splitlines()
        if any(_INBOX_BOUND.search(l) for l in err):
            return ReadFailed(_locked_reason(topic, binary))
        if any(s in l.lower() for l in err for s in _NO_TOPIC):
            return []
        return ReadFailed(f"reading {topic}: rc={proc.returncode} "
                          f"{err[-1] if err else ''}".strip())
    envelopes = []
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            envelopes.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return envelopes


def strict_reader(topic: str, cursor: int, limit: int = DEFAULT_LIMIT,
                  *, timeout: float | None = None) -> list[dict]:
    """`default_reader`, but a read that did not happen raises `Unreadable`.

    The reader for every surface that answers "is there mail?" — `fw sidecar
    inbox`, `fw sidecar alerts`, status, doctor and audit (T-3856, T-4312,
    T-4452). One definition: the strict copy used to live in alerts.py while
    `unread_summary` kept the lenient one, so a timeout still read as 0 there.
    """
    binary = _binary()
    if not (shutil.which(binary) or binary.startswith("/")):
        raise Unreadable(f"termlink binary not found ({binary})")
    envelopes = default_reader(topic, cursor, limit, binary=binary, timeout=timeout)
    if isinstance(envelopes, ReadFailed):
        raise Unreadable(envelopes.reason)
    return envelopes


def _decode(envelope: dict) -> str:
    import base64
    raw = envelope.get("payload_b64")
    if raw:
        try:
            return base64.b64decode(raw).decode("utf-8", "replace")
        except Exception:
            return ""
    return envelope.get("payload") or ""


#: T-3855 (ring20 §3.6): what a message with no sender metadata is called.
#: Never "unknown" — that reads as "we lost it"; this says what it is.
UNATTRIBUTED = "unattributed (raw post)"


def sender_of(meta: dict) -> str | None:
    """The sender's name from envelope metadata: `from_agent`, else the name
    its `from_circuit` carries. None only for a raw post with neither."""
    meta = meta or {}
    if meta.get("from_agent"):
        return str(meta["from_agent"])
    cid = str(meta.get("from_circuit") or "")
    if cid:
        parts = circuit.parse_circuit(cid)
        return parts.get("agent") or parts.get("project") or None
    return None


def sender_label(msg: dict) -> str:
    """How to NAME a message's sender to a human or agent (T-3855)."""
    return str(msg.get("from") or sender_of({"from_circuit": msg.get("from_circuit")})
               or UNATTRIBUTED)


def reply_address(msg: dict) -> str | None:
    """What to type as `--to` to answer `msg`. The sender's circuit when it
    lives on another hub (so the reply lands in ITS namespace, not ours), or
    when it names an agent below the project, on any hub (T-5210: the project
    name alone delivers to the project inbox, which a sub-agent never reads);
    else its name. None for a raw post — there is nobody to address."""
    cid = str(msg.get("from_circuit") or "")
    if cid:
        from . import addressing
        bare = addressing.strip_host(cid)
        parts = circuit.parse_circuit(bare)
        hub = parts.get("hub")
        try:
            own = circuit.hub_id()
        except circuit.CircuitError:
            own = None
        if hub and (hub != own or parts.get("agent")):
            return bare
    return msg.get("from") or sender_of({"from_circuit": cid}) or None


#: Envelope msg_types that are delivery receipts, never mail (T-3792).
RECEIPT_MSG_TYPES = frozenset({"sidecar.receipt", "receipt"})
RECEIPT_BODY_PREFIX = "[sidecar receipt]"


def is_receipt(envelope: dict) -> bool:
    """A delivery receipt, by any of the three marks a sender has used (T-3792).

    `metadata.kind=receipt` is the current mark (T-3684). The envelope's own
    `msg_type` (`sidecar.receipt`, or termlink's `receipt`) and the fixed body
    prefix catch receipts whose metadata lacks `kind` — 055 measured ~24 of 28
    surfaced entries as receipts. A receipt only ever hides itself.
    """
    meta = envelope.get("metadata") or {}
    if meta.get("kind") == "receipt" or envelope.get("msg_type") in RECEIPT_MSG_TYPES:
        return True
    return _decode(envelope).lstrip().startswith(RECEIPT_BODY_PREFIX)


def surface_filter(msgs: list[dict], answered: set[str] | None = None) -> tuple[list[dict], dict]:
    """What the prompt-hook peek should show, and what it held back (T-3792).

    Held back, and COUNTED (the caller prints one line — never a silent drop):
      receipts          — anything `is_receipt` would have caught upstream
      answered_nudges   — `<base>-nudge-N` whose base consult we have already
                          answered (a REPLIED receipt sent for it)
      duplicate_nudges  — a further nudge for a base that is already shown
                          (itself, or a newer nudge for it)
    Newest first, so the nudge kept for a base is the latest one.
    """
    from .receipts import REPLIED, base_id, read_sent
    if answered is None:
        answered = {base_id(r.get("client_msg_id")) for r in read_sent()
                    if r.get("state") == REPLIED and r.get("ok")}
    counts = {"receipts": 0, "answered_nudges": 0, "duplicate_nudges": 0}
    present = {m.get("client_msg_id") for m in msgs
               if m.get("client_msg_id") and base_id(m["client_msg_id"]) == m["client_msg_id"]}

    def _off(m):
        o = m.get("offset")
        return o if isinstance(o, (int, float)) else -1

    kept, nudged = [], set()
    for m in sorted(msgs, key=_off, reverse=True):
        if (m.get("msg_type") in RECEIPT_MSG_TYPES
                or str(m.get("body") or "").lstrip().startswith(RECEIPT_BODY_PREFIX)):
            counts["receipts"] += 1
            continue
        cid = str(m.get("client_msg_id") or "")
        base = base_id(cid)
        if cid and base != cid:
            if base in answered:
                counts["answered_nudges"] += 1
                continue
            if base in present or base in nudged:
                counts["duplicate_nudges"] += 1
                continue
            nudged.add(base)
        kept.append(m)
    return kept, counts


#: Ids the receiver stores messages under (same shape as watcher._ID_OK); a
#: peer-written id outside it is never used as a path.
_RECEIVER_ID_OK = re.compile(r"[A-Za-z0-9_:-]{1,128}")


def _held_by_receiver(keys: set[str], topic: str, offset) -> bool:
    """Does the receiver store hold this hub post, under any id the watcher
    would have stored it as (its client_msg_id, or `hub-<topic|offset>`)?"""
    from . import receiver
    ids = {k for k in keys if _RECEIVER_ID_OK.fullmatch(k)}
    ids.add("hub-" + hashlib.sha256(f"{topic}|{offset}".encode()).hexdigest()[:16])
    return any(receiver.read_message(i) is not None for i in ids)


def pending(agent: str | None = None, *, reader=default_reader,
            advance: bool = True, limit: int = DEFAULT_LIMIT) -> list[dict]:
    """Consults addressed to this agent that have not been shown before.

    Drains the `inbox:<circuit-id>` topic AND the legacy `sidecar:<agent>`
    alias (T-3433). Each topic keeps its own cursor — offsets are per-topic
    and comparing them across topics is meaningless — but the seen-set is
    SHARED, so a peer that posts to both during the transition, or a sender
    retrying past the hub's ~5-minute dedupe TTL (measured T-3405), surfaces
    once rather than twice.

    With `advance` (the default) the cursors and the seen-set move, so a
    second call returns nothing new. `advance=False` is a peek.
    """
    topics = read_topics(agent)  # T-3462: the one definition, shared with the sweep
    state = load_state()

    seen = list(state.get("seen") or [])
    seen_set = set(seen)
    # Seed from the per-topic seen-sets written before T-3433 made it shared,
    # so the transition does not re-surface anything already shown.
    for entry in state.get("topics", {}).values():
        for cmid in entry.get("seen") or []:
            if cmid not in seen_set:
                seen_set.add(cmid)
                seen.append(cmid)

    # T-3840: the one shown/answered ledger (lib/sidecar/seen.py). A consult
    # our agent already answered, or already had shown to it by the receiver
    # hook or an earlier drain, is not a pending consult — it is skipped
    # here (the cursor still moves past it), for the CLI and the watcher alike.
    from . import seen as seen_mod
    shown_table = seen_mod.shown()
    answered = seen_mod.answered_ids()

    fresh = []
    for topic in topics:
        entry = state["topics"].setdefault(topic, {"cursor": 0})
        highest = entry.get("cursor", 0)
        for env in reader(topic, highest, limit):
            offset = env.get("offset")
            if isinstance(offset, int):
                highest = max(highest, offset + 1)
            meta = env.get("metadata") or {}
            if is_receipt(env):
                # T-3684: a delivery receipt for a consult WE sent, posted to
                # our topic by a peer with no reachable receiver. It is ledger
                # data, never a consult: recorded (only if we really sent that
                # id to that peer) and never surfaced or counted as unread.
                from . import direct, receipts
                rf, rs = str(meta.get("receipt_for") or ""), str(meta.get("receipt_state") or "")
                note, since = meta.get("receipt_note"), meta.get("receipt_since")
                if not receipts.record_from_peer(rf, rs, meta.get("from_agent"),
                                                 via=f"hub:{topic}", note=note, since=since):
                    # T-3782: a receipt for a DIRECT-path send whose peer could
                    # not reach our receiver comes here too; the direct ledger
                    # applies the same "only what we sent, only from its
                    # addressee" rule.
                    direct.confirm_from_peer(rf, rs, meta.get("from_agent"),
                                             note=note, since=since)
                continue
            client_msg_id = meta.get("client_msg_id")
            # T-3782 (codex round 3): a duplicate is the same id WITH the same
            # content. The same id with different content is a second message
            # and must reach the receiver (watcher.ingest_hub keeps it under
            # its topic/offset id) — never be dropped here. A bare-id entry is
            # a pre-T-3782 seen record and still matches by id alone.
            seen_key = (f"{client_msg_id}#" + hashlib.sha256(
                str(env.get("payload_b64") or "").encode()).hexdigest()[:12]) if client_msg_id else None
            if client_msg_id and (seen_key in seen_set or client_msg_id in seen_set):
                continue  # duplicate the hub's TTL let through, or a dual post
            if client_msg_id:
                seen_set.add(seen_key)
                seen.append(seen_key)
                keys = seen_mod.keys_for(client_msg_id)
                if keys & answered:
                    continue
                # T-4530: a drain moves the cursor past what it skips, so it
                # may step over a "shown" post only when the receiver already
                # holds it. Shown by a peek or by alerts alone is not taken
                # over: skipping it lost the post (never stored, no receipt).
                if not seen_mod.may_show(keys, shown_table) and (
                        not advance or _held_by_receiver(keys, topic, offset)):
                    continue
            # T-3855: a sender that told us its circuit is a peer we can answer
            # on its own hub — learn it (the peer directory).
            if meta.get("from_circuit"):
                from . import addressing
                try:
                    addressing.learn(meta.get("from_agent"), meta.get("from_circuit"))
                except Exception:
                    pass
            fresh.append({
                "offset": offset,
                "topic": topic,
                "client_msg_id": client_msg_id,
                "from": sender_of(meta),
                "from_circuit": meta.get("from_circuit"),
                "conversation_id": meta.get("conversation_id"),
                "urgent": str(meta.get("urgent") or "").lower() in ("1", "true", "yes"),
                "urgent_reason": meta.get("urgent_reason"),   # T-5504
                # T-4348: `fw sidecar send --notice` — no reply expected.
                "notice": str(meta.get("notice") or "").lower() in ("1", "true", "yes"),
                "body": _decode(env),
                "ts": env.get("ts"),
            })
        if advance:
            entry["cursor"] = highest

    if advance:
        # T-3840: merged under the ledger lock, so a `shown` row the receiver
        # hook wrote while this ran is not overwritten by this stale copy.
        with seen_mod.update() as disk:
            disk["topics"] = state["topics"]
            disk["seen"] = seen[-SEEN_CAP:]
            for entry in disk["topics"].values():
                entry.pop("seen", None)   # superseded by the shared set

    return fresh


def unread_summary(agent: str | None = None, *, reader=strict_reader,
                   limit: int = DEFAULT_LIMIT,
                   now: datetime | None = None) -> dict:
    """What is sitting unread on this agent's consult inbox, per topic.

    T-3544 / OBS-567. Sibling of `dm.summary()` — same job on the rail peers
    are actually told to use — and the reason it exists is that until it did,
    nothing counted this. `fw audit` watched the OUTBOUND ledger, `fw doctor`
    watched `dm:*`, and an arriving consult was visible only to someone who
    chose to run `fw sidecar inbox` with no reason to think there was anything
    to read. 832 waited six days that way; 010-termlink found 49 of ours doing
    the same on their side.

    **This must not drain what it measures.** `pending()` moves cursors and
    the shared seen-set by default, so counting the naive way would consume
    the consult it was reporting — the OBS-566/T-3539 shape where the
    diagnostic destroys its own subject. The read here is `advance=False`,
    which touches no file; `tests/unit/test_sidecar_unread_summary.py` pins
    that by byte-comparing `inbox-state.json` across a call, with a control
    leg that fails against an advancing read.

    **Why this counts through `pending()` rather than offsets-minus-cursor.**
    The cheap arithmetic `dm._unread_count` uses is right for a DM rail, whose
    cursor is the whole story. A consult inbox additionally dedupes on
    `client_msg_id` across three alias topics, so records-past-cursor
    overstates owed work — measured here at 5 records versus 1 actual consult.
    Draining through the same function `fw sidecar inbox` uses means the number
    the WARN reports is exactly the number of consults the operator will be
    shown when they act on it. An alarm and its remedy that disagree teach
    people to distrust the alarm.
    """
    now_dt = now or datetime.now(timezone.utc)
    fresh = pending(agent, reader=reader, advance=False, limit=limit)

    by_topic: dict[str, list[dict]] = {}
    for msg in fresh:
        by_topic.setdefault(msg.get("topic") or "", []).append(msg)

    rows = []
    for topic, msgs in by_topic.items():
        oldest = None
        oldest_from = None
        for msg in msgs:
            ts_ms = msg.get("ts")
            if not isinstance(ts_ms, (int, float)):
                continue
            ts = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc)
            if oldest is None or ts < oldest:
                oldest = ts
                oldest_from = msg.get("from")
        row = {
            "topic": topic,
            "unread": len(msgs),
            "oldest_unread_ts": oldest.isoformat() if oldest else None,
            "age_hours": (round((now_dt - oldest).total_seconds() / 3600, 1)
                          if oldest else None),
            "oldest_from": oldest_from,
        }
        rows.append(row)

    rows.sort(key=lambda r: r["topic"])
    return {"unread": len(fresh), "topics": rows}


def unread_stale(min_age_hours: float = 24, *, agent: str | None = None,
                 reader=strict_reader, limit: int = DEFAULT_LIMIT,
                 now: datetime | None = None) -> list[dict]:
    """Consult-inbox topics holding an unread consult older than
    `min_age_hours` — the WARN shape for `fw doctor` and `fw audit`, mirroring
    `dm.stale()`.

    A topic whose oldest unread consult carries no usable timestamp is
    REPORTED, not skipped: an unread consult of unknown age is still owed work,
    and silently dropping it would reproduce the blindness this exists to end.
    Its `age_hours` comes back None so the caller can say "age unknown" rather
    than print a number it does not have.
    """
    snap = unread_summary(agent, reader=reader, limit=limit, now=now)
    return [r for r in snap["topics"]
            if r["age_hours"] is None or r["age_hours"] >= min_age_hours]
