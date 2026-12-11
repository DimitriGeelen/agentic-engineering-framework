"""T-5695 — `main.mail_waiting` per project, by TermLink's definition.

010-termlink request P-45 (msg c471418b), definition msg f2c45322; their source
of truth is crates/termlink-sidecar/src/mail_waiting.rs (WAIT_MS, READING_MS,
OOB_MS, OOB_CLAIM_MS). It serves G-142 / T-5682: role mail can sit stored and
never handed over while no session reads, and nobody is told.

Who computes it: the receiver that HOLDS the role mail. For inboxes the
framework receiver serves (mail to a project id) that is us, from our own store
(.context/sidecar/receiver/messages). For an inbox a TermLink sidecar serves, the
value is READ from `termlink sidecar status --json` on its status socket and never
recomputed here.

Raised when all hold:
  - role mail (addressed to the project or to main, never an exact instance) is
    STORED and not HANDED_OVER for WAIT_S (10 min);
  - nobody is a reading main: `termlink main status --project <id> --json` says
    the lease is vacant, lapsed, provisional or unknown, or the holder's last
    human prompt is unknown or older than READING_S (10 min), or the holder is
    another agent's session.
Cleared only when no role mail older than 10 minutes is left waiting (handed
over or dropped). A human prompt during an episode does not clear it.

Value (field names exactly as TermLink's):
  None                                  no episode
  {"state": "unknown", "why": "…"}      could not compute (never None for "not looked")
  {"count", "oldest_age_s", "holder", "holder_human_age_s", "lease_state",
   "since_ms", "oob", "episodes"}       an active episode

Out-of-band notice (tick() only; the Watchtower view never sends): once the
oldest waiting message is OOB_S (30 min) old, once per episode, at most one per
project per OOB_CAP_S (1 h). oob is "sent" only with the channel's receipt,
"not confirmed" for a send without one, "not available" when no channel is
configured. State: <project>/.context/working/mail-waiting/state.json (ignored).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

WAIT_S = 600
READING_S = 600
OOB_S = 1800
OOB_CAP_S = 3600

ACTIVE_KEYS = ("count", "oldest_age_s", "holder", "holder_human_age_s", "lease_state",
               "since_ms", "oob", "episodes")
LEASE_STATES = ("held", "vacant", "lapsed", "provisional", "unknown")
SENT, NOT_CONFIRMED, NOT_AVAILABLE = "sent", "not confirmed", "not available"

SIDECAR_SOCK_DIR = Path("/var/lib/termlink/sidecar")
_HUB_ID = re.compile(r"[0-9a-f]{16}")
#: per-root set of message ids already HANDED_OVER (a .pending never reverts),
#: so a long-running watcher reads each .pending once, not every tick.
_HANDED: dict[str, set[str]] = {}


def unknown(why: str) -> dict:
    return {"state": "unknown", "why": str(why)[:300]}


def _now_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def _ms(value) -> int | None:
    if value in (None, ""):
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


# ── role mail in the framework receiver's store ─────────────────────────────

def is_role_address(to, project: str) -> bool:
    """Role mail names the project or main, never an exact instance. Accepted:
    '', None, 'main', '<project>', '<project>/main', each optionally behind a
    16-hex hub id ('<hubid>/<project>')."""
    if to in (None, ""):
        return True
    parts = [p for p in str(to).strip().split("/") if p]
    if parts and _HUB_ID.fullmatch(parts[0]) and len(parts) > 1:
        parts = parts[1:]
    if len(parts) == 1:
        return parts[0] in (project, "main", f"main:{project}")
    return len(parts) == 2 and parts[0] == project and parts[1] == "main"


class StoreUnreadable(Exception):
    pass


def _handed_over(d: Path, mid: str, cache: set[str]) -> bool:
    if mid in cache:
        return True
    try:
        state = json.loads((d / f"{mid}.pending").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if isinstance(state, dict) and state.get("status") == "HANDED_OVER":
        cache.add(mid)
        return True
    return False


def waiting_role_mail(project_root, project: str, now_ms: int) -> list[dict]:
    """Role mail stored (message + ready flag) and not handed over or dropped,
    each {id, stored_ms, age_s}. No store at all is nothing held ([])."""
    d = Path(project_root) / ".context" / "sidecar" / "receiver" / "messages"
    if not d.exists():
        return []
    try:
        names = os.listdir(d)
    except OSError as e:
        raise StoreUnreadable(f"receiver store unreadable: {e}") from e
    by_ext: dict[str, set[str]] = {}
    for n in names:
        stem, _, ext = n.rpartition(".")
        if stem:
            by_ext.setdefault(ext, set()).add(stem)
    cache = _HANDED.setdefault(str(Path(project_root).resolve()), set())
    pending = by_ext.get("pending", set())
    out = []
    for mid in sorted((by_ext.get("json", set()) & by_ext.get("ready", set()))
                      - by_ext.get("dropped", set())):
        if mid in pending and _handed_over(d, mid, cache):
            continue
        try:
            env = json.loads((d / f"{mid}.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(env, dict) or not is_role_address(env.get("to"), project):
            continue
        stored = _ms(env.get("_stored_at"))
        if stored is None:
            continue
        out.append({"id": mid, "stored_ms": stored, "age_s": max(0, (now_ms - stored) // 1000)})
    return out


# ── the main lease ──────────────────────────────────────────────────────────

def termlink_bin() -> str:
    return os.environ.get("TERMLINK_BIN") or shutil.which("termlink") or "termlink"


def read_lease(project: str, runner=subprocess.run, timeout: float = 5) -> tuple[dict | None, str]:
    """(status, why-not) from `termlink main status --project <id> --json`.
    Exit 0/1 carry the verdict with a full body (T-5496); exit 2 is "unknown",
    used when it still carries a body with a state. Anything else is unreadable."""
    argv = [termlink_bin(), "main", "status", "--project", project, "--json"]
    try:
        proc = runner(argv, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return None, "termlink not installed"
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"{type(e).__name__}: {e}"
    try:
        data = json.loads(proc.stdout or "")
    except json.JSONDecodeError:
        return None, f"exit {proc.returncode}, no JSON"
    if not isinstance(data, dict) or "state" not in data:
        return None, f"exit {proc.returncode}, no lease state"
    if proc.returncode not in (0, 1, 2):
        return None, f"exit {proc.returncode}"
    return data, ""


def lease_facts(status: dict, project: str) -> dict:
    state = status.get("state")
    if status.get("provisional") is True:
        lease_state = "provisional"
    elif state in ("held", "vacant", "lapsed"):
        lease_state = state
    else:
        lease_state = "unknown"
    h = status.get("holder")
    if not isinstance(h, dict):
        h = {}
    holder = None
    if h.get("session"):
        holder = f"{h['session']}@{h['host']}" if h.get("host") else str(h["session"])
    hha = status.get("holder_human_age_s")
    if not isinstance(hha, (int, float)) or isinstance(hha, bool):
        hha = None
    other_agent = bool(h.get("agent")) and h.get("agent") != project
    reading = (lease_state == "held" and hha is not None and hha <= READING_S
               and not other_agent)
    return {"lease_state": lease_state, "holder": holder, "holder_human_age_s": hha,
            "reading": reading}


# ── compute ─────────────────────────────────────────────────────────────────

def compute(project_root, project: str, *, now_ms: int | None = None, lease_reader=None,
            episode: dict | None = None):
    """The value without episode bookkeeping: since_ms/episodes/oob are filled
    from `episode` when given (see tick / view)."""
    now_ms = _now_ms() if now_ms is None else now_ms
    lease_reader = lease_reader or read_lease
    try:
        mail = waiting_role_mail(project_root, project, now_ms)
    except StoreUnreadable as e:
        return unknown(str(e))
    old = [m for m in mail if m["age_s"] >= WAIT_S]
    if not old:
        return None
    status, why = lease_reader(project)
    in_episode = bool(episode and episode.get("since_ms"))
    if status is None:
        if not in_episode:
            return unknown(f"termlink main status unavailable: {why}")
        facts = {"lease_state": "unknown", "holder": None, "holder_human_age_s": None,
                 "reading": False}
    else:
        facts = lease_facts(status, project)
    if facts["reading"] and not in_episode:
        return None
    oldest = min(m["stored_ms"] for m in old)
    return {
        "count": len(old),
        "oldest_age_s": int(max(m["age_s"] for m in old)),
        "holder": facts["holder"],
        "holder_human_age_s": facts["holder_human_age_s"],
        "lease_state": facts["lease_state"],
        "since_ms": int((episode or {}).get("since_ms") or oldest + WAIT_S * 1000),
        "oob": (episode or {}).get("oob"),
        "episodes": 0,
    }


def is_active(value) -> bool:
    return isinstance(value, dict) and "count" in value


# ── state (episodes, notices) ───────────────────────────────────────────────

def state_path(project_root) -> Path:
    return Path(project_root) / ".context" / "working" / "mail-waiting" / "state.json"


def load_state(project_root) -> dict:
    try:
        data = json.loads(state_path(project_root).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("episode", None)
    data.setdefault("last_notice_ms", None)
    data.setdefault("episode_starts", [])
    return data


def _save_state(project_root, data: dict) -> None:
    p = state_path(project_root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"state.json.{os.getpid()}-{os.urandom(4).hex()}.tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _week_count(starts: list, now_ms: int) -> int:
    wk = datetime.fromtimestamp(now_ms / 1000, tz=timezone.utc).isocalendar()[:2]
    return sum(1 for s in starts if isinstance(s, (int, float)) and
               datetime.fromtimestamp(s / 1000, tz=timezone.utc).isocalendar()[:2] == wk)


def _decorate(value, state: dict, now_ms: int):
    if is_active(value):
        value["episodes"] = _week_count(state.get("episode_starts") or [], now_ms)
    return value


def view(project_root, project: str, *, now_ms: int | None = None, lease_reader=None):
    """Read-only (Watchtower): never writes state, never sends a notice."""
    now_ms = _now_ms() if now_ms is None else now_ms
    state = load_state(project_root)
    value = compute(project_root, project, now_ms=now_ms, lease_reader=lease_reader,
                    episode=state.get("episode"))
    return _decorate(value, state, now_ms)


# ── the notice ──────────────────────────────────────────────────────────────

def default_notifier(title: str, body: str) -> dict:
    """The framework channel (lib/notify.sh's dispatcher, via waiting.default_notifier).
    It reports dispatched/disabled/failed but returns no channel receipt, so a
    dispatched notice is recorded as "not confirmed", never "sent"."""
    from . import waiting
    out = waiting.default_notifier(title, body, "")
    return {"outcome": out, "receipt": None}


def _notice_text(project: str, value: dict) -> tuple[str, str]:
    mins = value["oldest_age_s"] // 60
    title = f"Peer mail waiting {mins} min in {project}"
    body = (f"{value['count']} role message(s) stored and not handed over; main lease "
            f"{value['lease_state']}, holder {value['holder'] or '-'}, last human prompt "
            f"{value['holder_human_age_s'] if value['holder_human_age_s'] is not None else 'unknown'} s ago. "
            f"Open a session in {project}, or: fw sidecar waiting")
    return title, body


def tick(project_root=None, project: str | None = None, *, now_ms: int | None = None,
         lease_reader=None, notifier=None):
    """One periodic check for the project this receiver serves: episode
    bookkeeping plus the notice. Returns the value."""
    if project_root is None:
        from . import receiver
        project_root = receiver._root()
    project = project or Path(project_root).resolve().name
    now_ms = _now_ms() if now_ms is None else now_ms
    notifier = notifier or default_notifier
    state = load_state(project_root)
    value = compute(project_root, project, now_ms=now_ms, lease_reader=lease_reader,
                    episode=state.get("episode"))
    changed = False
    if value is None:
        changed = state["episode"] is not None
        state["episode"] = None
    elif is_active(value):
        ep = state["episode"]
        if not ep:
            ep = state["episode"] = {"since_ms": now_ms, "oob": None}
            cutoff = now_ms - 8 * 86400 * 1000
            state["episode_starts"] = [s for s in state["episode_starts"]
                                       if isinstance(s, (int, float)) and s >= cutoff] + [now_ms]
            changed = True
        value["since_ms"] = ep["since_ms"]
        if ep.get("oob") in (None, NOT_AVAILABLE) and value["oldest_age_s"] >= OOB_S:
            last = state.get("last_notice_ms")
            if not (isinstance(last, (int, float)) and now_ms - last < OOB_CAP_S * 1000):
                res = notifier(*_notice_text(project, value)) or {}
                outcome = str(res.get("outcome") or "")
                if outcome == "disabled":
                    new = NOT_AVAILABLE
                else:
                    new = SENT if (outcome == "sent" and res.get("receipt")) else NOT_CONFIRMED
                    state["last_notice_ms"] = now_ms
                    ep["notice_at_ms"] = now_ms
                    ep["receipt"] = res.get("receipt")
                    ep["outcome"] = outcome[:200]
                if new != ep.get("oob"):
                    ep["oob"] = new
                    changed = True
        value["oob"] = ep.get("oob")
    if changed:
        _save_state(project_root, state)
    return _decorate(value, state, now_ms)


# ── TermLink sidecar inboxes: read, never recomputed ────────────────────────

def sidecar_agents(sock_dir: Path | None = None) -> list[str]:
    d = Path(sock_dir or SIDECAR_SOCK_DIR)
    try:
        return sorted(p.name[: -len(".status.sock")] for p in d.iterdir()
                      if p.name.endswith(".status.sock"))
    except OSError:
        return []


def sidecar_read(agent: str, *, sock_dir: Path | None = None, runner=None,
                 timeout: float = 5) -> tuple[object, str | None]:
    """(main.mail_waiting, project) from `termlink sidecar status --json` with
    TERMLINK_SIDECAR_STATUS_SOCKET set to this agent's status socket."""
    sock = Path(sock_dir or SIDECAR_SOCK_DIR) / f"{agent}.status.sock"
    if not sock.exists():
        return unknown(f"no status socket at {sock}"), None
    runner = runner or subprocess.run
    env = dict(os.environ, TERMLINK_SIDECAR_STATUS_SOCKET=str(sock))
    argv = [termlink_bin(), "sidecar", "status", "--json"]
    try:
        proc = runner(argv, capture_output=True, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError) as e:
        return unknown(f"termlink sidecar status: {type(e).__name__}: {e}"), None
    if proc.returncode != 0:
        return unknown(f"termlink sidecar status exit {proc.returncode}"), None
    try:
        data = json.loads(proc.stdout or "")
    except json.JSONDecodeError:
        return unknown("termlink sidecar status gave no JSON"), None
    main = data.get("main") if isinstance(data, dict) else None
    if not isinstance(main, dict) or "mail_waiting" not in main:
        return unknown("termlink sidecar status has no main.mail_waiting"), None
    lease = main.get("lease")
    return main["mail_waiting"], (lease.get("project") if isinstance(lease, dict) else None)


def sidecar_value(agent: str, **kw):
    return sidecar_read(agent, **kw)[0]


# ── host snapshot (Watchtower) ──────────────────────────────────────────────

def _registry_dir() -> Path:
    env = os.environ.get("FW_SIDECAR_REGISTRY_DIR")
    if env:
        return Path(env)
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "fw-sidecar" / "receivers"


def host_projects(extra_roots=()) -> list[tuple[str, Path]]:
    """(project id, root) of every project whose framework receiver registered on
    this host (the receiver registry's project_root), plus `extra_roots`. A root
    with no receiver store is skipped."""
    roots: list[Path] = [Path(r) for r in extra_roots]
    try:
        for p in sorted(_registry_dir().glob("*.json")):
            try:
                entry = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(entry, dict) and entry.get("project_root"):
                roots.append(Path(entry["project_root"]))
    except OSError:
        pass
    seen, out = set(), []
    for r in roots:
        try:
            r = r.resolve()
        except OSError:
            continue
        if str(r) in seen or not (r / ".context" / "sidecar" / "receiver").is_dir():
            continue
        seen.add(str(r))
        out.append((r.name, r))
    return sorted(out)


def host_snapshot(*, now_ms: int | None = None, lease_reader=None, extra_roots=(),
                  sock_dir: Path | None = None, runner=None) -> dict:
    now_ms = _now_ms() if now_ms is None else now_ms
    projects = []
    for pid, root in host_projects(extra_roots):
        try:
            value = view(root, pid, now_ms=now_ms, lease_reader=lease_reader)
        except Exception as e:  # noqa: BLE001 - one project must not blank the page
            value = unknown(f"{type(e).__name__}: {e}")
        projects.append({"project": pid, "root": str(root), "source": "framework-receiver",
                         "mail_waiting": value})
    sidecars = []
    for agent in sidecar_agents(sock_dir):
        value, proj = sidecar_read(agent, sock_dir=sock_dir, runner=runner)
        sidecars.append({"agent": agent, "project": proj, "source": "termlink-sidecar",
                         "mail_waiting": value})
    return {"generated_at_ms": now_ms, "wait_s": WAIT_S, "reading_s": READING_S,
            "oob_s": OOB_S, "projects": projects, "sidecars": sidecars}
