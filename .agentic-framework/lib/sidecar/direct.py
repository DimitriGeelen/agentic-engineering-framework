"""arc-011 sidecar — direct (receiver-to-receiver) send path and sender ledger.

T-3693 (arc-011 slice 1, finishing T-3561). The design (D-645 §2) is one verb:
call the peer's receiver API. This module is that call, plus the sender-side
ledger that records what happened to each message, each state written by the
party that can know it:

    SENT          us, before the call
    RECEIVED      us, from the receiver's HTTP response (CONFIRM-1)
    HANDED_OVER   our receiver, when the peer's receiver posts CONFIRM-2 — which
                  the peer's prompt hook sends only after it surfaced the
                  message to the peer agent
    REPLIED       our receiver, when a message answering this one is stored
    UNDELIVERABLE us, when the receiver is down and the retry budget is spent
    REJECTED      us, from a 401 (bad token) or 409 (id reused with other content)
    ESCALATED     infrastructure (`fw sidecar sweep`), when HANDED_OVER has not
                  arrived by the message's deadline

Ledger: .context/sidecar/direct-ack.jsonl (append-only; latest row per id wins).
It is separate from the hub path's awaiting-ack.jsonl on purpose: that ledger's
three-state machine and retry ladder (T-3434) are the hub fallback's and are
left untouched.

Every non-success outcome is also appended to .context/sidecar/refusals.jsonl,
recorded for the T-3555 refusal ledger, which has not shipped.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import lifecycle, receiver

SENT = "SENT"
RECEIVED = "RECEIVED"
HANDED_OVER = "HANDED_OVER"
REPLIED = "REPLIED"
UNDELIVERABLE = "UNDELIVERABLE"
REJECTED = "REJECTED"
ESCALATED = "ESCALATED"
WAITING = "WAITING_NO_RECIPIENT"   # T-3782: peer has the message, no live agent to take it
DROPPED = "DROPPED"                # T-3782: peer's operator closed it unhandled
NON_SUCCESS = frozenset({UNDELIVERABLE, REJECTED, ESCALATED})

#: A message's state is the HIGHEST-ranked row it has, not the newest. The
#: rows come from different processes (our send call, our receiver's /ack and
#: /message handlers) and may land out of order: the peer can surface the
#: message and confirm it before our own send call has written RECEIVED. With
#: latest-row-wins that late RECEIVED would regress HANDED_OVER/REPLIED and the
#: sweep would escalate a message that was already handled.
#: ESCALATED ranks below HANDED_OVER: a late hand-over is the truth arriving
#: late, and it supersedes the escalation (both rows stay in the ledger).
#: T-3782: WAITING sits between RECEIVED and ESCALATED (the peer holds it and
#: says why it cannot be taken; the deadline still escalates it), DROPPED above
#: ESCALATED and below HANDED_OVER (an operator closure; a late hand-over is
#: still the truth arriving late).
RANK = {SENT: 0, UNDELIVERABLE: 1, REJECTED: 1, RECEIVED: 2, WAITING: 2.5, ESCALATED: 3,
        DROPPED: 3.5, HANDED_OVER: 4, REPLIED: 5}

DEFAULT_HANDOVER_DEADLINE_S = 900   # 15 min — the retry ladder's first escalation rung
DEFAULT_RETRIES = 3
_BACKOFF_S = (0.5, 1.0, 2.0, 4.0)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ledger_path() -> Path:
    p = receiver._root() / ".context" / "sidecar" / "direct-ack.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _refusals_path() -> Path:
    return receiver._root() / ".context" / "sidecar" / "refusals.jsonl"


def record(client_msg_id: str, state: str, *, by: str, **fields) -> dict:
    """Append one ledger row. `by` names the party that set the state."""
    row = {"client_msg_id": client_msg_id, "state": state, "by": by,
           "ts": _now().isoformat()}
    row.update({k: v for k, v in fields.items() if v is not None})
    with open(_ledger_path(), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
    if state in NON_SUCCESS:
        with open(_refusals_path(), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"source": "sidecar-direct", "for": "T-3555",
                                 **row}) + "\n")
    return row


def read_ledger() -> list[dict]:
    path = _ledger_path()
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def history(client_msg_id: str) -> list[dict]:
    return [r for r in read_ledger() if r.get("client_msg_id") == client_msg_id]


def _effective(rows: list[dict]) -> str | None:
    best = None
    for row in rows:
        st = row.get("state")
        if best is None or RANK.get(st, -1) > RANK.get(best, -1):
            best = st
    return best


def latest() -> dict[str, dict]:
    """Per id: every row's fields merged in order, with `state` set to the
    EFFECTIVE (highest-ranked) state — see RANK."""
    rows_by: dict[str, list[dict]] = {}
    for row in read_ledger():
        rows_by.setdefault(str(row.get("client_msg_id") or ""), []).append(row)
    out: dict[str, dict] = {}
    for cid, rows in rows_by.items():
        merged: dict = {}
        for row in rows:
            merged.update(row)
        merged["state"] = _effective(rows)
        out[cid] = merged
    return out


def latest_state(client_msg_id: str) -> str | None:
    """The effective state (highest rank), not the newest row."""
    return _effective(history(client_msg_id))


# ── HTTP ────────────────────────────────────────────────────────────────────

def _post(url: str, path: str, token: str, payload: dict, timeout: float = 5.0):
    """POST JSON; returns (status, body-dict). Raises OSError on no connection."""
    req = urllib.request.Request(
        f"{url}{path}", data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read() or b"{}")
        except json.JSONDecodeError:
            body = {}
        return e.code, body
    except urllib.error.URLError as e:
        raise OSError(str(e.reason)) from e


def post_with_token(entry: dict, path: str, payload: dict,
                    token: str | None = None):
    """POST to a registered receiver using the token from its token_file."""
    if token is None:
        token = lifecycle.read_token(Path(entry.get("token_file", ""))) or ""
    return _post(entry["url"], path, token, payload)


# ── send ────────────────────────────────────────────────────────────────────

def _mark_epoch() -> None:
    """T-3782: the waiting register's outbound cut-off must exist BEFORE the
    first message is sent, or that message would fall before it forever.
    Fail-closed (codex round 2): if it cannot be written, the send fails
    loudly rather than producing a message no listing will ever show."""
    from . import waiting
    waiting.epoch()


def send(entry: dict, *, from_id: str, to: str, body: str, conversation_id: str,
         urgent: bool = False, in_reply_to: str | None = None,
         handover_deadline_s: int = DEFAULT_HANDOVER_DEADLINE_S,
         retries: int = DEFAULT_RETRIES, token: str | None = None,
         sleep=time.sleep, notice: bool = False, urgent_reason: str | None = None) -> dict:
    """Send one message to a registered receiver. Returns the final ledger row.

    `token` overrides the token read from the peer's token_file (tests use it
    to prove a bad token is REJECTED).
    """
    client_msg_id = str(uuid.uuid4())
    envelope = {
        "client_msg_id": client_msg_id,
        "from": from_id,
        "to": to,
        "conversation_id": conversation_id,
        "in_reply_to": in_reply_to,
        "urgent": bool(urgent),
        "body": body,
        "created_at": _now().isoformat(),
    }
    if notice:
        # T-4348: no reply expected. Only present when set: an older receiver
        # stores it verbatim and surfaces the message as an ordinary consult.
        envelope["notice"] = True
    if urgent and urgent_reason:
        # T-5504 (T-4012 IW-4): the named reason class travels with the message.
        envelope["urgent_reason"] = urgent_reason
    _mark_epoch()
    record(client_msg_id, SENT, by="sender", target=to, url=entry.get("url"),
           conversation_id=conversation_id, in_reply_to=in_reply_to,
           urgent=bool(urgent) or None,   # T-3782: the sender-side escalation reads it
           notice=True if notice else None)

    last_error = None
    for attempt in range(1, retries + 1):
        try:
            status, resp = post_with_token(entry, "/message", envelope, token=token)
        except OSError as e:
            last_error = f"receiver unreachable: {e}"
            if attempt < retries:
                sleep(_BACKOFF_S[min(attempt - 1, len(_BACKOFF_S) - 1)])
            continue
        if status == 200 and resp.get("status") == RECEIVED:
            # T-4348: a notice is terminal at RECEIVED — no hand-over deadline,
            # so escalate_expired never turns it into ESCALATED.
            deadline = None if notice else \
                (_now() + timedelta(seconds=handover_deadline_s)).isoformat()
            return record(client_msg_id, RECEIVED, by="receiver-response",
                          deadline=deadline, attempts=attempt)
        if status in (401, 403):
            return record(client_msg_id, REJECTED, by="receiver-response",
                          error=f"HTTP {status}: {resp.get('error', 'unauthorized')}",
                          attempts=attempt)
        if status in (400, 409, 413):
            return record(client_msg_id, REJECTED, by="receiver-response",
                          error=f"HTTP {status}: {resp.get('error', '')}",
                          attempts=attempt)
        last_error = f"HTTP {status}: {resp.get('error', '')}"
        if attempt < retries:
            sleep(_BACKOFF_S[min(attempt - 1, len(_BACKOFF_S) - 1)])
    return record(client_msg_id, UNDELIVERABLE, by="sender",
                  error=f"retry budget spent ({retries} attempts): {last_error}",
                  attempts=retries)


# ── peer-set states (called by OUR receiver) ────────────────────────────────

def _name(address) -> str:
    """The agent name a --to address resolves to in the receiver registry."""
    return str(address or "").rstrip("/").rsplit("/", 1)[-1]


def _first(client_msg_id: str) -> dict | None:
    rows = history(client_msg_id)
    return rows[0] if rows and rows[0].get("state") == SENT else None


def confirm_from_peer(client_msg_id: str, state: str, peer: str | None,
                      note: str | None = None, since: str | None = None) -> bool:
    """CONFIRM-2 arrived at our receiver: record HANDED_OVER for a message we
    sent.

    Accepted only when every one of these holds — otherwise nothing is written:
      * the state is HANDED_OVER (the only state a peer can know),
      * this ledger SENT that id (a peer cannot invent rows),
      * `peer` is the agent we sent it to (another agent holding our token
        cannot confirm a hand-over it was never party to),
      * the message has not already reached HANDED_OVER or REPLIED, so a late
        or repeated confirmation never moves the state backwards.
    A late confirmation after ESCALATED IS recorded: it is the truth arriving
    late, and the ledger keeps both rows.
    """
    sent = _first(client_msg_id)
    if state not in (HANDED_OVER, WAITING, DROPPED) or sent is None or not peer \
            or _name(peer) != _name(sent.get("target")):
        return False
    if latest_state(client_msg_id) in (HANDED_OVER, REPLIED):
        return False
    if state != HANDED_OVER and any(r.get("state") == state for r in history(client_msg_id)):
        return False   # T-3782: one WAITING / DROPPED row per message
    record(client_msg_id, state, by=f"peer-receiver:{peer}",
           note=str(note)[:300] if note else None, since=str(since)[:64] if since else None)
    return True


def note_reply(envelope: dict) -> str | None:
    """A message just stored by our receiver may answer one we sent. If so,
    record REPLIED on the original and return its id.

    Only the agent we sent the original to can reply to it. Explicit
    `in_reply_to` wins; otherwise the newest open message we sent to the same
    peer on the same conversation is the one answered.
    """
    sender = envelope.get("from")
    rows = latest()
    target = envelope.get("in_reply_to")
    if target and target in rows:
        sent = _first(target)
        if sent is None or _name(sent.get("target")) != _name(sender):
            return None
        original = target
    else:
        conv = envelope.get("conversation_id")
        candidates = [r for r in rows.values()
                      if _name(r.get("target")) == _name(sender) and r.get("conversation_id") == conv
                      and r.get("state") not in (REPLIED, REJECTED, UNDELIVERABLE)]
        if not candidates:
            return None
        original = candidates[-1]["client_msg_id"]
    if rows[original].get("state") == REPLIED:
        return original
    record(original, REPLIED, by="own-receiver",
           reply_msg_id=envelope.get("client_msg_id"))
    return original


# ── infrastructure ──────────────────────────────────────────────────────────

def escalate_expired(now: str | None = None) -> list[str]:
    """Flip every RECEIVED message whose HANDED_OVER deadline has passed to
    ESCALATED. Retrying would not help — the receiver HAS the message and the
    agent never got it — so this is an escalation, not a retry."""
    now_dt = datetime.fromisoformat(now) if now else _now()
    flipped = []
    for cid, row in latest().items():
        if row.get("state") not in (RECEIVED, WAITING):
            continue
        deadline = row.get("deadline")
        if deadline and now_dt > datetime.fromisoformat(deadline):
            record(cid, ESCALATED, by="infrastructure",
                   error=f"HANDED_OVER not confirmed by deadline {deadline}")
            flipped.append(cid)
    return flipped
