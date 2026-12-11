"""T-5695 — main.mail_waiting per project (TermLink's definition, msg f2c45322).

/mail-waiting       one row per project: no waiting mail, the active episode, or
                    "unknown" with why (never a blank for "could not look").
/api/mail-waiting   the same values as JSON (lib/sidecar/mail_waiting.host_snapshot).

Read-only: the view never writes episode state and never sends a notice; the
watcher tick in each project does both (mail_waiting.tick).
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone

from flask import Blueprint, jsonify

from web.shared import PROJECT_ROOT, render_page

bp = Blueprint("mail_waiting", __name__)

_CACHE: dict = {}
_LOCK = threading.Lock()
_TTL_S = 30


def _snapshot() -> dict:
    """host_snapshot, cached for 30 s (it asks termlink once per project with old mail)."""
    with _LOCK:
        hit = _CACHE.get("value")
        if hit and time.monotonic() - _CACHE["at"] < _TTL_S:
            return hit
        try:
            from lib.sidecar import mail_waiting
            value = mail_waiting.host_snapshot(extra_roots=[PROJECT_ROOT])
            value["error"] = None
        except Exception as e:  # noqa: BLE001 - shown as an error, never as "nothing waiting"
            value = {"projects": [], "sidecars": [], "error": f"{type(e).__name__}: {e}"[:300]}
            return value
        _CACHE.update(value=value, at=time.monotonic())
        return value


def _age(seconds) -> str:
    if not isinstance(seconds, (int, float)):
        return "unknown"
    s = int(seconds)
    if s >= 86400:
        return f"{s / 86400:.1f} d"
    if s >= 3600:
        return f"{s / 3600:.1f} h"
    return f"{s // 60} min"


def _when(ms) -> str:
    if not isinstance(ms, (int, float)):
        return "-"
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _row(entry: dict) -> dict:
    v = entry.get("mail_waiting")
    row = dict(entry)
    if v is None:
        row["kind"] = "none"
    elif isinstance(v, dict) and v.get("state") == "unknown":
        row["kind"] = "unknown"
        row["why"] = v.get("why") or "no reason given"
    elif isinstance(v, dict) and "count" in v:
        row["kind"] = "active"
        row["oldest_label"] = _age(v.get("oldest_age_s"))
        row["human_label"] = (_age(v.get("holder_human_age_s")) + " ago"
                              if isinstance(v.get("holder_human_age_s"), (int, float))
                              else "unknown")
        row["since_label"] = _when(v.get("since_ms"))
    else:
        row["kind"] = "unknown"
        row["why"] = "unrecognised value"
    return row


@bp.route("/mail-waiting")
def mail_waiting_page():
    snap = _snapshot()
    order = {"active": 0, "unknown": 1, "none": 2}
    rows = sorted((_row(e) for e in snap.get("projects", [])),
                  key=lambda r: (order[r["kind"]], -((r.get("mail_waiting") or {}).get("oldest_age_s") or 0)
                                 if r["kind"] == "active" else 0, r["project"]))
    sidecars = [_row(e) for e in snap.get("sidecars", [])]
    return render_page(
        "mail_waiting.html",
        page_title="Mail waiting",
        rows=rows,
        sidecars=sidecars,
        n_active=sum(1 for r in rows + sidecars if r["kind"] == "active"),
        n_unknown=sum(1 for r in rows + sidecars if r["kind"] == "unknown"),
        error=snap.get("error"),
        generated=_when(snap.get("generated_at_ms")),
    )


@bp.route("/api/mail-waiting")
def mail_waiting_api():
    snap = _snapshot()
    return jsonify({
        "generated_at_ms": snap.get("generated_at_ms"),
        "error": snap.get("error"),
        "projects": {e["project"]: e["mail_waiting"] for e in snap.get("projects", [])},
        "sidecars": {e["agent"]: {"project": e.get("project"), "mail_waiting": e["mail_waiting"]}
                     for e in snap.get("sidecars", [])},
    })
