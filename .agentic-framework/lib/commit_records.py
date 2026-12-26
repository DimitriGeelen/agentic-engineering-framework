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

Nothing local stands in for the objects: replacement refs and grafts are not honoured and the
commit-graph file is not read, so the bytes and the parents are the ones the id names; and nothing
inherited chooses the repository, the caller's directory does (`env`). A history cut short (a
shallow clone, a ref whose object is gone) is refused by `require_complete_history`; a reader of
all refs uses `whole_history`, which asks for it. `ids`, `ids_with_parents`, `read` and `commits` do
NOT ask: whoever walks history with them asks first, before anything is filtered out. Those callers
are pinned, and each one tested, by tests/unit/test_t5892_round4_completeness.py.

A commit keeps its text as bytes. Which task it names is decided on those (lib/task_commits.py), so
whoever asks that refuses first when a listed commit declares an encoding in which a task id need not
show in the bytes (`require_matchable`). The text properties decode strictly and raise. `read` and
`commits` decode everything at once, so they refuse a commit that is not text; a walk of all refs does
not (`decode=False`), so bytes that are not text stop only the readers that interpret them.
"""
from __future__ import annotations

import codecs
import os
import re
import signal
import stat
import subprocess
import tempfile
import threading
import time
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
_SPACE = b" \t\r\n"         # what git's isspace() accepts
#: `encoding` headers (as Python names the codec) in which the characters of a task id are their ASCII
#: bytes and nothing else, so an id shows in the text exactly when it shows in the bytes. Left out on
#: purpose: UTF-16/32, UTF-7 and EBCDIC; the ISO-2022 family and HZ, whose escapes can stand inside an
#: id; and the Arabic Mac sets, which have a second hyphen. Any other is refused too.
_ENCODINGS = re.compile(r"ascii|utf-8(?:-sig)?|iso8859-\d+|koi8-[rut]|gbk|gb2312|gb18030|big5(?:hkscs)?|johab"
                        r"|cp(?:125[0-8]|437|720|737|775|85\d|86[0-35-6]|869|874|932|936|949|950|1006|1125)"
                        r"|euc_(?:jp|kr|jis_2004|jisx0213)|shift_jis(?:_2004|x0213)?|hp-roman8|kz1048|ptcp154"
                        r"|tis-620|mac-(?!arabic|farsi)\w+")


#: The most that is read of one answer of git's, and the most file content that is compared at a time, in bytes
#: (T-5904 round 10). What is larger is not read in part: it is refused, `TooMuch`.
MOST_OUTPUT = 256 << 20
MOST_CONTENT = 64 << 20


class HistoryRecordError(subprocess.SubprocessError):
    """git's answer could not be read as the exact records asked for."""


class TooMuch(HistoryRecordError):
    """git's answer, or what it is asked to compare, is over the limit. The message holds no path."""


class Commit(NamedTuple):
    """One commit. The text properties raise HistoryRecordError when their bytes are not text in the
    encoding the commit declares (UTF-8 when it declares none)."""
    sha: str
    author_ident: tuple[bytes, bytes]       # name, address
    committer_ident: tuple[bytes, bytes]
    committer_date: str | None   # strict ISO 8601; None when the header carries no readable date
    body: bytes                  # the whole message as stored
    encoding: str                # a codec name; '' when the declared one is not in _ENCODINGS
    parents: tuple[str, ...] = ()
    declared: str = ""           # the `encoding` header as written, printable; '' when there is none

    @property
    def author(self) -> str:
        return _text(self.sha, "author", self.author_ident[0], self.encoding)

    @property
    def author_email(self) -> str:
        return _text(self.sha, "author", self.author_ident[1], self.encoding)

    @property
    def committer(self) -> str:
        return _text(self.sha, "committer", self.committer_ident[0], self.encoding)

    @property
    def committer_email(self) -> str:
        return _text(self.sha, "committer", self.committer_ident[1], self.encoding)

    @property
    def message(self) -> str:
        """The whole message, CR and CRLF read as newlines."""
        return _newlines(_text(self.sha, "message", self.body, self.encoding))

    @property
    def marked_message(self) -> str:
        """`message`, with U+FFFD where the bytes are not text. To search in; what is found is only
        usable when it holds no such mark."""
        return _newlines(self.body.decode(_codec(self.sha, self.encoding), "replace"))

    @property
    def subject_bytes(self) -> bytes:
        """git's %s: the first paragraph, its lines joined by a space."""
        return _subject(self.body)

    @property
    def subject(self) -> str:
        return _text(self.sha, "subject", self.subject_bytes, self.encoding)

    @property
    def shown_subject(self) -> str:
        """The subject to print: bytes that are not text come out escaped."""
        return self.subject_bytes.decode(self.encoding or "ascii", "backslashreplace")


def unmatchable(listed: Iterable[Commit]) -> list[Commit]:
    """Those of `listed` whose declared encoding does not keep a task id as its ASCII bytes, or cannot be
    shown to: which task they name cannot be read from the bytes."""
    return [c for c in listed if not c.encoding]


def require_matchable(listed: Iterable[Commit]) -> None:
    """Raises HistoryRecordError when it cannot be told which tasks one of `listed` names. Asked before
    commits are selected by task: the one left out could be anybody's work."""
    if odd := unmatchable(listed):
        raise HistoryRecordError(f"commit {odd[0].sha[:9]} declares the text encoding {odd[0].declared!r}, in which "
                                 f"a task id need not show in the stored bytes, so which task it names cannot be "
                                 f"told" + (f" (and {len(odd) - 1} more)" if len(odd) > 1 else ""))


#: Inherited variables that point git at another repository, or change which commits, refs or paths a
#: read names. No reader here needs them. One that must read a receiving hook's quarantined objects
#: adds the two object variables itself: {**env(), "GIT_OBJECT_DIRECTORY": ...}.
_REDIRECTS = frozenset(("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_OBJECT_DIRECTORY",
                        "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_INDEX_FILE", "GIT_NAMESPACE", "GIT_SHALLOW_FILE",
                        "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS",
                        "GIT_ICASE_PATHSPECS", "GIT_DIFF_OPTS"))


_INT_MAX = 2**31 - 1        # the most configuration entries git takes from the environment
#: Settings every read has, whatever is configured. The second one is of macOS: with it git rewrites the paths it is
#: given, so that one stored decomposed is listed and then matches nothing (T-5904 round 11).
_FORCED = ("core.commitGraph", "core.precomposeUnicode")


def env() -> dict[str, str]:
    """The environment of every verification read: the repository is the one of the directory git runs
    in, and every reader has the same settings. The graft file is a path that cannot exist, so git
    reads none and prints no advice about it. Configuration already in the environment stays; raises
    HistoryRecordError when its count is not one git accepts."""
    e = {k: v for k, v in os.environ.items() if k not in _REDIRECTS and not k.startswith("GIT_TRACE")}
    e |= {"GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": f"{os.devnull}/none", "GIT_REF_PARANOIA": "1",
          "GIT_NO_LAZY_FETCH": "1"}         # a git that knows it says what a partial clone lacks, and fetches nothing
    count = e.get("GIT_CONFIG_COUNT") or "0"
    if not (count.isascii() and count.isdigit() and len(count) <= 10
            and int(count) + len(_FORCED) <= _INT_MAX):
        raise HistoryRecordError(f"GIT_CONFIG_COUNT is not a number of entries git can read: {count[:20]!r}")
    for i, key in enumerate(_FORCED, int(count)):
        e |= {f"GIT_CONFIG_KEY_{i}": key, f"GIT_CONFIG_VALUE_{i}": "false", "GIT_CONFIG_COUNT": str(i + 1)}
    if e.get("GIT_CONFIG_PARAMETERS"):          # `git -c`, which git reads after the list above
        e["GIT_CONFIG_PARAMETERS"] += "".join(f" '{key}=false'" for key in _FORCED)
    return e


#: The most a whole command may take, well below what the system accepts, and one argument of it.
_COMMAND, _ARGUMENT = 500_000, 131_000


def bounded(args: Sequence[str]) -> Sequence[str]:
    """`args`, the arguments of one git call. Raises HistoryRecordError when they are too long for a command."""
    sizes = [len(os.fsencode(a)) + 9 for a in args]     # its end, and its place in the list
    if sum(sizes) > _COMMAND or max(sizes, default=0) > _ARGUMENT:
        raise HistoryRecordError(f"a git {args[0]} command of {sum(sizes)} bytes is too long to run")
    return args


#: How long the rest of an answer may take once git has ended. No more than a pipe holds is left to read then.
_REST = 30


def _end_group(group: int) -> None:
    """Ends what is left of process group `group`. Only for one whose leader is not reaped yet: until then the id is
    no other group's."""
    try:
        os.killpg(group, signal.SIGKILL)
    except OSError:                             # nothing is left of it
        pass


class _End:
    """The end of a pipe that a command writes its answer to, for the `stdout` of `_run`, and who reads the other one."""

    def __init__(self, fd: int):
        self.fd, self.reader = fd, None
        self.late = False                       # whether it ever was `held`

    def fileno(self) -> int:
        return self.fd

    def close(self) -> None:
        if self.fd >= 0:
            fd, self.fd = self.fd, -1
            os.close(fd)

    def held(self) -> bool:
        """Whether something else still has this end open `_REST` seconds after it is closed here."""
        self.close()
        self.reader.join(_REST)
        now = self.reader.is_alive()
        self.late |= now
        return now


class _Process(subprocess.Popen):
    """One that, when it has ended and `end` is still held, has its group ended, before it is reaped."""
    end: _End | None = None

    def _ended(self, timeout: float | None) -> bool:
        """Waits until it has ended and does not reap it. False when that cannot be told here."""
        if not hasattr(os, "waitid"):
            return False
        until = None if timeout is None else time.monotonic() + timeout
        pause = 0.0005
        try:
            while not os.waitid(os.P_PID, self.pid, os.WEXITED | os.WNOWAIT | (0 if until is None else os.WNOHANG)):
                left = until - time.monotonic()
                if left <= 0:
                    raise subprocess.TimeoutExpired(self.args, timeout)
                time.sleep(pause := min(pause * 2, left, 0.05))
        except ChildProcessError:               # reaped by something else
            return False
        return True

    def wait(self, timeout: float | None = None) -> int:
        if self.end is not None and self.returncode is None and self._ended(timeout):
            end, self.end = self.end, None
            held = True
            try:
                held = end.held()
            finally:                            # also when waiting for that was interrupted
                if held:
                    _end_group(self.pid)
        return super().wait(timeout)


def _run(cmd: list[str], input: bytes | None = None, timeout: float | None = None,
         **how) -> subprocess.CompletedProcess:
    """`subprocess.run`, with the command in a session, and so a process group, of its own: when it does not end in
    time, or waiting for it fails, what it started ends with it. The same when its `stdout` is an `_End` that is
    still held once the command has ended. A group is only ever ended before the command is reaped: after that its id
    can be another's. The group is `group` of what is returned."""
    if input is not None:
        how["stdin"] = subprocess.PIPE
    with _Process(cmd, start_new_session=True, **how) as process:
        if isinstance(how.get("stdout"), _End):
            process.end = how["stdout"]
        try:
            out, err = process.communicate(input, timeout=timeout)
        except BaseException:
            process.end = None
            if process.returncode is None:
                _end_group(process.pid)
            raise
    cp = subprocess.CompletedProcess(cmd, process.returncode, out, err)
    cp.group = process.pid
    return cp


def _captured(cmd: list[str], **how) -> subprocess.CompletedProcess:
    """`_run` with all that the command says kept, for a short answer. What still holds that open after the command has
    ended is waited for no longer than `timeout`, and then there is no answer: TimeoutExpired."""
    return _run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **how)


def answer(root: str | Path, args: Sequence[str], data: bytes | None = None, timeout: int = TIMEOUT,
           most: int | None = None, objects: str = "") -> subprocess.CompletedProcess:
    """What git said and how it ended; with `objects`, that is the object directory it uses. No more than `most`
    bytes of its stdout and one (MOST_OUTPUT when not given) are ever held: git is cut off there. Whoever calls this has to look whether that
    one is among them. Raises when what git said was not read to its end or to that limit, however git ended: any
    other part of an answer is never returned. That includes one that something git started still holds open after git
    has ended, or was stopped for the time it took: nobody waits for that longer than `_REST`."""
    room = (MOST_OUTPUT if most is None else most) + 1
    got: list[bytes] = []
    end: list[BaseException | None] = [HistoryRecordError("git's answer was not read to its end")]

    def take() -> None:
        left = room
        try:
            with out:                           # closed at the end, so a git that has more to say stops
                while left and (some := out.read(min(left, 1 << 20))):
                    got.append(some)
                    left -= len(some)
            end[0] = None
        except BaseException as e:              # nobody sees it in this thread: it is raised in the other one
            end[0] = e
    out = None
    ours, theirs = os.pipe()
    its = _End(theirs)
    try:
        out = os.fdopen(ours, "rb", 0)
        its.reader = threading.Thread(target=take, daemon=True)
        its.reader.start()
    except BaseException as e:
        its.close()                             # first: one that did start ends here
        if out is None:
            os.close(ours)
        else:
            out.close()
        if isinstance(e, RuntimeError):
            raise HistoryRecordError("no thread could be started to read git's answer") from e
        raise
    try:
        cp = _run(["git", *bounded(args)], cwd=str(root), input=data, stdout=its, stderr=subprocess.PIPE,
                  timeout=timeout, env={**env(), **({"GIT_OBJECT_DIRECTORY": objects} if objects else {})})
    finally:
        if its.held() or its.late:              # an answer that ended only because its group was is none either
            raise HistoryRecordError(f"git {args[0]} ended, and something it started still holds its answer open")
    if isinstance(end[0], (MemoryError, HistoryRecordError)):
        raise end[0]
    if end[0] is not None:
        raise HistoryRecordError(f"git's answer could not be read to its end ({type(end[0]).__name__})") from end[0]
    if cp.stdout is None:
        cp.stdout = b"".join(got)
    return cp


def whole(args: Sequence[str], cp: subprocess.CompletedProcess) -> subprocess.CompletedProcess:
    """`cp`, an `answer` with the usual limit. Raises TooMuch when git had more to say."""
    if len(cp.stdout) > MOST_OUTPUT:
        raise TooMuch(f"git {args[0]} answered with more than the {MOST_OUTPUT} bytes that are read")
    return cp


def _git(root: str | Path, args: list[str], data: bytes | None = None, timeout: int = TIMEOUT,
         warnings: bool = True, objects: str = "") -> bytes:
    """git's stdout. `warnings=False` refuses an answer that came with anything on stderr: git can leave
    something out of a listing, say so there, and still exit 0. Raises TooMuch for one over the limit."""
    cp = whole(args, answer(root, args, data, timeout, objects=objects))
    if cp.returncode:
        raise subprocess.CalledProcessError(cp.returncode, ["git", *args[:3]], cp.stdout, cp.stderr)
    if cp.stderr.strip() and not warnings:
        raise HistoryRecordError(f"git {args[0]} warned: {cp.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return cp.stdout


def _yes(root: str | Path, args: list[str]) -> bool:
    """git's answer to a yes-or-no question: exit 0 is yes, and 1 without a word on stderr is no. Anything
    else is a question git did not answer, and raises (T-5892 round 6)."""
    cp = _captured(["git", *args], cwd=str(root), timeout=TIMEOUT, env=env())
    if cp.returncode not in (0, 1):
        raise subprocess.CalledProcessError(cp.returncode, ["git", *args[:3]], cp.stdout, cp.stderr)
    if cp.returncode and cp.stderr.strip():
        raise HistoryRecordError(f"git {args[0]} warned: {cp.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return cp.returncode == 0


def is_ancestor(root: str | Path, old: str, new: str) -> bool:
    """Whether commit `old` is `new` or an ancestor of it. Raises when git cannot tell, which includes a
    commit that is not there. A "no" is only as good as the history is whole."""
    return _yes(root, ["merge-base", "--is-ancestor", old, new])


def common_ancestor(root: str | Path, shas: Sequence[str], most: int = 1000) -> str | None:
    """A common ancestor of all of the commits `shas`, None when git says that they have none. It is a best one
    when there are at most `most`; more are asked about in groups, each with the answer for those before it."""
    got, rest = None, list(shas)
    while rest:
        some, rest = [*([got] if got else []), *rest[:most]], rest[most:]
        cp = _captured(["git", *bounded(["merge-base", "--octopus", *some])], cwd=str(root), timeout=TIMEOUT, env=env())
        if cp.returncode not in (0, 1) or cp.returncode and (cp.stderr.strip() or cp.stdout.strip()):
            raise subprocess.CalledProcessError(cp.returncode, ["git", "merge-base", "--octopus"], cp.stdout, cp.stderr)
        found = parse_ids(cp.stdout)
        if bool(found) != (cp.returncode == 0):
            raise HistoryRecordError("git merge-base --octopus said that there is an ancestor and did not name it")
        if not found:
            return None
        got = found[0][0]
    return got


def is_commit(root: str | Path, rev: str) -> bool:
    """Whether `rev` names a commit, or a tag of one, that the repository holds. False only when git says
    that there is no such object or that it is of another kind; raises when it cannot be read."""
    if not rev or not rev.isprintable():
        return False
    for name in (rev, f"{rev}^{{commit}}"):     # only a tag needs the second
        row = _git(root, ["cat-file", "--batch-check"], _stdin([name]), warnings=False).removesuffix(b"\n")
        if row == name.encode("utf-8", "surrogateescape") + b" missing":
            return False
        f = row.split(b" ")
        if len(f) != 3 or not _ID_RE.match(f[0]) or f[1] not in (b"commit", b"tag", b"tree", b"blob"):
            raise HistoryRecordError(f"what {ascii(rev[:40])} names could not be read")
        if f[1] != b"tag":
            return f[1] == b"commit"
    raise HistoryRecordError(f"what the tag {ascii(rev[:40])} names could not be read")


def top(root: str | Path) -> Path:
    """The top directory of the repository `root` is in; in a bare one, `root`. Paths are asked for there, so
    that no setting or place makes git name them, or leave them out, relative to a directory below it."""
    return Path(root) / os.fsdecode(_git(root, ["rev-parse", "--show-cdup"], warnings=False).removesuffix(b"\n"))


def _present(p: Path) -> bool:
    """Whether `p` exists. Raises OSError when that cannot be told."""
    try:
        os.lstat(p)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


#: A section git writes in a repository's own configuration, wherever git accepts a section header.
_CONFIG_RE = re.compile(rb"(?:^(?:\xef\xbb\xbf)?|\])[ \t]*\[(?:(?:core|extensions)\]|(?:remote|branch|submodule)[ \t]+\")",
                        re.MULTILINE | re.IGNORECASE)
_LOOKED_AT = 1 << 20            # how much of a `config` is searched
#: Names only git gives to something, alone or below an ordinary one.
_GIT_ONLY = (".git", "HEAD", "packed-refs", "ORIG_HEAD", "FETCH_HEAD", "MERGE_HEAD", "COMMIT_EDITMSG",
             "refs/heads", "refs/tags", "refs/remotes", "refs/stash", "objects/pack", "objects/info",
             "logs/HEAD", "logs/refs", "info/exclude", "info/grafts", "info/refs", "reftable/tables.list",
             "hooks/pre-commit.sample", "hooks/update.sample", "commondir")


def _repository_evidence(d: Path) -> str:
    """The first thing in directory `d` that only a git repository has, or ''. One piece is enough,
    however much else is gone. Ordinary names count by what is in them. Raises, an OSError or a
    HistoryRecordError, when it cannot be looked at or not all of it was: that is not "none"."""
    if d.name.endswith(".git"):
        return "its name"
    for n in _GIT_ONLY:
        if _present(d / n):
            return n
    if (d / "objects").is_dir() and any(re.fullmatch("[0-9a-f]{2}", n) for n in os.listdir(d / "objects")):
        return "objects"
    for n, what, limit in (("shallow", re.compile(rb"\A(?:[0-9a-f]{40}|[0-9a-f]{64})$", re.MULTILINE), 65),
                           ("description", re.compile(rb"\AUnnamed repository"), 65),
                           ("config", _CONFIG_RE, _LOOKED_AT)):
        try:
            mode = os.stat(d / n).st_mode
        except (FileNotFoundError, NotADirectoryError):
            if _present(d / n):
                raise HistoryRecordError(f"{d / n} points nowhere, so whether a git repository was here is unknown")
            continue
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise HistoryRecordError(f"{d / n} is no regular file, so whether a git repository was here is unknown")
        with open(d / n, "rb") as fh:
            if what.search(fh.read(limit)):
                return n
            if n == "config" and fh.read(1):
                raise HistoryRecordError(f"{d / n} is too long to search, so whether a git repository was here is "
                                         f"unknown")
    return ""


#: Inherited variables that name a repository. `env` drops them, so what they name is not read.
_SELECTORS = ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_OBJECT_DIRECTORY")
#: The logs a review or its result leaves in a project. Each kind of row names or rests on commits.
_REVIEW_LOGS = tuple(f".context/reviews/{n}.jsonl" for n in (
    "verdicts", "recorded", "applied", "review-dispatches", "review-runs", "review-completions"))


def _reviewed(root: Path) -> bool:
    """Whether a review log of the project at `root` has a row. Raises OSError when one cannot be read."""
    for n in _REVIEW_LOGS:
        if _present(root / n):
            with open(root / n, "rb") as fh:
                if any(line.strip() for line in fh):
                    return True
    return False


def no_repository(root: str | Path) -> bool:
    """True only when `root` is in no git repository and nothing says it ever was: git says exactly
    that, neither `root` nor a directory above it holds any part of one (`_repository_evidence`), no
    inherited variable names one, and no review log has a row (a review is of a commit). False
    otherwise; reading then fails, which is not "nothing". Raises when git cannot run or a directory or
    a log cannot be looked at."""
    if any(v in os.environ for v in _SELECTORS):
        return False
    cp = _captured(["git", "rev-parse", "--git-dir"], cwd=str(root),
                   timeout=TIMEOUT, env={**env(), "LC_ALL": "C", "LANGUAGE": ""})
    if cp.returncode == 0 or b"not a git repository" not in cp.stderr:
        return False
    here = Path(root).resolve()
    return not any(_repository_evidence(d) for d in (here, *here.parents)) and not _reviewed(here)


def _leads_to(d: Path, git_dir: str) -> bool:
    """Whether git, looking in directory `d`, finds the repository `git_dir` there."""
    if os.path.realpath(d) == git_dir:
        return True
    dot = d / ".git"
    if not dot.is_file():
        return os.path.realpath(dot) == git_dir
    with open(dot, "rb") as fh:                 # a linked worktree or a submodule
        to = os.fsdecode(fh.read(1 << 16).removeprefix(b"gitdir:").strip())
    return os.path.realpath(d / to) == git_dir


def _require_nearest(root: str | Path, git_dir: str) -> None:
    """Raises when a directory between `root` and the repository git took holds part of another one: git
    passes over a damaged repository in silence and reads the next one above it."""
    git_dir = os.path.realpath(git_dir)
    here = Path(root).resolve()
    for d in (here, *here.parents):
        if _leads_to(d, git_dir):
            return
        if piece := _repository_evidence(d):
            raise HistoryRecordError(f"{d} holds part of a git repository ({piece}) that git cannot open; git "
                                     f"read the one at {git_dir} instead")
    raise HistoryRecordError(f"the repository git read, {git_dir}, is not found at or above {here}")


def _require_nothing_yet(root: str | Path) -> None:
    """Raises when HEAD names no commit and anything shows that there were commits: a ref, the HEAD of
    another worktree, or an entry in HEAD's log."""
    why = ""
    if _git(root, ["for-each-ref", "--count=1"], warnings=False) or _private_refs(root, "--format=%(refname)"):
        why = "there are other refs"
    elif any(ln.startswith(b"HEAD ") and ln[5:].strip(b"0")
             for ln in _git(root, ["worktree", "list", "--porcelain"]).split(b"\n")):
        why = "another worktree has one"
    else:
        log = Path(root) / os.fsdecode(_git(root, ["rev-parse", "--git-path", "logs/HEAD"]).removesuffix(b"\n"))
        if _present(log):
            why = "HEAD's log has entries" if os.stat(log).st_size else ""
        elif _yes(root, ["reflog", "exists", "HEAD"]):
            why = "HEAD has a log"              # one that is not kept in a file of its own
    if why:
        raise HistoryRecordError(f"the history is incomplete: HEAD names no commit, but {why}")


#: Refs each worktree has for itself. git lists only those of the worktree it runs in.
_PRIVATE = ("refs/bisect/", "refs/worktree/", "refs/rewritten/")


def _private_refs(root: str | Path, how: str) -> bytes:
    """`for-each-ref` of the private refs of every worktree, the main one included, asked in each one's
    own git directory: that is there also when the worktree's files are gone."""
    common = Path(root) / os.fsdecode(_git(root, ["rev-parse", "--git-common-dir"]).removesuffix(b"\n"))
    if not _present(common / "worktrees"):
        return b""                  # one worktree: the ordinary listing has them
    own = [d for d in sorted((common / "worktrees").iterdir()) if _present(d / "refs") or _present(d / "reftable")]
    return b"".join(_git(root, [f"--git-dir={d.absolute()}", "for-each-ref", how, *_PRIVATE], warnings=False)
                    for d in (common, *own))


def _tips(root: str | Path) -> dict[str, str]:
    """{commit id: where it stands} of every ref, those private to any worktree included, and every
    worktree's HEAD. Raises when a ref's object, or what a tag names, is missing."""
    tips: dict[str, str] = {}
    tags: list[tuple[str, str]] = []
    how = "--format=%(objectname) %(objecttype) %(refname)"
    # the private ones first, so a commit that has a shared ref too stands under that one
    listing = _private_refs(root, how) + _git(root, ["for-each-ref", how], warnings=False)
    for line in listing.split(b"\n")[:-1]:
        oid, kind, name = (line.split(b" ", 2) + [b"", b""])[:3]
        if not _ID_RE.match(oid) or kind not in (b"commit", b"tag", b"tree", b"blob") or not name:
            raise HistoryRecordError("git for-each-ref printed something that is not a ref")
        if kind == b"tag":
            tags.append((oid.decode(), os.fsdecode(name)))
        elif kind == b"commit":
            tips[oid.decode()] = os.fsdecode(name)
    if tags:
        out = _git(root, ["cat-file", "--batch-check"], _stdin(f"{o}^{{}}" for o, _ in tags), warnings=False)
        rows = out.split(b"\n")[:-1]
        for (_, name), row in zip(tags, rows):
            f = row.split(b" ")
            if len(f) != 3 or not _ID_RE.match(f[0]):
                raise HistoryRecordError(f"what the tag {ascii(name)} names could not be read")
            if f[1] == b"commit":
                tips[f[0].decode()] = name
        if len(rows) != len(tags):
            raise HistoryRecordError("git cat-file did not answer for every tag")
    for line in _git(root, ["worktree", "list", "--porcelain"]).split(b"\n"):
        if line.startswith(b"HEAD ") and _ID_RE.match(line[5:]) and line[5:].strip(b"0"):
            tips.setdefault(line[5:].decode(), "HEAD")
    return tips


def ref_exists(root: str | Path, ref: str) -> bool:
    """Whether the ref `ref` exists. Raises when it does and cannot be read."""
    out = _git(root, ["for-each-ref", "--format=%(refname)", ref], warnings=False)
    return os.fsencode(ref) in out.split(b"\n")


def require_complete_history(root: str | Path, walked: Iterable[Commit] | None = None,
                             tips: dict[str, str] | None = None) -> None:
    """Raises HistoryRecordError when the repository git reads is not the nearest one, or does not hold
    its whole history. A repository without any commit yet is whole (`_require_nothing_yet`). `walked`
    is a walk of all refs: each parent of a commit in it must be in it too, and so must every tip."""
    git_dir, _, is_shallow = _git(root, ["rev-parse", "--absolute-git-dir", "--is-shallow-repository"]) \
        .removesuffix(b"\n").rpartition(b"\n")
    _require_nearest(root, os.fsdecode(git_dir))
    if is_shallow != b"false":
        raise HistoryRecordError("the repository is shallow: its history is incomplete. Fetch it at full depth: "
                                 "git fetch --unshallow (in CI, check out with full depth, e.g. fetch-depth: 0)")
    if _captured(["git", "rev-parse", "-q", "--verify", "HEAD"], cwd=str(root), timeout=TIMEOUT, env=env()).returncode:
        _require_nothing_yet(root)
    if walked is not None:
        walked = list(walked)
        have = {c.sha for c in walked}
        for c in walked:
            if not have.issuperset(c.parents):
                raise HistoryRecordError(f"the history is incomplete: a parent of commit {c.sha[:9]} "
                                         f"was not listed")
        for sha, name in (_tips(root) if tips is None else tips).items():
            if sha not in have:
                raise HistoryRecordError(f"the history is incomplete: commit {sha[:9]}, where "
                                         f"{ascii(name)} stands, was not listed")


def whole_history(root: str | Path, timeout: int = TIMEOUT) -> list[Commit]:
    """Every commit any ref or worktree HEAD reaches, newest first, or a refusal. The tips are read
    before the walk, so a commit made meanwhile is no gap; a ref rewritten meanwhile is read again."""
    for last in (False, False, True):
        tips = _tips(root)
        # `--all` leaves out the refs private to other worktrees
        got = commits(root, "--all", *(sha for sha, name in tips.items() if name.startswith(_PRIVATE)),
                      timeout=timeout, decode=False)
        try:
            require_complete_history(root, got, tips)
            return got
        except HistoryRecordError:
            if last or _tips(root) == tips:
                raise
    raise AssertionError("unreachable")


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
    return [r[0] for r in parse_ids(_git(root, ["rev-list", *rev_args], timeout=timeout, warnings=False))]


def ids_with_parents(root: str | Path, *rev_args: str) -> list[tuple[str, list[str]]]:
    """[(id, parent ids)]. In a path-limited walk git names the nearest listed ancestors as the parents."""
    return [(r[0], r[1:]) for r in parse_ids(_git(root, ["rev-list", "--parents", *rev_args], warnings=False))]


def _codec(sha: str, enc: str) -> str:
    if not enc:
        raise HistoryRecordError(f"commit {sha[:9]} declares a text encoding that cannot be read")
    return enc


def _text(sha: str, what: str, raw: bytes, enc: str) -> str:
    try:
        return raw.decode(_codec(sha, enc))
    except UnicodeDecodeError:
        raise HistoryRecordError(f"the {what} of commit {sha[:9]} is not {enc} text")


def _newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _ident(sha: str, what: str, raw: bytes) -> tuple[tuple[bytes, bytes], bytes]:
    m = _IDENT_RE.match(raw)
    if not m:
        raise HistoryRecordError(f"commit {sha[:9]} has an unreadable {what} header")
    return (m.group(1).strip(_SPACE), m.group(2).strip(_SPACE)), m.group(3)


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


def _subject(message: bytes) -> bytes:
    lines: list[bytes] = []
    for ln in message.split(b"\n"):
        ln = ln.rstrip(_SPACE)
        if ln:
            lines.append(ln)
        elif lines:
            break
    return b" ".join(lines)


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
    enc, declared = "utf-8", ""
    if b"encoding" in got:
        declared = got[b"encoding"].decode("ascii", "backslashreplace")[:60]
        try:
            enc = codecs.lookup(got[b"encoding"].decode("ascii").strip()).name
        except (LookupError, ValueError):
            enc = ""
        if not _ENCODINGS.fullmatch(enc):
            enc = ""                # refused when its text, or which task it names, is asked for
    author, _ = _ident(sha, "author", got[b"author"])
    committer, when = _ident(sha, "committer", got[b"committer"])
    return Commit(sha, author, committer, _date(when), body, enc, tuple(parents), declared)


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


def sizes(root: str | Path, entries: Iterable[tuple[str, str]]) -> dict[str, int]:
    """{object id: its size} of `entries`, (mode, object id) each; 0 for one that is not in the repository, which
    only what a submodule points at may be. Raises for any other: that is a file git cannot read."""
    entries = set(entries)
    asked = sorted({oid for _, oid in entries})
    held = {oid for mode, oid in entries if mode != "160000"}
    rows = _git(root, ["cat-file", "--batch-check"], _stdin(asked), warnings=False).split(b"\n")
    if rows.pop() != b"" or len(rows) != len(asked):
        raise HistoryRecordError("git cat-file did not answer for every object")
    got = {}
    for oid, row in zip(asked, rows):
        f = row.split(b" ")
        if f[0] != oid.encode() or f[1:] != [b"missing"] and (len(f) != 3 or not f[2].isdigit()):
            raise HistoryRecordError(f"the size of object {oid[:9]} could not be read")
        if len(f) != 3 and oid in held:
            raise HistoryRecordError(f"object {oid[:9]} is not in the repository")
        got[oid] = int(f[2]) if len(f) == 3 else 0
    return got


def require_comparable(root: str | Path, entries: Iterable[tuple[str, str]]) -> dict[str, int]:
    """`sizes` of `entries`. Raises TooMuch when their content together is more than is compared at a time."""
    got = sizes(root, entries)
    if sum(got.values()) > MOST_CONTENT:
        raise TooMuch(f"file content of {sum(got.values())} bytes is more than the {MOST_CONTENT} that are compared")
    return got


def start(root: str | Path, oid: str, size: int, most: int) -> bytes:
    """The first `most` bytes of blob `oid`, which has `size` bytes; no more is read. Raises when they are not there."""
    args = ["cat-file", "blob", oid]
    cp = answer(root, args, most=most)
    if len(cp.stdout) <= most and cp.returncode:        # else it was cut off, which is no failure
        raise subprocess.CalledProcessError(cp.returncode, ["git", *args], cp.stdout, cp.stderr)
    if len(cp.stdout) != min(size, most + 1):
        raise HistoryRecordError(f"object {oid[:9]} could not be read")
    return cp.stdout[:most]


def read(root: str | Path, shas: list[str], timeout: int = TIMEOUT, decode: bool = True) -> list[Commit]:
    """The commits `shas`, in that order. Raises when one of them is not text; with `decode=False` that
    is left to whoever asks for the text."""
    got = parse_batch(shas, _git(root, ["cat-file", "--batch"], _stdin(shas), timeout)) if shas else []
    if decode:
        for c in got:
            c.author, c.author_email, c.committer, c.committer_email, c.message  # each raises
    return got


def commits(root: str | Path, *rev_args: str, timeout: int = TIMEOUT, decode: bool = True) -> list[Commit]:
    """The commits `git rev-list <rev_args>` lists, in its order, read like `read`."""
    return read(root, ids(root, *rev_args, timeout=timeout), timeout, decode)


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
          every_parent: bool = False, timeout: int = TIMEOUT) -> list[list[str]]:
    """The paths each commit changed against its first parent, exactly as git stores them: for a merge,
    everything it brought in or changed itself; for a rename, the old path and the new one.
    `every_parent` compares a merge with each of its parents, so what it left out counts too."""
    if not listed:
        return []
    read_now = iter(read(root, [c for c in listed if isinstance(c, str)], timeout, decode=False))
    listed = [next(read_now) if isinstance(c, str) else c for c in listed]
    args = ["diff-tree", "--stdin", "--root", "--always", "-r", "-z", "--raw", "--no-renames",
            "--no-relative", "--no-ext-diff", "--no-textconv", "--ignore-submodules=none"]
    if diff_filter:
        args.append(f"--diff-filter={diff_filter}")
    if pathspec:
        args += ["--", *pathspec]
    # "<id> <parent>" makes git compare with that parent, whatever the commit's others are
    asked = [(c.sha, *p) for c in listed
             for p in ([(x,) for x in (c.parents if every_parent else c.parents[:1])] or [()])]
    at = root if pathspec else top(root)            # a pathspec is the caller's, relative to `root`
    out = parse_paths([a[0] for a in asked], _git(at, args, _stdin(map(" ".join, asked)), timeout, warnings=False))
    if not every_parent:
        return out
    got: dict[str, dict[str, None]] = {}
    for a, found in zip(asked, out):
        got.setdefault(a[0], {}).update(dict.fromkeys(found))
    return [list(got[c.sha]) for c in listed]


def moves(root: str | Path, old: str, new: str, *pathspec: str, copies: bool = False,
          unchanged: bool = False, objects: str = "") -> list[tuple[str, str]]:
    """[(path in `old`, path in `new`)] of the files git finds renamed between two commits or trees, however
    many there are to compare: `-l0` is git's "no limit", and given here `diff.renameLimit` has no say. A `pathspec` is read from the top of the repository. With `copies` also those copied from a file that changed, and with `unchanged`
    from any file."""
    return [(a, b) for a, b, _ in _likenesses(root, old, new, *pathspec, copies=copies, unchanged=unchanged,
                                              objects=objects)]


def _likenesses(root: str | Path, old: str, new: str, *pathspec: str, copies: bool = False, unchanged: bool = False,
                objects: str = "") -> list[tuple[str, str, int]]:
    """`moves`, each with how alike git finds the two, in whole per cent."""
    how = ["-M", *(["-C"] if copies or unchanged else []), *(["--find-copies-harder"] if unchanged else [])]
    out = _git(top(root), ["diff-tree", "-r", "-z", "--name-status", *how, "-l0", "--diff-filter=RC", "--no-relative",
                           "--no-ext-diff", "--no-textconv", "--ignore-submodules=none", old, new,
                           *(["--", *pathspec] if pathspec else [])], warnings=False, objects=objects)
    tok = out.split(b"\0")
    if tok.pop() != b"" or len(tok) % 3:
        raise HistoryRecordError(f"the renames between {old[:9]} and {new[:9]} could not be read")
    for kind, a, b in zip(tok[::3], tok[1::3], tok[2::3]):
        if not re.fullmatch(rb"[RC]\d{1,3}", kind) or not a or not b:
            raise HistoryRecordError(f"a rename between {old[:9]} and {new[:9]} could not be read")
    return [(os.fsdecode(a), os.fsdecode(b), int(kind[1:])) for kind, a, b in zip(tok[::3], tok[1::3], tok[2::3])]


def made_from(root: str | Path, sources: Iterable[tuple[str, str]],
              files: Iterable[tuple[str, str]]) -> dict[tuple[str, str], tuple[tuple[str, str], int]]:
    """{one of `files`: (the one of `sources` that git finds it to be a move or copy of, the most alike; how alike, in
    whole per cent)}, each file and source a (mode, object id). Only what they hold is compared: git is given two
    trees made for this, in which the sources are and the files are new under names of their own, so it does not
    matter where a file is or what else was there under its name. The trees are written to a directory that is removed again, not to the repository."""
    sources, files = sorted(set(sources)), sorted(set(files))
    if not sources or not files:
        return {}
    kind = {"160000": "commit"}
    rows = [[f"{mode} {kind.get(mode, 'blob')} {oid}\t{side}{i}\0" for i, (mode, oid) in enumerate(entries)]
            for side, entries in (("a", sources), ("b", files))]
    at = Path(root, os.fsdecode(_git(root, ["rev-parse", "--git-path", "objects"], warnings=False)
                                .removesuffix(b"\n"))).resolve()
    if "\n" in str(at):                 # the file below has one path in each line
        raise HistoryRecordError("the object directory has a name that cannot be handed on")
    with tempfile.TemporaryDirectory(prefix="fw-trees-") as tmp:
        Path(tmp, "info").mkdir()
        Path(tmp, "info", "alternates").write_bytes(os.fsencode(at) + b"\n")
        trees = []
        for some in (rows[0], rows[0] + rows[1]):
            made = parse_ids(_git(root, ["mktree", "-z"], "".join(some).encode(), warnings=False, objects=tmp))
            if len(made) != 1 or len(made[0]) != 1:
                raise HistoryRecordError("git mktree did not name the tree it made")
            trees.append(made[0][0])
        found = _likenesses(root, *trees, unchanged=True, objects=tmp)
    got = {}
    for a, b, alike in found:
        if not re.fullmatch(r"a\d+", a) or not re.fullmatch(r"b\d+", b):
            raise HistoryRecordError("git named a file that is not in the trees it was given")
        got[files[int(b[1:])]] = sources[int(a[1:])], alike
    return got


_HUNK_RE = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)


def hunks(root: str | Path, old: str, new: str) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """[(lines of blob `old`, the lines of blob `new` in their place)] where two different blobs differ, read as
    text and without context. Lines are counted from 0, the end not included; an empty range stands between two
    lines. No attribute or configuration has a part in it."""
    out = _git(root, ["diff", "-U0", "--inter-hunk-context=0", "--text", "--diff-algorithm=myers", "--no-color",
                      "--no-relative", "--no-indent-heuristic", "--no-ext-diff", "--no-textconv", old, new], warnings=False)
    got = []
    for m in _HUNK_RE.finditer(out):
        a, n, b, k = (1 if g is None else int(g) for g in m.groups())
        got.append(((a - 1, a - 1 + n) if n else (a, a), (b - 1, b - 1 + k) if k else (b, b)))
    if not got:
        raise HistoryRecordError(f"the difference of blobs {old[:9]} and {new[:9]} could not be read")
    return got
