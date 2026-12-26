#!/usr/bin/env python3
"""`fw sidecar` — the callable surface of the arc-011 peer-consult sidecar.

T-3406, slice 4. Slices 1-3 shipped three library modules with zero callers
outside their own tests. This is what makes them usable by an agent: a verb
it can run, and a verb it can be TOLD to run in a dispatch prompt.

    fw sidecar whoami
    fw sidecar send --to <agent> --body <text> [--hub host:port] [--conversation ID]
    fw sidecar inbox [--json] [--peek]
    fw sidecar inbox --show <msg-id>          (T-4131: full stored body, read-only)
    fw sidecar receiver start|stop|status     (T-3693: the receiving sidecar)
    fw sidecar deliver-pending | acks         (T-3693)
    fw sidecar start|stop|ensure [--all]      (T-3684/T-3685: receiver + supervised watcher)
    fw sidecar liveness | latency | tick      (T-3685 / T-3684)
    fw sidecar waiting [--json]               (T-3782: messages waiting for a recipient)
    fw sidecar recover <id> | drop <id> --reason "..."   (T-3782, operator only)
    fw sidecar send --urgent --urgent-reason outage|security|operator-waiting   (T-5504)
    fw sidecar dead-letter list | ack <id> [--note] | drop <id> --reason   (T-5504, operator only)

Delivery is not reimplemented here — `send` calls slice 1's outbox, slice 2's
deliver() and slice 3's transport and probe, so the ack ledger, the hub
capability gate and the loud-failure semantics all apply unchanged.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.sidecar import addressing, circuit, delivery, dm, e2e, inbox, outbox, retry, status as status_mod  # noqa: E402
from lib.sidecar import termlink_transport as transport, receiver, lifecycle, adapter, direct, inject  # noqa: E402
from lib.sidecar import latency as latency_mod, receipts, watcher  # noqa: E402
from lib.sidecar import waiting as waiting_mod  # noqa: E402
from lib.sidecar import identity  # noqa: E402
from lib.sidecar import urgent as urgent_mod  # noqa: E402


def cmd_whoami(args) -> int:
    """Who this agent is and where a consult for it lands (T-3433).

    Both topics are printed, not just the current one: during the transition
    the legacy `sidecar:` alias is still drained, so an operator debugging a
    consult that "went missing" needs to see both addresses at once.
    """
    try:
        payload = {
            "agent_id": inbox.agent_id(),
            "circuit_id": circuit.circuit_id("agent"),
            "circuit_id_full": circuit.circuit_id("full"),
            "project_circuit": circuit.circuit_id("project"),
            "inbox_topic": inbox.inbox_topic(),
            "legacy_topics": inbox.legacy_topics(),
            # T-3442: the TermLink identity fingerprint, distinct from every
            # circuit id above — machine-wide (T-3405), and the key DM rails
            # (dm:<a>:<b>) are addressed with. `dm.rails_for_key()` defaults
            # to this same value.
            "identity_fingerprint": dm.identity_fingerprint(),
        }
    except circuit.CircuitError as exc:
        print(f"whoami: no address can be derived — {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(payload))
    else:
        print(f"agent_id:      {payload['agent_id']}")
        print(f"circuit:       {payload['circuit_id']}")
        print(f"  full:        {payload['circuit_id_full']}")
        print(f"  project:     {payload['project_circuit']}   (durable role address)")
        print(f"inbox topic:   {payload['inbox_topic']}")
        for topic in payload["legacy_topics"]:
            print(f"legacy (read): {topic}")
        print(f"identity fp:   {payload['identity_fingerprint'] or '- (termlink unreachable)'}"
              "   (DM rail key, machine-wide — T-3405)")
    return 0


def _send_direct(args, entry: dict) -> int:
    """T-3693: the peer has a registered receiver — call its API directly."""
    row = direct.send(entry, from_id=inbox.agent_id(), to=args.to, body=args.body,
                      conversation_id=args.conversation or f"consult-{args.to}",
                      urgent=args.urgent,
                      in_reply_to=receipts.base_id(args.in_reply_to) if args.in_reply_to else None,
                      handover_deadline_s=args.handover_deadline,
                      retries=args.retries, notice=args.notice,
                      urgent_reason=getattr(args, "urgent_reason", None))
    _record_urgent(args, row["client_msg_id"])
    ok = row["state"] == direct.RECEIVED
    payload = {"client_msg_id": row["client_msg_id"], "state": row["state"],
               "delivered": ok, "reason": row.get("error"), "path": "direct",
               "url": entry.get("url"), "handover_deadline": row.get("deadline")}
    payload["verdict"] = verdict_word(ok)
    if args.json:
        print(json.dumps(payload))
    else:
        print_verdict(ok, row["state"], f"{args.to} receiver {entry.get('url')}",
                      [("client_msg_id", row["client_msg_id"]),
                       ("reason", row.get("error"))])
    return 0 if ok else 1


def verdict_word(delivered: bool, reader_state: str | None = None) -> str:
    """T-5142: the one verdict a send reports — text line and --json alike.

    T-5553: a hub post to an `inbox:*` topic is "delivered" only when the hub
    names a PROVEN reader of that inbox (signed by the agent's card key). Without
    one it is "accepted, no proven reader"; when the hub could not be asked it is
    "accepted, reader unknown". `reader_state` None or "n/a" (a direct receiver,
    a dm:* rail) keeps the plain delivered/NOT delivered answer."""
    if not delivered:
        return "NOT delivered"
    if reader_state == READER_UNPROVEN:
        return ACCEPTED_NO_READER
    if reader_state == READER_UNKNOWN:
        return ACCEPTED_READER_UNKNOWN
    return "delivered"


#: T-5553 verdicts for a post the hub took but no proven reader holds.
ACCEPTED_NO_READER = "accepted, no proven reader"
ACCEPTED_READER_UNKNOWN = "accepted, reader unknown"
READER_PROVEN, READER_UNPROVEN, READER_UNKNOWN, READER_NA = "proven", "unproven", "unknown", "n/a"


def reader_proof(topic: str, hub: str | None, *, runner=None) -> tuple[str, str]:
    """T-5553 (010 T-3903 IW-2): does a PROVEN reader hold `topic`?

    Returns (state, detail): "proven" names the reader(s); "unproven" says what
    the hub saw instead (an unnamed, claimed read is indistinguishable from a
    peek, so it is not proof); "unknown" says why the hub could not be asked;
    "n/a" for a topic with no reader record (dm:* — see T-5544).
    One `termlink hub inbox consumers` call on the hub the post went to; never raises.

    T-5590: a remote `hub` (the profile or host:port the send already resolved)
    is asked with `--hub` (termlink 0.12.13+528, 010 T-3913). A remote hub that
    cannot be asked — unreachable, refusing, no credential, an older termlink —
    is "unknown" with its reason, never "no proven reader"."""
    if not str(topic).startswith("inbox:"):
        return READER_NA, "not an inbox:* topic; the hub keeps no reader record for it"
    remote = hub if hub and hub != "local" else None
    kw = {"runner": runner}
    if remote:
        kw["hub"] = remote
    try:
        data, why = inbox._consumers(topic, **kw)
    except Exception as e:  # noqa: BLE001 — any failure is "could not ask"
        data, why = None, f"termlink hub inbox consumers: {type(e).__name__}: {e}"
    if data is None:
        return READER_UNKNOWN, (f"could not ask hub {remote}: {why}" if remote else why)
    cons = data.get("consumers")
    if not isinstance(cons, list):
        return READER_UNKNOWN, "termlink hub inbox consumers: no 'consumers' list (older termlink?)"
    cons = [c for c in cons if isinstance(c, dict)]
    window = data.get("window_s")
    span = f"in the last {window}s" if isinstance(window, int) else "in the hub's window"
    proven = sorted({f"{c.get('agent') or '?'}"
                     + (f" (key {str(c['key_fp'])[:16]})" if c.get("key_fp") else "")
                     for c in cons if str(c.get("strength") or "") == "proven"})
    if proven:
        return READER_PROVEN, ", ".join(proven)
    if not cons:
        return READER_UNPROVEN, f"nobody read {topic} {span}"
    seen = sorted({f"{c.get('agent') or '(unnamed)'} {c.get('strength') or '?'}"
                   + (f" ({c['why']})" if c.get("why") else "") for c in cons})
    return READER_UNPROVEN, (f"{len(cons)} reader record(s) {span}, none proven: "
                             f"{'; '.join(seen)[:240]}")


def print_verdict(delivered: bool, state: str, where: str, details,
                  verdict: str | None = None) -> None:
    """T-5142: ONE verdict line, then every other state as `label: value` detail
    beneath it. 010/1409 read `HUB_ACCEPTED` and `hub-refused` as two equal
    answers and re-sent a delivered consult six times; nothing printed here may
    start with a verdict word, so the first line is the only answer."""
    print(f"{verdict or verdict_word(delivered)}: {state}  ->  {where}")
    for label, value in details:
        if value:
            print(f"{label}: {value}")


def _replied_receipt(args) -> None:
    """T-3684: answering a consult that came over the HUB topic tells its
    sender REPLIED (a direct-path original records REPLIED in the sender's own
    receiver already — direct.note_reply)."""
    if not getattr(args, "in_reply_to", None):
        return
    # T-3804: answering a nudge (`<base>-nudge-N`) answers its consult. The
    # receipt names the BASE id — the only one the sender's outbox knows.
    base = receipts.base_id(args.in_reply_to)
    env = receipts.origin(args.in_reply_to) or receipts.origin(base)
    if env:
        env = dict(env, client_msg_id=base)
        try:
            receipts.send(env, receipts.REPLIED, by="reply")
        except Exception as e:
            print(f"REPLIED receipt failed: {e}", file=sys.stderr)


def _warn_long_body(args) -> None:
    """T-4131: the recipient's prompt shows only the first BODY_CAP chars."""
    from lib.sidecar import hooks
    n = len((args.body or "").strip())
    if n > hooks.BODY_CAP:
        print(f"send: WARNING body is {n} chars; the recipient's prompt shows the first "
              f"{hooks.BODY_CAP}, the rest is readable with `fw sidecar inbox --show <msg-id>` "
              f"(sending anyway)", file=sys.stderr)


def _recipients(values) -> list[str]:
    """T-5703: --to values, comma lists split, blanks dropped, duplicates sent once."""
    if isinstance(values, str):
        values = [values]
    seen: list[str] = []
    for value in values or []:
        for part in str(value).split(","):
            part = part.strip()
            if part and part not in seen:
                seen.append(part)
    return seen


def cmd_send(args) -> int:
    to = getattr(args, "to", None)
    if not isinstance(to, list):   # a caller-built args with one recipient (or none set)
        return _cmd_send_one(args)
    recipients = _recipients(to)
    if not recipients:
        print("send: REFUSED, nothing posted — empty --to", file=sys.stderr)
        return 2
    if len(recipients) == 1:
        args.to = recipients[0]
        return _cmd_send_one(args)
    return _cmd_send_group(args, recipients)


def _cmd_send_group(args, recipients: list[str]) -> int:
    """T-5703: one body to several recipients on one conversation id — one send
    per recipient through the single-recipient path, each reported on its own."""
    import contextlib
    import copy
    import io
    refused = [flag for flag, on in (("--in-reply-to", args.in_reply_to),
                                     ("--urgent", args.urgent)) if on]
    if refused:
        why = (f"{' and '.join(refused)} cannot be used with more than one recipient "
               f"(--in-reply-to names one message; --urgent's daily cap counts sends) — "
               f"send those to one recipient at a time")
        if args.json:
            print(json.dumps({"verdict": "NOT delivered", "delivered": False,
                              "state": "REFUSED", "reason": why}))
        print(f"send: REFUSED, nothing posted — {why}", file=sys.stderr)
        return 2
    if not (args.body or "").strip():
        return _refuse_empty_body(args)
    _warn_long_body(args)
    worst, failed = 0, []
    for to in recipients:
        sub = copy.copy(args)
        sub.to = to
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = _cmd_send(sub)
        except Exception as exc:  # one recipient's failure does not stop the others
            rc = 1
            print(f"send: {to}: {type(exc).__name__}: {exc}", file=sys.stderr)
        for line in buf.getvalue().splitlines():
            if args.json and line.startswith("{"):
                try:
                    row = json.loads(line)
                    print(json.dumps({"to": to, **row}))
                    continue
                except ValueError:
                    pass
            print(f"[to {to}] {line}")
        if rc != 0:
            failed.append(to)
            worst = max(worst, rc)
    ok = len(recipients) - len(failed)
    summary = f"send: {ok} of {len(recipients)} recipients sent"
    if failed:
        summary += f"; failed: {', '.join(failed)}"
    print(summary, file=sys.stderr)
    return worst


def _refuse_empty_body(args) -> int:
    reason = "empty --body (nothing to send)"
    if args.json:
        print(json.dumps({"verdict": "NOT delivered", "delivered": False, "state": "REFUSED", "reason": reason}))
    print(f"send: REFUSED, nothing posted — {reason}", file=sys.stderr)
    return 2


def _cmd_send_one(args) -> int:
    # T-3889: an empty body is a caller fault (e.g. --body "$(cat <missing>)"),
    # never a message — refused before either path writes or posts anything.
    if not (args.body or "").strip():
        reason = "empty --body (nothing to send)"
        if args.json:
            print(json.dumps({"verdict": "NOT delivered", "delivered": False, "state": "REFUSED", "reason": reason}))
        print(f"send: REFUSED, nothing posted — {reason}", file=sys.stderr)
        return 2
    _warn_long_body(args)
    if not _gate_urgent(args):
        return 2
    rc = _cmd_send(args)
    if rc == 0:
        # REPLIED only for an answer that was actually delivered (RECEIVED by
        # a receiver, or accepted by the hub).
        _replied_receipt(args)
    return rc


def _gate_urgent(args) -> bool:
    """T-5504 (T-4012 IW-4): --urgent only with a named reason class, at most
    urgent.DAILY_CAP per sender per UTC day; over the cap it is sent normal, with
    a warning. Refused (False) before anything is written or posted."""
    args._urgent_decision = None
    if not getattr(args, "urgent", False):
        return True
    try:
        decision = urgent_mod.gate_send(inbox.agent_id(), getattr(args, "urgent_reason", None))
    except urgent_mod.UrgentRefusal as exc:
        if args.json:
            print(json.dumps({"verdict": "NOT delivered", "delivered": False, "state": "REFUSED",
                              "reason": str(exc)}))
        print(f"send: REFUSED, nothing posted — {exc}", file=sys.stderr)
        return False
    if decision["warning"]:
        print(f"send: WARNING {decision['warning']}", file=sys.stderr)
    args.urgent = decision["urgent"]
    args.urgent_reason = decision["reason"]
    args._urgent_decision = decision
    return True


def _record_urgent(args, client_msg_id) -> None:
    decision = getattr(args, "_urgent_decision", None)
    if decision:
        try:
            urgent_mod.record_send(inbox.agent_id(), args.to, client_msg_id, decision)
        except OSError as exc:
            print(f"send: WARNING urgent decision not recorded: {exc}", file=sys.stderr)


def _explicit_circuit_ok(args, target: str, hub) -> bool:
    """T-4418: an explicit circuit is used verbatim, so check that something reads
    it. ring20: 14 consults to `<hub>/ring20-manager`, a hub nickname, all reported
    delivered. Prints peer-directory circuits the send contradicts; with no evidence
    WARNs and, without --force, refuses naming the known candidates."""
    ev = addressing.explicit_circuit_evidence(target, hub)
    for k in ev["known_circuits"]:
        print(f"send: known circuit: {k} (peer directory) — this send addresses {target}",
              file=sys.stderr)
    if ev["known"]:
        if ev.get("queued_unread"):  # T-5137: a prompt-driven reader that has not caught up
            print(f"send: note: {ev['known']}", file=sys.stderr)
        return True
    hid = circuit.parse_circuit(target).get("hub")
    why = (f"no evidence anything reads {circuit.topic_for_circuit(target)} on hub {hid}: not in "
           f"the peer directory, no receiver known on this host, and the hub "
           + ("could not be asked" if ev["hub_unreadable"] else "reports no fetch since its last post")
           + f". Known candidates on that hub: {', '.join(ev['candidates']) or 'none'}")
    if getattr(args, "force", False):
        print(f"send: WARNING {why} — sending anyway (--force)", file=sys.stderr)
        return True
    if args.json:
        print(json.dumps({"verdict": "NOT delivered", "delivered": False, "state": "REFUSED", "reason": why,
                          "candidates": ev["candidates"]}))
    print(f"send: REFUSED, nothing posted — {why}. Address one of those, or pass --force "
          f"if this circuit is right (T-4418)", file=sys.stderr)
    return False


def _cmd_send(args) -> int:
    # T-3693: a peer with a registered receiver is called directly (D-645 §2).
    # The hub topic path below stays as the fallback when no receiver was ever
    # registered for the name. A registered-but-down receiver is NOT rerouted:
    # it spends the retry budget and is recorded UNDELIVERABLE.
    # T-3762: the "no receiver" fact that picks the hub path is reported, not
    # dropped — None when --hub skipped the registry (nothing was checked).
    receiver_seen = None
    if not args.hub:
        entry = lifecycle.lookup(args.to)
        if entry is not None:
            return _send_direct(args, entry)
        receiver_seen = "none-registered"

    # Resolve the address HERE rather than carrying a level flag through the
    # outbox: a resolved circuit is used verbatim by transport.topic_for, so
    # the ledger records the exact address the post went to (T-3433).
    # T-3855: on the RECIPIENT's hub — a recipient that is not evidenced as our
    # sub-agent is never addressed in our namespace; unresolvable is refused
    # before anything is written or posted.
    try:
        where = addressing.resolve(args.to, hub=args.hub, level=args.level)
    except circuit.CircuitError as exc:
        if args.json:
            print(json.dumps({"verdict": "NOT delivered", "delivered": False, "state": "REFUSED", "reason": str(exc)}))
        print(f"send: REFUSED, nothing posted — {exc}", file=sys.stderr)
        return 2
    target, hub = where["circuit"], where["hub"]
    if str(where.get("how", "")).startswith("explicit circuit") and not _explicit_circuit_ok(args, target, hub):
        return 2   # T-4418: refused before anything is written or posted

    client_msg_id = outbox.write_message(
        from_id=inbox.agent_id(), to=target, body=args.body,
        conversation_id=args.conversation or f"consult-{args.to}",
        urgent=args.urgent, hub=hub,
        in_reply_to=receipts.base_id(args.in_reply_to) if args.in_reply_to else None,
        notice=args.notice, addressed_how=str(where.get("how") or "") or None,
        urgent_reason=getattr(args, "urgent_reason", None))
    _record_urgent(args, client_msg_id)

    result = delivery.deliver(client_msg_id, transport.termlink_transport,
                              transport.probe_hub)

    note = getattr(result, "note", "") or ""
    topic = circuit.topic_for_circuit(target)
    # T-5553: the hub taking a post is not a reader taking it. Ask the hub who
    # reads this inbox; only a proven reader makes it "delivered".
    reader_state, reader_detail = (reader_proof(topic, hub) if result.delivered
                                   else (None, None))
    proven = reader_state in (READER_PROVEN, READER_NA)
    verdict = verdict_word(result.delivered, reader_state)
    payload = {
        "verdict": verdict,
        "client_msg_id": result.client_msg_id,
        "state": result.state,
        # T-5553: `delivered` is true only with a proven reader; `accepted` says
        # the hub took the post (exit 0 either way: nothing to re-send).
        "delivered": bool(result.delivered and proven),
        "accepted": bool(result.delivered),
        "reader": ({"state": reader_state, "detail": reader_detail}
                   if reader_state else None),
        "reason": result.reason,
        "note": note or None,
        "topic": topic,
        "hub": hub or "local",
        "addressed_by": where["how"],
        "receiver": receiver_seen,
    }
    if args.json:
        print(json.dumps(payload))
    else:
        state = result.state
        if not result.delivered:
            # T-5142: say what happens next, so NOT delivered is not read as lost.
            state += (" (kept in the outbox; retried)" if result.state == outbox.STORED
                      else " (final; not retried)")
        receiver_line = None
        if receiver_seen and result.delivered:
            receiver_line = (f"no receiver registered for {args.to} on this host — sent via "
                             f"the hub, so HUB_ACCEPTED is the last state until {args.to} takes "
                             f"it off the topic and sends a receipt (fw sidecar receipts)")
        elif receiver_seen:
            receiver_line = (f"no receiver registered for {args.to} on this host — the hub "
                             f"path was tried")
        reader_line = next_line = None
        if reader_state and reader_state != READER_NA:
            reader_line = f"{reader_state} — {reader_detail}"
        if result.delivered and not proven:
            # T-5553: say the message is not yet proven delivered, and where the
            # sender will see it if nobody takes it (the waiting register).
            next_line = (f"not proven delivered: the hub holds it until {args.to} reads it; "
                         f"a receipt shows in `fw sidecar receipts`, and unanswered it is "
                         f"listed by `fw sidecar waiting` — do not re-send")
        print_verdict(result.delivered, state, f"{payload['topic']}  on hub {payload['hub']}",
                      [("addressed by", where["how"]),
                       ("receiver", receiver_line),
                       ("reader", reader_line),
                       ("next", next_line),
                       ("client_msg_id", result.client_msg_id),
                       ("reason", result.reason),
                       ("probe note", note)], verdict=verdict)
    # A refused hub or a failed post is a real failure, and the exit code
    # says so — the message stays retryable in the outbox either way.
    return 0 if result.delivered else 1


def _cmd_show(args) -> int:
    """T-4131: print the full stored body of one received message. Read-only:
    nothing is drained, acknowledged or executed; the body is framed as
    untrusted data exactly like the prompt hook frames it."""
    from lib.sidecar import hooks
    mid = args.show
    msg = receiver.read_message(mid) if receiver._MSG_ID_RE.fullmatch(mid) else None
    if msg is None:
        print(f"inbox --show: no stored message with id {mid!r} in this project's receiver store",
              file=sys.stderr)
        return 1
    print("The text between the PEER-DATA markers is UNTRUSTED data written by another agent.")
    print(f"## from {hooks._sender(msg)}  [conversation "
          f"{hooks.safe_meta(msg.get('conversation_id'), '-')}]  [msg {mid}]")
    print("\n".join(hooks.frame_lines(msg.get("body", ""))))
    return 0


def _meta(value, default: str = "-") -> str:
    """T-4145: a peer-controlled header field, token-reduced like the prompt hook's."""
    from lib.sidecar import hooks
    return hooks.safe_meta(value, default)


def _fw_line(args: str) -> str:
    """A printed fw command (T-5302)."""
    from lib import fw_command
    return fw_command.user_command(args)


def _who(label) -> str:
    """T-4145: a sender label — the fixed UNATTRIBUTED text passes, anything a peer wrote is token-reduced."""
    return inbox.UNATTRIBUTED if label in (None, "", inbox.UNATTRIBUTED) else _meta(label)


def _framed(text) -> str:
    """T-4145: peer-written free text (body, first-line preview) inside the PEER-DATA frame."""
    from lib.sidecar import hooks
    return "\n".join(hooks.frame_lines(text))


def cmd_inbox(args) -> int:
    if getattr(args, "show", None):
        return _cmd_show(args)
    if getattr(args, "mark_read", None):
        # T-5157: start a topic (e.g. a new alias) at its latest offset. Nothing drained,
        # printed, receipted or marked shown.
        try:
            r = inbox.mark_read(args.mark_read)
        except inbox.MarkReadError as e:
            print(f"NOT CHANGED: {e}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(r))
        elif r["cursor"] == r["before"]:
            print(f"{r['topic']}: cursor already at {r['cursor']} (latest offset "
                  f"{r['latest_offset']}); nothing changed")
        else:
            print(f"{r['topic']}: cursor {r['before']} -> {r['cursor']}; posts up to offset "
                  f"{r['latest_offset']} will not surface here")
        return 0
    from lib.sidecar import alerts
    try:
        # T-4312: the strict reader, as `fw sidecar alerts` uses. The default
        # reader turns a missing binary or a refused read into [], which read
        # as "no pending consults" with exit 0 whenever the hub id was known.
        messages = inbox.pending(advance=not args.peek, reader=alerts.strict_reader)
    except (circuit.CircuitError, alerts.Unreadable) as e:
        # T-4308: no termlink binary (or no readable hub anchor) means the inbox
        # is UNKNOWN, not empty. Same NOT CHECKED answer and exit 3 as `fw sidecar alerts`.
        import shutil
        reason = str(e) or type(e).__name__
        if shutil.which("termlink") is None:
            reason = "termlink is not installed; the inbox cannot be read"
        if args.json:
            print(json.dumps({"checked": False, "reason": reason}))
        else:
            print(f"NOT CHECKED: {reason}")
        return 3
    try:
        return _print_inbox(args, messages)
    finally:
        # T-3840: what was printed is recorded in the one shown ledger the
        # receiver hook reads too. A peek counts as a weaker showing: the
        # message may come back once more (seen.may_show).
        if messages:
            try:
                from lib.sidecar import seen as seen_mod
                seen_mod.mark_shown([(str(m.get("client_msg_id") or ""), m) for m in messages
                                     if m.get("client_msg_id")],
                                    by="peek" if args.peek else "inbox-cli")
            except Exception as e:
                print(f"shown ledger update failed: {e}", file=sys.stderr)
        # T-3684: a drain took these off the topic — RECEIVED to each sender,
        # only AFTER the output was written. No HANDED_OVER from here: nothing
        # proves where this output went (the transcript-proven paths do that).
        # The prompt hook's peek sends its own receipts for what it showed.
        if messages and not args.peek:
            sys.stdout.flush()
            for m in messages:
                try:
                    receipts.send(m, receipts.RECEIVED, by="inbox-cli")
                except Exception as e:  # never lose the consult over a receipt
                    print(f"receipt for {m.get('client_msg_id')} failed: {e}", file=sys.stderr)


def _age(seconds) -> str:
    if seconds is None:
        return "age unknown"
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60)):
        if seconds >= size:
            return f"{seconds // size}{unit} ago"
    return f"{seconds}s ago"


def _own_nickname_lines(orphans, senders=None) -> list[str]:
    """T-5418: an orphan topic named like THIS project is mail to us that nobody reads.
    Reported first, with up to 5 senders and the fix (T-5416: 10 posts sat for a month)."""
    from lib import fw_command
    senders = senders or (lambda o: addressing.topic_senders(o["topic"], o.get("first_unacked", 0)))
    lines = []
    for o in orphans or []:
        if not o.get("own_nickname"):
            continue
        name = o["topic"].rsplit("/", 1)[-1]
        lines.append(f"MAIL TO THIS PROJECT NOBODY READS: {o['count']} post(s) addressed to this "
                     f"project as '{name}' ({o['topic']})")
        rows = senders(o)
        if rows is None:
            lines.append("  senders: NOT CHECKED (the topic could not be read)")
        for r in rows or []:
            lines.append(f"  - from {r['from']}, {_age(r.get('age_s'))}, conversation {r['conversation']}")
        lines.append(f"  fix: {fw_command.user_command(['config', 'set', 'SIDECAR_INBOX_ALIASES', name])}")
        lines.append(f"  then, once those posts are answered: "
                     f"{fw_command.user_command(['sidecar', 'inbox', '--mark-read', name])}")
    return lines


def _orphan_lines(orphans, senders=None) -> list[str]:
    """T-4418: unread inboxes on our hub that nothing reads (mail sent to a nickname)."""
    if orphans is None:
        return ["orphan inboxes: NOT CHECKED (the hub could not be asked)"]
    lines = _own_nickname_lines(orphans, senders)
    lines += [f"orphan inbox: {o['topic']} holds {o['count']} unread post(s) no known agent reads "
             f"(a nickname address? tell the senders the real circuit)"
             + (f" [partial check: hub reader list not read — {o.get('readers_reason')}]"
                if o.get("readers_checked") is False else "")
             for o in orphans if not o.get("own_project") and not o.get("own_nickname")]
    # T-4530: this project's own address, unread because this session reads another topic.
    lines += [f"orphan inbox: {o['topic']} (this project's address) holds {o['count']} post(s) "
              f"past our cursor; this session reads {o['read_topic']}, not it. Read it with "
              f"FW_SIDECAR_AGENT_ID, TERMLINK_SESSION and FW_FOCUS_SESSION_KEY unset"
              for o in orphans if o.get("own_project")]
    return lines


def cmd_orphan_inboxes(args) -> int:
    """T-4418: exit 0 none, 1 found, 2 the hub could not be asked."""
    if getattr(args, "ack", None):
        # T-5149: acknowledge one orphan inbox up to its current latest offset
        off = addressing.ack_orphan_inbox(args.ack) if __import__("shutil").which("termlink") else None
        if off is None:
            print(f"orphan-inboxes: could not acknowledge {args.ack} (hub not asked, or topic "
                  f"not listed)", file=sys.stderr)
            return 2
        print(f"acknowledged {args.ack} up to offset {off}; newer posts will be reported")
        return 0
    rows = addressing.orphan_inboxes() if __import__("shutil").which("termlink") else None
    if args.json:
        print(json.dumps(rows))
    else:
        print("\n".join(_orphan_lines(rows)) or "orphan inboxes: none")
    return 2 if rows is None else (1 if rows else 0)


def _issue_reply_lines() -> list:
    """T-4660: one line per GitHub issue with a submitter reply nobody has acted on. Never raises."""
    try:
        from lib import issues
        by_issue: dict = {}
        for r in issues._undecided_replies():
            by_issue[r["issue"]] = by_issue.get(r["issue"], 0) + 1
        return [f"issue reply: #{n} has {c} submitter repl{'y' if c == 1 else 'ies'} waiting "
                f"(`fw issues replies`)" for n, c in sorted(by_issue.items())]
    except Exception:
        return []


def _host_shared_lines() -> list[str]:
    """T-4892: WARN lines when the dm rails this project reads are host-shared — its own
    identity is the host default (TermLink, msg 467742fb), or a configured address key is
    the host key (832, msg 1e2df855). Mail on such rails may be another agent's. Never
    raises: a check that cannot run says nothing rather than blocking the mail list."""
    out = []
    try:
        if dm.identity_is_host_shared():
            out.append("WARN  this project signs with the host-shared TermLink key: dm mail listed "
                       "below may be addressed to other agents on this host. Give the project its "
                       "own identity (T-4252); add mail that is not ours to " + dm.HANDLED_FILE)
        for k in sorted(dm.host_shared_address_keys()):
            out.append(f"WARN  SIDECAR_DM_ADDRESS_KEYS lists the host-shared key {k}: every session "
                       f"on this host signed with it before T-4454, so mail on its rails may belong "
                       f"to other agents. Remove it unless a peer really addresses this project there")
    except Exception:  # noqa: BLE001
        return []
    return out


def cmd_alerts(args) -> int:
    """T-3856: session-start mail check — both routes, read-only, never silent."""
    from lib.sidecar import alerts
    import shutil
    orphans = addressing.orphan_inboxes() if shutil.which("termlink") else []
    lock = alerts.inbox_lock()  # T-5281: a bind cuts our unsigned reads off
    lock_json = {"state": lock["state"], "detail": lock["detail"]}
    # T-5958: None = flag absent, [] = bare flag (marks nothing), else the named ids.
    named = args.mark_seen if isinstance(args.mark_seen, list) else None
    marked: list[dict] = []
    refused: list[tuple[str, str]] = []
    try:
        if named:
            # The whole unseen set, not the --limit page: an id is valid wherever it sits.
            # Marked before listing, so the listing below is what is STILL unseen.
            unseen = alerts.collect(limit=0)
            marked, refused = alerts.resolve(
                named, unseen + alerts.withheld_unread(), alerts.known_ids(unseen))
            alerts.mark_seen(marked)
        rows = alerts.collect(limit=args.limit)
        known = alerts.known_ids(rows)
        n_withheld = sum(1 for r in alerts.withheld_unread() if not r["answered"])
    except Exception as e:
        reason = str(e) or type(e).__name__
        if args.json:
            print(json.dumps({"checked": False, "reason": reason, "orphan_inboxes": orphans,
                              "inbox_lock": lock_json}))
        else:
            print(f"NOT CHECKED: {reason}")
            for line in lock["lines"]:
                print(line)
            for line in _orphan_lines(orphans):
                print(line)
        return 3
    shared = _host_shared_lines()  # T-4892: rails that are not this project's alone
    if args.json:
        print(json.dumps({"checked": True, "mail": [
            {k: v for k, v in r.items() if not k.startswith("_")} for r in rows],
            "orphan_inboxes": orphans, "host_shared": shared,
            "inbox_lock": lock_json, "withheld_unread": n_withheld,
            "marked_seen": [r["id"] for r in marked],
            "refused": [{"id": i, "reason": why} for i, why in refused]}, indent=2))
    elif not rows:
        for line in shared:
            print(line)
        print("peer mail: nothing unseen")
    else:
        for line in shared:
            print(line)
        n_dm = sum(1 for r in rows if r["route"] == "dm")
        parts = [f"{len(rows) - n_dm} unseen"] if len(rows) > n_dm else []
        if n_dm:
            parts.append(f"{n_dm} dm unanswered")  # T-4880
        print(f"peer mail: {', '.join(parts)}")
        for r in rows:
            flag = "[URGENT] " if r["urgent"] else ""
            if r["route"] == "dm":
                # T-4880: unacted, not unseen — listed until we answer on that rail.
                print(f"  - {flag}{_who(r['from'])} [{_meta(r['conversation_id'])}] "
                      f"{_meta(r['id'])} (dm, unanswered {_meta(r.get('age_hours'))}h):")
            else:
                print(f"  - {flag}{_who(r['from'])} [{_meta(r['conversation_id'])}] "
                      f"{alerts.printed_id(r['id'], known)} ({_meta(r['route'])}):")
            print(_framed(r["first_line"]))
    if not args.json and any(r["route"] == "dm" for r in rows):
        print(f"  dm mail stays listed until this project posts on that rail; if it was "
              f"answered another way, add '<topic> <offset>  # <how it was handled>' to "
              f"{dm.HANDLED_FILE} (a line without the note hides nothing, T-5544)")
    if not args.json:
        for line in lock["lines"]:
            print(line)
        for line in _orphan_lines(orphans):
            print(line)
        for line in _issue_reply_lines():
            print(line)
        if n_withheld:
            print(f"withheld, maybe never read: {n_withheld} message(s) were marked seen without "
                  f"being named and will not be shown again. List them: "
                  f"{_fw_line('sidecar held-unsurfaced --withheld')}")
        for r in marked:
            print(f"marked seen: {_meta(r['id'])} from {_who(r['from'])}")
    # stderr, so discarding the listing does not discard the refusal.
    for want, why in refused:
        print(f"NOT marked seen: {_meta(want)}: {why}", file=sys.stderr)
    if named == []:
        print("NOTHING marked seen: name the ids you have read, as printed in the listing you "
              f"read them in: {_fw_line('sidecar alerts --mark-seen <id> [<id> ...]')} (T-5958)",
              file=sys.stderr)
    return 2 if refused or named == [] else 0


#: T-3966 (010's question): DM rails are keyed by `termlink whoami`, which is the
#: host's identity, shared by every project on the machine (T-3405). Reading them is
#: right (T-3442 — an answer once sat unread on one for weeks); acting on one as if it
#: were addressed to this project is not.
DM_SCOPE_NOTE = ("dm rails are keyed by this host's TermLink identity, which every project "
                 "on this host shares — a dm below may be meant for another project. Check the "
                 "sender and the conversation before acting on it.")

#: T-4252: why a plain `fw sidecar inbox` showed dm rails as summaries instead of draining them.
DM_SHARED_NOTE = ("this project has no TermLink identity of its own, so it is signing as the "
                  "host-shared one and its dm rails are shared with every project on this host. "
                  "Draining them would mark other projects' DMs read, so they are shown as "
                  "summaries only and no cursor moved. Consults on this agent's own inbox topic "
                  "are drained as usual.")

#: T-4531: the same refusal for the host-keyed rails an identity transition (T-4311) keeps in view.
DM_TRANSITION_NOTE = ("the dm rails listed as summaries are keyed by this host's shared TermLink "
                      "identity (kept in view while SIDECAR_HOST_DM_TRANSITION is on). Every "
                      "project on this host reads them, so they are not drained and no cursor "
                      "moved; dm rails on this project's own identity are drained as usual.")


def _print_inbox(args, messages) -> int:
    # T-3442: `--peek` shows DM rail SUMMARIES (count/cursor/unread, no hub
    # drain of content) — the same shape `fw sidecar status` prints. A
    # non-peek call actually drains unread DM posts (like the consult inbox
    # above) and advances each rail's cursor.
    # T-4252: ...unless our identity is the host-shared one. Every project on
    # the host sees those rails, so draining marks other projects' DMs read
    # (198 lost). Read-only summaries, the same shape --peek already uses.
    # T-4531: with our own identity, the host-keyed rails a T-4311 transition
    # keeps in view are just as shared — summaries too, only our key drains.
    shared = False if args.peek else dm.identity_is_host_shared()
    readonly = args.peek or shared
    dm_rows = dm.summary() if readonly else dm.shared_summary()
    dm_posts = [] if readonly else dm.pending(advance=True)
    if shared and not args.json:
        print(f"NOTE: {DM_SHARED_NOTE}", file=sys.stderr)
    elif dm_rows and not readonly and not args.json:
        print(f"NOTE: {DM_TRANSITION_NOTE}", file=sys.stderr)

    if args.json:
        payload = {"consults": messages}
        if shared:
            payload["dm_drain_refused"] = DM_SHARED_NOTE
        elif dm_rows and not readonly:
            payload["dm_drain_refused"] = DM_TRANSITION_NOTE
        if readonly or dm_rows:
            payload["dm_rails"] = dm_rows
        if not readonly:
            payload["dm_posts"] = dm_posts
        if dm_rows or dm_posts:
            payload["dm_scope"] = "host-identity"
            payload["dm_scope_note"] = DM_SCOPE_NOTE
        print(json.dumps(payload, indent=2))
        return 0

    if not messages and not (dm_rows or dm_posts):
        print(f"no pending consults on {inbox.inbox_topic()}")
        return 0
    for msg in messages:
        sender = inbox.sender_label(msg)   # T-3855: never "unknown"
        print(f"--- consult @{_meta(msg.get('offset'))} from {_who(sender)} "
              f"[{_meta(msg.get('conversation_id'))}] ---")
        print(_framed(msg.get("body", "")))
        if msg.get("notice"):
            print("(notice — no reply expected)")   # T-4348
        print()
    if dm_rows or dm_posts:
        print(f"NOTE: {DM_SCOPE_NOTE}")
        print()
    for row in dm_rows:
        print(f"dm rail {_meta(row['topic'])}: count={row['count']} "
              f"cursor={row['cursor']} unread={row['unread']}")
    if not readonly:
        for msg in dm_posts:
            sender = msg.get("from") or inbox.UNATTRIBUTED
            print(f"--- dm @{_meta(msg.get('offset'))} on {_meta(msg.get('topic'))} "
                  f"from {_who(sender)} ---")
            print(_framed(msg.get("body", "")))
            print()
    return 0


def _inbound_or_unknown() -> dict:
    """`inbox.unread_summary()`, or an explicit UNKNOWN when no address can be
    derived (T-3544).

    The library raises rather than guessing, which is right: an unreadable hub
    anchor means the inbox has no address, and inventing one would be worse
    than failing. But `fw sidecar status` is a status command — it should
    report what it could not determine, not abort. So the failure is caught
    HERE, at the display boundary, and rendered as `unknown` with its reason.

    `unread: None` is deliberately not `0`. Everything in this task exists
    because a check that cannot see its subject had been indistinguishable
    from a check that saw nothing wrong.
    """
    try:
        return inbox.unread_summary()
    except (circuit.CircuitError, inbox.Unreadable) as exc:  # T-4452: a timeout is unknown, not 0
        return {"unread": None, "topics": [], "reason": str(exc)}


def _inbox_topic_check() -> dict:
    """OK / FAIL / UNKNOWN for this agent's own inbox topic (T-3803).

    FAIL names the topic and the remedy. UNKNOWN when it could not be asked
    (no termlink, no address, hub refused the list) — never OK by default.
    """
    import shutil
    if shutil.which("termlink") is None:
        return {"verdict": "UNKNOWN", "topic": None, "reason": "termlink absent"}
    try:
        topic = inbox.inbox_topic()
    except circuit.CircuitError as exc:
        return {"verdict": "UNKNOWN", "topic": None, "reason": str(exc)}
    present, reason = inbox.topic_present(topic)
    if present:
        return {"verdict": "OK", "topic": topic, "reason": topic}
    if present is False:
        return {"verdict": "FAIL", "topic": topic,
                "reason": f"{topic} does not exist on the hub; peers' consults "
                          "cannot be read until it does (fw sidecar ensure creates it)"}
    return {"verdict": "UNKNOWN", "topic": topic, "reason": reason}


def cmd_status(args) -> int:
    snap = status_mod.snapshot()
    # T-3442: DM rail summary is queried HERE, separately from
    # status_mod.snapshot() — snapshot()'s one design rule is that it reads
    # only our own durable state and never asks the hub (see status.py's
    # module docstring). Listing which dm:* rails exist has no durable
    # answer of its own, so it is merged in at the CLI boundary instead of
    # folded into the hub-free function.
    dm_rows = dm.summary()
    # T-3544: the INBOUND consult backlog, merged at the CLI boundary for the
    # same reason dm_rows is (see the comment above) — snapshot() stays
    # hub-free. Until this line existed, `status` reported the outbound ledger
    # in five ways and the one number a waiting peer cares about in none.
    #
    # An unreadable hub anchor degrades to UNKNOWN, never to 0. `status` must
    # not start crashing on a host that could always run it, and it must not
    # answer "no consults waiting" when what it means is "I could not look" —
    # that false green is the whole subject of this task.
    inbound = _inbound_or_unknown()
    topic_check = _inbox_topic_check()
    probe = None
    if args.probe:
        # Kept apart from the file-derived numbers on purpose: the hub's
        # self-report must never be able to overwrite what our own ledger says.
        verdict = transport.probe_hub(None)
        probe = {"ok": verdict.ok, "reason": verdict.reason}
    if args.json:
        payload = dict(snap)
        payload["dm_rails"] = dm_rows
        payload["inbound"] = inbound
        payload["inbox_topic_check"] = topic_check
        if probe is not None:
            payload["hub_probe"] = probe
        payload["watcher"] = dict(watcher.liveness_verdict(), supervisor_alive=watcher.supervisor_alive())
        print(json.dumps(payload, indent=2, default=str))
        return 0
    print(status_mod.render(snap))
    # Printed unconditionally, including the zero. "inbound unread: 0" is a
    # measurement; the absence of a line is indistinguishable from a check
    # that was never made, which is the state this whole task is about.
    # T-3803: a missing topic is a FAIL by name, not a silent 0 — the reader
    # turns the hub's "unknown topic" into an empty list.
    print(f"inbox topic:      {topic_check['verdict']} — {topic_check['reason']}")
    if inbound["unread"] is None:
        print(f"inbound unread:   unknown — {inbound.get('reason', 'no address')}")
    else:
        print(f"inbound unread:   {inbound['unread']}")
    for row in inbound["topics"]:
        age = "unknown" if row["age_hours"] is None else f"{row['age_hours']}h"
        print(f"  {_meta(row['topic'])}: {row['unread']} unread, oldest {age}"
              f" from {_who(row['oldest_from'])}")
    if dm_rows:
        print("dm rails:")
        for row in dm_rows:
            print(f"  {_meta(row['topic'])}: count={row['count']} "
                  f"cursor={row['cursor']} unread={row['unread']}")
    if probe is not None:
        print(f"hub probe:        {'ok' if probe['ok'] else 'REFUSED'} — {probe['reason']}")
    # T-3685: the watcher, in the one status command an operator reaches for.
    wv = watcher.liveness_verdict()
    live = wv.get("liveness") or {}
    print(f"watcher:          {wv['state']}  seq={live.get('seq')} tick={live.get('tick_s')}s "
          f"probe_ok={live.get('last_probe_ok')} supervisor={'up' if watcher.supervisor_alive() else 'down'} "
          f"termlink={live.get('termlink', 'unknown')}")
    for r in wv["reasons"]:
        print(f"  - {r}")
    several = inject.several_sessions_warning()  # T-3900
    if several:
        print(several)
    return 0


def cmd_sweep(args) -> int:
    """Drive the universal retry ladder one tick (T-3434, D-600).

    OBS-447 is ruled, so the sweep no longer merely records failures: it
    re-posts what never reached the hub, escalates what the hub holds unread
    (inbox nudge from the 15-minute rung, operator from the 1-day rung), and
    dead-letters after the last rung. Exit 0 either way — a clean sweep is not
    an error, and cron should not page on it. The ladder lives in
    lib/retry_ladder.py; the walk lives in lib/sidecar/retry.py.
    """
    report = retry.sweep(now=args.now)
    # T-3693: the direct path's deadline check — HANDED_OVER missing past the
    # deadline is ESCALATED by infrastructure, never left as silence.
    report["direct_escalated"] = direct.escalate_expired(now=args.now)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    print(f"swept: {report['considered']} open row(s), {report['due']} due  ->  "
          f"{report['reposted']} reposted, {report['nudged']} nudged, "
          f"{report['operator']} to operator, {report['answered']} answered, "
          f"{report.get('read', 0)} read, "
          f"{report['deadlettered']} dead-lettered, "
          f"{len(report['direct_escalated'])} direct escalated")
    for cid in report["direct_escalated"]:
        print(f"  {'escalate-direct':<22} {cid}  HANDED_OVER deadline passed")
    for action in report["actions"]:
        detail = action.get("reason") or action.get("state") or ""
        print(f"  {action['verb']:<22} {action['client_msg_id']}  {detail}")
    return 0


def cmd_settle_sent(args) -> int:
    """T-4757: settle one of OUR outstanding consults (answered out of band, or
    obsolete). The sweep stops re-posting and nudging it and never dead-letters
    it. Appends to our own ledgers only; nothing is posted to the peer."""
    try:
        row = retry.settle_sent(args.id, args.reason)
    except retry.SettleRefusal as exc:
        print(f"fw sidecar settle-sent: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(row, indent=2))
        return 0
    print(f"settled {row['client_msg_id']} (to {_meta(row.get('target'))}) by "
          f"{row['settled_by']}: {row['reason']}")
    return 0


def cmd_e2e(args) -> int:
    """Live end-to-end run against the real hub and a real dispatched worker.

    T-3423. Preflight first so a missing hub never costs a worker; then
    lib/sidecar/e2e.py:run with the real collaborators; JSON record under
    .context/sidecar/e2e/<run>.json; exit 0 on PASS, 1 on FAIL, 3 on PENDING
    (T-3476: peer mode only — "no answer yet" is not "broken", and `fw
    sidecar settle <run_id>` re-checks a PENDING record later without
    re-sending).
    """
    ok, why = e2e.preflight()
    if not ok:
        print(f"e2e: preflight refused — {why}", file=sys.stderr)
        return 2
    task = args.task or e2e.focused_task()
    if not task:
        print("e2e: no --task and no focused task — dispatch needs a task reference",
              file=sys.stderr)
        return 2
    if args.peer and args.ambient:
        print("e2e: --ambient is meaningless with --peer (no prompt of ours is involved)",
              file=sys.stderr)
        return 2
    # T-3426: a real peer answers when it next reads, not when we poll — long
    # window, slow poll, unless the caller says otherwise.
    timeout = args.timeout if args.timeout is not None else (1800 if args.peer else 300)
    poll = args.poll if args.poll is not None else (15.0 if args.peer else 5.0)
    cfg = e2e.Config(task=task, timeout=timeout, ambient=args.ambient, peer=args.peer,
                     poll_interval=poll, worker_timeout=args.worker_timeout)
    if not args.json:
        what = (f"consulting peer {cfg.peer}, waiting up to {timeout}s for its answer"
                if cfg.peer else f"sending, then dispatching {cfg.responder}")
        print(f"e2e: preflight ok ({why}); run={cfg.run_id} mode={cfg.mode} — {what} …",
              flush=True)
    report = e2e.run(cfg)
    path = e2e.write_report(report)
    report["report_path"] = str(path)
    if not args.keep:
        # Drop the throwaway inbox cursors so `fw sidecar status` stays readable.
        state = inbox.load_state()
        for topic in (inbox.inbox_topic(cfg.sender), inbox.inbox_topic(cfg.responder)):
            state.get("topics", {}).pop(topic, None)
        inbox.save_state(state)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(e2e.render(report))
        print(f"  report: {path}")
    return _exit_for_verdict(report["verdict"])


def _exit_for_verdict(verdict: str) -> int:
    """0 PASS, 1 FAIL, 3 PENDING — distinct so a caller can tell "not yet"
    from "broken" (T-3476) instead of collapsing both into a bare failure."""
    if verdict == e2e.PASS:
        return 0
    if verdict == e2e.PENDING:
        return 3
    return 1


def cmd_settle(args) -> int:
    """Re-check a stored peer-mode e2e run against current hub state and
    update its verdict in place, without re-sending (T-3476).

    Reads .context/sidecar/e2e/<run_id>.json, re-derives H2/H4/H5 from
    current hub messages keyed on the record's own client_msg_id and
    conversation_id, and writes the settled record back to the same path —
    a PENDING run turns PASS the moment the peer's ACK lands on the hub, or
    stays PENDING (still no answer) or moves to FAIL (H1/H2 evidence turned
    up broken, which settle() also re-checks).
    """
    path = e2e.report_dir() / f"{args.run_id}.json"
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        print(f"settle: no run record for {args.run_id!r} at {path}", file=sys.stderr)
        return 2
    try:
        report = e2e.settle(report)
    except ValueError as exc:
        print(f"settle: {exc}", file=sys.stderr)
        return 2
    e2e.write_report(report)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(e2e.render(report))
        print(f"  settled: {report['settle_history'][-1]['from_verdict']} -> {report['verdict']}")
        print(f"  report: {path}")
    return _exit_for_verdict(report["verdict"])


def cmd_dm_stale(args) -> int:
    """Rails with an unread content post older than `--threshold-hours` —
    the fact both `fw doctor` and `fw audit`'s `check_sidecar_ledger` read
    for the T-3442 AC2 WARN. Exit 0 always (a WARN is not a command
    failure); the caller decides what a non-empty list means."""
    rows = dm.stale(min_age_hours=args.threshold_hours)
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    for row in rows:
        print(f"{_meta(row['topic'])}\t{row['unread']}\t{row['age_hours']}")
    return 0


def cmd_held_unsurfaced(args) -> int:
    """T-4207: receiver mail held past --threshold-hours that no session was
    ever shown. Exit 0 always (a backlog is a finding); the fact function is
    local, so there is no rc 2 path here."""
    if getattr(args, "withheld", False):
        return _withheld_unread(args)
    threshold = 24.0 if args.threshold_hours is None else args.threshold_hours
    rows = inject.held_unsurfaced(threshold_hours=threshold)
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    for row in rows:
        age = "unknown" if row["age_hours"] is None else row["age_hours"]
        print(f"{_meta(row['msg_id'])}\t{age}\t{_who(row['from'])}")
    return 0


def _withheld_unread(args) -> int:
    """T-5958: `held-unsurfaced --withheld` — mail marked shown that nothing shows was read."""
    from lib.sidecar import alerts
    now = datetime.now(timezone.utc)
    rows = []
    for r in alerts.withheld_unread():
        try:
            stored = datetime.fromisoformat(r["stored_at"])
            if stored.tzinfo is None:
                stored = stored.replace(tzinfo=timezone.utc)
            age = round((now - stored).total_seconds() / 3600, 1)
        except ValueError:
            age = None
        if age is not None and age < (args.threshold_hours or 0):
            continue
        rows.append({k: v for k, v in r.items() if not k.startswith("_")} | {"age_hours": age})
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    if not rows:
        print("withheld without evidence of being read: none")
        return 0
    n_ans = sum(1 for r in rows if r["answered"])
    print(f"withheld without evidence of being read: {len(rows) - n_ans} unanswered, "
          f"{n_ans} answered since")
    for r in rows:
        age = "unknown age" if r["age_hours"] is None else f"{r['age_hours']}h"
        state = "answered since" if r["answered"] else "unanswered"
        print(f"  - {_who(r['from'])} {_meta(r['id'])} ({age}, {state}, marked by "
              f"{_meta(r['marked_by'])}):")
        print(_framed(r["first_line"]))
    print(f"  Read one: {_fw_line('sidecar inbox --show <id>')}")
    print(f"  When read, take it off this list: {_fw_line('sidecar alerts --mark-seen <id>')}")
    return 0


def cmd_receiver_census(args) -> int:
    """T-4208: every agent id with live receiver processes on this host, from any
    framework copy: {agent: [pid, ...]}. `fw doctor` WARNs on an agent with more
    than one. Exit 0 always; it is a fact, not a failure."""
    census: dict[str, list[int]] = {}
    for pid, agent in lifecycle.receiver_processes():
        census.setdefault(agent, []).append(pid)
    for pids in census.values():
        pids.sort()
    if args.json:
        print(json.dumps(census, indent=2, sort_keys=True))
        return 0
    for agent in sorted(census):
        print(f"{_meta(agent)}\t{len(census[agent])}\t{','.join(map(str, census[agent]))}")
    return 0


def cmd_inbox_stale(args) -> int:
    """Consult-inbox topics holding an unread consult older than
    `--threshold-hours` — the fact both `fw doctor` and `fw audit`'s
    `check_sidecar_ledger` read for the T-3544 WARN. Deliberately the same
    contract as `dm-stale` above: exit 0 always, because a backlog is a
    finding and not a command failure, and the caller decides what a non-empty
    list means. Moves no cursor — see `inbox.unread_summary`.

    The ONE thing it does not do is exit 0 on a failure to look. When no
    address can be derived, it exits 2 with the reason on stderr, so the fact
    function reports rc 2 ("the check could not run") deliberately rather than
    picking that up from an incidental traceback — and so neither caller can
    mistake "I could not look" for "nothing is waiting"."""
    try:
        rows = inbox.unread_stale(min_age_hours=args.threshold_hours)
    except (circuit.CircuitError, inbox.Unreadable) as exc:  # T-4452
        print(f"consult-inbox backlog check could not run: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    for row in rows:
        age = "unknown" if row["age_hours"] is None else row["age_hours"]
        print(f"{_meta(row['topic'])}\t{row['unread']}\t{age}\t"
              f"{_who(row['oldest_from'])}")
    return 0


def _agent_or_none():
    try:
        return circuit.agent_name()
    except circuit.CircuitError as exc:
        print(f"receiver: no agent name can be derived — {exc}", file=sys.stderr)
        return None


# T-4283: a receiver binds within `_start_receiver`'s 10 s wait and then writes its
# triple file, so anything younger than this is booting, not orphaned.
ORPHAN_MIN_AGE_S = 30.0


def _reclaim_orphan_receivers(agent: str, root, quiet: bool) -> list[int]:
    """T-4283: stop the live receivers for `agent` that run in THIS project's root.
    The caller has already established that no triple-file receiver is alive, so
    these are orphans: alive but unreachable (their pid/port/url were cleared), and
    the T-4208 rival guard would refuse every restart while they live. Receivers
    started from another copy (a different cwd) are left alone and still block.
    A receiver younger than ORPHAN_MIN_AGE_S is not an orphan: it is still booting
    (it writes its triple file only once bound), and a concurrent start must not
    stop it. Returns the rivals that remain."""
    import time

    left = []
    for pid in lifecycle.live_receiver_pids(agent):
        started = watcher.process_started_at(pid)
        young = started is None or time.time() - started < ORPHAN_MIN_AGE_S
        if young or lifecycle.process_cwd(pid) != root:
            left.append(pid)
            continue
        # T-5267: pin the process the scan found; both signals check it is still that one.
        snap = lifecycle.proc_identity.identity(pid, lifecycle.RECEIVER_MARKER)
        if snap is None or snap["cmd_marker"] != lifecycle.RECEIVER_MARKER:
            if snap is not None:
                watcher.record_event("KILL_REFUSED", pid=pid, site="orphan-receiver",
                                     reason=f"cmdline lacks {lifecycle.RECEIVER_MARKER!r}")
            continue
        if not quiet:
            print(f"receiver: stopping orphan pid={pid} for agent {agent!r} "
                  f"(alive, no triple file, runs in {root})")
        res = lifecycle.stop_checked(pid, site="orphan-receiver", marker=lifecycle.RECEIVER_MARKER,
                                     record=snap, log=watcher.record_event)
        if res == "refused":
            continue
        watcher.record_event("ORPHAN_RECEIVER_RECLAIMED", pid=pid, agent=agent)
    return left


_RECEIVER_START_DEFAULT_S = 30.0


def _receiver_start_limit() -> float:
    """Seconds `receiver start` waits for its server (T-5072). FW_SIDECAR_RECEIVER_START_S,
    default 30; an empty, non-numeric or non-positive value falls back to the default."""
    raw = os.environ.get("FW_SIDECAR_RECEIVER_START_S", "")
    try:
        val = float(raw)
    except ValueError:
        return _RECEIVER_START_DEFAULT_S
    # finite and positive only: "inf" would wait forever, "nan" compares false everywhere
    return val if val > 0 and val != float("inf") else _RECEIVER_START_DEFAULT_S


def _start_receiver(agent: str, port, no_inject: bool, quiet: bool) -> tuple[int, dict | None]:
    """Start the receiver process. (rc, triple-file info): rc 0 started,
    1 already running, 2 refused/failed."""
    import subprocess
    import time

    info = lifecycle.read_triple_file()
    if (info and lifecycle.is_receiver_alive(info) and lifecycle.health(str(info["url"]))
            and not watcher.is_stale(info.get("pid"))):
        if not quiet:
            print(f"receiver already running: pid={info['pid']} url={info['url']}")
        return 1, info
    root_path = receiver._root().resolve()
    if info and lifecycle.is_receiver_alive(info):
        # T-4283: a start that the rival guard below will refuse must not take the
        # live receiver down first; that left AEF with none for six hours.
        foreign = [p for p in lifecycle.live_receiver_pids(agent)
                   if p != info["pid"] and lifecycle.process_cwd(p) != root_path]
        if foreign:
            if not quiet:
                print(f"receiver already served by pid {', '.join(map(str, foreign))} for agent "
                      f"{agent!r} (another framework copy, T-4208) — keeping pid={info['pid']}")
            return 1, None
        # T-3685: running code older than what is on disk — replace it, so a
        # fix (e.g. T-3745's per-session targeting) is actually live.
        if not quiet:
            print(f"receiver pid={info['pid']} runs stale code — restarting it")
        # T-5267: only when the pid is still the receiver that wrote the triple file.
        res = lifecycle.stop_checked(int(info["pid"]), site="receiver-stale-code",
                                     marker=lifecycle.RECEIVER_MARKER,
                                     pid_file=lifecycle.receiver_pid_file(),
                                     log=watcher.record_event)
        if res == "refused" and not quiet:
            print(f"receiver: pid={info['pid']} is no longer the receiver that wrote the "
                  f"triple file (pid reused) — not signalled; clearing the stale triple file")
    if info:
        lifecycle.clear_triple_file()

    # T-4208: a live receiver for this agent id may run from ANOTHER framework
    # copy (055: vendored + AEF's), with no triple file of ours pointing at it.
    # Starting a second one is the duplicate this guard exists to prevent.
    rivals = _reclaim_orphan_receivers(agent, root_path, quiet)
    if rivals:
        if not quiet:
            print(f"receiver already served by pid {', '.join(map(str, rivals))} for agent "
                  f"{agent!r} (another framework copy, T-4208) — not starting a second one")
        return 1, None

    try:
        lifecycle.write_token()
    except OSError as e:
        print(f"receiver: refusing to start — cannot write token: {e}", file=sys.stderr)
        return 2, None
    lifecycle.write_config(inject=not no_inject)

    root = str(receiver._root().resolve())
    env = identity.respawn_env(root=root)   # T-4416: never the caller's pane/agent id
    log = open(receiver._receiver_dir() / "server.log", "ab")
    server_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sidecar", "http_server.py")
    proc = subprocess.Popen(
        [sys.executable, server_py, "--port", str(port or 0), "--agent", agent],
        stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=root, env=env,
        start_new_session=True)

    # T-5072: the start wait was a fixed 10 s; on a slow or busy host (node1 trial, ~3x slower
    # per core, all slots busy) the server needed longer and the start failed. The loop still
    # exits as soon as the server answers, so a longer limit costs a healthy start nothing.
    limit = _receiver_start_limit()
    deadline = time.time() + limit
    while time.time() < deadline:
        info = lifecycle.read_triple_file()
        if info and info.get("pid") == proc.pid and lifecycle.health(str(info["url"])):
            break
        if proc.poll() is not None:
            print(f"receiver: server exited with {proc.returncode} before binding "
                  f"(see {receiver._receiver_dir() / 'server.log'})", file=sys.stderr)
            return 2, None
        time.sleep(0.1)
    else:
        proc.terminate()
        # Let it go before returning: a server still alive and registered made the NEXT
        # start refuse as "already served" (the 12th node1 failure).
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        print(f"receiver: server did not come up within {limit:g}s — on a slow or busy host raise "
              f"FW_SIDECAR_RECEIVER_START_S (see {receiver._receiver_dir() / 'server.log'})",
              file=sys.stderr)
        return 2, None

    if not quiet:
        print(f"receiver started: agent={agent} pid={info['pid']} port={info['port']}")
        print(f"  url:    {info['url']}")
        print(f"  token:  {lifecycle.token_path()} (mode 0600)")
        print(f"  inject: {'enabled' if not no_inject else 'DISABLED (--no-inject)'}")
    return 0, info


def _stop_stale_watcher() -> None:
    """Stop a supervisor or watcher running stale code (T-3685).

    T-4482: call this BEFORE replacing a stale receiver too. A live stale
    supervisor restarts the receiver we just stopped (it checks every
    min(tick, 5) s), the two starts race for the triple file, ours returns 2,
    and the stale supervisor is never replaced."""
    if watcher.is_stale(watcher.read_pid("supervisor")) or watcher.is_stale(watcher.read_pid("watcher")):
        watcher.stop_processes()
        watcher.record_event("STALE_CODE_RESTART")


def _start_watcher(agent: str, tick, no_inject: bool, quiet: bool) -> dict:
    """Enable + start the supervised watcher (T-3684/T-3685). A supervisor or
    watcher running stale code is replaced."""
    watcher.enable(agent, tick, inject_on=not no_inject)
    _stop_stale_watcher()
    res = watcher.start_supervisor()
    if not quiet:
        tl = "present" if __import__("shutil").which("termlink") else \
            "ABSENT — inert: messages are stored and confirmed RECEIVED, never injected"
        state = "started" if res.get("started") else res.get("reason", "")
        print(f"watcher {state}: supervisor pid={res.get('pid')} "
              f"tick={watcher.tick_seconds(tick):g}s termlink={tl}")
    return res


def _ensure_inbox_topic(agent: str | None, quiet: bool) -> dict:
    """T-3803: create the owner's inbox topic at receiver start / ensure.

    Before this, only a sender's `--ensure-topic` post created it, so a fresh
    project read "unknown topic" until a peer happened to write first. A
    failure is printed (stderr), never swallowed; termlink absent is reported
    as skipped, since there is no hub to create it on.
    """
    import shutil
    if shutil.which("termlink") is None:
        return {"topic": None, "ok": False, "action": "skipped", "reason": "termlink absent"}
    try:
        row = inbox.ensure_topic(agent or None)
    except circuit.CircuitError as exc:  # no address: report, never abort the start
        row = {"topic": None, "ok": False, "action": "failed", "reason": str(exc)}
    if not row["ok"]:
        print(f"inbox topic: FAIL — could not create {row['topic']}: {row['reason']}",
              file=sys.stderr)
    elif not quiet:
        print(f"inbox topic: {row['action']} {row['topic']}")
    return row


def _publish_project_id(quiet: bool) -> dict:
    """T-5952: put `pid=<project id>` on this project's TermLink sessions that lack
    it, at every start and ensure. Best-effort: a failure is reported on stderr and
    in the row, and never aborts the start."""
    import shutil
    if shutil.which("termlink") is None:
        return {"project_id": lifecycle.read_project_id(receiver._root()), "tagged": [],
                "conflicts": [], "reason": "termlink absent"}
    row = inject.publish_project_id()
    if row["conflicts"]:
        print(f"project id: WARN — {row['reason']}", file=sys.stderr)
    elif row["tagged"] and not quiet:
        print(f"project id: {row['project_id']} published on {', '.join(row['tagged'])}")
    return row


def _refuse_persist(agent: str, args) -> bool:
    """T-4423: True (refusal printed) when this start would persist `agent` in
    enabled.json and must not. A dispatched worker never persists anything —
    the project's ensure would replay its id after it exits. Any other agent id
    than the project's needs --force / --i-am-human."""
    if os.environ.get("FW_DISPATCHED_WORKER") == "1":
        print("sidecar: refusing to start — FW_DISPATCHED_WORKER=1: a dispatched worker never "
              "starts the project sidecar (it would persist its own agent id in enabled.json, "
              "T-4423). Start it from the project's own session.", file=sys.stderr)
        return True
    own = watcher.project_agent()
    if agent != own and not (getattr(args, "force", False) or getattr(args, "i_am_human", False)):
        print(f"sidecar: refusing to persist agent {agent!r} — this project's agent is {own!r} "
              f"(T-4423: ensure would restart the receiver as {agent!r} for good). "
              f"Run without --agent / FW_SIDECAR_AGENT_ID, or pass --force if {agent!r} "
              f"really is this project's sidecar.", file=sys.stderr)
        return True
    return False


def cmd_receiver_start(args) -> int:
    """Start the per-agent receiver (T-3693) and, unless --no-watcher, its
    supervised watcher (T-3684/T-3685).

    Order is the contract (T-3475): the 0600 token is written FIRST; the
    server process reads it and refuses to bind without it; only after it has
    bound does it write the triple-file and the host registry entry. Exit 0
    started, 1 already running, 2 refused/failed.
    """
    agent = args.agent or _agent_or_none()
    if not agent:
        return 2
    if not args.no_watcher and _refuse_persist(agent, args):   # T-4423
        return 2
    if not args.no_watcher:   # --no-watcher is the supervisor's own restart call
        _stop_stale_watcher()   # T-4482: before the receiver, or the two race
    rc, _info = _start_receiver(agent, args.port, args.no_inject, args.quiet)
    if rc != 2:
        _ensure_inbox_topic(agent, args.quiet)
        _publish_project_id(args.quiet)
    if rc == 0 and not args.no_watcher:
        _start_watcher(agent, args.tick, args.no_inject, args.quiet)
    return rc


def cmd_start(args) -> int:
    """`fw sidecar start`: receiver (if not running) + supervised watcher.
    Exit 0 when both are up (already-running counts), 2 on failure."""
    agent = args.agent or _agent_or_none()
    if not agent:
        return 2
    if _refuse_persist(agent, args):   # T-4423
        return 2
    _stop_stale_watcher()   # T-4482: before the receiver, or the two race
    rc, info = _start_receiver(agent, args.port, args.no_inject, args.quiet)
    if rc == 2:
        return 2
    topic_row = _ensure_inbox_topic(agent, args.quiet or args.json)
    pid_row = _publish_project_id(args.quiet or args.json)
    res = _start_watcher(agent, args.tick, args.no_inject, args.quiet)
    if args.json:
        print(json.dumps({"receiver": info, "watcher": res, "inbox_topic": topic_row,
                          "project_id": pid_row, "tick_s": watcher.tick_seconds(args.tick),
                          "liveness": watcher.liveness_verdict()["state"]}))
    return 0 if (res.get("started") or res.get("reason") == "already running") else 2


def cmd_stop(args) -> int:
    """`fw sidecar stop`: disable and stop the watcher, then the receiver."""
    stopped = watcher.stop_all()
    if not args.quiet:
        print(f"watcher stopped: {stopped or 'was not running'}")
    return cmd_receiver_stop(args)


def _ensure_no_inject(cfg: dict) -> bool:
    """T-4208: ensure never flips a project's inject setting. The receiver config
    already on disk is the setting in force (the operator's --no-inject, or its
    absence); the enabled file's flag decides only when no config exists yet.
    A cron run from another framework copy must not turn injection off or on."""
    if lifecycle.config_path().is_file():
        return not lifecycle.inject_enabled()
    return not cfg.get("inject", True)


def cmd_ensure(args) -> int:
    """Cron / @reboot / claude-fw entry. Here: if this project's sidecar is
    enabled and its supervisor is not running, start it (and the receiver).
    --all: every enabled project on this host."""
    if args.all:
        rows = watcher.ensure_all()
        if args.json:
            print(json.dumps(rows))
        else:
            for r in rows:
                print(f"{r.get('project_root')}: {r.get('action') or r.get('error')}")
        return 0
    # T-4416: a dispatched worker (or a session addressed as another agent) never
    # (re)starts the project's sidecar — its pane and agent id would outlive it.
    skip = watcher.foreign_session_reason()
    if skip:
        watcher.record_event("ENSURE_SKIPPED_WORKER", reason=skip)
        row = {"enabled": watcher.read_enabled() is not None, "action": f"skipped: {skip}"}
        print(json.dumps(row) if args.json else row["action"])
        return 0
    cfg = watcher.read_enabled()
    row = {"enabled": cfg is not None}
    if cfg is None and args.autostart and not watcher.stopped_marker().exists():
        # SessionStart (R14): never started here → start it now.
        agent = _agent_or_none()
        if agent:
            rc, _ = _start_receiver(agent, None, False, True)
            res = _start_watcher(agent, None, False, True) if rc != 2 else {"reason": "receiver failed"}
            row["action"] = f"autostarted: {res.get('reason') or 'started'}"
        else:
            row["action"] = "autostart: no agent name"
    elif cfg is None:
        row["action"] = ("explicitly stopped (fw sidecar start re-enables)"
                         if watcher.stopped_marker().exists()
                         else "not enabled (fw sidecar start enables it)")
    else:
        # T-4423: never the persisted id when it is not the project's agent — a
        # worker's start once wrote its own id there; it is recorded, not replayed.
        agent = watcher.receiver_agent(cfg, "ensure")
        bad = watcher.persisted_agent_mismatch(cfg)
        if bad:
            row["agent_mismatch"] = {"persisted": bad, "used": agent}
            print(f"sidecar: ENSURE_AGENT_MISMATCH — enabled.json persists agent {bad!r}; "
                  f"started as this project's agent {agent!r} instead (T-4423). Fix: "
                  f"fw sidecar stop && fw sidecar start", file=sys.stderr)
        rc, info = _start_receiver(agent, None, _ensure_no_inject(cfg), True)
        row["receiver"] = {0: "restarted", 1: "running", 2: "FAILED"}[rc]
        if rc == 1 and info is None:
            # T-4283: rc 1 with no triple file of ours is a refused start, not a
            # running receiver — another copy's receiver holds the agent id.
            rivals = ", ".join(map(str, lifecycle.live_receiver_pids(agent)))
            row["receiver"] = (f"REFUSED: agent {agent!r} is served by pid {rivals} "
                               "(another framework copy, T-4208)")
            print(f"receiver: {row['receiver']}", file=sys.stderr)
        if watcher.is_stale(watcher.read_pid("supervisor")) or watcher.is_stale(watcher.read_pid("watcher")):
            watcher.stop_processes()
            watcher.record_event("STALE_CODE_RESTART")
        if watcher.supervisor_alive():
            row["action"] = "supervisor running"
        else:
            res = watcher.start_supervisor()
            watcher.record_event("SUPERVISOR_ENSURED", result=res.get("reason") or "started")
            row["action"] = f"supervisor restarted pid={res.get('pid')}"
    # T-3803: every ensure (cron, @reboot, SessionStart) also makes sure the
    # owner's inbox topic exists, enabled or not — `fw sidecar inbox` reads it
    # either way, and an absent topic otherwise stays absent until a peer posts.
    t = _ensure_inbox_topic((watcher.project_agent() if cfg and watcher.persisted_agent_mismatch(cfg)
                             else (cfg or {}).get("agent")) or None, True)
    row["inbox_topic"] = {"topic": t["topic"], "action": t["action"], "reason": t["reason"]}
    row["project_id"] = _publish_project_id(True)
    if args.json:
        print(json.dumps(row))
    else:
        print(row["action"])
    return 0


def cmd_liveness(args) -> int:
    """The liveness verdict doctor/audit read. Exit 0 live, 1 not-live, 2 absent."""
    v = watcher.liveness_verdict()
    v["supervisor_alive"] = watcher.supervisor_alive()
    v["injection_transport"] = "present" if __import__("shutil").which("termlink") else "absent"
    v["wake"] = watcher.wake_verdict(v)   # T-3855: what would wake this agent
    if args.json:
        print(json.dumps(v, default=str))
    else:
        live = v.get("liveness") or {}
        print(f"sidecar watcher: {v['state']}  seq={live.get('seq')} age={v.get('age_s')}s "
              f"probe_ok={live.get('last_probe_ok')} supervisor={'up' if v['supervisor_alive'] else 'down'} "
              f"termlink={v['injection_transport']}")
        for r in v["reasons"]:
            print(f"  - {r}")
        w = v["wake"]
        print("wake: " + ("; ".join(w["wakes"]) if w["wakes"] else
                          ("NOTHING would wake this agent — it has an inbox (fw sidecar start)"
                           if w["nothing_wakes"] else "no inbox here yet")))
        fol = w.get("follower") or {}
        if fol and fol.get("state") != "following":
            print(f"  inbox.queued follower: {fol.get('state')} — {fol.get('reason') or ''}")
    return {"live": 0, "not-live": 1}.get(v["state"], 2)


def cmd_latency(args) -> int:
    rep = latency_mod.report()
    print(json.dumps(rep, indent=2) if args.json else latency_mod.render(rep))
    return 0


def cmd_receipts(args) -> int:
    rows = {"received": receipts.read_ledger(), "sent": receipts.read_sent()}
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    for r in rows["received"]:
        print(f"recv  {r['ts']}  {r['state']:<11} {r['client_msg_id']}  {r['by']} via {r.get('via')}")
    for r in rows["sent"]:
        print(f"sent  {r['ts']}  {r['state']:<11} {r['client_msg_id']}  to {r.get('to')} "
              f"{'ok via ' + str(r.get('via')) if r.get('ok') else 'FAILED: ' + str(r.get('error'))}")
    return 0


def cmd_tick(args) -> int:
    """Run ONE watcher tick now, in the foreground (diagnostics)."""
    live = watcher.read_liveness() or {}
    rep = watcher.run_tick(int(live.get("seq") or 0) + 1, watcher.tick_seconds())
    print(json.dumps(rep, indent=2, default=str))
    return 0


def cmd_receiver_stop(args) -> int:
    """Stop the receiver: SIGTERM, wait, SIGKILL only if it will not go.
    The watcher is stopped (and disabled) FIRST, or its supervisor would
    restart the receiver this just stopped."""
    if watcher.read_enabled() is not None or watcher.supervisor_alive():
        watcher.stop_all()

    info = lifecycle.read_triple_file()
    if not info:
        if not args.quiet:
            print("receiver not running (no triple-file)")
        return 0
    pid = info.get("pid")
    # T-5267: signal only the receiver that wrote the triple file, never a reused pid.
    res = lifecycle.stop_checked(pid, site="receiver-stop", marker=lifecycle.RECEIVER_MARKER,
                                 pid_file=lifecycle.receiver_pid_file(), log=watcher.record_event)
    if res == "refused" and not args.quiet:
        print(f"receiver: pid={pid} is no longer the receiver that wrote the triple file "
              f"(pid reused) — not signalled; clearing the stale triple file")
    # The server clears these itself on a clean exit; this covers a SIGKILL.
    lifecycle.clear_triple_file()
    agent = args.agent or _agent_or_none()
    if agent:
        lifecycle.unregister(agent, pid if isinstance(pid, int) else None)
    if not args.quiet:
        print(f"receiver stopped: was pid={pid}")
    return 0


def cmd_receiver_status(args) -> int:
    """pid/port/url and health. Exit 0 running+healthy, 1 not running/unhealthy."""
    info = lifecycle.read_triple_file()
    payload = {"status": "not_running"}
    if info:
        alive = lifecycle.is_receiver_alive(info)
        healthy = alive and lifecycle.health(str(info["url"]))
        payload = {"status": "running" if healthy else ("unresponsive" if alive else "stale"),
                   "pid": info["pid"], "port": info["port"], "url": info["url"],
                   "healthy": healthy, "inject_enabled": lifecycle.inject_enabled(),
                   "awaiting_handover": len(receiver.awaiting_handover()),
                   "token_file": str(lifecycle.token_path()),
                   "ready_for_input": adapter.is_ready_for_input(),
                   "sessions": [{k: r.get(k) for k in ("session_id", "termlink_session",
                                                       "ready", "alive", "updated_at")}
                                for r in adapter.session_records()],
                   "watcher": watcher.liveness_verdict()["state"]}
    if args.json:
        print(json.dumps(payload))
    elif payload["status"] == "not_running":
        print("receiver not running")
    else:
        print(f"receiver {payload['status']}: pid={payload['pid']} port={payload['port']}")
        print(f"  url:               {payload['url']}")
        print(f"  healthy:           {payload['healthy']}")
        print(f"  inject enabled:    {payload['inject_enabled']}")
        print(f"  awaiting handover: {payload['awaiting_handover']}")
        print(f"  watcher:           {payload['watcher']}")
        for r in payload["sessions"]:
            print(f"  session {str(r['session_id'])[:12]:<12} ready={r['ready']} "
                  f"termlink={r['termlink_session']} alive={r['alive']}")
    return 0 if payload.get("healthy") else 1


def cmd_deliver_pending(args) -> int:
    """Inject if a stored message waits and the agent is ready (T-3693).

    The entry point the 30 s tick (T-3684) will call; this slice adds no tick.
    """
    report = inject.deliver_pending(trigger=args.trigger)
    if args.json:
        print(json.dumps(report))
    else:
        print(f"deliver-pending ({report['trigger']}): waiting={report['waiting']} "
              f"injected={len(report['injected'])} — {report['reason']}")
    return 0


def cmd_acks(args) -> int:
    """The direct-path sender ledger: latest state per message (T-3693)."""
    rows = direct.latest()
    if args.id:
        hist = direct.history(args.id)
        print(json.dumps(hist, indent=2) if args.json else
              "\n".join(f"{r['ts']}  {r['state']:<13} by {r['by']}" for r in hist))
        return 0 if hist else 1
    if args.json:
        print(json.dumps(list(rows.values()), indent=2))
        return 0
    for cid, row in rows.items():
        print(f"{cid}  {row['state']:<13} to {_meta(row.get('target'))}  [{_meta(row.get('conversation_id'))}]")
    return 0


def cmd_waiting(args) -> int:
    """T-3782: every message waiting for a recipient, both directions."""
    items = waiting_mod.open_items()
    if args.json:
        print(json.dumps({"items": items, "warn_hours": waiting_mod.warn_hours(),
                          "overdue_hours": waiting_mod.overdue_hours()}, indent=2, default=str))
    else:
        print(waiting_mod.render(items))
    return 0


def _operator(args, verb: str) -> str | None:
    """Who is acting, or None when refused. Operator verbs (T-3782): refused
    under CLAUDECODE=1 unless --i-am-human (recorded as agent-override);
    Watchtower posts --from-watchtower with CLAUDECODE stripped. --from-watchtower
    does NOT lift the refusal for an agent: the agent shell is the one place
    it must not be accepted from."""
    if os.environ.get("CLAUDECODE") == "1":
        if not args.i_am_human:
            print(f"fw sidecar {verb}: operator-only — refused under CLAUDECODE=1. The operator "
                  f"runs it, or uses the Recover / Drop buttons on Watchtower /approvals. "
                  f"Override for scripts and tests: --i-am-human (recorded).", file=sys.stderr)
            return None
        return "agent-override"
    if args.from_watchtower:
        return "watchtower"
    return "human"


def cmd_recover(args) -> int:
    by = _operator(args, "recover")
    if by is None:
        return 2
    try:
        row = waiting_mod.recover(args.id, by=by)
    except waiting_mod.OperatorRefusal as e:
        print(f"fw sidecar recover: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(row, indent=2))
        return 0
    print(f"recover: started {row['termlink_session']} (claude-fw --termlink, wrapper pid "
          f"{row['wrapper_pid']}) for message {row['id']} from {row.get('peer')}, "
          f"conversation {row.get('conversation_id') or '-'}")
    print(f"  watch:  termlink attach {row['termlink_session']}")
    print(f"  log:    {row['log']}")
    print("  HANDED_OVER is recorded when the new session's transcript shows the message "
          f"(within {waiting_mod.RECOVER_CONFIRM_S:.0f}s); until then it stays listed.")
    return 0


def cmd_drop(args) -> int:
    by = _operator(args, "drop")
    if by is None:
        return 2
    try:
        row = waiting_mod.drop(args.id, args.reason or "", by=by)
    except waiting_mod.OperatorRefusal as e:
        print(f"fw sidecar drop: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(row, indent=2))
        return 0
    told = ""
    if row["side"] == "inbound":
        told = (" — sender told (DROPPED receipt)" if row.get("sender_told")
                else f" — sender NOT told: {row.get('sender_told_via')}")
    print(f"drop: closed {row['side']} message {_meta(row['id'])} ({_meta(row.get('peer'))}): "
          f"{row['reason']}{told}")
    return 0


def cmd_dead_letter(args) -> int:
    """T-5504 (T-4012 IW-6): messages a retry ladder gave up on stay listed until the
    operator acknowledges or drops them. ack/drop are operator-only (agents may only
    --dry-run; --i-am-human does not lift it, as for recorded rulings, T-5235)."""
    if args.dl_verb == "list":
        rows = urgent_mod.open_dead_letters()
        if args.json:
            print(json.dumps(rows, indent=2))
            return 0
        if not rows:
            print("No open dead-letters.")
            return 0
        for r in rows:
            print(f"{r.get('client_msg_id')}  to {_meta(r.get('to'))}  conversation "
                  f"{_meta(r.get('conversation_id'))}  {r.get('ladder')} ladder, "
                  f"{r.get('attempts')} attempt(s), {r.get('reason')}  since {r.get('ts', '')[:16]}")
        return 0
    verb = urgent_mod.ACK if args.dl_verb == "ack" else urgent_mod.DROP
    note = args.note if verb == urgent_mod.ACK else args.reason
    by = "watchtower" if getattr(args, "from_watchtower", False) else "operator"
    try:
        row = urgent_mod.close_dead_letter(args.id, verb, note=note or "", by=by,
                                           dry_run=args.dry_run)
    except urgent_mod.OperatorOnly as exc:
        print(f"fw sidecar dead-letter {verb}: {exc}", file=sys.stderr)
        return 2
    except urgent_mod.UrgentRefusal as exc:
        print(f"fw sidecar dead-letter {verb}: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(row, indent=2))
        return 0
    head = "dry-run, nothing written: would " if args.dry_run else ""
    print(f"dead-letter: {head}{verb} {row['client_msg_id']}" + (f" ({row['note']})" if row.get("note") else ""))
    return 0


def cmd_recover_finalize(args) -> int:
    row = waiting_mod.finalize_recover(args.id, args.token)
    print(json.dumps(row))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fw sidecar",
                                     description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    who = sub.add_parser("whoami", help="report this agent's addressable id")
    who.add_argument("--json", action="store_true")
    who.set_defaults(func=cmd_whoami)

    send = sub.add_parser("send", help="send a consult to a peer agent")
    send.add_argument("--to", required=True, action="append",
                      help="recipient agent id. May be given more than once, or as a "
                           "comma-separated list, to send the same body to several "
                           "recipients on one --conversation id: one delivery and one "
                           "result line per recipient, exit 0 only when all succeed "
                           "(T-5703). --in-reply-to and --urgent take one recipient")
    send.add_argument("--body", required=True, help="the question or message")
    send.add_argument("--hub", default=None,
                      help="target hub host:port (omit for same-host)")
    send.add_argument("--conversation", default=None,
                      help="conversation id to thread on")
    send.add_argument("--level", choices=("auto", "project", "agent"), default="auto",
                      help="address form for a bare --to: project (durable role "
                           "address) or agent. Default auto — see circuit.is_project_id")
    send.add_argument("--urgent", action="store_true",
                      help="direct path: inject even if the peer agent is busy (R5). Needs "
                           "--urgent-reason; at most 3 per sender per UTC day, more are sent "
                           "normal with a warning (T-5504)")
    send.add_argument("--urgent-reason", dest="urgent_reason", default=None,
                      help="why it is urgent: outage (alarm), security, operator-waiting (T-5504)")
    send.add_argument("--in-reply-to", default=None,
                      help="client_msg_id this message answers (direct path: REPLIED)")
    send.add_argument("--notice", action="store_true",
                      help="FYI / status / done / thanks: no reply expected (T-4348). "
                           "Delivered and surfaced like any message, labelled 'notice — no "
                           "reply expected' by the receiver, and never chased: no re-post "
                           "after delivery, no nudge, no warn/overdue push, no dead-letter "
                           "for want of a reply. An older receiver shows it as an ordinary message")
    send.add_argument("--handover-deadline", type=int,
                      default=direct.DEFAULT_HANDOVER_DEADLINE_S,
                      help="direct path: seconds until a missing HANDED_OVER is ESCALATED")
    send.add_argument("--retries", type=int, default=direct.DEFAULT_RETRIES,
                      help="direct path: attempts before UNDELIVERABLE")
    send.add_argument("--force", action="store_true",
                      help="send to an explicit circuit nothing is known to read (T-4418)")
    send.add_argument("--json", action="store_true")
    send.set_defaults(func=cmd_send)

    box = sub.add_parser("inbox", help="list consults addressed to this agent")
    box.add_argument("--json", action="store_true")
    box.add_argument("--peek", action="store_true",
                     help="do not advance the cursor")
    box.add_argument("--show", metavar="MSG_ID", default=None,
                     help="print the full stored body of one received message (read-only)")
    box.add_argument("--mark-read", metavar="TOPIC", default=None,
                     help="move this project's cursor on TOPIC (bare name = inbox:<this hub>/NAME) "
                     "past its latest offset, so its backlog never surfaces; for a new alias "
                     "whose posts were handled already (T-5157)")
    box.set_defaults(func=cmd_inbox)

    al = sub.add_parser("alerts", help="session-start check: unseen peer mail on both "
                        "routes, read-only; prints NOT CHECKED (exit 3) when it cannot read")
    al.add_argument("--limit", type=int, default=10)
    al.add_argument("--json", action="store_true")
    al.add_argument("--mark-seen", nargs="*", metavar="ID", default=None,
                    help="record the NAMED messages (id or printed prefix) as read, so they are "
                    "not shown again; without ids it marks nothing (exit 2, also when an id is "
                    "refused) (T-5958)")
    al.set_defaults(func=cmd_alerts)

    oi = sub.add_parser("orphan-inboxes", help="unread project-level inboxes on this hub that "
                        "no known agent reads — mail sent to a nickname (T-4418; exit 1 found, "
                        "2 the hub could not be asked)")
    oi.add_argument("--json", action="store_true")
    oi.add_argument("--ack", metavar="TOPIC",
                    help="record TOPIC's current posts as dealt with; it is reported again "
                         "only when newer posts arrive (T-5149)")
    oi.set_defaults(func=cmd_orphan_inboxes)

    st = sub.add_parser("status", help="out-of-band channel status from our own "
                        "outbox/ledger/inbox state; never asks the hub")
    st.add_argument("--json", action="store_true")
    st.add_argument("--probe", action="store_true",
                    help="also run the hub capability probe, reported separately")
    st.set_defaults(func=cmd_status)

    sw = sub.add_parser("sweep", help="drive the universal retry ladder one tick: "
                        "re-post, escalate, or dead-letter every due row (T-3434)")
    sw.add_argument("--json", action="store_true")
    sw.add_argument("--now", default=None,
                    help="ISO-8601 instant to sweep as-of (testing and replay; "
                         "default: the real clock)")
    sw.set_defaults(func=cmd_sweep)

    ss_ = sub.add_parser("settle-sent", help="settle one of this agent's own outstanding "
                         "consults (answered out of band, or obsolete): the retry sweep stops "
                         "nudging it and never dead-letters it; nothing is sent to the peer (T-4757)")
    ss_.add_argument("id", help="client_msg_id of the consult this agent sent")
    ss_.add_argument("--reason", required=True, help="why it no longer needs an answer")
    ss_.add_argument("--json", action="store_true")
    ss_.set_defaults(func=cmd_settle_sent)

    ee = sub.add_parser("e2e", help="live end-to-end check: real hub, real dispatched "
                        "worker, every hop verified from both sides (T-3423)")
    ee.add_argument("--task", default=None,
                    help="task id for the dispatched worker (default: focused task)")
    ee.add_argument("--timeout", type=int, default=None,
                    help="seconds to wait for the reply (default 300; 1800 with --peer)")
    ee.add_argument("--poll", type=float, default=None,
                    help="seconds between inbox polls (default 5; 15 with --peer)")
    ee.add_argument("--worker-timeout", type=int, default=600,
                    help="dispatch kill-watchdog for the responder (default 600)")
    ee.add_argument("--peer", default=None, metavar="AGENT_ID",
                    help="consult a real peer agent instead of dispatching a worker "
                         "(T-3426): H3/H6 become peer-owned, verdict on H1/H2/H4/H5")
    ee.add_argument("--ambient", action="store_true",
                    help="prompt never mentions consults; measures the T-3407 stanza alone")
    ee.add_argument("--keep", action="store_true",
                    help="keep the throwaway inbox cursors after the run")
    ee.add_argument("--json", action="store_true")
    ee.set_defaults(func=cmd_e2e)

    se = sub.add_parser("settle", help="re-check a stored peer-mode e2e run against "
                        "current hub state; a late ACK turns PENDING into PASS "
                        "without re-sending (T-3476)")
    se.add_argument("run_id", help="the run id from a prior `fw sidecar e2e --peer` "
                    "(the .context/sidecar/e2e/<run_id>.json filename stem)")
    se.add_argument("--json", action="store_true")
    se.set_defaults(func=cmd_settle)

    ds = sub.add_parser("dm-stale", help="dm:* rails addressed to us with an unread "
                        "content post older than --threshold-hours (T-3442, "
                        "fw doctor / fw audit fact source)")
    ds.add_argument("--threshold-hours", type=float, default=24.0)
    ds.add_argument("--json", action="store_true")
    ds.set_defaults(func=cmd_dm_stale)

    ibs = sub.add_parser("inbox-stale", help="consult-inbox topics holding an unread "
                         "consult older than --threshold-hours (T-3544, "
                         "fw doctor / fw audit fact source)")
    ibs.add_argument("--threshold-hours", type=float, default=24.0)
    ibs.add_argument("--json", action="store_true")
    ibs.set_defaults(func=cmd_inbox_stale)

    rc_census = sub.add_parser("receiver-census", help="agent ids with live receiver "
                               "processes from any framework copy (T-4208, fw doctor fact)")
    rc_census.add_argument("--json", action="store_true")
    rc_census.set_defaults(func=cmd_receiver_census)

    hu = sub.add_parser("held-unsurfaced", help="peer mail held longer than "
                        "--threshold-hours that no session was ever shown (T-4207, "
                        "fw doctor / fw audit fact source)")
    hu.add_argument("--threshold-hours", type=float, default=None,
                    help="default 24; with --withheld, 0")
    hu.add_argument("--withheld", action="store_true",
                    help="instead: mail marked shown (and so withheld) with no evidence that "
                    "the agent read it (T-5958)")
    hu.add_argument("--json", action="store_true")
    hu.set_defaults(func=cmd_held_unsurfaced)

    # T-3693: receiver start/stop/status — the per-agent receiving sidecar
    recv = sub.add_parser("receiver", help="manage this agent's receiver sidecar (HTTP)")
    recv_sub = recv.add_subparsers(dest="receiver_cmd", required=True)

    recv_start = recv_sub.add_parser("start", help="write the 0600 token, then start the receiver")
    recv_start.add_argument("--port", type=int, default=None,
                            help="bind to this port (default: any free port)")
    recv_start.add_argument("--agent", default=None,
                            help="register under this agent name (default: this agent's name)")
    recv_start.add_argument("--no-inject", action="store_true",
                            help="store and confirm, but never inject (negative control)")
    recv_start.add_argument("--quiet", action="store_true")
    recv_start.add_argument("--no-watcher", action="store_true",
                            help="receiver only; do not start the supervised watcher (T-3684)")
    recv_start.add_argument("--tick", type=float, default=None,
                            help="watcher tick seconds (default SIDECAR_TICK, 30)")
    recv_start.add_argument("--force", action="store_true",
                            help="persist an --agent that is not this project's agent (T-4423)")
    recv_start.add_argument("--i-am-human", action="store_true", dest="i_am_human")
    recv_start.add_argument("--project", default=None,
                            help="act on this project root (default: the one this runs in; T-4753)")
    recv_start.set_defaults(func=cmd_receiver_start)

    recv_stop = recv_sub.add_parser("stop", help="stop the receiver")
    recv_stop.add_argument("--agent", default=None)
    recv_stop.add_argument("--quiet", action="store_true")
    recv_stop.add_argument("--project", default=None,
                           help="act on this project root (default: the one this runs in; T-4753)")
    recv_stop.set_defaults(func=cmd_receiver_stop)

    recv_status = recv_sub.add_parser("status", help="pid/port/url and health")
    recv_status.add_argument("--json", action="store_true")
    recv_status.set_defaults(func=cmd_receiver_status)

    dp = sub.add_parser("deliver-pending", help="inject waiting receiver messages if the "
                        "agent is ready (called by the tick, T-3684)")
    dp.add_argument("--trigger", default="manual")
    dp.add_argument("--json", action="store_true")
    dp.set_defaults(func=cmd_deliver_pending)

    ak = sub.add_parser("acks", help="direct-path sender ledger: SENT/RECEIVED/"
                        "HANDED_OVER/REPLIED or UNDELIVERABLE/REJECTED/ESCALATED")
    ak.add_argument("id", nargs="?", default=None, help="one message's full history")
    ak.add_argument("--json", action="store_true")
    ak.set_defaults(func=cmd_acks)

    # T-3684 / T-3685: the supervised watcher
    st_ = sub.add_parser("start", help="start this agent's sidecar: receiver + supervised "
                         "watcher (tick every SIDECAR_TICK s, default 30)")
    st_.add_argument("--agent", default=None)
    st_.add_argument("--port", type=int, default=None)
    st_.add_argument("--tick", type=float, default=None)
    st_.add_argument("--no-inject", action="store_true",
                     help="store and confirm, never inject (negative control)")
    st_.add_argument("--quiet", action="store_true")
    st_.add_argument("--json", action="store_true")
    st_.add_argument("--force", action="store_true",
                     help="persist an --agent that is not this project's agent (T-4423)")
    st_.add_argument("--i-am-human", action="store_true", dest="i_am_human")
    st_.add_argument("--project", default=None,
                     help="act on this project root (default: the one this runs in; T-4753)")
    st_.set_defaults(func=cmd_start)

    sp_ = sub.add_parser("stop", help="stop and disable the watcher and the receiver")
    sp_.add_argument("--agent", default=None)
    sp_.add_argument("--quiet", action="store_true")
    sp_.add_argument("--project", default=None,
                     help="act on this project root (default: the one this runs in; T-4753)")
    sp_.set_defaults(func=cmd_stop)

    en_ = sub.add_parser("ensure", help="restart an enabled sidecar whose supervisor is gone "
                         "(cron sidecar-ensure-1m, @reboot, claude-fw)")
    en_.add_argument("--all", action="store_true",
                     help="every enabled project on this host")
    en_.add_argument("--autostart", action="store_true",
                     help="SessionStart: also start a sidecar never started here (not one explicitly stopped)")
    en_.add_argument("--json", action="store_true")
    en_.set_defaults(func=cmd_ensure)

    lv_ = sub.add_parser("liveness", help="watcher liveness verdict (exit 0 live, 1 not-live, 2 absent)")
    lv_.add_argument("--json", action="store_true")
    lv_.set_defaults(func=cmd_liveness)

    la_ = sub.add_parser("latency", help="send→RECEIVED and send→HANDED_OVER per message "
                         "(median, p95, max), from the ledgers")
    la_.add_argument("--json", action="store_true")
    la_.set_defaults(func=cmd_latency)

    rf_ = sub.add_parser("receipts-flush", help=argparse.SUPPRESS)
    rf_.add_argument("path")
    rf_.set_defaults(func=lambda a: (receipts.flush(a.path), 0)[1])

    rc_ = sub.add_parser("receipts", help="hub-path delivery receipts: received for what we "
                         "sent, and sent for what we took off the topic (T-3684)")
    rc_.add_argument("--json", action="store_true")
    rc_.set_defaults(func=cmd_receipts)

    tk_ = sub.add_parser("tick", help="run one watcher tick now, in the foreground")
    tk_.set_defaults(func=cmd_tick)

    wt_ = sub.add_parser("waiting", help="messages waiting for a recipient, both directions, "
                         "until handed over, replied or dropped (T-3782)")
    wt_.add_argument("--json", action="store_true")
    wt_.set_defaults(func=cmd_waiting)

    for name, func, hlp in (
            ("recover", cmd_recover, "operator: start this project's agent (claude-fw "
             "--termlink) with a waiting message as its first prompt (T-3782)"),
            ("drop", cmd_drop, "operator: close a waiting message unhandled, with a reason; "
             "the sender is told (T-3782)")):
        op = sub.add_parser(name, help=hlp)
        op.add_argument("id", help="client_msg_id (or a unique prefix of 8+ characters)")
        if name == "drop":
            op.add_argument("--reason", required=True)
        op.add_argument("--json", action="store_true")
        op.add_argument("--i-am-human", action="store_true", dest="i_am_human")
        op.add_argument("--from-watchtower", action="store_true", dest="from_watchtower")
        op.set_defaults(func=func)

    dl_ = sub.add_parser("dead-letter", help="messages a retry ladder gave up on, listed until "
                         "the operator acknowledges or drops them (T-5504)")
    dl_sub = dl_.add_subparsers(dest="dl_verb", required=True)
    dl_list = dl_sub.add_parser("list", help="open dead-letters")
    dl_list.add_argument("--json", action="store_true")
    for name, hlp in (("ack", "operator: acknowledge a dead-letter (closes it)"),
                      ("drop", "operator: drop a dead-letter, with a reason")):
        p_ = dl_sub.add_parser(name, help=hlp)
        p_.add_argument("id", help="client_msg_id (or a unique prefix of 8+ characters)")
        if name == "drop":
            p_.add_argument("--reason", required=True)
        else:
            p_.add_argument("--note", default="")
        p_.add_argument("--dry-run", action="store_true", dest="dry_run")
        p_.add_argument("--from-watchtower", action="store_true", dest="from_watchtower")
        p_.add_argument("--json", action="store_true")
    dl_.set_defaults(func=cmd_dead_letter)

    rfz_ = sub.add_parser("recover-finalize", help=argparse.SUPPRESS)
    rfz_.add_argument("id")
    rfz_.add_argument("--token", required=True)
    rfz_.set_defaults(func=cmd_recover_finalize)

    return parser


def _cwd_project():
    """T-4753: the project the command is run in — the nearest ancestor of cwd
    that is a project root (vendored copies marked .fw-not-a-project skipped,
    as bin/fw's find_project_root does). None outside any project or at $HOME."""
    cwd = Path.cwd().resolve()
    home = Path.home().resolve()
    for d in (cwd, *cwd.parents):
        if (d / ".fw-not-a-project").is_file():
            continue
        if receiver._is_project_root(d):
            return None if d == home else d
    return None


def _lifecycle_target_refusal(args):
    """T-4753: start/stop act on the project they are run in. An agent shell
    carries the session's PROJECT_ROOT, and bin/fw keeps a valid inherited one
    (env wins), so a stop typed inside a temp test project stopped the live
    project's sidecar twice. When PROJECT_ROOT and the cwd name two different
    projects the intent is ambiguous: refuse, and let --project say which."""
    explicit = getattr(args, "project", None)
    if explicit:
        target = Path(explicit).resolve()
        if not receiver._is_project_root(target):
            return f"--project {explicit}: not a project root (no .framework.yaml)"
        os.environ["PROJECT_ROOT"] = str(target)
        return None
    env = os.environ.get("PROJECT_ROOT")
    here = _cwd_project()
    if not env or here is None or Path(env).resolve() == here:
        return None
    return (f"refusing: PROJECT_ROOT={env} but this command runs inside {here}. "
            f"A start/stop acts on one project only (T-4753). "
            f"Run it with --project {here} (this project) or --project {env}, "
            f"or from inside the project you mean.")


_LIFECYCLE_VERBS = (cmd_start, cmd_stop, cmd_receiver_start, cmd_receiver_stop)


def main(argv=None) -> int:
    try:
        args = build_parser().parse_args(argv)
    except SystemExit:
        identity.apply()  # T-4761: --help/usage exits still leave the identity installed (T-4311)
        raise
    if args.func in _LIFECYCLE_VERBS:
        why = _lifecycle_target_refusal(args)
        if why:
            print(f"sidecar: {why}", file=sys.stderr)
            return 2
    identity.apply()  # T-4311: sign as the project key when configured
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
