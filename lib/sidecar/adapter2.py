"""T-5054 slice 1 — Claude Code adapter for TermLink's ``termlink.adapter/2`` contract (010 P-44).

The producer side only (scope settled with 010, 2026-11-13; design note
docs/reports/T-5054-adapter2-design.md): each Claude Code hook writes one or more
reports, one JSON object per line WITHOUT an ``op`` field, to the TermLink sidecar's
owner-only send socket named by ``TERMLINK_SIDECAR_SOCKET``. TermLink's meter orders
and checks them (its AL-1); AEF's receiver does not.

    python3 lib/sidecar/adapter2.py <hook>     # session-start | prompt | pre-tool |
                                               # post-tool | stop | session-end

Contract points this module carries (spec pack, 04 v0.4 section 17):

- every report: ``schema, harness, harness_version, agent_id, session_id, event, at_ms``
  plus ``boot_id`` and ``mono_ns`` (host-monotonic ns through suspend, as a DECIMAL
  STRING) when both are known, never one without the other (17.2.a). ``at_ms`` is wall
  time for display only; nothing here orders on it.
- two reports from one hook take two clock reads, so their order is strict.
- prompt origin (17.5): ``automated`` with basis ``doorbell`` (a line a receiver typed),
  ``non-interactive`` (print mode / dispatched worker) or ``harness-mark`` (Claude
  Code's own transcript marks a generated prompt); ``human`` only as ``inferred``;
  ``unknown`` (no basis) when it cannot decide. 17.5.d finding: the transcript marks
  prove a prompt generated, never human.
- the turn fails open: any error prints nothing, exits 0 and appends one line to the
  receiver's hook-errors.log (TermLink 6.3).

Off unless enabled: ``TERMLINK_ADAPTER2=1`` (config or ``FW_TERMLINK_ADAPTER2``) AND a
socket in the environment. Never install it beside TermLink's own ``termlink-sidecar
hook`` entries (010, 17.9); wiring and that guard are slice 3.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    __package__ = "lib.sidecar"

SCHEMA = "termlink.adapter/2"
HARNESS = "claude-code"
MAX_LINE = 65536
SEND_TIMEOUT_S = 0.5

_BOOT_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")
_SESSION_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_AGENT_SOCK_RE = re.compile(r"^(.+)\.send\.sock$")

# 06 AL-1 check_origin: the only origin/basis pairs a receiver accepts.
VALID_ORIGIN = {"human": {"pty-input", "inferred"},
                "automated": {"doorbell", "non-interactive", "harness-mark", "pty-input"},
                "unknown": {None}}
#: How "no basis" is written on the wire with origin unknown (010 msg 0d44a3d3).
UNKNOWN_BASIS_WIRE = "absent"

# Order fields a pre-P-2 sidecar refuses; the report is sent once more without them
# and the receiver orders it by its own receive stamp (p2 fixture, hook_requests).
ORDER_FIELDS = ("boot_id", "mono_ns")


# ── clocks ──────────────────────────────────────────────────────────────────────

def boot_id() -> str | None:
    """The host's boot identifier, or None. Linux: /proc/sys/kernel/random/boot_id;
    macOS: sysctl kern.bootsessionuuid."""
    raw = ""
    try:
        raw = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        if sys.platform == "darwin":
            try:
                raw = subprocess.run(["sysctl", "-n", "kern.bootsessionuuid"], capture_output=True,
                                     text=True, timeout=2).stdout.strip()
            except Exception:
                raw = ""
    return raw if _BOOT_RE.match(raw) else None


def mono_ns() -> str:
    """Host-monotonic ns that counts through suspend, as a decimal string (17.2.a):
    CLOCK_BOOTTIME on Linux; on macOS CLOCK_MONOTONIC, which keeps counting in sleep."""
    clk = getattr(time, "CLOCK_BOOTTIME", None)
    if clk is None:
        clk = time.CLOCK_MONOTONIC
    return str(time.clock_gettime_ns(clk))


class Clock:
    """Injectable clock source. ``tick()`` returns one (at_ms, mono_ns) pair; two calls
    never return the same mono_ns, so two reports from one hook are strictly ordered."""

    def __init__(self, boot=boot_id, mono=mono_ns, wall_ms=None):
        b = boot() if callable(boot) else boot
        self._boot = b if isinstance(b, str) and _BOOT_RE.match(b) else None   # never a malformed id
        self._mono = mono
        self._wall = wall_ms or (lambda: int(time.time() * 1000))
        self._last = -1

    @property
    def boot(self):
        return self._boot

    def tick(self) -> tuple[int, str | None]:
        ns = int(self._mono())
        if ns <= self._last:
            ns = self._last + 1
        self._last = ns
        return self._wall(), str(ns)


# ── reports ─────────────────────────────────────────────────────────────────────

def report(event: str, *, agent_id: str, session_id: str, clock: Clock,
           harness_version: str = "unknown", **fields) -> dict:
    """One adapter/2 report. Key order follows the parity fixtures."""
    at_ms, ns = clock.tick()
    r = {"schema": SCHEMA, "harness": HARNESS, "harness_version": harness_version,
         "agent_id": agent_id, "session_id": session_id, "event": event, "at_ms": at_ms}
    r.update({k: v for k, v in fields.items() if v is not None})
    if clock.boot and ns is not None:          # both or neither (17.2.a)
        r["boot_id"], r["mono_ns"] = clock.boot, ns
    return r


def encode(r: dict) -> bytes:
    if "op" in r:
        raise ValueError("an adapter/2 report never carries 'op' (a line with op is an API call)")
    line = json.dumps(r, separators=(",", ":"), ensure_ascii=True).encode() + b"\n"
    if len(line) > MAX_LINE:
        raise ValueError(f"report is {len(line)} bytes, over the {MAX_LINE}-byte line limit")
    return line


# ── prompt origin (17.5) ────────────────────────────────────────────────────────

def _is_doorbell(prompt: str) -> bool:
    """A line a receiver typed. AEF's own injector line is recognised exactly
    (inject.parse_doorbell); TermLink's doorbell prefix is added when 010 names it."""
    try:
        from . import inject
    except Exception:
        inject = None
    if inject is not None and inject.parse_doorbell(prompt):
        return True
    return bool(TERMLINK_DOORBELL_RE.match(str(prompt or "").lstrip()))


#: TermLink's SI-1 line, typed by both its doorbell and its watchdog (010, 2026-11-13; B-16,
#: termlink-session handler.rs:651): 'sidecar: <N> peer messages waiting, ids <32-hex>[ ...]. ...'.
#: The text cannot tell the two apart, and TermLink's meter accepts basis "doorbell" for both.
TERMLINK_DOORBELL_RE = re.compile(r"^sidecar: \d+ peer messages? waiting, ids [0-9a-f]{32}")

#: T-5439 (010 msg 2d00f766): Claude Code writes a task-notification turn's transcript
#: record AFTER the UserPromptSubmit hook, so the hook can never read its mark there.
#: The payload carries the harness's own envelope instead: in this repo's transcript all
#: 1236 task-notification records start with it, and no other record does.
TASK_NOTIFICATION_ENVELOPE = "<task-notification>"


def _is_task_notification(prompt: str) -> bool:
    return str(prompt or "").lstrip().startswith(TASK_NOTIFICATION_ENVELOPE)


_GENERATED_KINDS = {"task-notification", "peer"}
_GENERATED_TURNS = {"task_notification", "scheduled"}


def _record_text(rec: dict) -> str:
    c = (rec.get("message") or {}).get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    return ""


#: T-5379: total time to keep re-reading the transcript when the record for this prompt
#: is not there yet (the hook can run before Claude Code writes it). Only spent when the
#: first read finds nothing; overridable with FW_ORIGIN_REREAD_MS (0 = read once).
REREAD_TOTAL_S = 0.4
REREAD_STEP_S = 0.05


def _reread_total() -> float:
    try:
        return max(0.0, int(os.environ.get("FW_ORIGIN_REREAD_MS", "")) / 1000.0)
    except ValueError:
        return REREAD_TOTAL_S


#: T-5437: the newest user record the last scan saw, (promptId, origin kind), for the log.
_LAST_NEWEST: list = [None, None]


def _is_tool_result(rec: dict) -> bool:
    """A tool result is stored as a user record carrying the turn's promptId; it is
    never the prompt itself and carries none of the origin marks (T-5437)."""
    c = (rec.get("message") or {}).get("content")
    return (isinstance(c, list) and bool(c) and isinstance(c[0], dict)
            and c[0].get("type") == "tool_result") or "toolUseResult" in rec


def _mark_of(rec: dict) -> str:
    kind = (rec.get("origin") or {}).get("kind")
    if (kind in _GENERATED_KINDS or rec.get("turnOrigin") in _GENERATED_TURNS
            or rec.get("scheduledTaskId") or rec.get("promptSource") == "system"):
        return "generated"
    return "unmarked"


def _scan_transcript(transcript_path: str, want: str, prompt_id: str | None,
                     tail_bytes: int, now: float | None = None) -> tuple[str | None, str]:
    """One read: (mark, matched_by). matched_by is 'id', 'text' or 'none'.

    Only PROMPT records count: tool results share the turn's promptId but carry no
    marks, so matching them answered "unmarked" for any turn (T-5437). With a
    prompt_id, the prompt record carrying it decides; nothing else is borrowed
    (T-5439: a task-notification record is written AFTER the hook, so the newest
    record on disk at hook time is the PREVIOUS prompt)."""
    _LAST_NEWEST[0] = _LAST_NEWEST[1] = None
    try:
        with open(transcript_path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            fh.seek(max(0, fh.tell() - tail_bytes))
            lines = fh.read().decode("utf-8", "ignore").splitlines()
    except OSError:
        return None, "none"
    newest = None
    for line in reversed(lines):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if rec.get("type") != "user" or "promptId" not in rec or _is_tool_result(rec):
            continue
        if newest is None:
            newest = rec
            _LAST_NEWEST[0] = str(rec.get("promptId") or "")
            _LAST_NEWEST[1] = (rec.get("origin") or {}).get("kind") or rec.get("promptSource") or "-"
        if prompt_id:
            if rec.get("promptId") == prompt_id:
                return _mark_of(rec), "id"
            continue
        if _record_text(rec).strip() == want:
            return _mark_of(rec), "text"
    return None, "none"


def transcript_mark(transcript_path: str | None, prompt: str, tail_bytes: int = 262144, *,
                    prompt_id: str | None = None, wait_s: float = 0.0,
                    sleep=time.sleep, clock=time.monotonic) -> str | None:
    """'generated' when Claude Code's transcript record for THIS prompt marks it
    generated, 'unmarked' when the record is found without such a mark, None when no
    record for this prompt is found.

    T-5379 (010 msg 03b9b550): with `prompt_id` (the hook payload's, equal to the
    record's promptId) the record is matched by id, never by text; without it, by exact
    text as before. When nothing matches, the transcript is re-read until `wait_s` has
    passed (the hook can run before the record is written). Every outcome is logged."""
    if not transcript_path or (not prompt and not prompt_id):
        return None
    want = str(prompt or "").strip()
    start = clock()
    mark, by = _scan_transcript(transcript_path, want, prompt_id, tail_bytes)
    reads = 1
    while mark is None and wait_s > 0 and clock() - start < wait_s:
        sleep(REREAD_STEP_S)
        mark, by = _scan_transcript(transcript_path, want, prompt_id, tail_bytes)
        reads += 1
    _log_origin_lookup(mark, by, bool(prompt_id), reads, clock() - start, prompt_id)
    return mark


def _log_origin_lookup(mark, by: str, had_id: bool, reads: int, waited: float,
                       prompt_id: str | None = None) -> None:
    """T-5379: one line per lookup, so a human/inferred verdict can be traced to its
    branch (none / unmarked / generated, matched by id or text). Never raises."""
    try:
        d = _project_root() / ".context" / "sidecar" / "receiver"   # gitignored, beside hook-errors.log
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "origin-lookup.log", "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now(timezone.utc).isoformat()} mark={mark or 'none'} by={by} "
                     f"prompt_id={'yes' if had_id else 'no'} reads={reads} "
                     f"waited_ms={int(waited * 1000)} "
                     # T-5437 (010 msg 6a450593): ids, so a miss shows whether the hook's
                     # prompt_id differs from the record's promptId or the record was late.
                     f"hook_id={(prompt_id or '-')[:8]} newest_id={(_LAST_NEWEST[0] or '-')[:8]} "
                     f"newest_kind={_LAST_NEWEST[1] or '-'}\n")
    except Exception:
        pass


def classify_origin(hook_input: dict, interactive: bool | None) -> tuple[str, str | None]:
    """(origin, basis) per 17.5; every result is a pair the receiver accepts."""
    try:
        prompt = str(hook_input.get("prompt") or "")
        if _is_doorbell(prompt):
            return "automated", "doorbell"
        if _is_task_notification(prompt):
            return "automated", "harness-mark"
        if interactive is False:
            return "automated", "non-interactive"
        if transcript_mark(hook_input.get("transcript_path"), prompt,
                           prompt_id=str(hook_input.get("prompt_id") or "") or None,
                           wait_s=_reread_total()) == "generated":
            return "automated", "harness-mark"
        if interactive is True:
            return "human", "inferred"
    except Exception:
        _log_error("classify_origin")
    return "unknown", None


# ── hook → reports ──────────────────────────────────────────────────────────────

def _interactive(harness_pid: int | None) -> bool | None:
    try:
        from . import adapter
        return not adapter._is_headless(harness_pid)
    except Exception:
        return None


def _harness_pid() -> int | None:
    try:
        from . import adapter
        return adapter._claude_ancestor_pid()
    except Exception:
        return None


def reports_for(hook: str, hook_input: dict, *, agent_id: str, clock: Clock,
                harness_pid: int | None = None, interactive: bool | None = None,
                harness_version: str = "unknown") -> list[dict]:
    """The reports one Claude Code hook sends, in order (design note, event mapping)."""
    sid = str(hook_input.get("session_id") or "")
    if not _SESSION_RE.match(sid):
        raise ValueError("hook input has no usable session_id")
    kw = {"agent_id": agent_id, "session_id": sid, "clock": clock, "harness_version": harness_version}
    tool = str(hook_input.get("tool_name") or "")[:128] or None
    if hook == "session-start":
        if harness_pid is None:
            raise ValueError("session_start needs harness_pid (17.4.a)")
        return [report("session_start", **kw, harness_pid=int(harness_pid),
                       interactive=bool(interactive), transcript_path=hook_input.get("transcript_path"))]
    if hook == "prompt":
        origin, basis = classify_origin(hook_input, interactive)
        if origin == "unknown":
            # 010 (msg 0d44a3d3, 2026-11-13): TermLink's meter reads a MISSING basis as "" and
            # accepts only the literal "absent" with origin unknown, so an omitted field
            # counted as inconsistent. Say it explicitly on the wire; the claim still omits it.
            basis = UNKNOWN_BASIS_WIRE
        return [report("ready", **kw, state="BUSY"),
                report("prompt_submit", **kw, origin=origin, basis=basis)]
    if hook == "pre-tool":
        return [report("ready", **kw, state="BUSY"), report("tool_start", **kw, tool=tool)]
    if hook == "post-tool":
        return [report("tool_end", **kw, tool=tool)]
    if hook == "stop":
        return [report("turn_stop", **kw), report("ready", **kw, state="READY")]
    if hook == "session-end":
        return [report("session_end", **kw)]
    raise ValueError(f"unknown hook {hook!r}")


# ── transport ───────────────────────────────────────────────────────────────────

def _exchange(sock_path: str, line: bytes, timeout: float) -> dict:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        s.connect(sock_path)
        s.sendall(line)
        buf = b""
        while b"\n" not in buf and len(buf) < MAX_LINE:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf += chunk
    return json.loads(buf.split(b"\n", 1)[0] or b"{}")


def _old_sidecar_refusal(reply: dict) -> bool:
    why = str(reply.get("ignored") or reply.get("error") or "")
    return reply.get("ok") is False and any(f in why for f in ORDER_FIELDS)


def send(reports: list[dict], sock_path: str, timeout: float = SEND_TIMEOUT_S) -> list[dict | None]:
    """Write each report on its own connection; return the replies (None on failure).
    A pre-P-2 sidecar that refuses the order fields gets the report once more without
    them. Never raises: the turn fails open."""
    replies: list[dict | None] = []
    for r in reports:
        try:
            reply = _exchange(sock_path, encode(r), timeout)
            if _old_sidecar_refusal(reply) and any(f in r for f in ORDER_FIELDS):
                reply = _exchange(sock_path, encode({k: v for k, v in r.items() if k not in ORDER_FIELDS}),
                                  timeout)
            replies.append(reply)
            _log_reply(r, reply)
        except Exception:
            _log_error(f"send {r.get('event')}")
            replies.append(None)
    return replies


_REPLY_LOG_CAP = 512 * 1024
_REPLY_FIELDS = ("ok", "dropped", "origin_checked", "basis_checked")


def _log_reply(report: dict, reply) -> None:
    """T-5054 (010 msg d6e77987): what the meter answered each report — its origin verdict is
    in the REPLY (`origin_checked`, `basis_checked`), not in the status JSON. Fields only, never
    prompt text; one rotation past _REPLY_LOG_CAP keeps the file bounded. Never raises."""
    try:
        from datetime import datetime, timezone
        d = _project_root() / ".context" / "sidecar"
        p = d / "adapter2-replies.jsonl"
        if p.exists() and p.stat().st_size > _REPLY_LOG_CAP:
            p.replace(d / "adapter2-replies.jsonl.1")
        row = {"ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "event": report.get("event"), "session": str(report.get("session_id") or "")[:36]}
        if isinstance(reply, dict):
            row.update({k: reply[k] for k in _REPLY_FIELDS if k in reply})
            why = reply.get("ignored") or reply.get("error")
            if why:
                row["why"] = str(why)[:160]
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
    except Exception:
        pass


def checked_origin(reports: list[dict], replies: list[dict | None]) -> str:
    """The origin the lease claim may use (17.5.e): the receiver's ``origin_checked``,
    or ``unknown`` when the receiver could not be reached or did not apply the prompt;
    never the hook's own ``human``."""
    return checked_pair(reports, replies)[0]


def checked_pair(reports: list[dict], replies: list[dict | None]) -> tuple[str, str | None]:
    """(origin_checked, basis_checked) for the claim; ("unknown", None) when unchecked."""
    for r, reply in zip(reports, replies):
        if r.get("event") == "prompt_submit":
            if reply and reply.get("ok") is True and not reply.get("dropped"):
                o = reply.get("origin_checked")
                if o in VALID_ORIGIN:
                    return o, (reply.get("basis_checked") if o != "unknown" else None)
            return "unknown", None
    return "unknown", None


def hook_reports(hook: str, hook_input: dict) -> dict | None:
    """Slice 2 entry for lib/sidecar/hooks.py: send this hook's reports and return what
    the lease claim needs, or None when the adapter is off (then every claim stays
    exactly as before). Never raises; an unreachable sidecar gives origin unknown.

      prompt        → {"claim": True,  "origin", "basis", "kind": "prompt"}
      stop          → {"claim": False}   (CR-O3: only a human prompt renews the lease)
      session-start → {"claim": True, "kind": "session-start", "interactive"}
      others        → {"claim": False}
    """
    if not enabled():
        return None
    reps: list[dict] = []
    replies: list[dict | None] = []
    interactive = None
    try:
        sock = socket_path()
        agent = agent_id_for(sock)
        if not agent:
            raise ValueError("cannot tell the sidecar's agent id (set TERMLINK_AGENT_ID)")
        _log_hook_keys(hook, hook_input)
        pid = _harness_pid()
        interactive = _interactive(pid)
        reps = reports_for(hook, hook_input, agent_id=agent, clock=Clock(), harness_pid=pid,
                           interactive=interactive)
        replies = send(reps, sock)
    except Exception:
        _log_error(f"hook_reports {hook}")
    if hook == "prompt":
        origin, basis = checked_pair(reps, replies)
        return {"claim": True, "origin": origin, "basis": basis, "kind": "prompt"}
    if hook == "session-start":
        return {"claim": True, "kind": "session-start", "interactive": interactive is True}
    return {"claim": False}


# ── enablement, errors, entry point ─────────────────────────────────────────────

def _project_root() -> Path:
    """The CONSUMER project root. CLAUDE_PROJECT_DIR (set by Claude Code for hooks), else the
    sidecar's shared resolver `receiver._root()`: PROJECT_ROOT, the nearest ancestor of cwd with
    `.framework.yaml`, the vendored `.agentic-framework` dir's parent, the framework root (T-5501).
    Never bare `parents[2]`: in a vendored consumer that is `<project>/.agentic-framework`, so the
    receiver (PROJECT_ROOT, no CLAUDE_PROJECT_DIR) read no `.framework.yaml` and no socket."""
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env)
    from . import receiver   # lazy: hooks always carry CLAUDE_PROJECT_DIR, so the hot path skips it
    return receiver._root()


def _config(key: str) -> str:
    """env FW_<KEY> > .framework.yaml > ''. A regex read, no YAML import: this runs on every
    tool call, so the off path must cost almost nothing (same reader as lib/testhost.py)."""
    val = os.environ.get("FW_" + key)
    if val:
        return val
    try:
        text = (_project_root() / ".framework.yaml").read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.search(rf"^\s*{key}:\s*['\"]?([^'\"#\n]+?)['\"]?\s*(#.*)?$", text, re.M)
    return m.group(1).strip() if m else ""


def socket_path() -> str:
    """The sidecar's send socket: ``TERMLINK_SIDECAR_SOCKET`` in the hook's environment (what
    TermLink sets), else the ``TERMLINK_SIDECAR_SOCKET`` config key (T-5054 slice 3: the operator
    sets it once instead of changing the session's environment)."""
    return os.environ.get("TERMLINK_SIDECAR_SOCKET") or _config("TERMLINK_SIDECAR_SOCKET")


#: TermLink's own Claude Code hooks (W1). The adapter never runs beside them (010, 04 17.9).
_W1_HOOK = re.compile(r"termlink[- ]sidecar\s+hook\b")


def w1_hook_files() -> list[str]:
    """Settings files that run TermLink's own sidecar hooks for this session."""
    home = Path(os.environ.get("HOME") or "~").expanduser()
    root = _project_root()
    found = []
    for f in (root / ".claude" / "settings.json", root / ".claude" / "settings.local.json",
              home / ".claude" / "settings.json"):
        try:
            if _W1_HOOK.search(f.read_text(encoding="utf-8", errors="ignore")):
                found.append(str(f))
        except OSError:
            continue
    return found


def enabled() -> bool:
    """On only when the switch is 1, a socket is known, and no settings file runs TermLink's
    own sidecar hooks (never both on one session; a W1 hit is logged and keeps it off)."""
    if _config("TERMLINK_ADAPTER2") != "1" or not socket_path():
        return False
    w1 = w1_hook_files()
    if w1:
        try:
            raise RuntimeError("TERMLINK_ADAPTER2=1 but TermLink's own sidecar hooks run here ("
                               + ", ".join(w1) + "); the adapter stays off")
        except RuntimeError:
            _log_error("w1-guard")
        return False
    return True


#: T-5351: one prompt_submit, sent only for the claim's origin, waits at most this long.
W1_PROMPT_TIMEOUT_S = 0.25


def w1_prompt_origin(hook_input: dict, timeout: float = W1_PROMPT_TIMEOUT_S) -> dict | None:
    """T-5351 (010-termlink T-3694, operator ruling A): in a project running TermLink's own W1
    sidecar hooks the adapter stays off (``enabled()`` is False), so the main claim would carry
    no origin and, once origin reporting is on, be ignored (FCW-53). Behind
    ``SIDECAR_W1_PROMPT_ORIGIN=1``, and only when W1 hooks run here and a socket is known, send
    exactly ONE ``prompt_submit`` (no BUSY, nothing else) and return the claim's
    ``{"origin", "basis", "kind": "prompt"}`` from the receiver's check. Any failure gives
    origin ``unknown`` with a basis naming it, and one stderr line; never ``human`` by default.
    None means the path does not apply: the claim stays exactly as today. Never raises."""
    try:
        if _config("SIDECAR_W1_PROMPT_ORIGIN") != "1":
            return None
        sock = socket_path()
        if not sock or not w1_hook_files():
            return None
    except Exception:
        return None
    why = "error"
    try:
        agent = agent_id_for(sock)
        if not agent:
            why = "no-agent-id"
            raise ValueError("cannot tell the sidecar's agent id from the socket name")
        pid = _harness_pid()
        reps = reports_for("prompt", hook_input, agent_id=agent, clock=Clock(), harness_pid=pid,
                           interactive=_interactive(pid))
        rep = next(r for r in reps if r.get("event") == "prompt_submit")
        try:
            reply = _exchange(sock, encode(rep), timeout)
            if _old_sidecar_refusal(reply) and any(f in rep for f in ORDER_FIELDS):
                reply = _exchange(sock, encode({k: v for k, v in rep.items() if k not in ORDER_FIELDS}),
                                  timeout)
        except (FileNotFoundError, ConnectionRefusedError):
            why = "no-socket"
            raise
        except (socket.timeout, TimeoutError):
            why = "timeout"
            raise
        except ValueError:
            why = "malformed-reply"
            raise
        _log_reply(rep, reply)
        if not isinstance(reply, dict):
            why = "malformed-reply"
            raise ValueError(f"reply is not an object: {type(reply).__name__}")
        if reply.get("ok") is not True or reply.get("dropped"):
            why = "refused"
            raise ValueError(f"receiver did not apply the report: {str(reply.get('ignored') or reply.get('error') or reply)[:120]}")
        o = reply.get("origin_checked")
        if o not in VALID_ORIGIN:
            why = "malformed-reply"
            raise ValueError(f"reply has no valid origin_checked: {o!r}")
        return {"origin": o, "basis": reply.get("basis_checked") if o != "unknown" else None,
                "kind": "prompt"}
    except Exception as e:
        _log_error(f"w1-origin {why}")
        try:
            sys.stderr.write(f"sidecar: w1-origin {why}: {str(e)[:160] or type(e).__name__}; "
                             "main claim carries origin unknown\n")
        except Exception:
            pass
        return {"origin": "unknown", "basis": f"w1-origin: {why}", "kind": "prompt"}


def agent_id_for(sock_path: str) -> str | None:
    """The sidecar's agent, from the socket name ``<agent>.send.sock``: the sidecar compares
    ``agent_id`` with exactly that name (010, meter.rs:657). ``TERMLINK_AGENT_ID`` is only a
    cross-check; a mismatch is logged, never sent instead."""
    m = _AGENT_SOCK_RE.match(os.path.basename(sock_path or ""))
    agent = m.group(1) if m else None
    env = os.environ.get("TERMLINK_AGENT_ID")
    if agent and env and env != agent:
        try:
            raise ValueError(f"TERMLINK_AGENT_ID {env!r} differs from the socket's agent {agent!r}; "
                             "using the socket's")
        except ValueError:
            _log_error("agent_id")
    return agent


def _log_error(where: str) -> None:
    try:
        d = _project_root() / ".context" / "sidecar" / "receiver"
        d.mkdir(parents=True, exist_ok=True)
        exc = sys.exc_info()[1]
        with open(d / "hook-errors.log", "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now(timezone.utc).isoformat()} adapter2 {where}: {exc!r}\n")
    except Exception:
        pass


def _log_hook_keys(hook: str, hook_input: dict) -> None:
    """17.5.d follow-up: record which KEYS Claude Code's hook input carries (names only,
    never values), to settle whether the hook sees the origin marks itself."""
    try:
        d = _project_root() / ".context" / "sidecar"
        with open(d / "adapter2-hook-keys.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"hook": hook, "keys": sorted(hook_input)}) + "\n")
    except Exception:
        pass


def run(hook: str, hook_input: dict) -> list[dict | None]:
    if not enabled():
        return []
    sock = socket_path()
    agent = agent_id_for(sock)
    if not agent:
        raise ValueError("cannot tell the sidecar's agent id (set TERMLINK_AGENT_ID)")
    _log_hook_keys(hook, hook_input)
    pid = _harness_pid()
    reps = reports_for(hook, hook_input, agent_id=agent, clock=Clock(), harness_pid=pid,
                       interactive=_interactive(pid))
    return send(reps, sock)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    hook = argv[0] if argv else ""
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        hook_input = json.loads(raw) if raw.strip() else {}
        run(hook, hook_input)
    except Exception:
        _log_error(hook or "main")
    return 0


if __name__ == "__main__":
    sys.exit(main())
