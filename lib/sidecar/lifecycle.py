"""arc-011 sidecar receiver lifecycle — address, token and host registry.

T-3561 / T-3693 (arc-011 slice 1). Manages the per-agent receiver process's
durable address and credentials.

Triple-file pattern (from CLAUDE.md §Watchtower Port):
  .context/sidecar/receiver.pid     — process ID
  .context/sidecar/receiver.port    — listening port
  .context/sidecar/receiver.url     — full URL (http://127.0.0.1:PORT)
  .context/sidecar/receiver.token   — bearer token, mode 0600 (T-3475: the
                                      token exists BEFORE the port opens)

Read these, never guess the port.

Host registry (T-3693): a sender addresses a peer by name, not by port, so a
started receiver also writes
  $FW_SIDECAR_REGISTRY_DIR/<agent>.json   (default ~/.local/state/fw-sidecar/receivers)
holding {agent, url, pid, project_root, token_file}. The token itself is never
copied into the registry; a same-host sender reads it from token_file, which
only the same user can. Cross-host addressing is T-3688.
"""

from __future__ import annotations

import json
import os
import secrets
import socket
import urllib.request
from pathlib import Path

from . import receiver
try:
    from ..aef_project_root import read_project_id
except ImportError:  # imported as top-level `sidecar` (lib/ on sys.path)
    from aef_project_root import read_project_id


def _load_proc_identity():
    """lib/proc_identity.py (T-5267), loaded by path: this package is imported both as
    `lib.sidecar` and as a top-level `sidecar` (lib/ on sys.path)."""
    import importlib.util
    import sys as _sys
    mod = _sys.modules.get("fw_proc_identity")
    if mod is None:
        spec = importlib.util.spec_from_file_location(
            "fw_proc_identity", Path(__file__).resolve().parent.parent / "proc_identity.py")
        mod = importlib.util.module_from_spec(spec)
        _sys.modules["fw_proc_identity"] = mod
        spec.loader.exec_module(mod)
    return mod


proc_identity = _load_proc_identity()

#: T-5267: the substring a receiver's cmdline carries (legacy pid files are checked on it).
RECEIVER_MARKER = "http_server.py"


def _sidecar_dir() -> Path:
    d = receiver._root() / ".context" / "sidecar"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _triple_file_path(suffix: str) -> Path:
    return _sidecar_dir() / f"receiver.{suffix}"


def token_path() -> Path:
    return _triple_file_path("token")


def config_path() -> Path:
    return _sidecar_dir() / "receiver" / "config.json"


def find_free_port(start: int = 9000) -> int:
    """Find an available localhost port."""
    for port in range(start, start + 1000):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    raise RuntimeError("Could not find available port")


# ── token ───────────────────────────────────────────────────────────────────

def write_token() -> str:
    """Generate a fresh token and write it 0600 (created with that mode, so it
    is never world-readable even for an instant). Returns the token."""
    token = secrets.token_hex(32)
    path = token_path()
    tmp = path.with_suffix(".token.tmp")
    try:
        tmp.unlink()
    except FileNotFoundError:
        pass
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(token)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    os.chmod(path, 0o600)
    _ensure_runtime_ignored(path.parent)
    return token


#: T-3725: runtime files beside the token that must never reach git. Written by
#: the receiver itself so every project (vendored consumers included) is covered,
#: not only repos whose root .gitignore happens to list them.
#: T-4231: plus the per-host process/cache state (pid/port/url, inbox cursors,
#: hub-id and peer caches, waiting/ dedupe). The *.jsonl ledgers (awaiting-ack,
#: direct-ack, receipts, receipts-sent, refusals) are audit records and stay tracked.
_RUNTIME_IGNORES = ("receiver.token", "receiver.token.tmp", "ready-for-input.yaml", "receiver/",
                    "sessions/", "watcher/", "liveness.yaml",
                    "receiver.pid", "receiver.pid.identity", "receiver.port", "receiver.url", "inbox-state.json",
                    "hub-id", "peers.json", "waiting/", "*.lock", "*.tmp")


def _ensure_runtime_ignored(sidecar_dir: Path) -> None:
    gi = sidecar_dir / ".gitignore"
    have = set()
    if gi.exists():
        have = {ln.strip() for ln in gi.read_text(encoding="utf-8").splitlines()}
    missing = [e for e in _RUNTIME_IGNORES if e not in have]
    if not missing:
        return
    with open(gi, "a", encoding="utf-8") as fh:
        if not have:
            fh.write("# T-3725: sidecar receiver runtime state; the token is a secret\n")
        for e in missing:
            fh.write(e + "\n")


def read_token(path: Path | None = None) -> str | None:
    path = path or token_path()
    try:
        token = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return token or None


# ── config ──────────────────────────────────────────────────────────────────

def write_config(inject: bool) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"inject": bool(inject)}), encoding="utf-8")


def inject_enabled() -> bool:
    """Injection is on unless the receiver was started with --no-inject."""
    try:
        return bool(json.loads(config_path().read_text(encoding="utf-8")).get("inject", True))
    except (OSError, json.JSONDecodeError):
        return True


# ── triple-file ─────────────────────────────────────────────────────────────

def write_triple_file(pid: int, port: int, url: str) -> None:
    """Write the pid/port/url triple files, plus the pid's identity (T-5267)."""
    _triple_file_path("pid").write_text(str(pid), encoding="utf-8")
    proc_identity.write_identity(_triple_file_path("pid"), pid, RECEIVER_MARKER)
    _triple_file_path("port").write_text(str(port), encoding="utf-8")
    _triple_file_path("url").write_text(url, encoding="utf-8")


def read_triple_file() -> dict[str, str | int] | None:
    """Read the pid/port/url triple files. Returns None if incomplete."""
    pid_path = _triple_file_path("pid")
    port_path = _triple_file_path("port")
    url_path = _triple_file_path("url")
    if not (pid_path.exists() and port_path.exists() and url_path.exists()):
        return None
    try:
        pid = int(pid_path.read_text(encoding="utf-8").strip())
        port = int(port_path.read_text(encoding="utf-8").strip())
        url = url_path.read_text(encoding="utf-8").strip()
        return {"pid": pid, "port": port, "url": url}
    except (ValueError, OSError):
        return None


def pid_alive(pid) -> bool:
    if not pid or not isinstance(pid, int):
        return False
    try:
        os.kill(pid, 0)
    except PermissionError:
        # T-4216 (055 T-509): EPERM means the process EXISTS under another user.
        # Reading it as dead let a desktop-user session start a second receiver
        # beside root's and rewrite the shared token.
        return True
    except OSError:
        return False
    # T-4292: kill(0) succeeds on a zombie. A receiver started by this process
    # (Popen in _start_receiver) and then stopped stays a zombie until reaped.
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as fh:
            return fh.read().rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return True


def is_receiver_alive(info: dict) -> bool:
    """Check if the receiver process is still running."""
    return pid_alive(info.get("pid"))


def health(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/health", timeout=timeout) as resp:
            return resp.status == 200 and json.loads(resp.read()).get("status") == "ok"
    except Exception:
        return False


def clear_triple_file() -> None:
    """Remove the triple files (process shutdown). The token stays: it is
    regenerated by the next start, and removing it here would race a
    concurrent start."""
    for suffix in ("pid", "port", "url"):
        try:
            _triple_file_path(suffix).unlink()
        except FileNotFoundError:
            pass
    proc_identity.remove_identity(_triple_file_path("pid"))


def receiver_pid_file() -> Path:
    return _triple_file_path("pid")


# ── identity-checked kills (T-5267, G-135) ──────────────────────────────────
# A pid file names a number; after a reboot or pid wrap it can belong to an
# unrelated process. Every pid-file kill goes through stop_checked, which signals
# only when the pid is still the process that wrote the file (lib/proc_identity.py).

def checked_signal(pid, sig, *, site: str, marker: str, pid_file=None, record=None,
                   log=None) -> bool:
    """Send `sig` to `pid` only when its identity matches. `record` (a snapshot from
    proc_identity.identity) wins over `pid_file`. Refusal is logged via `log(event,
    **detail)` and returns False. Without /proc the old behaviour stands, logged."""
    if record is not None:
        ok, why = proc_identity.verdict(record)
    else:
        ok, why = proc_identity.check_pid_file(pid_file, pid, marker)
    detail = {"pid": pid, "site": site, "signal": int(sig), "reason": why}
    if ok is False:
        if log:
            log("KILL_REFUSED", **detail)
        return False
    if ok is None and log:
        log("KILL_IDENTITY_UNCHECKED", **detail)
    try:
        os.kill(int(pid), sig)
    except ProcessLookupError:
        pass
    return True


def stop_checked(pid, *, site: str, marker: str, pid_file=None, record=None, log=None,
                 timeout: float = 5.0) -> str:
    """SIGTERM, wait up to `timeout`, SIGKILL if still there — each signal behind the
    identity check. Returns "refused" (nothing signalled), "stopped" or "not-running"."""
    import signal
    import time
    if not pid_alive(pid):
        return "not-running"
    if record is None and proc_identity.check_pid_file(pid_file, pid, marker)[0] is True:
        # Pin the process just verified, so the SIGKILL below cannot reach a pid that
        # was reused while we waited, even after the exiting process removed its file.
        record = proc_identity.identity(pid, marker)
    if not checked_signal(pid, signal.SIGTERM, site=site, marker=marker, pid_file=pid_file,
                          record=record, log=log):
        return "refused"
    deadline = time.time() + timeout
    while time.time() < deadline and pid_alive(pid):
        time.sleep(0.1)
    if pid_alive(pid):
        checked_signal(pid, signal.SIGKILL, site=site, marker=marker, pid_file=pid_file,
                       record=record, log=log)
    return "stopped"


def get_receiver_url() -> str | None:
    """Get the receiver's URL from the triple file, or None if not running."""
    info = read_triple_file()
    if not info or not is_receiver_alive(info):
        return None
    url = info.get("url")
    return url if isinstance(url, str) else None


# ── host registry ───────────────────────────────────────────────────────────

def registry_dir() -> Path:
    env = os.environ.get("FW_SIDECAR_REGISTRY_DIR")
    if env:
        d = Path(env)
    else:
        base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
        d = Path(base) / "fw-sidecar" / "receivers"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _registry_file(agent: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in agent)
    return registry_dir() / f"{safe}.json"


def register(agent: str, url: str, pid: int) -> Path:
    entry = {
        "agent": agent,
        "url": url,
        "pid": pid,
        "project_root": str(receiver._root().resolve()),
        "project_id": read_project_id(receiver._root()),   # T-5952; None when unminted
        "token_file": str(token_path().resolve()),
    }
    path = _registry_file(agent)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(entry), encoding="utf-8")
    os.replace(tmp, path)
    return path


def unregister(agent: str, pid: int | None = None) -> None:
    """Remove our registry entry — only if it is still ours (a newer receiver
    for the same agent name must not be unregistered by a stale stop)."""
    path = _registry_file(agent)
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    if pid is None or entry.get("pid") == pid:
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def lookup(agent: str) -> dict | None:
    """The registry entry for `agent`, or None if no receiver ever registered.

    The entry carries `live` (pid running AND /health answering). A
    registered-but-dead receiver is returned with live=False rather than as
    None: the sender then spends its retry budget and records UNDELIVERABLE
    ("receiver down"), instead of silently rerouting to the hub as though the
    peer had never had a receiver. A lookup is a read; nothing is deleted.
    """
    if not agent:
        return None
    name = agent.rstrip("/").rsplit("/", 1)[-1]
    try:
        entry = json.loads(_registry_file(name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    entry["live"] = pid_alive(entry.get("pid")) and health(entry.get("url", ""))
    return entry


# ── one live receiver per agent id (T-4208) ─────────────────────────────────
#
# 055 ran two receivers for one agent id: its vendored copy, and one started
# from AEF's tree by AEF's own cron. The triple file is per project and
# overwritten by whichever started last, so no file-based check saw the other.
# The guard therefore reads the process table: any framework copy's
# http_server.py, old or new, counts, because the other copy never has to
# cooperate. Linux /proc only; elsewhere the guard sees nothing.

def _receiver_argv_agent(args: list[str]) -> str | None:
    """The agent id a receiver argv serves (`--agent X`), or None."""
    for i, a in enumerate(args[:-1]):
        if a == "--agent":
            return args[i + 1]
    return None


def receiver_processes(proc_root: Path = Path("/proc")) -> list[tuple[int, str]]:
    """(pid, agent) for every live http_server.py process on this host, from any
    framework copy. Zombies and our own process are skipped."""
    me = os.getpid()
    out: list[tuple[int, str]] = []
    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return out
    for d in entries:
        if not d.name.isdigit() or int(d.name) == me:
            continue
        try:
            raw = (d / "cmdline").read_bytes()
        except OSError:
            continue
        args = [x.decode("utf-8", "replace") for x in raw.split(b"\0") if x]
        if not any(Path(a).name == "http_server.py" for a in args):
            continue
        agent = _receiver_argv_agent(args)
        if agent:
            out.append((int(d.name), agent))
    return out


def live_receiver_pids(agent: str) -> list[int]:
    """Pids of live receivers (any framework copy) already serving `agent`."""
    return sorted(pid for pid, a in receiver_processes() if a == agent)


def process_cwd(pid: int) -> Path | None:
    """The working directory of `pid`, or None when it cannot be read (gone, or
    another user's process). T-4283: `_start_receiver` starts every receiver with
    cwd = its project root, so the cwd says which project a receiver belongs to."""
    try:
        return Path(os.readlink(f"/proc/{pid}/cwd")).resolve()
    except OSError:
        return None
