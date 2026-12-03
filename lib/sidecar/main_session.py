"""T-5014 — is this Claude session the project's MAIN session?

Peer mail is surfaced and handed over only in a project's main (operator-facing)
session, never in a background session of the same identity (ring20 incident,
2026-11-02). TermLink owns the main pin, its lease and its liveness (010 T-3654);
AEF only asks:

    termlink main am-i --session <claude-session-id> [--project P]

    exit 0 → "main"        this session holds the main lease
    exit 1 → "not-main"    stdout names the holder
    exit 2 → "unknown"     fail closed: mail waits
    verb missing           → "unsupported": keep today's delivery

ONLY the exit code decides the answer (plus the error text that tells "the verb
does not exist" apart from exit 2 "unknown"). The one stdout read is the vacancy
flag. T-5473: asked with --json first (state == "vacant"); the text fallback
matches what termlink really prints (fixtures: tests/unit/fixtures/t5473/):

    exit 1  not-main: held by main <session>@<host> pid <pid> (agent <a>) (generation N)
    exit 1  not-main: main of <project> is vacant (generation N[, last held by <s>@<h>]); …

A timeout or any unexpected failure reads "unknown" — never an exception.

Nobody holds main until a session CLAIMS it (`termlink main claim --session
<sid>`: takes a vacant lease or renews one this session holds; lease 15 min,
quiet 5 min, cooldown 10 min). claim() is called by an interactive session's
SessionStart (forced), UserPromptSubmit and Stop hooks; renewals are rate-limited
client-side to one per CLAIM_MIN_INTERVAL_S per session (a claim is a few hub
RPCs). Headless `claude -p` workers, review seats and dispatched workers never
claim (may_claim). release() exists for a SessionEnd hook, which is not wired.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import time

MAIN = "main"
NOT_MAIN = "not-main"
UNKNOWN = "unknown"
UNSUPPORTED = "unsupported"

UNSUPPORTED_LINE = "main-only delivery not active: termlink lacks main am-i"
VACANT_LINE = ("peer mail waiting: main lease for this project is vacant and could not be "
               "claimed yet (quiet or cooldown window)")

# claim() / release() results
CLAIMED = "claimed"
REFUSED = "refused"        # the hub said no: held by another session, quiet or cooldown
SKIPPED = "skipped"        # rate limit: this session claimed less than a minute ago
INELIGIBLE = "ineligible"  # not an interactive session: never claims
RELEASED = "released"
CLAIM_MIN_INTERVAL_S = 60

# T-5473: the real line (termlink 0.12.13, and 010 msg b0386381) is
#   not-main: main of 010-termlink is vacant (generation 3, last held by 10c2f139…@host); …
#   not-main: main of zz-probe is vacant (generation 0); takeover eligible now
# so: no line anchor (it starts "not-main: ") and no ")" required after the number.
# The JSON answer (`am-i --json`, state in NO_LIVE_HOLDER_STATES) is preferred; this is the fallback.
# T-5487: termlink's JSON says "lapsed" for a lease that simply ran out (no release: the
# operator went quiet) and "vacant" only after a clean release or an expired provisional claim
# (termlink main_lease.rs). Both mean no live holder, and holder/previous still name the last
# one in the current generation. The text line prints "is vacant" for both.
NO_LIVE_HOLDER_STATES = ("vacant", "lapsed")
_VACANT = re.compile(r"\bmain of (?P<project>\S+) is vacant \(generation (?P<gen>\d+)\b"
                     r"(?:, last held by (?P<last>[^)\s;]+))?")
_HELD = re.compile(r"\bheld by main \S+|\bthis session is main of \S+")
UNKNOWN_LINE = ("peer mail waiting: main-only delivery could not confirm this session is "
                "main (termlink main am-i: unknown)")

# What a CLI says when the subcommand or flag does not exist (clap: "unrecognized
# subcommand 'main'", "unexpected argument '--session'"; others: "unknown command").
_VERB_MISSING = re.compile(
    r"unrecognized subcommand|unexpected argument|unknown (sub)?command|invalid subcommand|"
    r"no such (sub)?command|unrecognized (command|argument|option)", re.IGNORECASE)
_HOLDER_CAP = 120


def termlink_bin() -> str:
    return os.environ.get("FW_TERMLINK_BIN") or "termlink"


def _one_line(text) -> str:
    s = " ".join(str(text or "").split())
    s = "".join(c for c in s if c.isprintable())
    return s[:_HOLDER_CAP]


#: T-5054 (TermLink B-25, CR-O3): what a claim may say about the hook that makes it.
ORIGINS = ("human", "automated", "unknown")
KINDS = ("prompt", "session-start", "tool")
_BASIS = re.compile(r"^[a-z][a-z-]{0,31}$")


def origin_args(origin=None, basis=None, kind=None, interactive=None) -> list[str]:
    """The B-25 flags of `termlink main claim`. Empty when no origin and no kind is
    given: the claim is then exactly today's (origin `absent`, counted as built until
    the operator switches the harness to origin reporting, 04 17.10.a)."""
    args: list[str] = []
    if origin is not None:
        args += ["--origin", origin if origin in ORIGINS else "unknown"]
        if basis and _BASIS.match(str(basis)) and origin in ("human", "automated"):
            args += ["--basis", str(basis)]
    if kind is not None:
        args += ["--kind", kind if kind in KINDS else "prompt"]
    if interactive:
        args += ["--interactive"]
    return args


def _run(verb: str, session_id, runner, timeout: float, project: str | None, extra=()):
    """(rc, stdout, stderr) of `termlink main <verb> --session <sid>`, or the
    answer string UNSUPPORTED / UNKNOWN when it could not run at all."""
    argv = [termlink_bin(), "main", verb, "--session", str(session_id)]
    if project:
        argv += ["--project", str(project)]
    argv += list(extra)
    try:
        proc = runner(argv, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return UNSUPPORTED
    except Exception:  # noqa: BLE001 - timeout, permission, anything: fail closed
        return UNKNOWN
    try:
        return int(proc.returncode), str(proc.stdout or ""), str(proc.stderr or "")
    except Exception:  # noqa: BLE001
        return UNKNOWN


def _verb_missing(out: str, err: str) -> bool:
    # Exit 2 is also what clap uses for a usage error, so the error text decides.
    return bool(_VERB_MISSING.search(err) or _VERB_MISSING.search(out))


def _from_json(rc: int, out: str) -> dict | None:
    """The am-i --json answer as a detail dict, or None when out is not that JSON."""
    try:
        data = json.loads(out)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(data, dict) or "state" not in data:
        return None
    verdict = data.get("verdict") or (MAIN if rc == 0 else NOT_MAIN)
    message = data.get("message")
    holder = _one_line(f"{verdict}: {message}") if message else _one_line(verdict)
    d = {"answer": MAIN if rc == 0 else NOT_MAIN, "holder": holder, "vacant": False,
         "generation": None, "last_holder": None, "source": "json", "reason": ""}
    if rc == 0:
        return d
    state = data.get("state")
    gen = data.get("generation")
    if state in NO_LIVE_HOLDER_STATES:
        d["vacant"] = True
        if isinstance(gen, int) and not isinstance(gen, bool):
            d["generation"] = gen
        for key in ("holder", "previous"):
            h = data.get(key)
            if isinstance(h, dict) and h.get("session"):
                d["last_holder"] = str(h["session"])
                break
    elif state == "held":
        d["reason"] = "held"
    else:
        d["reason"] = f"am-i --json state {_one_line(state) or 'missing'}, not vacant"
    return d


def _from_text(rc: int, out: str) -> dict:
    d = {"answer": MAIN if rc == 0 else NOT_MAIN, "holder": _one_line(out), "vacant": False,
         "generation": None, "last_holder": None, "source": "text", "reason": ""}
    if rc == 0:
        return d
    m = _VACANT.search(out)
    if m:
        d.update(vacant=True, generation=int(m.group("gen")), last_holder=m.group("last"))
    elif _HELD.search(out):
        d["reason"] = "held"
    else:
        # Unknown output: never vacant, and say so where the holder text is read.
        d["reason"] = "am-i output not understood (neither JSON nor a known line)"
        d["holder"] = _one_line(f"{d['reason']}: {out}")
    return d


def ask_detail(session_id, runner=subprocess.run, timeout: float = 5,
               project: str | None = None) -> dict:
    """ask() with the evidence: {answer, holder, vacant, generation, last_holder,
    source (json|text|''), reason}. Asks `am-i --json` first (T-5473); a termlink
    without --json on am-i is asked again in text."""
    d = {"answer": UNKNOWN, "holder": "", "vacant": False, "generation": None,
         "last_holder": None, "source": "", "reason": ""}
    if not session_id:
        d["reason"] = "no session id"
        return d
    res = _run("am-i", session_id, runner, timeout, project, ["--json"])
    if (not isinstance(res, str) and res[0] not in (0, 1) and "--json" in res[2]
            and _verb_missing(res[1], res[2])):
        res = _run("am-i", session_id, runner, timeout, project)
    if isinstance(res, str):
        d.update(answer=res, reason=f"termlink main am-i: {res}")
        return d
    rc, out, err = res
    if rc in (0, 1):
        return _from_json(rc, out) or _from_text(rc, out)
    if _verb_missing(out, err):
        d.update(answer=UNSUPPORTED, reason="termlink lacks main am-i")
        return d
    d["reason"] = f"termlink main am-i exit {rc}"
    return d


def ask(session_id, runner=subprocess.run, timeout: float = 5,
        project: str | None = None) -> tuple[str, str, bool]:
    """(answer, holder, vacant). answer ∈ {main, not-main, unknown, unsupported};
    holder is the not-main answer reduced to one short printable line, else '';
    vacant is True only for a not-main answer that says the lease is vacant."""
    d = ask_detail(session_id, runner=runner, timeout=timeout, project=project)
    if d["answer"] not in (MAIN, NOT_MAIN):
        return d["answer"], "", False
    return d["answer"], d["holder"], bool(d["vacant"]) and d["answer"] == NOT_MAIN


def am_i(session_id, runner=subprocess.run, timeout: float = 5,
         project: str | None = None) -> tuple[str, str]:
    """(answer, holder) — ask() without the vacancy flag."""
    answer, holder, _vacant = ask(session_id, runner=runner, timeout=timeout, project=project)
    return answer, holder


def may_claim(me: dict | None) -> bool:
    """Only an interactive Claude session claims main: never a headless
    `claude -p` worker, a review seat (FW_REVIEW_WORKER) or a dispatched worker
    (FW_DISPATCHED_WORKER=1, FW_REVIEWER_IN_DISPATCH)."""
    if not me or not me.get("session_id") or me.get("headless"):
        return False
    if os.environ.get("FW_REVIEW_WORKER") or os.environ.get("FW_REVIEWER_IN_DISPATCH"):
        return False
    if os.environ.get("FW_DISPATCHED_WORKER") == "1":
        return False
    return True


def _stamp(session_id):
    from . import receiver
    safe = "".join(c for c in str(session_id) if c.isalnum() or c in "-_")[:80] or "unknown"
    d = receiver._receiver_dir() / "main-lease"
    d.mkdir(parents=True, exist_ok=True)
    return d / safe


def _recently_claimed(session_id, now: float) -> bool:
    try:
        return now - _stamp(session_id).stat().st_mtime < CLAIM_MIN_INTERVAL_S
    except OSError:
        return False


def claim(session_id, force: bool = False, runner=subprocess.run, timeout: float = 5,
          project: str | None = None, now: float | None = None, origin=None, basis=None,
          kind=None, interactive=None) -> str:
    """Take the vacant main lease or renew the one this session holds.
    Returns claimed / refused / skipped (rate limit) / unsupported / unknown.
    Never raises. The rate-limit stamp is written only on success.

    T-5054: with the adapter on, `origin`/`basis` are the RECEIVER-CHECKED values
    (17.5.e), never the hook's own guess, and `kind`/`interactive` say which hook
    claims; the hub decides what they are worth (r3 parity cases)."""
    try:
        if not session_id:
            return UNKNOWN
        now = time.time() if now is None else now
        if not force and _recently_claimed(session_id, now):
            return SKIPPED
        res = _run("claim", session_id, runner, timeout, project,
                   origin_args(origin, basis, kind, interactive))
        if isinstance(res, str):
            return res
        rc, out, err = res
        if rc == 0:
            try:
                p = _stamp(session_id)
                p.touch()
                os.utime(p, (now, now))
            except OSError:
                pass
            return CLAIMED
        if _verb_missing(out, err):
            return UNSUPPORTED
        return REFUSED if rc == 1 else UNKNOWN
    except Exception:  # noqa: BLE001 - a claim must never break a hook
        return UNKNOWN


def release(session_id, runner=subprocess.run, timeout: float = 5,
            project: str | None = None) -> str:
    """Give the lease up cleanly (skips the quiet period). Not wired to a hook
    yet: there is no SessionEnd hook in .claude/settings.json."""
    try:
        if not session_id:
            return UNKNOWN
        res = _run("release", session_id, runner, timeout, project)
        if isinstance(res, str):
            return res
        rc, out, err = res
        try:
            _stamp(session_id).unlink()
        except OSError:
            pass
        if rc == 0:
            return RELEASED
        if _verb_missing(out, err):
            return UNSUPPORTED
        return REFUSED if rc == 1 else UNKNOWN
    except Exception:  # noqa: BLE001
        return UNKNOWN


# ── T-5459: a VACANT main may still wake its last holder ───────────────────────
#
# The main lease lasts 900 s and only a human prompt renews it (automated prompts do
# not, T-5379 origin reporting). Fifteen minutes after the operator last typed, main is
# vacant and the main-only rule above delivered to nobody, so nothing could wake an idle
# main session. Rule agreed with 010-termlink (msgs c5a5f4d2, 3c878a1a): while main is
# vacant, deliver to the LAST HOLDER only when ALL hold —
#   (1) `termlink main status --json` says state vacant and names that session as the
#       holder (or previous holder) of the CURRENT generation: no newer claim;
#   (2) its sidecar status has activity.sessions[<sid>].ended == false (harness alive);
#   (3) s1 == "known" (bound to its live TermLink PTY) and it is idle (ready.state
#       READY or turn_stopped), with its own record ready, as for normal delivery.
# Nothing here claims or renews the lease. Any doubt returns no target and names the reason.
#
# T-5474: since termlink 0.12.13+465 (010 T-3888) the lease's holder carries {pid, start}:
# the holder's claude process and its /proc/<pid>/stat field 22 (clock ticks since boot;
# microseconds on macOS; 0 = an old record, unknown). That is checked BEFORE rule (2):
#   - start > 0, holder.host == this host and /proc readable: the harness is alive only
#     when /proc/<pid>/stat exists and its field 22 equals start. Otherwise not alive:
#     blocked, the reason names the lease fact (pid gone, or pid reused).
#     Alive replaces rule (2)'s `ended` check; rule (3) (s1 known, idle) still applies,
#     because the lease proves only that the process is alive.
#   - start 0 / missing, another host, or no /proc (macOS): rule (2) unchanged.

VACANT_DELIVERY = "delivered to last holder of vacant main"


def lease_status(runner=subprocess.run, timeout: float = 5,
                 project: str | None = None) -> dict | None:
    """`termlink main status --json` (read-only), or None when it cannot be read."""
    argv = [termlink_bin(), "main", "status", "--json"]
    if project:
        argv += ["--project", str(project)]
    try:
        proc = runner(argv, capture_output=True, text=True, timeout=timeout)
        # T-5496: `main status --json` exits with the VERDICT code (termlink main_lease.rs:
        # 0 main, 1 not-main, 2 unknown). A vacant or lapsed lease asked by a non-main caller
        # exits 1 with a complete body, which is exactly the idle-wake case. Only 2 (unknown),
        # another code, no JSON or no "state" is unreadable.
        if int(proc.returncode) not in (0, 1):
            return None
        data = json.loads(proc.stdout or "")
    except Exception:  # noqa: BLE001 - timeout, missing binary, bad JSON: unreadable
        return None
    return data if isinstance(data, dict) and "state" in data else None


def vacant_lease(status: dict | None) -> tuple[int | None, str | None, str]:
    """(generation, last holder session, why-not) of a vacant lease status.
    generation/last are set only when the status is vacant AND names its last holder
    in the current generation; else why-not says what is missing."""
    if not isinstance(status, dict):
        return None, None, "termlink main status unreadable"
    if status.get("state") not in NO_LIVE_HOLDER_STATES:
        return None, None, f"main status says {_one_line(status.get('state')) or 'no state'}, not vacant or lapsed"
    gen = status.get("generation")
    if not isinstance(gen, int) or isinstance(gen, bool):
        return None, None, "main status names no generation"
    for key in ("holder", "previous"):
        h = status.get(key)
        if not isinstance(h, dict) or not h.get("session"):
            continue
        hg = h.get("generation", gen)
        if hg != gen:
            return None, None, (f"last holder {_one_line(h.get('session'))} is of generation "
                                f"{_one_line(hg)}, lease is at generation {gen}")
        return gen, str(h["session"]), ""
    return None, None, f"main status names no last holder (generation {gen})"


def _lease_holder(status: dict, session: str) -> dict:
    """The holder/previous dict of a lease status naming `session` ({} if none)."""
    for key in ("holder", "previous"):
        h = status.get(key) if isinstance(status, dict) else None
        if isinstance(h, dict) and h.get("session") == session:
            return h
    return {}


def proc_start_ticks(pid, proc_root: str = "/proc") -> int | None:
    """Field 22 of <proc_root>/<pid>/stat, or None when absent/unreadable. Parsed after
    the LAST ')' because comm (field 2) may contain spaces and parentheses."""
    try:
        with open(os.path.join(proc_root, str(int(pid)), "stat"), encoding="utf-8",
                  errors="replace") as fh:
            rest = fh.read().rsplit(")", 1)[1].split()
        return int(rest[19])  # rest[0] is field 3 (state); field 22 is rest[19]
    except (OSError, ValueError, IndexError, TypeError):
        return None


def lease_liveness(holder: dict, proc_root: str = "/proc",
                   hostname: str | None = None) -> tuple[bool | None, str]:
    """(alive, detail) from the lease's holder {host, pid, start} (T-5474).
    alive True/False when the lease can decide; None when it cannot (start 0 or
    missing, another host, no /proc) — the caller falls back to the sidecar check."""
    start, pid = holder.get("start"), holder.get("pid")
    if not isinstance(start, int) or isinstance(start, bool) or start <= 0:
        return None, "lease start unknown (0)"
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None, "lease names no pid"
    here = socket.gethostname() if hostname is None else hostname
    host = holder.get("host")
    if not host or str(host) != here:
        return None, f"holder host {_one_line(host) or 'missing'} is not this host"
    if not os.path.isdir(proc_root):
        return None, "no /proc on this host"
    got = proc_start_ticks(pid, proc_root)
    if got is None:
        return False, f"lease pid {pid} not running (no /proc/{pid}/stat)"
    if got != start:
        return False, f"lease pid {pid} reused (start {got}, lease start {start})"
    return True, f"lease pid {pid} alive (start {start})"


def sidecar_sessions(runner=subprocess.run, timeout: float = 5) -> dict | None:
    """activity.sessions of `termlink sidecar status --json`, or None when unreadable."""
    try:
        from . import adapter2
        sock = adapter2.socket_path()
    except Exception:  # noqa: BLE001
        sock = ""
    if not sock:
        return None
    env = dict(os.environ, TERMLINK_SIDECAR_SOCKET=sock)
    try:
        proc = runner([termlink_bin(), "sidecar", "status", "--json"], capture_output=True,
                      text=True, timeout=timeout, env=env)
        data = json.loads(proc.stdout or "")
        sessions = data["activity"]["sessions"]
    except Exception:  # noqa: BLE001
        return None
    return sessions if isinstance(sessions, dict) else None


def vacant_last_holder(records: list[dict], runner=subprocess.run, status=None,
                       sessions=None, proc_root: str = "/proc",
                       hostname: str | None = None) -> tuple[dict | None, int | None, str]:
    """(record, generation, reason). record is the candidate to wake when rules (1)-(3)
    all hold; else None and reason names the first rule that failed. The lease check
    (T-5474) runs first; proc_root/hostname are injectable for tests."""
    st = lease_status(runner=runner) if status is None else status
    gen, last, why = vacant_lease(st)
    if last is None:
        return None, None, why
    alive, lease_why = lease_liveness(_lease_holder(st, last), proc_root, hostname)
    if alive is False:
        return None, None, f"last holder {_one_line(last)} not alive: {lease_why}"
    rec = next((r for r in records if r.get("session_id") == last), None)
    if rec is None:
        return None, None, f"last holder {_one_line(last)} (generation {gen}) is not a live candidate here"
    act = sidecar_sessions(runner=runner) if sessions is None else sessions
    if not isinstance(act, dict):
        return None, None, "sidecar status unreadable (activity.sessions)"
    a = act.get(last)
    if not isinstance(a, dict):
        return None, None, f"sidecar status has no activity for last holder {_one_line(last)}"
    if alive is not True and a.get("ended") is not False:
        ended = f"ended={a['ended']}" if "ended" in a else "ended missing"
        return None, None, f"last holder {_one_line(last)} {_one_line(ended)} in sidecar status"
    if a.get("s1") != "known":
        return None, None, (f"last holder {_one_line(last)} s1 not known "
                            f"({_one_line(a.get('s1'))[:60]})")
    state = (a.get("ready") or {}).get("state") if isinstance(a.get("ready"), dict) else None
    if not (state == "READY" or a.get("turn_stopped")) or rec.get("ready") is not True:
        return None, None, f"last holder {_one_line(last)} busy (sidecar state {_one_line(state)})"
    return rec, gen, f"{VACANT_DELIVERY} {_one_line(last)} (generation {gen})"


def gate(records: list[dict], runner=subprocess.run) -> tuple[str, list[dict], str]:
    """Apply the main-only rule to a candidate list (newest first, already filtered).

    Returns (mode, kept, detail):
      ("legacy", records, "")        no candidates, or every answer unsupported → today's rule
      ("main", [main records], "")   at least one candidate is main → only those
      ("unknown", [], detail)        none main, at least one unknown → no target
      ("not-main", [], holder)       every candidate not-main → no target
      ("vacant", [], holder)         every candidate not-main because main is vacant
                                     (T-5459: the caller decides on vacant_last_holder)
    """
    if not records:
        return "legacy", records, ""
    asked = [(r, ask(r.get("session_id"), runner=runner)) for r in records]
    answers = [(r, (a, h)) for r, (a, h, _v) in asked]
    mains = [r for r, (a, _) in answers if a == MAIN]
    if mains:
        return "main", mains, "; ".join(sorted({h for _, (a, h) in answers if a == MAIN and h}))
    if all(a == UNSUPPORTED for _, (a, _) in answers):
        return "legacy", records, ""
    if any(a == UNKNOWN for _, (a, _) in answers):
        return "unknown", [], "termlink main am-i: unknown"
    holders = sorted({h for _, (a, h) in answers if a == NOT_MAIN and h})
    if all(a == NOT_MAIN and v for _, (a, _h, v) in asked):
        # T-5459: every answer says the lease is vacant; the caller may wake its last holder.
        return "vacant", [], "; ".join(holders) or "main vacant"
    return "not-main", [], "; ".join(holders) or "holder not named"


def main(argv=None) -> int:
    """`main_session.py claim <session-id>`: the detached SessionStart claim."""
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "claim":
        claim(argv[1], force=True)
    elif len(argv) >= 2 and argv[0] == "claim" and argv[2:] in (["--kind", "session-start"],
                                                                 ["--kind", "session-start", "--interactive"]):
        claim(argv[1], force=True, kind="session-start", interactive="--interactive" in argv)
    return 0


if __name__ == "__main__":
    import sys as _sys
    if __package__ in (None, ""):
        _sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
        from lib.sidecar import main_session as _ms  # noqa: E402
        _sys.exit(_ms.main())
    _sys.exit(main())
