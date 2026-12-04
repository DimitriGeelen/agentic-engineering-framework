"""arc-011 sidecar — uniform delivery transport for the outbox.

T-3404 (T-3397 Amendment 5, slice 2). Slice 1 (T-3402, `outbox.py`) made
messages durable; this module delivers them.

Two things this module is deliberately built around, both from the design
doc rather than invented here:

1. **One path, not two.** Amendment 5 settles delivery as cross-host-capable
   by construction, with same-host as the *degenerate* case (`hub: None`).
   So there is no same-host branch: `hub` is data flowing through one code
   path, and the per-hub precondition probe runs for the local hub too.

2. **Failure is loud and non-terminal.** Amendment 4: TermLink supplies no
   retry-on-blip, and cross-hub posts bypass its offline queue entirely —
   a post either succeeds or fails loudly, with no free retry underneath.
   So a failed delivery here records the attempt and leaves the message in
   `STORED`, which is the one non-terminal state; retry is caller-owned and
   is idempotent because the `client_msg_id` travels with the retry. The
   failure row carries a deadline, so a message nobody retries is swept to
   `UNKNOWN` by `outbox.resolve_expired` rather than sitting stuck forever
   wearing a success label.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .. import retry_ladder
from . import outbox

DEFAULT_DEADLINE_SECONDS = 30


class TransportError(Exception):
    """A transport failed to post. Raised by the transport, never swallowed."""


@dataclass(frozen=True)
class ProbeResult:
    """Outcome of a hub's capability / version-floor precondition check."""

    ok: bool
    reason: str = ""
    # T-3905 (G-109): the refusal is about the SENDER's credential — no
    # usable secret, or the hub rejected it. Final: a retry runs as whoever
    # next runs the project's watcher, which is not the principal who sent.
    credential_refused: bool = False
    # T-5141/T-5142: a passing probe can still carry a failure of a weaker rung
    # (the unauthenticated reachability probe). Detail, never a verdict.
    note: str = ""
    # T-5236: the refusal is a missing or broken hubs.toml profile of THIS user —
    # {kind, hub, profile, fix, command} from profile_notices.gap(). Feeds the one
    # operator notice per (user, hub); never changes the verdict or the retry.
    profile_gap: dict | None = None


_AUTH_FAILURE = re.compile(
    r"Authentication failed|-32010|Token validation failed|invalid signature", re.I)


def is_auth_failure(text: str) -> bool:
    """T-3905: does a hub/transport error say the CREDENTIAL was rejected?
    (TermLink: `Authentication failed: -32010 Token validation failed:
    invalid signature`.) Reachability and version errors do not match."""
    return bool(_AUTH_FAILURE.search(text or ""))


@dataclass(frozen=True)
class DeliveryResult:
    client_msg_id: str
    state: str
    delivered: bool
    reason: str = ""
    # T-5142: detail that does not change the verdict (a delivered post whose
    # weaker reachability probe failed). Printed beneath the verdict line.
    note: str = ""


def _message_path(client_msg_id: str):
    return outbox._outbox_dir() / f"{client_msg_id}.json"


def _flag_path(client_msg_id: str):
    return outbox._outbox_dir() / f"{client_msg_id}.flag"


def read_message(client_msg_id: str) -> dict:
    with open(_message_path(client_msg_id), encoding="utf-8") as fh:
        return json.load(fh)


def _deadline_iso(now: datetime | None, seconds: int) -> str:
    base = now or datetime.now(timezone.utc)
    return (base + timedelta(seconds=seconds)).isoformat()


def always_ok_probe(hub: str | None) -> ProbeResult:
    """Default probe. Accepts every hub.

    A real probe checks the hub's advertised capabilities and version floor
    before it is treated as a valid send target (Amendment 5's cross-host
    extension, which that amendment makes an acceptance gate rather than a
    follow-up). This default exists so the transport seam is testable and so
    the caller must pass a real probe deliberately — it is NOT the probe to
    ship against a live fleet.
    """
    return ProbeResult(ok=True)


def deliver(client_msg_id: str, transport, probe=always_ok_probe, *,
            fast_path: bool = True, now: datetime | None = None,
            deadline_seconds: int = DEFAULT_DEADLINE_SECONDS,
            attempts: int = 1) -> DeliveryResult:
    """Deliver one stored message. Returns the resulting DeliveryResult.

    `transport(message: dict) -> Any` posts the message and raises
    TransportError on failure. `probe(hub) -> ProbeResult` gates the hub.
    `fast_path` distinguishes the two terminal success states Amendment 5
    defines: INJECTED_NOW (fired before the caller returns) from
    INJECTED_LATER (a later sweep delivered it).

    `attempts` is this delivery's position on the universal retry ladder
    (T-3434) — 1 for the producer's own in-process attempt, and whatever the
    sweep passes for a retry. Every row written here carries `attempts`, the
    `rung` this attempt was made on, and the `next_retry_at` the following one
    is due at, so the sweep never has to reconstruct a ladder position from
    timestamps. A successful
    delivery is scheduled too: `INJECTED_*` means the hub took it, not that
    anyone read it, and the unread case is the second failure class D-600
    escalates rather than abandons.
    """
    msg = read_message(client_msg_id)
    hub = msg.get("hub")
    target = msg.get("to")
    deadline = _deadline_iso(now, deadline_seconds)
    base = (now or datetime.now(timezone.utc)).isoformat()
    # `rung` names the rung THIS attempt was made on; `next_retry_at` is when
    # the following attempt comes due. Keeping the two on different clocks —
    # one backward-looking, one forward — is what lets a forensics reader
    # answer "where was it, and when is it next" from a single row.
    # T-5503: a message flagged urgent runs on the urgent ladder, and its rows
    # say so (`ladder: urgent`) so the sweep reads `attempts` on that ladder.
    urgent = bool(msg.get("urgent"))
    rung = retry_ladder.rung_for(attempts - 1, urgent=urgent)
    scheduled = retry_ladder.next_attempt(attempts, base, urgent=urgent)
    next_retry_at = scheduled[1] if scheduled else None

    def _record(state: str, error: str | None = None) -> None:
        outbox.record_ack(client_msg_id, target, hub, state, deadline=deadline,
                          error=error, attempts=attempts,
                          next_retry_at=next_retry_at, rung=rung,
                          ladder=retry_ladder.URGENT if urgent else None)

    # T-3887: a row written before T-3855 carries a bare `to` with a REMOTE hub.
    # topic_for resolves a bare name in OUR namespace, so every retry posted it
    # into the sender's own hub inbox, where nobody reads it (ring20-manager,
    # after its 1.8.0 refusal). Never post it: dead-letter it (the audit rail
    # counts ladder-unretryable) with the resend command.
    if hub and "/" not in str(target or ""):
        reason = (f"ladder-unretryable: pre-T-3855 address {target!r} would land in the "
                  f"sender's own namespace — resend: fw sidecar send --to {target} --hub {hub}")
        _record(outbox.UNKNOWN, reason)
        _consume_flag(client_msg_id)
        return DeliveryResult(client_msg_id, outbox.UNKNOWN, False, reason)

    def _credential_final(detail: str) -> DeliveryResult:
        # T-3905 (G-109): ring20 s6 step 6 — a wrong-secret send was STORED as
        # retryable and the watcher, holding the right secret, delivered the
        # message that "must NOT arrive". A refusal of the sender's authority
        # is an answer, not a delay: terminal, flag consumed, never re-posted.
        reason = (f"credential-refused (final, not retried): {detail} — fix the "
                  f"credential, then resend: fw sidecar send --to {target}"
                  + (f" --hub {hub}" if hub else ""))
        _record(outbox.UNKNOWN, reason)
        _consume_flag(client_msg_id)
        return DeliveryResult(client_msg_id, outbox.UNKNOWN, False, reason)

    verdict = probe(hub)
    if not verdict.ok:
        _note_profile_gap(verdict, client_msg_id)
        if getattr(verdict, "credential_refused", False):
            return _credential_final(verdict.reason)
        reason = f"hub-refused: {verdict.reason}"
        _record(outbox.STORED, reason)
        return DeliveryResult(client_msg_id, outbox.STORED, False, reason)

    try:
        transport(msg)
    except TransportError as exc:
        if is_auth_failure(str(exc)):
            return _credential_final(f"post refused: {exc}")
        reason = f"transport-failed: {exc}"
        _record(outbox.STORED, reason)
        return DeliveryResult(client_msg_id, outbox.STORED, False, reason)

    state = outbox.INJECTED_NOW if fast_path else outbox.INJECTED_LATER
    if msg.get("notice"):
        # T-4348: a notice expects no reply, so once the hub has it there is
        # nothing left to chase — closed here, never scheduled on the ladder.
        outbox.record_ack(client_msg_id, target, hub, state, deadline=deadline,
                          error="notice: delivered, no reply expected",
                          attempts=attempts, next_retry_at=None, rung=rung)
    else:
        _record(state)
    _consume_flag(client_msg_id)
    _resolve_profile_notice(hub, client_msg_id)
    return DeliveryResult(client_msg_id, state, True, note=getattr(verdict, "note", "") or "")


def _note_profile_gap(verdict, client_msg_id: str) -> None:
    """T-5236: a missing/broken profile reaches the operator once per (user, hub).
    Best effort: the notice ledger can never change a delivery outcome."""
    g = getattr(verdict, "profile_gap", None)
    if not g:
        return
    try:
        from . import profile_notices
        profile_notices.record(g, client_msg_id,
                               final=bool(getattr(verdict, "credential_refused", False)))
    except Exception:
        pass


def _resolve_profile_notice(hub, client_msg_id: str) -> None:
    """T-5236: a delivered send to `hub` resolves its notice."""
    if not hub:
        return
    try:
        from . import profile_notices
        profile_notices.resolve(hub, client_msg_id)
    except Exception:
        pass


def _consume_flag(client_msg_id: str) -> None:
    """Drop the dirty-bit so the message leaves `list_pending`.

    The message file itself is kept: it is the durable record of what was
    sent, and the flag alone is what marks work outstanding.
    """
    try:
        os.unlink(_flag_path(client_msg_id))
    except FileNotFoundError:
        pass
