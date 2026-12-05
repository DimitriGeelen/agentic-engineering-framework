"""arc-011 sidecar — the retry ladder's first consumer (T-3434, D-600).

Before this module the 5-minute `sidecar-sweep-5m` cron called
`outbox.resolve_expired`, which flipped a past-deadline STORED row to UNKNOWN
and never re-sent: "the sidecar never re-sends on its own; retry policy is
OBS-447, the operator's". OBS-447 has since been ruled (D-600), so the sweep
stops recording failures and starts working them.

**What the sweep walks.** Every message whose latest ledger row is still
*open*, which is narrower than "not terminal in the ack state machine":

    UNKNOWN                         closed — already dead-lettered
    error starts with "answered"    closed — a reply arrived on the
                                    conversation, so there is nothing left
                                    to chase
    everything else                 open

Note what that includes: `INJECTED_NOW` / `INJECTED_LATER` are terminal *ack*
states and still open *ladder* positions. The hub taking a message is not the
recipient reading it, and unread-after-delivery is precisely D-600's second
failure class. The ack state machine is untouched — ladder position lives in
the `attempts` / `rung` / `next_retry_at` row fields (T-3434, `outbox.record_ack`).

**Two classes, two verbs** (`retry_ladder.verb_for`):

    un-posted (STORED)   -> repost on every rung. The recipient holds
                            nothing; sending again is the only move.
    posted, unread       -> repost on rungs 0-1, then escalate: nudge the
                            recipient's inbox from the 15-minute rung,
                            surface to the operator from the 1-day rung.

    exhausted (20 attempts; urgent: 34) -> dead-letter: state UNKNOWN, error
                            `ladder-exhausted`, counted by the audit rail.

**Which ladder** (T-5503). A message flagged urgent (`fw sidecar send
--urgent`) runs on the urgent ladder; its rows carry `ladder: urgent`. Every
other message runs on the normal ladder. Both are in lib/retry_ladder.py.

**One hub read per sweep.** Reply detection walks *our own* inbox topic once
and collects the conversation ids anyone has answered on; each due row then
tests membership. It is a peek — it never advances the inbox cursor, because
`fw sidecar inbox` owns that cursor and a sweep must not consume an agent's
unread consults.

**Legacy rows join at rung 0.** A row written before T-3434 has no `attempts`
field. It is read as one attempt made at its own `ts`, so it enters the ladder
at rung 0 rather than being dead-lettered for having been written early.

**A nudge does not get its own ladder.** The pointer message is posted and
then recorded against the ORIGINAL message's id. Giving escalations their own
ladder entries would multiply them geometrically.

**A nudge does not repeat a route** (T-5554). The first goes to the original
inbox; later ones go to the peer's learned address, then the operator, each
once, and then the nudge rung holds. The route is recorded as `route=` on the
ledger row (`default_nudge`, `nudge_routes_used`).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone

from .. import retry_ladder
from . import delivery, inbox, outbox

#: Error prefix marking a row the ladder has finished with because the peer
#: answered. Kept in `error` because that field is already the ledger's
#: annotation channel (T-3404) and adding a state would change the three-state
#: machine, which this task deliberately does not.
ANSWERED = "answered"
#: Error prefix marking a row the ladder has deliberately let go of without
#: either succeeding or giving up — it was never the ladder's to work. Distinct
#: from `answered` (the peer replied) and from `ladder-*` (the ladder tried and
#: failed), because it must not be counted as a dead-letter in the audit rail.
RELEASED = "released"
#: T-3908: error prefix for a posted message the addressee has been SHOWN
#: (HANDED_OVER receipt). The nudge class is "a message the hub holds that
#: nobody read" (retry_ladder.verb_for) — a read message is outside it.
#: Without this, informational messages that need no reply (acks, release
#: notes) were nudged until the ladder ran out (ring20 s6: "v1.8.3 note x3").
READ = "read"
#: T-4348: error prefix for a delivered `fw sidecar send --notice` — no reply
#: was ever expected, so the ladder has nothing to chase (delivery.deliver
#: writes it). Not a dead-letter.
NOTICE = "notice"
#: T-4757: error prefix for a consult its SENDER settled (`fw sidecar
#: settle-sent`) — answered out of band, or obsolete. The sender's own
#: knowledge, not a peer signal; not a dead-letter.
SETTLED = "settled"
EXHAUSTED = "ladder-exhausted"
UNRETRYABLE = "ladder-unretryable"
#: T-4962: conversation-id prefix of the live sidecar self-test (e2e.Config).
E2E_PREFIX = "e2e-"


def _now(now: str | datetime | None) -> datetime:
    if isinstance(now, datetime):
        return now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    if now:
        return retry_ladder._parse(now)
    return datetime.now(timezone.utc)


def is_open(row: dict) -> bool:
    """Is the ladder still responsible for this message?

    Four ways a row is closed, and the last is the one that needs saying.
    A row with no `attempts` field predates T-3434; if it is also in a posted
    state, it was DELIVERED before the ladder existed and was never promised
    escalation. The ladder does not adopt it — re-opening every consult this
    project ever delivered would fire a month of nudges at peers about
    conversations that are long finished. (The live ledger held 34 such rows
    when the ladder shipped.) A pre-T-3434 row that is still STORED is a
    different matter: it never reached anyone, which is exactly what the
    ladder is for, so it joins at rung 0.
    """
    state = row.get("state")
    if state == outbox.UNKNOWN:
        return False
    error = row.get("error") or ""
    if error.startswith((ANSWERED, RELEASED, READ, NOTICE, SETTLED)):
        return False
    if row.get("attempts") is None and state in (outbox.INJECTED_NOW,
                                                 outbox.INJECTED_LATER):
        return False
    return True


def latest_rows() -> dict[str, dict]:
    """Latest ledger row per client_msg_id, in ledger order."""
    latest: dict[str, dict] = {}
    for row in outbox._read_ledger():
        cmid = row.get("client_msg_id")
        if cmid:
            latest[cmid] = row
    return latest


def closed_ids() -> set[str]:
    """T-4766: ids whose latest ledger row the ladder is finished with —
    `is_open` over `latest_rows`, the one question settle-sent and the sweep
    ask, so `fw sidecar waiting` cannot list what they call closed."""
    return {cmid for cmid, row in latest_rows().items() if not is_open(row)}


def ladder_position(row: dict, *, urgent: bool = False
                    ) -> tuple[int, int | None, str | None]:
    """`(attempts_so_far, next_rung, next_retry_at)`, legacy rows included.

    The row's own `rung` field is backward-looking — the rung its attempt was
    made ON — so the NEXT rung is derived here rather than read off the row.
    That keeps one definition of "where is this message going next" instead of
    two that can disagree.

    `urgent` (T-5503) says the message is flagged urgent, so its position is
    read on the urgent ladder. A row without `ladder: urgent` was counted on
    the normal ladder (every urgent row before T-5503); its count is mapped
    onto the urgent ladder at the time it had already reached
    (`retry_ladder.urgent_attempts_from_normal`), never back to a finer rung.
    """
    attempts = row.get("attempts")
    last_at = row.get("ts") or _now(None)
    if attempts is None:
        # Pre-T-3434 row: one attempt was made, at the row's own timestamp.
        scheduled = retry_ladder.next_attempt(1, last_at, urgent=urgent)
        return 1, (scheduled[0] if scheduled else None), (scheduled[1] if scheduled else None)
    if urgent and row.get("ladder") != retry_ladder.URGENT:
        mapped, wait = retry_ladder.urgent_attempts_from_normal(attempts)
        rung = retry_ladder.rung_for(mapped, urgent=True)
        if rung is None:
            return mapped, None, None
        due = retry_ladder._parse(last_at) + timedelta(seconds=wait)
        return mapped, rung, due.isoformat()
    rung = retry_ladder.rung_for(attempts, urgent=urgent)
    due_at = row.get("next_retry_at")
    if due_at is None and rung is not None and attempts >= 1:
        # A row written when its ladder was exhausted (before T-5503 the normal
        # ladder ended at attempt 16) has no due time. Schedule it from its own
        # timestamp rather than firing the next rung at once.
        scheduled = retry_ladder.next_attempt(attempts, last_at, urgent=urgent)
        due_at = scheduled[1] if scheduled else None
    return attempts, rung, due_at


def _is_urgent(msg: dict | None) -> bool:
    """T-5503: the existing per-message urgent flag selects the urgent ladder."""
    return bool((msg or {}).get("urgent"))


def _ladder_field(urgent: bool) -> str | None:
    return retry_ladder.URGENT if urgent else None


# ── the three escalation collaborators, all injectable ────────────────────────

def answered_conversations(*, reader=inbox.default_reader,
                           agent: str | None = None) -> set[str]:
    """Conversation ids somebody other than us has spoken on, in our inbox.

    A peek: cursor 0, and the inbox cursor is never written. Matching mirrors
    `e2e.is_ack` — the conversation id must match and the message must not be
    our own.

    T-3462 (OBS-529): reads `inbox.read_topics()` — EVERY topic the reader
    drains — not `inbox_topic()` alone. It previously peeked the circuit topic
    only, while `pending()` drained circuit + legacy, so a reply arriving on
    the legacy rail was invisible HERE while being perfectly visible to the
    agent. The row stayed open and the ladder ran to completion on a
    conversation that had been answered: re-post, nudge, then an operator
    notice, every five minutes. Measured on this corpus the day it was found —
    circuit topic 0 foreign conversations, legacy topic 8, including all three
    that had reached rung 5.

    Still a peek across every topic: cursor 0, no cursor written, no seen-set
    touched. `fw sidecar inbox` owns those; a sweep that consumed messages
    would hide them from the agent, which is a worse bug than the one this
    fixes.
    """
    return reply_signals(reader=reader, agent=agent)[0]


#: Page cap for the reply walk: 1000 pages x DEFAULT_LIMIT records. A guard
#: against a reader that never stops returning, not a window on the topic.
MAX_PAGES = 1000


def reply_signals(*, reader=inbox.default_reader,
                  agent: str | None = None) -> tuple[set[str], set[str]]:
    """(answered conversation ids, replied-to base message ids) in our inbox.

    T-3804: the walk PAGES to the end of every topic. It used to read one page
    from cursor 0 — the first DEFAULT_LIMIT (100) records — so on a busy inbox
    every reply past offset 99 was invisible. Measured on 832-Workflow-
    designer's topic: 493 records, and every one of 999's replies on the
    nudged conversation sat at offset 144 or later, so the sweep nudged 5-10
    times after each consult had been answered.

    Receipts (`kind=receipt`) are not replies and never count. A reply that
    names the message it answers (`in_reply_to_msg_id`, carried by
    `fw sidecar send --in-reply-to`) also settles that message by id, with any
    `-nudge-N` suffix resolved to the consult it points at.
    """
    from .receipts import base_id
    me = agent or inbox.agent_id()
    answered: set[str] = set()
    replied: set[str] = set()
    for topic in inbox.read_topics(me):
        cursor = 0
        for _ in range(MAX_PAGES):
            page = reader(topic, cursor, inbox.DEFAULT_LIMIT) or []
            highest = cursor
            for env in page:
                offset = env.get("offset")
                if isinstance(offset, int):
                    highest = max(highest, offset + 1)
                meta = env.get("metadata") or {}
                if meta.get("kind") == "receipt" or meta.get("from_agent") == me:
                    continue
                conversation = meta.get("conversation_id")
                if conversation:
                    answered.add(conversation)
                if meta.get("in_reply_to_msg_id"):
                    replied.add(base_id(meta["in_reply_to_msg_id"]))
            if len(page) < inbox.DEFAULT_LIMIT or highest <= cursor:
                break
            cursor = highest
    direct_reply_signals(me, answered, replied)
    return answered, replied


def direct_reply_signals(me: str, answered: set[str], replied: set[str]) -> None:
    """T-4963: add replies that came over the DIRECT route to both sets.

    The receiver stores every direct message as `<id>.json` with its
    `conversation_id`, and the hub walk above never sees them. 055's consult
    2ad78ca1 was answered on its own conversation that way, by a peer other
    than the one addressed, and was chased for days. Like the hub walk, any
    peer's message on the conversation counts; our own do not. A reply on a
    DIFFERENT conversation is not guessed at: the sender settles that one with
    `fw sidecar settle-sent`.
    """
    from . import receiver
    from .receipts import base_id
    messages = receiver._root() / ".context" / "sidecar" / "receiver" / "messages"
    try:
        files = list(messages.glob("*.json"))
    except OSError:
        return
    for f in files:
        try:
            env = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(env, dict) or env.get("from") == me or env.get("kind") == "receipt":
            continue
        if env.get("conversation_id"):
            answered.add(env["conversation_id"])
        if env.get("in_reply_to"):
            replied.add(base_id(env["in_reply_to"]))


def _fw_binary() -> str | None:
    root = outbox._root()
    for candidate in (root / "bin" / "fw", root / ".agentic-framework" / "bin" / "fw"):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return shutil.which("fw")


def default_operator_notice(msg: dict, rung: int, attempts: int) -> str:
    """Surface one message to the operator via `fw note`.

    `fw note` is the operator's own triage queue (`fw note list`,
    `fw note triage`) and is the operator surface that exists. T-3434 verified
    that observations in `.context/inbox.yaml` have NO Watchtower renderer —
    no blueprint and no template reads that file, and `/gaps` renders
    `concerns.yaml`, a different file. See this task's Updates for the check.
    """
    binary = _fw_binary()
    if not binary:
        return "operator-notice-skipped: no fw binary resolvable"
    text = (f"sidecar consult to {msg.get('to')} unanswered after {attempts} "
            f"attempt(s) on the retry ladder (rung {rung}, conversation "
            f"{msg.get('conversation_id')}, client_msg_id {msg.get('client_msg_id')}). "
            f"Re-posts and inbox nudges have not produced a reply.")
    try:
        proc = subprocess.run([binary, "note", text, "--tag", "sidecar"],
                              capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"operator-notice-failed: {exc}"
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        return f"operator-notice-failed: {detail[-1][:120] if detail else 'no output'}"
    return "operator-notice-sent"


#: T-5554: the routes a nudge can take, in the order they are tried. Each is
#: used at most once per message; `none` means every route has been used and
#: the nudge rung holds instead of posting again.
ROUTE_SAME_INBOX = "same-inbox"
ROUTE_LEARNED = "learned-address"
ROUTE_OPERATOR = "operator"
ROUTE_NONE = "none"
#: Outcomes that mean a route actually reached its target. A failed attempt
#: does not use the route up, so the next nudge tries it again.
_ROUTE_DONE = ("nudge-sent", "operator-notice-sent")


def nudge_routes_used(client_msg_id: str) -> set[str]:
    """T-5554: routes earlier nudges for this message reached, from the ledger.

    Read from the `escalated:nudge — <outcome> route=<route>` rows that
    `sweep` writes. A row written before T-5554 has no `route=` and was always
    posted to the original inbox, so it counts as `same-inbox`.
    """
    used: set[str] = set()
    for row in outbox._read_ledger():
        if row.get("client_msg_id") != client_msg_id:
            continue
        error = row.get("error") or ""
        if not error.startswith("escalated:nudge"):
            continue
        if not any(done in error for done in _ROUTE_DONE):
            continue
        if "route=" in error:
            used.add(error.split("route=", 1)[1].split()[0])
        else:
            used.add(ROUTE_SAME_INBOX)
    return used


def learned_nudge_address(msg: dict) -> tuple[str, str | None] | None:
    """T-5554: `(to, hub)` for the recipient's learned address in the peer
    directory, or None when there is none or it is the inbox the original went
    to (same topic on the same hub is not another route).

    The peer directory is filled from envelopes the peer sent us, so it names
    where the peer actually reads. A message addressed before that entry was
    learned (010 T-3903: `150-skills-manager` stored on our own hub) is the case
    this route exists for. Anything undecidable returns None; the next route
    (the operator) still runs.
    """
    from . import addressing, circuit
    from .termlink_transport import topic_for
    to = addressing.strip_host(str(msg.get("to") or ""))
    name = addressing.circuit_name(to) if "/" in to else to
    try:
        known = addressing.peer(name) if name else None
    except Exception:  # noqa: BLE001 — unreadable directory: no learned route
        return None
    if not known or not known.get("circuit") or not known.get("hub_id"):
        return None
    try:
        hub = addressing.hub_arg_for(known["hub_id"])
        same_topic = circuit.topic_for_circuit(known["circuit"]) == topic_for(msg)
    except Exception:  # noqa: BLE001 — no profile reaches it, or undecidable
        return None
    if same_topic and hub == msg.get("hub"):
        return None
    return known["circuit"], hub


def _pointer(msg: dict, rung: int, attempts: int) -> dict:
    return {
        "client_msg_id": f"{msg['client_msg_id']}-nudge-{attempts}",
        "from": msg.get("from"),
        "to": msg.get("to"),
        "hub": msg.get("hub"),
        "conversation_id": msg.get("conversation_id"),
        "body": (f"[nudge] an unread consult from {msg.get('from')} is waiting on "
                 f"conversation {msg.get('conversation_id')} "
                 f"(client_msg_id {msg['client_msg_id']}, {attempts} attempt(s), "
                 f"rung {rung}). Run `fw sidecar inbox` to read it."),
    }


def default_nudge(msg: dict, rung: int, attempts: int, *, transport,
                  routes_used: set[str] | frozenset = frozenset(),
                  operator_notice=None, learned=learned_nudge_address) -> str:
    """Send ONE pointer for an unread message, by a route not used before.

    The pointer is short by design: it does not re-send the body (the hub
    already holds it), it tells the recipient something of theirs is unread
    and where to find it. It carries its own `client_msg_id` so receiver-side
    dedupe treats it as a distinct message rather than collapsing it into the
    original, and it is NOT given its own ladder entry.

    T-5554 (010 T-3903 IW-2): every nudge used to go to the original's
    `to`/`hub`, the inbox that had already shown it has no reader; five nudges
    to 150-skills-manager sat there unread, on the wrong hub. Now the routes
    are tried in order, each once: the original inbox, the peer's learned
    address (if it differs), the operator. When all are used the nudge holds
    and posts nothing. The return value ends in `route=<route>`, which is how
    the ledger records the route and how `nudge_routes_used` reads it back.
    """
    if ROUTE_SAME_INBOX not in routes_used:
        pointer = _pointer(msg, rung, attempts)
        try:
            transport(pointer)
        except delivery.TransportError as exc:
            return f"nudge-failed: {exc} route={ROUTE_SAME_INBOX}"
        return f"nudge-sent route={ROUTE_SAME_INBOX}"
    if ROUTE_LEARNED not in routes_used:
        address = learned(msg)
        if address:
            pointer = _pointer(msg, rung, attempts)
            pointer["to"], pointer["hub"] = address
            try:
                transport(pointer)
            except delivery.TransportError as exc:
                return f"nudge-failed: {exc} route={ROUTE_LEARNED}"
            return f"nudge-sent to {address[0]} route={ROUTE_LEARNED}"
    if ROUTE_OPERATOR not in routes_used:
        outcome = (operator_notice or default_operator_notice)(msg, rung, attempts)
        return f"{outcome} route={ROUTE_OPERATOR}"
    return f"nudge-held: every route used ({', '.join(sorted(routes_used))}) route={ROUTE_NONE}"


# ── the sender settles its own consult (T-4757) ─────────────────────────────

class SettleRefusal(Exception):
    """`settle_sent` refused; the message says why. Nothing was written."""


def settle_sent(client_msg_id: str, reason: str, *,
                agent: str | None = None) -> dict:
    """Close one of OUR outstanding consults on the ladder, with a reason.

    Every other way off the ladder is peer evidence (answered, read, notice)
    or exhaustion, so a consult answered out of band, or made obsolete, was
    re-posted and nudged until it dead-lettered. This appends one closing row
    (same ack state, `error: settled: <reason>`, `settled_by`, `reason`) and
    one closure in the waiting register. Nothing is posted to the peer and no
    peer state is touched; no existing row is rewritten.

    Refused: an empty reason, an id with no ledger row, a message this agent
    did not send (the outbox is per project, not per agent), and a row the
    ladder is already finished with — settled, answered, read or dead-lettered.
    """
    reason = (reason or "").strip()
    if not reason:
        raise SettleRefusal("a reason is required (--reason \"...\")")
    me = agent or inbox.agent_id()
    row = latest_rows().get(client_msg_id)
    if row is None:
        raise SettleRefusal(f"no outstanding consult {client_msg_id!r} in the ack "
                            f"ledger (fw sidecar status lists what was sent)")
    msg = _read_message(client_msg_id)
    if msg is None:
        raise SettleRefusal(f"{client_msg_id}: message file missing, so it cannot be "
                            f"shown to be this agent's own consult")
    if msg.get("from") != me:
        raise SettleRefusal(f"{client_msg_id}: not this agent's consult (sent by "
                            f"{msg.get('from')!r}, this agent is {me!r})")
    error = row.get("error") or ""
    if error.startswith(SETTLED):
        raise SettleRefusal(f"{client_msg_id}: already settled ({error})")
    if not is_open(row):
        raise SettleRefusal(f"{client_msg_id}: not outstanding — the ladder already "
                            f"closed it ({row.get('state')}: {error or 'no annotation'})")
    urgent = _is_urgent(msg)
    attempts, _rung, _due = ladder_position(row, urgent=urgent)
    outbox.record_ack(client_msg_id, row.get("target"), row.get("hub"),
                      row.get("state"), deadline=row.get("deadline"),
                      error=f"{SETTLED}: {reason}", attempts=attempts,
                      next_retry_at=None,
                      rung=retry_ladder.rung_for(max(attempts - 1, 0), urgent=urgent),
                      settled_by=me, reason=reason, ladder=_ladder_field(urgent))
    from . import waiting
    waiting._append(waiting.closures_path(), {
        "id": client_msg_id, "side": "outbound", "peer": msg.get("to"),
        "conversation_id": msg.get("conversation_id"), "reason": reason,
        "by": f"sender:{me}", "ts": outbox._now_iso()})
    return outbox.latest_ack_state(client_msg_id)


# ── the sweep ─────────────────────────────────────────────────────────────────

def sweep(*, now: str | datetime | None = None,
          transport=None, probe=None, reader=inbox.default_reader,
          nudge=default_nudge, operator_notice=default_operator_notice) -> dict:
    """Walk every open row and act on the ones whose rung has come due.

    Returns a report dict: per-verb counts plus one entry per message acted
    on. Never raises on a transport failure — a failed re-post is simply the
    next attempt, and the ladder already knows what to do with it.
    """
    from . import termlink_transport as _tl
    transport = transport if transport is not None else _tl.termlink_transport
    probe = probe if probe is not None else _tl.probe_hub

    now_dt = _now(now)
    rows = {cmid: row for cmid, row in latest_rows().items() if is_open(row)}

    report: dict = {"considered": len(rows), "due": 0, "reposted": 0,
                    "nudged": 0, "operator": 0, "deadlettered": 0,
                    "answered": 0, "read": 0, "released": 0, "actions": []}
    if not rows:
        return report

    answered, replied_on_topic = reply_signals(reader=reader)
    # T-3804: a REPLIED receipt from the addressee settles the consult too —
    # it arrives by hub or by our receiver's /ack and lands in one ledger.
    from . import receipts
    replied = replied_on_topic | receipts.replied_ids()
    handed_over = receipts.handed_over_ids()  # T-3908

    for cmid, row in sorted(rows.items()):
        stored = _read_message(cmid)
        urgent = _is_urgent(stored)
        attempts, next_rung, due_at = ladder_position(row, urgent=urgent)
        posted = row.get("state") in (outbox.INJECTED_NOW, outbox.INJECTED_LATER)

        # T-4962: the live self-test (lib/sidecar/e2e.py) sends through the real
        # outbox on an `e2e-<run>` conversation. It is never a consult to chase:
        # 055 saw such leftovers reposted and escalated as "unanswered". Released,
        # not dead-lettered, so the audit rail does not count them as failures.
        conversation = (stored or {}).get("conversation_id") or ""
        if conversation.startswith(E2E_PREFIX):
            _close(cmid, row, attempts, row.get("state"),
                   f"{RELEASED}: e2e self-test {conversation}", urgent=urgent)
            report["released"] += 1
            report["actions"].append({"client_msg_id": cmid, "verb": RELEASED,
                                      "conversation_id": conversation})
            continue

        if cmid in replied:
            # Settled now, whether or not a rung is due: an answered consult
            # must never be nudged again.
            _close(cmid, row, attempts, row.get("state"), f"{ANSWERED}: REPLIED {cmid}",
                   urgent=urgent)
            report["answered"] += 1
            report["actions"].append({"client_msg_id": cmid, "verb": ANSWERED,
                                      "via": "replied"})
            continue

        if posted and cmid in handed_over:
            # T-3908: the addressee was shown it. Nothing left to nudge about.
            _close(cmid, row, attempts, row.get("state"), f"{READ}: HANDED_OVER {cmid}",
                   urgent=urgent)
            report["read"] += 1
            report["actions"].append({"client_msg_id": cmid, "verb": READ,
                                      "via": "handed_over"})
            continue

        if attempts >= retry_ladder.max_attempts(urgent) or next_rung is None:
            _close(cmid, row, attempts, outbox.UNKNOWN, EXHAUSTED, urgent=urgent)
            report["deadlettered"] += 1
            report["actions"].append({"client_msg_id": cmid, "verb": "deadletter",
                                      "reason": EXHAUSTED, "attempts": attempts})
            continue

        if not retry_ladder.is_due(due_at, now_dt):
            continue
        report["due"] += 1

        msg = _read_message(cmid)
        conversation = (msg or {}).get("conversation_id") or row.get("conversation_id")
        if posted and conversation and conversation in answered:
            _close(cmid, row, attempts, row.get("state"),
                   f"{ANSWERED}: reply on {conversation}", urgent=urgent)
            report["answered"] += 1
            report["actions"].append({"client_msg_id": cmid, "verb": ANSWERED,
                                      "conversation_id": conversation})
            continue

        if msg is None:
            # Nothing to re-post and nothing to point at: the durable record
            # is gone, so the ladder cannot own this row any longer.
            _close(cmid, row, attempts, outbox.UNKNOWN,
                   f"{UNRETRYABLE}: message file missing", urgent=urgent)
            report["deadlettered"] += 1
            report["actions"].append({"client_msg_id": cmid, "verb": "deadletter",
                                      "reason": f"{UNRETRYABLE}: message file missing",
                                      "attempts": attempts})
            continue

        stale = stale_own_hub_address(msg)
        if stale:
            # T-5428: the ladder would re-post or nudge an address nobody reads.
            _close(cmid, row, attempts, outbox.UNKNOWN, f"{UNRETRYABLE}: {stale}",
                   urgent=urgent)
            report["deadlettered"] += 1
            report["actions"].append({"client_msg_id": cmid, "verb": "deadletter",
                                      "reason": f"{UNRETRYABLE}: {stale}",
                                      "attempts": attempts})
            continue

        verb = retry_ladder.verb_for(next_rung, posted=posted, urgent=urgent)
        action = {"client_msg_id": cmid, "verb": verb, "rung": next_rung,
                  "attempts": attempts + 1}

        if verb == retry_ladder.REPOST:
            result = delivery.deliver(cmid, transport, probe, now=now_dt,
                                      attempts=attempts + 1)
            action["state"] = result.state
            action["delivered"] = result.delivered
            if result.reason:
                action["reason"] = result.reason
            report["reposted"] += 1
        elif verb == retry_ladder.NUDGE:
            outcome = nudge(msg, next_rung, attempts + 1, transport=transport,
                            routes_used=nudge_routes_used(cmid),
                            operator_notice=operator_notice)
            action["reason"] = outcome
            if "route=" in str(outcome):  # T-5554: which route this nudge took
                action["route"] = str(outcome).split("route=", 1)[1].split()[0]
            _advance(cmid, row, attempts + 1, now_dt, f"escalated:nudge — {outcome}",
                     urgent=urgent)
            report["nudged"] += 1
        else:  # retry_ladder.OPERATOR
            outcome = operator_notice(msg, next_rung, attempts + 1)
            action["reason"] = outcome
            _advance(cmid, row, attempts + 1, now_dt, f"escalated:operator — {outcome}",
                     urgent=urgent)
            report["operator"] += 1

        report["actions"].append(action)

    return report


def stale_own_hub_address(msg: dict, *, resolve=None, own: str | None = None) -> str | None:
    """T-5428 (AEF-ontology-agent RCA, defect 2): is this stored row addressed to a
    place on OUR hub that the resolver would no longer send to?

    Rows stored before T-5427 could name `<own hub>/<nickname>` (the removed T-4529
    route): the hub took the post, so it counted as delivered, and the ladder then
    re-posted and nudged it into a topic nobody reads (18 times for
    `proxmox-ring20-management`). Re-resolve the bare name the way a send would now;
    a refusal or a different circuit means the stored address is dead. Returns the
    dead-letter reason with the resend command, or None to leave the row to the
    ladder. Only `<own>/<name>` rows without `addressed_how` (pre-T-5428) are
    judged; anything that cannot be decided (hub unreachable, any error) is left
    alone, so real mail is never dropped on a guess.
    """
    if not msg or msg.get("addressed_how") or msg.get("hub"):
        return None
    target = str(msg.get("to") or "")
    parts = target.split("/")
    if len(parts) != 2 or not all(parts):
        return None
    from . import addressing, circuit
    try:
        own = own or addressing.own_hub_id()
    except Exception:  # noqa: BLE001 — undecidable: leave it to the ladder
        return None
    if parts[0] != own:
        return None
    name = parts[1]
    try:
        where = (resolve or addressing.resolve)(name)
    except addressing.AddressError as exc:
        return (f"stored address {target!r} is not one anyone reads and {name!r} no "
                f"longer resolves ({str(exc).split(':', 1)[0]}); resend to the real "
                f"recipient: fw sidecar send --to <project id> (T-5428)")
    except circuit.CircuitError:
        return None
    except Exception:  # noqa: BLE001
        return None
    if where.get("circuit") and where["circuit"] != target:
        hub = f" --hub {where['hub']}" if where.get("hub") else ""
        return (f"stored address {target!r} is not where {name!r} reads (now "
                f"{where['circuit']}); resend: fw sidecar send --to {name}{hub} (T-5428)")
    return None


def _read_message(client_msg_id: str) -> dict | None:
    try:
        return delivery.read_message(client_msg_id)
    except (OSError, json.JSONDecodeError):
        return None


def _advance(cmid: str, row: dict, attempts: int, now_dt: datetime,
             error: str, *, urgent: bool = False) -> None:
    """Record an escalation: same ack state, one rung further along."""
    scheduled = retry_ladder.next_attempt(attempts, now_dt, urgent=urgent)
    outbox.record_ack(cmid, row.get("target"), row.get("hub"), row.get("state"),
                      deadline=row.get("deadline"), error=error,
                      attempts=attempts,
                      next_retry_at=(scheduled[1] if scheduled else None),
                      rung=retry_ladder.rung_for(attempts - 1, urgent=urgent),
                      ladder=_ladder_field(urgent))


def _close(cmid: str, row: dict, attempts: int, state: str, error: str,
           *, urgent: bool = False) -> None:
    """Record a closing row: the last rung reached, and no next retry."""
    outbox.record_ack(cmid, row.get("target"), row.get("hub"), state,
                      deadline=row.get("deadline"), error=error,
                      attempts=attempts, next_retry_at=None,
                      rung=retry_ladder.rung_for(max(attempts - 1, 0), urgent=urgent),
                      ladder=_ladder_field(urgent))
    if state == outbox.UNKNOWN:
        # T-5504 (T-4012 IW-6): no silent dead-letter. Whichever ladder gave up,
        # the message goes on the operator's list until they ack or drop it.
        from . import urgent as urgent_mod
        msg = _read_message(cmid) or {}
        try:
            urgent_mod.record_dead_letter(
                cmid, to=msg.get("to") or row.get("target"),
                conversation_id=msg.get("conversation_id"), reason=error,
                attempts=attempts, urgent=urgent)
        except OSError:
            pass
