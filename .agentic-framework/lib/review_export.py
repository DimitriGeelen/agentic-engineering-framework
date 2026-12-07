#!/usr/bin/env python3
"""T-5585: write the reviewed commit into a harness seat's export, exactly, and prove it.

A harness review seat (codex, opencode, antigravity, vibe) reads a disposable copy of the reviewed
revision, never the live working tree (T-3582). That copy must hold exactly the commit's files: the
seat votes on what it reads, and the verdict is recorded against the commit.

`git archive`, which built the copy before, applies the reviewed tree's own `.gitattributes`
(`export-ignore`, `export-subst`), so a commit could decide what its own reviewers were shown. This
module does not use any attribute-aware path: it lists the tree with `git ls-tree` and writes every
blob's raw bytes from `git cat-file --batch` (no filters, no eol conversion, no substitution).

`verify` then compares the export with the commit independently of how it was written: the set of
paths, each file's git blob id (hashed from the bytes on disk), the executable bit and every symlink
target. Anything else on disk is an extra. `.context/` is left out, as before (it is operator memory,
not reviewed code).

Fail closed: any git error, unknown entry type, unsafe path or non-empty destination raises
ExportError; the CLI exits 2 for that and 1 for a mismatch, and run.sh stops the seat on either.

CLI:
    review_export.py export <project_dir> <revision> <dest>
    review_export.py verify <project_dir> <revision> <dest>
"""
from __future__ import annotations

import hashlib
import os
import stat
import subprocess
import sys
from pathlib import Path

EXCLUDED_TOP = ".context"

#: git environment that could point the commands at another repository or index.
_GIT_ENV_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_NAMESPACE",
                 "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CEILING_DIRECTORIES")


class ExportError(Exception):
    """The export could not be built or checked. Never treat as success."""


def _git(project_dir, *args: str, data: bytes | None = None) -> bytes:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_ENV_DROP}
    try:
        r = subprocess.run(["git", "-C", str(project_dir), *args], input=data,
                           capture_output=True, env=env, check=False)
    except OSError as exc:
        raise ExportError(f"cannot run git: {exc}") from exc
    if r.returncode != 0:
        msg = r.stderr.decode(errors="replace").strip().splitlines()
        raise ExportError(f"git {args[0]} failed: {msg[-1] if msg else r.returncode}")
    return r.stdout


def _safe_relpath(path: str) -> bool:
    if not path or path.startswith("/") or "\0" in path:
        return False
    return all(part not in ("", ".", "..") for part in path.split("/"))


def _excluded(path: str) -> bool:
    return path == EXCLUDED_TOP or path.startswith(EXCLUDED_TOP + "/")


def _entries(project_dir, revision: str) -> tuple[str, list[tuple[str, str, str]]]:
    """(object format, [(mode, oid, path)]) for the revision's tree, `.context/` left out."""
    if not revision or revision.startswith("-"):
        raise ExportError(f"refusing revision {revision!r}")
    tree = _git(project_dir, "rev-parse", "--verify", "--quiet", f"{revision}^{{tree}}").decode().strip()
    if not tree:
        raise ExportError(f"revision {revision!r} does not name a tree")
    fmt = _git(project_dir, "rev-parse", "--show-object-format").decode().strip() or "sha1"
    if fmt not in ("sha1", "sha256"):
        raise ExportError(f"unknown object format {fmt!r}")
    out = []
    for rec in _git(project_dir, "ls-tree", "-r", "-z", "--full-tree", tree).split(b"\0"):
        if not rec:
            continue
        meta, _, raw_path = rec.partition(b"\t")
        try:
            mode, typ, oid = meta.decode().split(" ")
        except ValueError as exc:
            raise ExportError(f"unreadable ls-tree record {rec[:80]!r}") from exc
        path = os.fsdecode(raw_path)
        if _excluded(path):
            continue
        if not _safe_relpath(path):
            raise ExportError(f"unsafe path in tree: {path!r}")
        if (typ, mode) not in (("blob", "100644"), ("blob", "100755"), ("blob", "100664"),
                               ("blob", "120000"), ("commit", "160000")):
            raise ExportError(f"unsupported tree entry {mode} {typ}: {path}")
        out.append((mode, oid, path))
    return fmt, out


def _read_blobs(project_dir, oids: list[str]) -> dict[str, bytes]:
    if not oids:
        return {}
    uniq = list(dict.fromkeys(oids))
    raw = _git(project_dir, "cat-file", "--batch", data=("\n".join(uniq) + "\n").encode())
    blobs, pos = {}, 0
    for oid in uniq:
        nl = raw.index(b"\n", pos)
        header = raw[pos:nl].decode().split(" ")
        if len(header) != 3 or header[0] != oid or header[1] != "blob":
            raise ExportError(f"git cat-file returned {raw[pos:nl][:80]!r} for {oid}")
        size = int(header[2])
        blobs[oid] = raw[nl + 1:nl + 1 + size]
        pos = nl + 1 + size + 1
    return blobs


def _blob_id(fmt: str, data: bytes) -> str:
    h = hashlib.sha256() if fmt == "sha256" else hashlib.sha1()
    h.update(b"blob %d\0" % len(data))
    h.update(data)
    return h.hexdigest()


def export(project_dir, revision: str, dest) -> int:
    """Write the revision's files (minus `.context/`) into `dest`, raw. Returns the entry count."""
    dest = Path(dest)
    if dest.exists() and (not dest.is_dir() or dest.is_symlink() or any(dest.iterdir())):
        raise ExportError(f"export destination is not an empty directory: {dest}")
    _fmt, entries = _entries(project_dir, revision)
    blobs = _read_blobs(project_dir, [oid for mode, oid, _ in entries if mode != "160000"])
    dest.mkdir(parents=True, exist_ok=True)
    root = os.path.realpath(dest)
    for mode, oid, path in entries:
        target = os.path.join(root, path)
        parent = os.path.dirname(target)
        os.makedirs(parent, exist_ok=True)
        if os.path.realpath(parent) != parent or not (parent + "/").startswith(root + "/"):
            raise ExportError(f"path escapes the export through a link: {path}")
        if mode == "160000":
            os.mkdir(target)              # a submodule: an empty directory, as git archive wrote
        elif mode == "120000":
            os.symlink(os.fsdecode(blobs[oid]), target)
        else:
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o755 if mode == "100755" else 0o644)
            with os.fdopen(fd, "wb") as fh:
                fh.write(blobs[oid])
            os.chmod(target, 0o755 if mode == "100755" else 0o644)
    return len(entries)


def verify(project_dir, revision: str, dest) -> list[str]:
    """Differences between `dest` and the revision; [] when it holds exactly the commit's files."""
    dest = Path(dest)
    if not dest.is_dir() or dest.is_symlink():
        raise ExportError(f"export is not a directory: {dest}")
    fmt, entries = _entries(project_dir, revision)
    links = _read_blobs(project_dir, [oid for mode, oid, _ in entries if mode == "120000"])
    want = {path: (mode, oid) for mode, oid, path in entries}
    problems: list[str] = []
    seen: set[str] = set()
    root = str(dest)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in sorted(dirnames + filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            st = os.lstat(full)
            exp = want.get(rel)
            if stat.S_ISDIR(st.st_mode):
                if exp is None:
                    continue                      # an ordinary parent directory; contents checked
                seen.add(rel)
                if exp[0] != "160000":
                    problems.append(f"type differs: {rel}")
                elif os.listdir(full):
                    problems.append(f"extra: {rel}/ (submodule directory not empty)")
                continue
            if exp is None:
                problems.append(f"extra: {rel}")
                continue
            seen.add(rel)
            mode, oid = exp
            if stat.S_ISLNK(st.st_mode):
                if mode != "120000":
                    problems.append(f"type differs: {rel}")
                elif os.readlink(full) != os.fsdecode(links[oid]):
                    problems.append(f"link target differs: {rel}")
            elif stat.S_ISREG(st.st_mode):
                if mode in ("120000", "160000"):
                    problems.append(f"type differs: {rel}")
                    continue
                with open(full, "rb") as fh:
                    if _blob_id(fmt, fh.read()) != oid:
                        problems.append(f"content differs: {rel}")
                if bool(st.st_mode & stat.S_IXUSR) != (mode == "100755"):
                    problems.append(f"mode differs: {rel}")
            else:
                problems.append(f"unexpected file type: {rel}")
        dirnames[:] = [d for d in dirnames if not os.path.islink(os.path.join(dirpath, d))]
    for path in sorted(set(want) - seen):
        problems.append(f"missing: {path}")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 4 or argv[0] not in ("export", "verify"):
        print((__doc__ or "").split("CLI:")[-1], file=sys.stderr)
        return 2
    verb, project_dir, revision, dest = argv
    try:
        if verb == "export":
            n = export(project_dir, revision, dest)
            print(f"review export: {n} entries of {revision} written (T-5585)", file=sys.stderr)
            return 0
        problems = verify(project_dir, revision, dest)
    except ExportError as exc:
        print(f"review export {verb} refused (T-5585): {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # fail closed on anything unforeseen
        print(f"review export {verb} refused (T-5585): {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if problems:
        print(f"review export differs from {revision} (T-5585): {len(problems)} difference(s)",
              file=sys.stderr)
        for p in problems[:20]:
            print(f"  export {p}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
