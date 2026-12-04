"""arc-011 sidecar — the rules around an URGENT message (T-5504, T-4012 GO IW-3..IW-7).

T-5503 gave urgent its own retry ladder. The operator's GO on T-4012 (2026-12-04)
accepted five more rules, and this module is where the decisions they need live:

  IW-3  urgent unread after URGENT_UNREAD_S (15 min) -> one operator push plus a line
        in `fw operator pending`. The push itself is the waiting register's
        (waiting.escalate, level LEVEL_URGENT); `unread_urgent()` is the listing.
  IW-4  an agent marks urgent only with a named REASON_CLASSES entry, at most
        DAILY_CAP urgent sends per sender per UTC day. Further ones go normal with a
        warning (`gate_send`). Every decision is a row in sends.jsonl, which
        `audit_summary()` lists for `fw audit`.
  IW-5  busy-session handling lives in inject.py (urgent bypass, marker written
        here: `mark_busy_inject`) and hooks.post_tool (surfaced at the end of the
        current tool call). Nothing here or there ever sends an interrupt key.
  IW-6  no silent dead-letter: retry.sweep calls `record_dead_letter` for every
        message either ladder gives up on; it stays on the operator list until the
        operator acknowledges or drops it (`close_dead_letter`, operator-only).
  IW-7  incoming urgent mail: `gate_inbound` applies the same daily cap at receiver
        store time; the 15-minute push covers inbound items too.

State: <project>/.context/sidecar/urgent/
    sends.jsonl                 one row per outbound urgent decision (granted/downgraded)
    inbound.jsonl               one row per inbound urgent decision
    dead-letters.jsonl          one row per message a ladder gave up on
    dead-letter-closures.jsonl  operator acks/drops (operator-only, guarded)
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

#: The three reason classes the operator accepted (IW-4). Aliases map to them.
REASON_CLASSES = ("outage", "security", "operator-waiting")
REASON_ALIASES = {"alarm": "outage", "outage/alarm": "outage", "sec": "security",
                  "operator": "operator-waiting", "blocked": "operator-waiting"}
#: Inbound urgent from a sender that named no class (an install older than T-5504).
UNCLASSIFIED = "unclassified"
DAILY_CAP = 3
URGENT_UNREAD_S = 15 * 60
CLOSURES_NAME = "dead-letter-closures.jsonl"
ACK, DROP = "ack", "drop"


class UrgentRefusal(Exception):
    """The send was refused before anything was written; the message says why."""


class OperatorOnly(Exception):
    """An operator verb was run under agent control without --dry-run."""


def _now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    return now if now.tzinfo else now.replace(tzinfo=timezone.utc)


def _root() -> Path:
    from . import receiver
    return receiver._root()


def _dir() -> Path:
    d = _root() / ".context" / "sidecar" / "urgent"
    d.mkdir(parents=True, exist_ok=True)
    return d


def sends_path() -> Path:
    return _dir() / "sends.jsonl"


def inbound_path() -> Path:
    return _dir() / "inbound.jsonl"


def dead_letters_path() -> Path:
    return _dir() / "dead-letters.jsonl"


def closures_path() -> Path:
    return _dir() / CLOSURES_NAME


def _read(path: Path) -> list[dict]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            row = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def _append(path: Path, row: dict) -> None:
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def _day(now: datetime) -> str:
    return now.astimezone(timezone.utc).strftime("%Y-%m-%d")


# ── IW-4: who may mark urgent ────────────────────────────────────────────────

def normalise_reason(value: str | None) -> str | None:
    """The canonical reason class for `value`, or None when it names none."""
    v = str(value or "").strip().lower()
    if not v:
        return None
    v = REASON_ALIASES.get(v, v)
    return v if v in REASON_CLASSES else None


def _granted_today(path: Path, sender: str, now: datetime) -> int:
    day = _day(now)
    return sum(1 for r in _read(path)
               if r.get("sender") == sender and r.get("granted")
               and str(r.get("ts", "")).startswith(day))


def gate_send(sender: str, reason: str | None, *, now: datetime | None = None) -> dict:
    """Decide an outbound `--urgent` send. Raises UrgentRefusal when no valid reason
    class is named (nothing is written or posted). Otherwise returns
    {urgent, reason, warning}: urgent False with a warning once `sender` already has
    DAILY_CAP granted urgent sends today (UTC). Recording is `record_send`, after the
    message has an id."""
    cls = normalise_reason(reason)
    if cls is None:
        named = f" ({reason!r} is not one)" if reason else ""
        raise UrgentRefusal(
            f"--urgent needs --urgent-reason naming why{named}: one of "
            f"{', '.join(REASON_CLASSES)} (outage/alarm, a security issue, or work the "
            f"operator is waiting on). Without one, send it normal (T-5504, T-4012 IW-4)")
    used = _granted_today(sends_path(), sender, _now(now))
    if used >= DAILY_CAP:
        return {"urgent": False, "reason": cls,
                "warning": (f"{sender} already sent {used} urgent message(s) today (UTC); the "
                            f"cap is {DAILY_CAP} per sender per day, so this one is sent NORMAL "
                            f"(T-5504, T-4012 IW-4)")}
    return {"urgent": True, "reason": cls, "warning": None}


def record_send(sender: str, to: str, client_msg_id: str | None, decision: dict,
                *, now: datetime | None = None) -> dict:
    row = {"ts": _now(now).isoformat(), "sender": sender, "to": to,
           "client_msg_id": client_msg_id, "reason": decision.get("reason"),
           "granted": bool(decision.get("urgent")),
           "downgraded": not decision.get("urgent")}
    _append(sends_path(), row)
    return row


# ── IW-7: incoming urgent mail ───────────────────────────────────────────────

def gate_inbound(msg_id: str, record: dict, *, now: datetime | None = None) -> dict:
    """Apply the daily cap to an incoming urgent message, in place, at store time.

    A sender over the cap is stored as NORMAL (`urgent: False`, `urgent_downgraded`
    says why). An urgent message naming no class (a sender older than T-5504) keeps
    its urgency and is recorded `unclassified`; the audit lists it. Not urgent ->
    untouched and not recorded."""
    if not record.get("urgent"):
        return record
    clock = _now(now)
    sender = str(record.get("from") or "unattributed")
    cls = normalise_reason(record.get("urgent_reason")) or UNCLASSIFIED
    used = _granted_today(inbound_path(), sender, clock)
    granted = used < DAILY_CAP
    record["urgent_reason"] = cls
    if not granted:
        record["urgent"] = False
        record["urgent_downgraded"] = (f"sender over the daily urgent cap ({DAILY_CAP}/day, "
                                       f"{used} already today) — handled as normal (T-5504)")
    _append(inbound_path(), {"ts": clock.isoformat(), "sender": sender, "client_msg_id": msg_id,
                             "reason": cls, "granted": granted, "downgraded": not granted})
    return record


# ── IW-5: urgent typed into a busy session ───────────────────────────────────

def busy_marker(msg_id: str) -> Path:
    from . import receiver
    return receiver._messages_dir() / f"{msg_id}.urgent-busy"


def mark_busy_inject(msg_id: str) -> None:
    """The injector typed an urgent message into a BUSY session. The PostToolUse
    hook looks for these markers (cheap glob first) and surfaces the message at the
    end of the current tool call."""
    try:
        busy_marker(msg_id).write_text(_now().isoformat(), encoding="utf-8")
    except OSError:
        pass


def busy_markers() -> list[str]:
    from . import receiver
    try:
        return sorted(p.name[:-len(".urgent-busy")]
                      for p in receiver._messages_dir().glob("*.urgent-busy"))
    except OSError:
        return []


def clear_busy_marker(msg_id: str) -> None:
    try:
        busy_marker(msg_id).unlink()
    except OSError:
        pass


# ── IW-6: no silent dead-letter ──────────────────────────────────────────────

def record_dead_letter(client_msg_id: str, *, to: str | None, conversation_id: str | None,
                       reason: str, attempts: int, urgent: bool,
                       now: datetime | None = None) -> dict | None:
    """One row per message a ladder gave up on (idempotent per id)."""
    if any(r.get("client_msg_id") == client_msg_id for r in _read(dead_letters_path())):
        return None
    row = {"ts": _now(now).isoformat(), "client_msg_id": client_msg_id, "to": to,
           "conversation_id": conversation_id, "reason": reason, "attempts": attempts,
           "ladder": "urgent" if urgent else "normal"}
    _append(dead_letters_path(), row)
    return row


def _closed_ids() -> dict[str, dict]:
    return {str(r.get("client_msg_id")): r for r in _read(closures_path())}


def open_dead_letters() -> list[dict]:
    """Dead-letters the operator has not acknowledged or dropped. Age closes nothing."""
    closed = _closed_ids()
    return [r for r in _read(dead_letters_path()) if str(r.get("client_msg_id")) not in closed]


def _under_agent_control() -> bool:
    # Same test as lib/recorded_ruling.py: --i-am-human does not lift it.
    return os.environ.get("CLAUDECODE") == "1" or bool(os.environ.get("AI_AGENT", "").strip())


def _find_open(item_id: str) -> dict | None:
    rows = open_dead_letters()
    exact = [r for r in rows if r.get("client_msg_id") == item_id]
    if exact:
        return exact[0]
    if len(item_id) >= 8:
        pre = [r for r in rows if str(r.get("client_msg_id", "")).startswith(item_id)]
        if len(pre) == 1:
            return pre[0]
    return None


def close_dead_letter(item_id: str, verb: str, *, note: str = "", by: str = "operator",
                      dry_run: bool = False, now: datetime | None = None) -> dict:
    """Operator acknowledges (`ack`) or drops (`drop`, reason required) one open
    dead-letter. Refused under agent control unless dry_run (T-5235 rule)."""
    if verb not in (ACK, DROP):
        raise ValueError(f"unknown verb {verb!r}")
    if not dry_run and _under_agent_control():
        raise OperatorOnly(
            f"dead-letter {verb} is operator-only: refused under agent control "
            f"(CLAUDECODE / AI_AGENT), --i-am-human included. An agent may only --dry-run. "
            f"Operator: run it in your own terminal (T-5504)")
    note = (note or "").strip()
    if verb == DROP and not note:
        raise UrgentRefusal("drop needs --reason \"...\"")
    row = _find_open(item_id)
    if row is None:
        raise UrgentRefusal(f"no open dead-letter {item_id!r} (fw sidecar dead-letter list)")
    out = {"ts": _now(now).isoformat(), "client_msg_id": row["client_msg_id"], "verb": verb,
           "note": note or None, "by": by}
    if dry_run:
        return {**out, "dry_run": True}
    _append(closures_path(), out)
    return out


# ── IW-3: the operator's list ────────────────────────────────────────────────

def unread_urgent(now: datetime | None = None) -> list[dict]:
    """Urgent waiting items (either direction) unread for URGENT_UNREAD_S or more."""
    from . import waiting
    return [i for i in waiting.open_items(now)
            if i.get("urgent") and i.get("age_s", 0) >= URGENT_UNREAD_S]


# ── fw audit ─────────────────────────────────────────────────────────────────

def audit_summary(days: int = 7, now: datetime | None = None) -> dict:
    """Every urgent decision in the last `days` days, both directions, for the audit."""
    since = (_now(now) - timedelta(days=days)).isoformat()
    out = {"days": days, "outbound": [], "inbound": [], "open_dead_letters": open_dead_letters()}
    for key, path in (("outbound", sends_path()), ("inbound", inbound_path())):
        out[key] = [r for r in _read(path) if str(r.get("ts", "")) >= since]
    return out


def audit_lines(days: int = 7) -> list[str]:
    s = audit_summary(days)
    lines = []
    for side in ("outbound", "inbound"):
        for r in s[side]:
            verdict = "urgent" if r.get("granted") else "DOWNGRADED to normal (cap)"
            peer = r.get("to") if side == "outbound" else r.get("sender")
            lines.append(f"{r.get('ts', '')[:16]} {side:<8} {'to' if side == 'outbound' else 'from'} "
                         f"{peer} [{r.get('reason')}] {verdict} {r.get('client_msg_id') or '-'}")
    return lines


def main(argv: list[str] | None = None) -> int:
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["audit"]:
        s = audit_summary()
        if "--json" in argv:
            print(json.dumps(s))
        else:
            for ln in audit_lines():
                print(ln)
        return 0
    print("usage: urgent.py audit [--json]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    import sys
    sys.exit(main())
