#!/usr/bin/env python3
"""T-5922: the one definition of a designer map's current version.

A map is a directory with meta.json and v<N>.bpmn files. Its current version is meta.json
`latest`, and `latest` is the newest v<N>.bpmn on disk unless meta.json records why not:

    "latest_held": {"newest": 5, "reason": "why v5 is not current"}

A hold names the version it is about, so it never excuses a later one.

Everything that writes a version (web /api/save, lib/designer_scope.py mark) takes its number
from next_version() and records it with record_version(); /api/delete uses remove_version(). Origin: `mark` appended to `versions`
and left `latest` alone, so nine maps served the version before (T-5415, 5021abea3), and the
next /api/save, numbering from `latest`, would have overwritten their newest file.

    python3 lib/designer_store.py check <projects_dir>              exit 1 and list the maps that disagree
    python3 lib/designer_store.py sync  <projects_dir> [<name>...]  set `latest` to the newest version
    python3 lib/designer_store.py hold  <projects_dir> <name> <v> --reason TEXT
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path


def read_meta(map_dir: Path) -> dict:
    """meta.json as a dict. Raises OSError/ValueError: an unreadable map is never an empty one."""
    meta = json.loads((Path(map_dir) / "meta.json").read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
        raise ValueError(f"{map_dir}/meta.json is not an object")
    return meta


def write_meta(map_dir: Path, meta: dict) -> None:
    """Atomic replace (L-493): temp file in the same directory, then rename."""
    path = Path(map_dir) / "meta.json"
    tmp = path.with_name("meta.json.tmp")
    tmp.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    tmp.replace(path)


def newest_file(map_dir: Path) -> int | None:
    """N of the highest v<N>.bpmn on disk, or None."""
    return max((int(m[1]) for p in Path(map_dir).glob("v*.bpmn")
                if (m := re.fullmatch(r"v(\d+)\.bpmn", p.name))), default=None)


def next_version(map_dir: Path, meta: dict) -> int:
    """The number for a new version: above `latest`, every ledger entry and every file, so a
    save can never overwrite a version, whatever state meta.json is in."""
    ledger = [int(e["v"]) for e in meta.get("versions") or []]
    return max([int(meta.get("latest") or 0), newest_file(map_dir) or 0, *ledger]) + 1


def record_version(meta: dict, v: int, note: str = "") -> None:
    """Enter v in the ledger and make it current. The caller has written v<N>.bpmn and then
    calls write_meta()."""
    ts = int(time.time())
    meta.setdefault("versions", []).append({"v": v, "note": note, "ts": ts})
    meta["latest"] = v
    meta["updated"] = ts
    meta.pop("latest_held", None)


def remove_version(map_dir: Path, meta: dict, v: int) -> None:
    """Drop v from the ledger after its file is deleted. A hold survives unless v was the
    version it names or the one it keeps current; otherwise the highest entry is current."""
    meta["versions"] = [e for e in meta.get("versions") or [] if e.get("v") != v]
    if meta.get("latest") != v and held_reason(meta, newest_file(map_dir)):
        return
    meta["latest"] = max((e["v"] for e in meta["versions"]), default=0)
    meta.pop("latest_held", None)


def held_reason(meta: dict, newest: int | None) -> str:
    """The recorded reason `latest` is behind `newest`; "" when none is recorded for it."""
    held = meta.get("latest_held")
    if not isinstance(held, dict) or held.get("newest") != newest:
        return ""
    return str(held.get("reason") or "").strip()


def sync_latest(map_dir: Path) -> tuple[int, int] | None:
    """Set `latest` to the newest version. (old, new) when changed; None when it already
    agrees, is held for a recorded reason, or the map has no version file."""
    meta, newest = read_meta(map_dir), newest_file(map_dir)
    old = int(meta.get("latest") or 0)
    if newest is None or old == newest or held_reason(meta, newest):
        return None
    entry = next((e for e in meta.get("versions") or [] if e.get("v") == newest), None)
    if entry is None:
        raise ValueError(f"{map_dir}: v{newest}.bpmn has no entry in meta.json versions; "
                         "nothing records what it is, so it is not made current")
    meta["latest"] = newest
    meta["updated"] = entry.get("ts", meta.get("updated"))
    meta.pop("latest_held", None)
    write_meta(map_dir, meta)
    return old, newest


def hold(map_dir: Path, v: int, reason: str) -> None:
    """Make v current although a newer version exists, and record why."""
    if not reason.strip():
        raise ValueError("a hold needs a reason")
    newest = newest_file(map_dir)
    if not (Path(map_dir) / f"v{v}.bpmn").is_file():
        raise ValueError(f"{map_dir}: no v{v}.bpmn")
    if v == newest:
        raise ValueError(f"{map_dir}: v{v} is the newest version, there is nothing to hold back")
    meta = read_meta(map_dir)
    meta["latest"] = v
    meta["latest_held"] = {"newest": newest, "reason": reason.strip()}
    write_meta(map_dir, meta)


def disagreements(projects_dir: Path) -> list[str]:
    """One line per map whose `latest` is not its newest version and has no recorded reason."""
    out = []
    for d in sorted(p for p in Path(projects_dir).iterdir() if p.is_dir()):
        newest = newest_file(d)
        try:
            meta = read_meta(d)
        except (OSError, ValueError) as e:
            out.append(f"{d.name}: meta.json unreadable ({e})")
            continue
        if (meta.get("latest") or None) != newest and not held_reason(meta, newest):
            out.append(f"{d.name}: latest {meta.get('latest')}, newest version on disk {newest}")
    return out


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] not in ("check", "sync", "hold"):
        sys.stderr.write(__doc__ or "")
        return 2
    verb, projects, rest = argv[1], Path(argv[2]), argv[3:]
    try:
        if verb == "check":
            bad = disagreements(projects)
            print("\n".join(bad) if bad else "every map's latest is its newest version or is held for a recorded reason")
            return 1 if bad else 0
        if verb == "hold":
            if len(rest) != 4 or rest[2] != "--reason":
                sys.stderr.write(__doc__ or "")
                return 2
            hold(projects / rest[0], int(rest[1]), rest[3])
            print(f"{rest[0]}: latest held at {rest[1]}")
            return 0
        names = rest or sorted(p.name for p in projects.iterdir() if p.is_dir())
        for name in names:
            changed = sync_latest(projects / name)
            if changed:
                print(f"{name}: latest {changed[0]} -> {changed[1]}")
        return 0
    except (OSError, ValueError) as e:
        print(f"designer_store: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
