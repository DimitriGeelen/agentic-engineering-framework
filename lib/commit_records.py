#!/usr/bin/env python3
"""lib/commit_records.py — commits read from git so that no content can change the framing (T-5892).

Every reader that decides WHO made a commit or WHAT it changed uses this module. A `git log
--format` listing puts free text (message, names, paths) in the same stream as the separators
that delimit it; here nothing is delimited by a byte that content can hold:

  ids      `git rev-list`: hexadecimal ids, one per line, nothing else.
  fields   `git cat-file --batch`: each commit object is framed by its id and byte length; its
           headers end at the first blank line and the message is everything after it.
  paths    `git diff-tree --stdin --raw -z`: a positional grammar. A record is the commit's id,
           then (status, path) pairs; whether a token is a path is decided by its position.

The ids are the reference: every id must come back exactly once, in order. Anything else (a
missing object, a count or id mismatch, a header that does not parse) raises HistoryRecordError;
no record is ever skipped. HistoryRecordError is a subprocess.SubprocessError, so callers that
already fail closed when git cannot answer fail closed on it too.

Nothing local stands in for the objects: replacement refs and grafts are not honoured (`env`) and
the commit-graph file is not read, so the bytes and the parents are the ones the id names. A
history cut short (a shallow clone) is refused by `require_complete_history`.
"""
from __future__ import annotations

import codecs
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, NamedTuple, Sequence

TIMEOUT = 120
_ID_RE = re.compile(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
#: git's own ident split: the name ends at the first `<`, the address at the first `>` after it.
_IDENT_RE = re.compile(rb"([^<]*)<([^>]*)>(.*)\Z", re.DOTALL)
_DATE_RE = re.compile(rb"\s*(\d+)\s*(.*?)\s*\Z", re.DOTALL)
_ZONE_RE = re.compile(rb"([+-])(\d\d)(\d\d)\Z")
_STATUS_RE = re.compile(rb":[0-7]{6} [0-7]{6} [0-9a-f]+ [0-9a-f]+ [A-Z]\d*\Z")
_SPACE = " \t\r\n"          # what git's isspace() accepts
#: `encoding` headers whose text can be decoded without guessing: supersets of ASCII, so an ASCII
#: task id reads the same in the bytes and in the text. Any other encoding refuses.
_ENCODINGS = re.compile(r"ascii|utf-8|iso8859-\d+|cp(?:125\d|437|85\d|866|874|932|936|949|950)|koi8-[rut]"
                        r"|gbk|gb2312|gb18030|big5|euc_(?:jp|kr|jis_2004|jisx0213)|shift_jis|mac-\w+")


class HistoryRecordError(subprocess.SubprocessError):
    """git's answer could not be read as the exact records asked for."""


class Commit(NamedTuple):
    sha: str
    author: str
    author_email: str
    committer: str
    committer_email: str
    committer_date: str | None   # strict ISO 8601; None when the header carries no readable date
    subject: str              # git's %s: the first paragraph, its lines joined by a space
    message: str              # the whole message, CR and CRLF read as newlines
    parents: tuple[str, ...] = ()


def env() -> dict[str, str]:
    """The environment of every verification read. The graft file is a path that cannot exist, so
    git reads none and prints no advice about it."""
    return {**os.environ, "GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": f"{os.devnull}/none"}


def _git(root: str | Path, args: list[str], data: bytes | None = None, timeout: int = TIMEOUT) -> bytes:
    cp = subprocess.run(["git", "-c", "core.commitGraph=false", *args], cwd=str(root), input=data,
                        capture_output=True, timeout=timeout, env=env())
    if cp.returncode:
        raise subprocess.CalledProcessError(cp.returncode, ["git", *args[:3]], cp.stdout, cp.stderr)
    return cp.stdout


def no_repository(root: str | Path) -> bool:
    """True only when `root` is in no git repository at all: git says so AND no `.git` exists there or
    above. A repository git cannot open is not "no repository"."""
    cp = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=str(root), capture_output=True,
                        timeout=TIMEOUT, env=env())
    if cp.returncode == 0 or os.environ.get("GIT_DIR"):
        return False
    here = Path(root).resolve()
    return not any(os.path.lexists(d / ".git") for d in (here, *here.parents))


def require_complete_history(root: str | Path, walked: Iterable[Commit] | None = None) -> None:
    """Raises HistoryRecordError when the repository does not hold its whole history. `walked` is a walk
    that should reach every root: each parent of a commit in it must be in it too."""
    if _git(root, ["rev-parse", "--is-shallow-repository"]).strip() != b"false":
        raise HistoryRecordError("the repository is shallow: its history is incomplete "
                                 "(git fetch --unshallow)")
    if walked is not None:
        walked = list(walked)
        have = {c.sha for c in walked}
        for c in walked:
            if not have.issuperset(c.parents):
                raise HistoryRecordError(f"the history is incomplete: a parent of commit {c.sha[:9]} "
                                         f"was not listed")


def parse_ids(out: bytes) -> list[list[str]]:
    """`rev-list` output as [[id, parent...]]; every word must be an object id."""
    if out and not out.endswith(b"\n"):
        raise HistoryRecordError("git rev-list output is truncated")
    rows = []
    for line in out.split(b"\n")[:-1]:
        words = line.split(b" ")
        if not all(_ID_RE.match(w) for w in words):
            raise HistoryRecordError("git rev-list printed something that is not a commit id")
        rows.append([w.decode() for w in words])
    return rows


def ids(root: str | Path, *rev_args: str, timeout: int = TIMEOUT) -> list[str]:
    """The commit ids `git rev-list <rev_args>` lists, in its order."""
    return [r[0] for r in parse_ids(_git(root, ["rev-list", *rev_args], timeout=timeout))]


def ids_with_parents(root: str | Path, *rev_args: str) -> list[tuple[str, list[str]]]:
    """[(id, parent ids)]. Not for path-limited walks: git rewrites the parents of those."""
    return [(r[0], r[1:]) for r in parse_ids(_git(root, ["rev-list", "--parents", *rev_args]))]


def _ident(sha: str, what: str, raw: bytes, enc: str) -> tuple[str, str, bytes]:
    m = _IDENT_RE.match(raw)
    if not m:
        raise HistoryRecordError(f"commit {sha[:9]} has an unreadable {what} header")
    return (m.group(1).decode(enc, "replace").strip(_SPACE),
            m.group(2).decode(enc, "replace").strip(_SPACE), m.group(3))


def _date(raw: bytes) -> str | None:
    """The instant, in the zone the header names when that is a real one, else in UTC. None, never a
    string that sorts as old, when there is no instant to read."""
    m = _DATE_RE.match(raw)
    if not m:
        return None
    try:
        when = datetime.fromtimestamp(int(m.group(1)), timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None
    zone = _ZONE_RE.match(m.group(2))
    try:
        off = timedelta(hours=int(zone.group(2)), minutes=int(zone.group(3))) if zone else timedelta()
        return when.astimezone(timezone(-off if zone and zone.group(1) == b"-" else off)).isoformat()
    except (ValueError, OverflowError):
        return when.isoformat()


def _subject(message: str) -> str:
    lines: list[str] = []
    for ln in message.split("\n"):
        ln = ln.rstrip(_SPACE)
        if ln:
            lines.append(ln)
        elif lines:
            break
    return " ".join(lines)


def parse_commit(sha: str, raw: bytes) -> Commit:
    """One commit object. Its headers stop at the first blank line, which no header can contain (a
    continuation line starts with a space), so the message cannot reach into them."""
    head, _, body = raw.partition(b"\n\n")
    got: dict[bytes, bytes] = {}
    parents: list[str] = []
    for line in head.rstrip(b"\n").split(b"\n"):
        if line.startswith(b" "):
            continue
        key, _, value = line.partition(b" ")
        if key == b"parent":
            if not _ID_RE.match(value):
                raise HistoryRecordError(f"commit {sha[:9]} has an unreadable parent header")
            parents.append(value.decode())
        if key in (b"tree", b"author", b"committer", b"encoding"):
            if key in got:
                raise HistoryRecordError(f"commit {sha[:9]} has more than one {key.decode()} header")
            got[key] = value
    if not {b"tree", b"author", b"committer"} <= set(got):
        raise HistoryRecordError(f"commit {sha[:9]} lacks a tree, author or committer header")
    enc = "utf-8"
    if b"encoding" in got:
        try:
            enc = codecs.lookup(got[b"encoding"].decode("ascii").strip()).name
        except (LookupError, ValueError):
            enc = ""
        if not _ENCODINGS.fullmatch(enc):
            raise HistoryRecordError(f"commit {sha[:9]} declares a text encoding that cannot be read")
    an, ae, _ = _ident(sha, "author", got[b"author"], enc)
    cn, ce, when = _ident(sha, "committer", got[b"committer"], enc)
    text = body.decode(enc, "replace")
    return Commit(sha, an, ae, cn, ce, _date(when), _subject(text),
                  text.replace("\r\n", "\n").replace("\r", "\n"), tuple(parents))


def parse_batch(shas: list[str], out: bytes) -> list[Commit]:
    """`cat-file --batch` output for `shas`, framed by id and length."""
    got, i = [], 0
    for sha in shas:
        nl = out.find(b"\n", i)
        head = out[i:nl].split(b" ") if nl >= 0 else []
        if len(head) != 3 or head[0] != sha.encode() or head[1] != b"commit" or not head[2].isdigit():
            raise HistoryRecordError(f"commit {sha[:9]} could not be read")
        end = nl + 1 + int(head[2])
        if out[end:end + 1] != b"\n":
            raise HistoryRecordError(f"commit {sha[:9]} was cut short")
        got.append(parse_commit(sha, out[nl + 1:end]))
        i = end + 1
    if i != len(out):
        raise HistoryRecordError("git cat-file returned more records than were asked for")
    return got


def _stdin(shas: Iterable[str]) -> bytes:
    return "".join(f"{s}\n" for s in shas).encode()


def read(root: str | Path, shas: list[str], timeout: int = TIMEOUT) -> list[Commit]:
    """The commits `shas`, in that order."""
    return parse_batch(shas, _git(root, ["cat-file", "--batch"], _stdin(shas), timeout)) if shas else []


def commits(root: str | Path, *rev_args: str, timeout: int = TIMEOUT) -> list[Commit]:
    """The commits `git rev-list <rev_args>` lists, in its order."""
    return read(root, ids(root, *rev_args, timeout=timeout), timeout)


def parse_paths(shas: list[str], out: bytes) -> list[list[str]]:
    """`diff-tree --stdin --always --raw -z` output for `shas`: the changed paths of each."""
    tok = out.split(b"\0")
    if tok.pop() != b"":
        raise HistoryRecordError("git diff-tree output is truncated")
    got: list[list[str]] = []
    i, n = 0, len(tok)
    for sha in shas:
        if i >= n or tok[i] != sha.encode():
            raise HistoryRecordError(f"the paths of commit {sha[:9]} could not be read")
        i += 1
        found: list[str] = []
        while i < n and tok[i].startswith(b":"):
            if not _STATUS_RE.match(tok[i]) or i + 1 >= n or not tok[i + 1]:
                raise HistoryRecordError(f"a changed path of commit {sha[:9]} could not be read")
            found.append(os.fsdecode(tok[i + 1]))
            i += 2
        got.append(found)
    if i != n:
        raise HistoryRecordError("git diff-tree returned more records than were asked for")
    return got


def paths(root: str | Path, listed: Sequence[str | Commit], *pathspec: str, diff_filter: str = "",
          timeout: int = TIMEOUT) -> list[list[str]]:
    """The paths each commit changed against its first parent, exactly as git stores them: for a merge,
    everything it brought in or changed itself; for a rename, the old path and the new one."""
    if not listed:
        return []
    read_now = iter(read(root, [c for c in listed if isinstance(c, str)], timeout))
    listed = [next(read_now) if isinstance(c, str) else c for c in listed]
    args = ["diff-tree", "--stdin", "--root", "--always", "-r", "-z", "--raw", "--no-renames",
            "--no-ext-diff", "--no-textconv", "--ignore-submodules=none"]
    if diff_filter:
        args.append(f"--diff-filter={diff_filter}")
    if pathspec:
        args += ["--", *pathspec]
    # "<id> <parent>" makes git compare with that parent, whatever the commit's others are
    asked = _stdin(" ".join((c.sha, *c.parents[:1])) for c in listed)
    return parse_paths([c.sha for c in listed], _git(root, args, asked, timeout))
