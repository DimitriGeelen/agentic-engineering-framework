"""T-3541 (arc-020): slot 3 of the five-part address -> a local project root.

Slot 3 (``project=``) of the AEF address now carries the immutable project id
minted by T-3534 (``pid-<16 hex>``, ``project_id:`` in ``.framework.yaml``)
instead of a filesystem path. D2 of the T-3287 identity model is amended
(operator ruling 2026-12-11): a session is bound to a project ID, resolved to a
local root on each host. This module is that resolution, and it is the ONLY
place a slot-3 value becomes a directory. Every consumer that needs
``<project>/`` on disk (the D7 write-claim, the D4-C reconnect loader, the
ladder's existence/liveness probes) goes through ``project_root()``.

Resolver design — a per-host index, not a per-project file:

  ``$XDG_STATE_HOME/agentic-framework/project-roots.json``
  (default ``~/.local/state/agentic-framework/project-roots.json``;
  ``FW_PROJECT_INDEX`` overrides it, which is how tests isolate it).

  * Per HOST because the question "where does project X live HERE?" has no
    answer inside any single project; the id is committed and shared by every
    clone, the root is not (T-3534: instance = id + host + root).
  * Under the user's STATE dir, not config: it is written by tools
    (``fw whoami --register``), never hand-edited, and losing it costs only a
    re-register.
  * One id may map to SEVERAL roots on one host (two checkouts of one project
    share the id by design). Resolution keeps only roots whose
    ``.framework.yaml`` still carries the id (a moved/deleted checkout drops
    out by itself), then prefers ``$PROJECT_ROOT`` when it is one of them; any
    remaining ambiguity is an error, never a guess.
  * The current project (``$PROJECT_ROOT``) always resolves its own id, even
    when it was never registered — a project never needs an index to find
    itself.

Path-form values (legacy, migration option B) are passed through
``aef_address.check_project_slot`` — accepted with an audit WARN inside the
window, refused after it — and then used as the root, as before.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

try:  # imported as lib.aef_project_root (test convention) or standalone
    from .aef_address import AddressError, check_project_slot, is_project_id
except ImportError:  # pragma: no cover - standalone import path
    from aef_address import AddressError, check_project_slot, is_project_id


def _fw_user_command(args, root) -> str:
    """Printed commands come from the one builder (T-5302)."""
    try:
        from .fw_command import user_command
    except ImportError:  # pragma: no cover - standalone import path
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from fw_command import user_command
    return user_command(args, root)

INDEX_ENV = "FW_PROJECT_INDEX"
INDEX_RELPATH = Path("agentic-framework") / "project-roots.json"
_ID_LINE = re.compile(r"^project_id:\s*['\"]?(pid-[0-9a-f]{16})['\"]?\s*(#.*)?$", re.M)


class ProjectRootError(AddressError):
    """A project id cannot be resolved to exactly one local root on this host."""


class UnknownProjectId(ProjectRootError):
    """No root on this host carries the id."""


class AmbiguousProjectId(ProjectRootError):
    """Several roots on this host carry the id and none is the current project."""


# ── reading the id ───────────────────────────────────────────────────────


def read_project_id(root: str | Path) -> str | None:
    """The ``project_id:`` in ``<root>/.framework.yaml``, or None."""
    try:
        text = (Path(root) / ".framework.yaml").read_text(encoding="utf-8")
    except OSError:
        return None
    m = _ID_LINE.search(text)
    return m.group(1) if m else None


def describe_project_id(root: str | Path) -> dict:
    """What `fw project id --json` prints (T-5952). Read-only.

    ``{"project_id": "pid-…", "root": …}``, or ``project_id: null`` with a typed
    ``error`` (no_framework_yaml | unreadable | malformed_project_id |
    no_project_id) and a ``reason``.
    """
    root = Path(root).resolve()
    out: dict = {"project_id": read_project_id(root), "root": str(root)}
    if out["project_id"]:
        return out
    cfg = root / ".framework.yaml"
    mint = _fw_user_command("whoami --register", str(root))
    try:
        raw = re.search(r"^project_id:[ \t]*(\S.*)$", cfg.read_text(encoding="utf-8"), re.M)
    except FileNotFoundError:
        error, reason = "no_framework_yaml", f"{cfg} does not exist"
    except (OSError, UnicodeDecodeError) as exc:
        error, reason = "unreadable", f"cannot read {cfg}: {exc}"
    else:
        if raw:
            error = "malformed_project_id"
            reason = f"project_id in {cfg} is not pid-<16 lowercase hex>: {raw.group(1).strip()!r}"
        else:
            error, reason = "no_project_id", f"{cfg} has no project_id; mint one with: {mint}"
    return {**out, "error": error, "reason": reason}


# ── the per-host index ───────────────────────────────────────────────────


def index_path() -> Path:
    override = os.environ.get(INDEX_ENV)
    if override:
        return Path(override)
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / INDEX_RELPATH


def load_index(path: str | Path | None = None) -> dict[str, list[str]]:
    """``{project_id: [root, ...]}``. A missing or unreadable index is empty."""
    p = Path(path) if path is not None else index_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    projects = data.get("projects") if isinstance(data, dict) else None
    if not isinstance(projects, dict):
        return {}
    out: dict[str, list[str]] = {}
    for pid, roots in projects.items():
        if is_project_id(pid) and isinstance(roots, list):
            out[pid] = [r for r in roots if isinstance(r, str) and r]
    return out


def _write_index(index: dict[str, list[str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": 1,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "projects": {k: sorted(set(v)) for k, v in sorted(index.items())},
    }
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".project-roots.")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def register(root: str | Path, path: str | Path | None = None) -> str:
    """Add ``root`` under its own project id. Returns the id. Idempotent."""
    abs_root = str(Path(root).resolve())
    pid = read_project_id(abs_root)
    if pid is None:
        raise ProjectRootError(
            f"{abs_root} has no project_id in .framework.yaml — mint one first: "
            + _fw_user_command(["whoami", "--register"], abs_root)
        )
    p = Path(path) if path is not None else index_path()
    index = load_index(p)
    roots = index.setdefault(pid, [])
    if abs_root not in roots:
        roots.append(abs_root)
        _write_index(index, p)
    return pid


def registered_roots(project_id: str, path: str | Path | None = None) -> list[str]:
    return list(load_index(path).get(project_id, []))


# ── resolution ───────────────────────────────────────────────────────────


def _current_root() -> str | None:
    r = os.environ.get("PROJECT_ROOT")
    return str(Path(r).resolve()) if r else None


def resolve_root(
    project_id: str,
    *,
    index: str | Path | None = None,
    current_root: str | None = None,
) -> str:
    """Map a project id to exactly one local root on this host, or raise."""
    if not is_project_id(project_id):
        raise ProjectRootError(f"{project_id!r} is not a project id (pid-<16 hex>)")
    here = current_root if current_root is not None else _current_root()
    candidates = registered_roots(project_id, index)
    if here and here not in candidates:
        candidates.append(here)
    live = [r for r in candidates if read_project_id(r) == project_id]
    if not live:
        raise UnknownProjectId(
            f"project id {project_id} has no local root on this host — the "
            f"host index ({index or index_path()}) does not list it and the "
            "current project is a different one. On the host that holds the "
            "checkout, register it with the framework's `whoami --register` verb "
            "run from inside that checkout."
        )
    if len(live) == 1:
        return live[0]
    if here in live:
        return here
    raise AmbiguousProjectId(
        f"project id {project_id} resolves to {len(live)} roots on this host "
        f"({', '.join(live)}) and none is the current project — set "
        "PROJECT_ROOT to the intended checkout"
    )


def project_root(value: str, *, now: datetime | None = None, **kw) -> str:
    """Slot 3 -> local root. THE dereference every consumer goes through.

    id-form -> ``resolve_root``; path-form -> window-gated (WARN inside, refused
    after, see ``aef_address.check_project_slot``) and returned as-is.
    """
    if is_project_id(value):
        return resolve_root(value, **kw)
    check_project_slot(value, now=now)
    return value


def project_present(value: str, path_exists, *, now: datetime | None = None, **kw) -> bool:
    """Existence probe on slot 3: False for an id with no root on this host.

    Ambiguity and a refused path-form still raise — neither is an absence.
    """
    try:
        root = project_root(value, now=now, **kw)
    except UnknownProjectId:
        return False
    return bool(path_exists(root))


def main(argv: list[str]) -> int:  # `python3 lib/aef_project_root.py ...`
    if len(argv) >= 2 and argv[0] == "register":
        print(register(argv[1]))
        return 0
    if len(argv) == 2 and argv[0] == "resolve":
        try:
            print(resolve_root(argv[1]))
        except ProjectRootError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        return 0
    if argv[:1] == ["id"]:  # `fw project id [--json]` (T-5952)
        rest = [a for a in argv[1:] if a != "--json"]
        if rest:
            print(f"ERROR: unknown argument {rest[0]!r} (usage: fw project id [--json])",
                  file=sys.stderr)
            return 2
        row = describe_project_id(os.environ.get("PROJECT_ROOT") or os.getcwd())
        if "--json" in argv:
            print(json.dumps(row))
        elif row["project_id"]:
            print(row["project_id"])
        if not row["project_id"]:
            print(f"ERROR: {row['error']}: {row['reason']}", file=sys.stderr)
            return 1
        return 0
    if argv[:1] == ["index-path"]:
        print(index_path())
        return 0
    print("usage: aef_project_root.py register ROOT | resolve PID | id [--json] | index-path",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
