"""arc-011 sidecar — session-start mail alerts (T-3856).

`/resume` step 7 ran a project-local `scripts/session-start-alerts.sh` and
skipped silently when it was absent — which it is in every consumer (832,
vendored 1.7.740) and in this repo too. The unseen-mail check never ran in
exactly the places it was built for. This is the shipped replacement for the
mail half (canaries are TermLink's, their T-3327).

Two routes carry peer mail, and both are read here, read-only:
  - the hub consult inbox: `inbox.pending(advance=False)`, through
    `inbox.strict_reader` — a failed read raises instead of returning [],
    which would read as "no mail" (the very silence this exists to end);
  - receiver-stored messages awaiting hand-over, minus `seen.withheld` (T-3872),
    so this lists exactly what the prompt hook would show.

A third, T-4880: DM posts addressed to this project that it has not answered
(`dm.unacted`). 055's and 1023's reports sat on DM rails for 8 and 13 days
because nothing here read DM rails. Unlike the two routes above these are not
"unseen" but "unacted": they stay listed until we post on that rail, or the
post is marked handled in `dm.HANDLED_FILE`; --mark-seen does not hide them.

T-5958: `--mark-seen` marks only ids the agent NAMES. It used to mark every row
the same call listed, so a message that arrived after the agent last read its
mail was marked shown without being read (output discarded or cut) and the
receiver withheld it for good. See `resolve` and `withheld_unread`.

Any failure to read raises `Unreadable`; the CLI turns it into
`NOT CHECKED: <reason>` (exit 3). Never an empty answer for a failed read.
"""

from __future__ import annotations

from . import dm, inbox, receiver, seen

DEFAULT_LIMIT = 10


# T-4452: one strict reader, defined beside the lenient one in inbox.py.
# Re-exported under the names callers already use.
Unreadable = inbox.Unreadable
strict_reader = inbox.strict_reader


def _first_line(body) -> str:
    for line in str(body or "").splitlines():
        if line.strip():
            return line.strip()[:160]
    return ""


def collect(limit: int = DEFAULT_LIMIT, *, reader=strict_reader,
            dm_unacted=None) -> list[dict]:
    """Unseen peer mail on both routes, plus unacted DM mail (T-4880), one
    row per message (by base id). `dm_unacted` is a no-arg callable returning
    `dm.unacted()` rows (default: the live hub, strict)."""
    rows: list[dict] = []
    keys_seen: set[str] = set()

    def add(mid: str, msg: dict, route: str) -> None:
        keys = seen.keys_for(mid, msg)
        if keys & keys_seen:
            return
        keys_seen.update(keys)
        rows.append({
            "route": route,
            "id": mid,
            "from": inbox.sender_label(msg),
            "conversation_id": msg.get("conversation_id"),
            "urgent": bool(msg.get("urgent")),
            "first_line": _first_line(msg.get("body")),
            "_msg": msg,
        })

    try:
        consults = inbox.pending(advance=False, reader=reader)
    except Unreadable:
        raise
    except Exception as e:
        raise Unreadable(f"hub inbox: {type(e).__name__}: {e}") from e
    for m in consults:
        add(str(m.get("client_msg_id") or f"@{m.get('offset')}"), m, "hub")

    try:
        waiting = receiver.awaiting_handover()
        held = seen.withheld(waiting)
        for mid in waiting:
            if mid in held:
                continue
            m = receiver.read_message(mid)
            if m:
                add(mid, m, "receiver")
    except Exception as e:
        raise Unreadable(f"receiver store: {type(e).__name__}: {e}") from e

    if dm_unacted is None:
        def dm_unacted():
            return dm.unacted(lister=dm.strict_lister, reader=reader)
    try:
        dm_rows = dm_unacted()
    except Unreadable:
        raise
    except Exception as e:
        raise Unreadable(f"dm rails: {type(e).__name__}: {e}") from e
    for r in dm_rows:
        rows.append({
            "route": "dm",
            "id": r["id"],
            "from": r["from"],
            "conversation_id": r.get("conversation_id"),
            "urgent": r.get("urgent", False),
            "first_line": _first_line(r.get("body")),
            "age_hours": r.get("age_hours"),
            "_unacted": True,
        })

    rows.sort(key=lambda r: not r["urgent"])
    return rows[:limit] if limit and limit > 0 else rows


def inbox_lock() -> dict:
    """T-5281: is our own inbox bound to an agent's key? One cheap hub call.

    Our reads are unsigned (010's sidecar peek is not adopted), so a bind cuts
    this project off from its mail. Returns {"state", "detail", "lines"}:
    "bound" -> a WARN line; "unbound" -> no lines; "unknown" -> a "not checked"
    line, never an OK.
    """
    state, detail = inbox.own_inbox_bound()
    return {"state": state, "detail": detail, "lines": lock_lines(state, detail)}


def lock_lines(state: str, detail: str) -> list[str]:
    """The human lines for an inbox-lock state (shared by alerts and doctor)."""
    if state == "bound":
        return [f"WARN: our inbox is locked (bound to {detail}): AEF's reads are "
                f"unsigned, so the hub refuses them and no mail arrives (T-5281)",
                "  Ask the operator who bound it; unbinding (or signed reads) is "
                "needed before mail flows again."]
    if state == "at-risk":
        return [f"WARN: our inbox is likely to be locked first ({detail}): AEF's reads "
                f"are unsigned and would be refused after a bind (T-5281)",
                "  Before anyone binds it: decide signed reads or leave reading to the "
                "signed reader."]
    if state == "unbound":
        return []
    return [f"inbox lock: not checked ({detail})"]


def mark_seen(rows: list[dict]) -> None:
    """Record messages the agent NAMED as shown, so the prompt hook and a later
    `alerts` call do not repeat them. Pass only rows from `resolve`."""
    seen.mark_shown([(r["id"], r.get("_msg")) for r in rows if not r.get("_unacted")],
                    by=seen.NAMED)


#: Characters of an id the listing prints, and the fewest a prefix may have.
PRINTED_ID = 12
MIN_PREFIX = 8


def known_ids(rows: list[dict]) -> set[str]:
    """Every message id this project knows: listed, in the shown ledger, or in
    the receiver store. A prefix must be unique among ALL of them: if the
    message the agent read has left the listing, its prefix must not fall
    through to a newer message that happens to share it."""
    return ({str(r["id"]) for r in rows} | set(seen.shown())
            | set(receiver.list_pending_messages()))


def printed_id(mid: str, known: set[str]) -> str:
    """The form of an id the listing prints: a short prefix when it names one
    message, else the whole id."""
    from .hooks import safe_meta
    short = mid[:PRINTED_ID]
    if (len(mid) <= PRINTED_ID or safe_meta(short, "-") != short
            or len({seen.base(k) for k in known if k.startswith(short)}) > 1):
        return safe_meta(mid, "-")
    return short


def resolve(wanted: list[str], rows: list[dict],
            known: set[str]) -> tuple[list[dict], list[tuple[str, str]]]:
    """Match the ids an agent named against `rows` (unseen mail plus
    `withheld_unread`). Returns (rows to mark, [(id, why refused)]). Nothing
    is ever matched that was not named."""
    from .hooks import safe_meta
    picked: dict[str, dict] = {}
    refused: list[tuple[str, str]] = []
    for want in wanted:
        hits = [r for r in rows if want in (r["id"], safe_meta(r["id"], "-"))]
        if not hits and want not in known:
            if len(want) < MIN_PREFIX:
                refused.append((want, f"too short: give the id as printed (at least "
                                      f"{MIN_PREFIX} characters)"))
                continue
            if len({seen.base(k) for k in known if k.startswith(want)}) > 1:
                refused.append((want, "ambiguous: more than one message starts with it; "
                                      "give the full id"))
                continue
            hits = [r for r in rows if str(r["id"]).startswith(want)]
        if not hits:
            refused.append((want, "no unseen message has this id (already seen, answered, "
                                  "or mistyped)"))
        elif hits[0].get("_unacted"):
            refused.append((want, "a dm stays listed until this project answers on that rail"))
        else:
            for r in hits:
                picked[r["id"]] = r
    return list(picked.values()), refused


def withheld_unread() -> list[dict]:
    """T-5958: stored mail marked shown with no evidence the agent read it:
    never confirmed handed over, and neither named in `--mark-seen` nor printed
    in full by `fw sidecar inbox`. The receiver withholds these for good.

    `answered` is True when we have replied since; such a message is listed only
    if a bulk `alerts --mark-seen` marked it, because the reply may have come
    after the loss. Unanswered first, newest first. Local and read-only."""
    waiting = receiver.awaiting_handover()
    reasons = seen.withheld(waiting)
    table = seen.shown()
    out: list[dict] = []
    for mid in waiting:
        reason = reasons.get(mid)
        if reason is None:
            continue
        msg = receiver.read_message(mid) or {}
        by = {(table.get(k) or {}).get("by") for k in seen.keys_for(mid, msg) if k in table}
        if by & {seen.NAMED, "inbox-cli"}:
            continue
        if reason == "answered" and "alerts" not in by:
            continue
        out.append({
            "id": mid,
            "from": inbox.sender_label(msg),
            "conversation_id": msg.get("conversation_id"),
            "stored_at": str(msg.get("_stored_at") or ""),
            "marked_by": ",".join(sorted(b for b in by if b)) or "unknown",
            "answered": reason == "answered",
            "first_line": _first_line(msg.get("body")),
            "_msg": msg,
        })
    out.sort(key=lambda r: r["stored_at"], reverse=True)
    out.sort(key=lambda r: r["answered"])
    return out
