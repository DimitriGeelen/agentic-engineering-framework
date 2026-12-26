"""T-5904 round 12 — an answer of git's is whole or it is no answer: P1, P2 (task file)."""
from __future__ import annotations

import os
import re
import subprocess
import threading

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, LONG, Z
from test_t5904_staleness import MINE, commit, git, no_kept_merges, stale, why  # noqa: F401

from lib import commit_records
from lib import verdict_ledger as vl

FAULTS = pytest.mark.parametrize("fault", [MemoryError(), OSError(5, "I/O"), RuntimeError("x"), SystemExit(0)],
                                 ids=lambda e: type(e).__name__)


def failing_reader(monkeypatch, fault: BaseException, *words: str, keep: bytes = b"") -> list[int]:
    """The reader of each git call that has all of `words` takes in all that git says, hands on only what comes before
    `keep` (nothing when that is empty), and then fails with `fault`. How those git calls ended is returned."""
    ended: list[int] = []
    asked = threading.local()
    real_run, real_open, real_answer = subprocess.run, os.fdopen, commit_records.answer

    def answer(root, args, *a, **kw):
        asked.hit = all(w in args for w in words)
        try:
            return real_answer(root, args, *a, **kw)
        finally:
            asked.hit = False

    def run(cmd, *a, **kw):
        cp = real_run(cmd, *a, **kw)
        if getattr(asked, "hit", False):
            ended.append(cp.returncode)
        return cp

    class Pipe:
        def __init__(self, f):
            self.f, self.given = f, False

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.f.close()

        def close(self):
            self.f.close()

        def read(self, n):
            if self.given:
                raise fault
            said = b"".join(iter(lambda: self.f.read(1 << 16), b""))      # to the end, so git is content
            self.given = True
            if not keep:
                raise fault
            assert said.count(keep) > 1, said
            return said[:said.index(keep, said.index(keep) + 1)]

    def fdopen(fd, *a, **kw):
        f = real_open(fd, *a, **kw)
        return Pipe(f) if getattr(asked, "hit", False) else f
    monkeypatch.setattr(commit_records, "answer", answer)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    monkeypatch.setattr(commit_records.os, "fdopen", fdopen)
    return ended


def refused(repo, rev: str) -> str:
    got = stale(repo, rev)
    assert got and got[0] == "stale-review" and isinstance(got[1], vl.Unreadable), got
    return got[1]


def two_places(repo) -> str:
    """The reviewed line is 40. Afterwards somebody changes line 3 and line 40."""
    commit(repo, "T-1: a", {Z: LONG})
    rev = commit(repo, f"{TID}: work", {Z: LONG.replace("value_40 =", "forty =")}, who=MINE)
    commit(repo, "T-3: on", {Z: LONG.replace("value_3 =", "three =").replace("value_40 =", "fourty =")})
    return rev


# ── P1: the reader fails, git does not ───────────────────────────────────────


@FAULTS
def test_a_reader_that_fails_before_anything_is_kept(repo, monkeypatch, fault):
    rev = two_places(repo)
    assert f"{Z} no longer has" in why(repo, rev)
    vl._HOLDS.clear()
    ended = failing_reader(monkeypatch, fault, "-U0")
    refused(repo, rev)
    assert ended and set(ended) == {0}


@FAULTS
def test_a_reader_that_fails_after_a_hunk_that_is_not_about_the_review(repo, monkeypatch, fault):
    rev = two_places(repo)
    then, now = (git(repo, "rev-parse", f"{r}:{Z}") for r in (rev, "HEAD"))
    assert len(commit_records.hunks(repo.path, then, now)) == 2
    ended = failing_reader(monkeypatch, fault, "-U0", then, now, keep=b"\n@@ ")
    refused(repo, rev)
    assert ended == [0]


@FAULTS
@pytest.mark.parametrize("ask", [
    lambda at: commit_records.moves(at, "HEAD~1", "HEAD"), lambda at: vl._moves(at, "HEAD~1", "HEAD", ())],
    ids=["moves", "the ledger's"])
def test_no_answer_is_not_no_renames(repo, monkeypatch, fault, ask):
    commit(repo, "T-1: a", {Z: LONG})
    commit(repo, "T-3: move", {Z: None, H: LONG})
    assert ask(repo.path)
    vl._MOVES.clear()
    ended = failing_reader(monkeypatch, fault, "--name-status")
    with pytest.raises((commit_records.HistoryRecordError, MemoryError)):
        ask(repo.path)
    assert ended == [0]


@FAULTS
def test_a_copy_that_could_not_be_looked_for_is_refused(repo, monkeypatch, fault):
    commit(repo, "T-1: a", {Z: LONG})
    rev = commit(repo, f"{TID}: remove", {Z: None}, who=MINE)
    commit(repo, f"T-2: bring it back, undoes {TID}", {H: LONG})
    assert f"touches {H}" in why(repo, rev)
    failing_reader(monkeypatch, fault, "--name-status", "--find-copies-harder")
    refused(repo, rev)


def test_git_that_fails_too_is_no_answer_either(repo, monkeypatch):
    commit(repo, "T-1: a", {Z: LONG})
    failing_reader(monkeypatch, OSError(5, "I/O"), "cat-file")
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.answer(repo.path, ["cat-file", "blob", "0" * 40])


# ── P2: the reader does not start ────────────────────────────────────────────


def descriptors() -> set[str]:
    return {os.readlink(f"/proc/self/fd/{n}") for n in os.listdir("/proc/self/fd")
            if os.path.lexists(f"/proc/self/fd/{n}")}


def pipes() -> set[str]:
    return {d for d in descriptors() if re.match("pipe:", d)}


needs_proc = pytest.mark.skipif(not os.path.isdir("/proc/self/fd"), reason="no /proc")


def no_thread(monkeypatch) -> None:
    def start(self):
        raise RuntimeError("can't start new thread")
    monkeypatch.setattr(threading.Thread, "start", start)


def test_no_thread_is_the_typed_reason(repo, monkeypatch):
    rev = two_places(repo)
    no_thread(monkeypatch)
    refused(repo, rev)
    assert "could not be read" in vl._disregarded_text(repo.path, TID, rev)


@needs_proc
def test_no_thread_leaves_no_pipe_open(repo, monkeypatch):
    before = pipes()
    no_thread(monkeypatch)
    for _ in range(3):
        with pytest.raises(commit_records.HistoryRecordError, match="no thread"):
            commit_records.answer(repo.path, ["version"])
    assert pipes() == before


@needs_proc
@pytest.mark.parametrize("how", ["answers", "too long", "reader", "no file", "timeout"])
def test_no_pipe_stays_open(repo, monkeypatch, how):
    before = pipes()
    args = ["version"]
    if how == "too long":
        args = ["version", "x" * 200_000]
    elif how == "reader":
        failing_reader(monkeypatch, OSError(5, "I/O"), "version")
    elif how == "no file":
        def none(*a, **kw):
            raise OSError(24, "Too many open files")
        monkeypatch.setattr(commit_records.os, "fdopen", none)
    elif how == "timeout":
        def late(cmd, *a, **kw):
            raise subprocess.TimeoutExpired(cmd, 1)
        monkeypatch.setattr(subprocess, "run", late)
        monkeypatch.setattr(commit_records, "_run", late)
    if how == "answers":
        assert commit_records.answer(repo.path, args).stdout.startswith(b"git version")
    else:
        with pytest.raises((OSError, subprocess.SubprocessError)):
            commit_records.answer(repo.path, args)
    assert pipes() == before
