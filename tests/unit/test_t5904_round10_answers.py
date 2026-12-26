"""T-5904 round 10 — how much of git's answers is read, and what `verdict status` says of the task's later commits: M5, M6
and the warnings of `paths` (task file)."""
from __future__ import annotations

import subprocess
import sys
import tracemalloc

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import Z
from test_t5904_staleness import (BASE, F, FAR, MINE, WORK, commit, git, no_kept_merges, reviewed,  # noqa: F401
                                  stale, why)

from lib import commit_records
from lib import verdict_ledger as vl

STATE = ".context/working/x"


def refused(repo, rev: str, *words: str) -> None:
    for memo in (vl._GIT_MEMO, vl._COMMITS_MEMO, vl._REVIEWED, vl._MOVES, vl._HOLDS, vl._READ, vl._NAMED):
        memo.clear()
    got = stale(repo, rev)
    assert got and got[0] == "stale-review" and isinstance(got[1], vl.Unreadable), got
    assert all(w in got[1] for w in words), got[1]


# ── M6: budgets ──────────────────────────────────────────────────────────────


def test_the_limits():
    assert (commit_records.MOST_OUTPUT, commit_records.MOST_CONTENT) == (256 << 20, 64 << 20)
    assert issubclass(commit_records.TooMuch, commit_records.HistoryRecordError)


def test_an_answer_over_the_limit_is_unreadable(repo, monkeypatch):
    rev = reviewed(repo)
    commit(repo, "T-3: far", {F: FAR})
    assert stale(repo, rev) is None
    monkeypatch.setattr(commit_records, "MOST_OUTPUT", 100)
    refused(repo, rev, "more than the 100 bytes that are read")


@pytest.mark.parametrize("words", [["rev-list"], ["cat-file", "--batch"], ["ls-tree", "-r"], ["--no-abbrev"],
                                   ["--stdin", "--raw"], ["-U0"], ["--literal-pathspecs", "ls-tree"]])
def test_each_reader_has_the_limit(repo, monkeypatch, words):
    """git says the rest without end for one question at a time."""
    rev = reviewed(repo)
    commit(repo, "T-3: far", {F: FAR})
    monkeypatch.setattr(commit_records, "MOST_OUTPUT", 1 << 20)
    assert stale(repo, rev) is None
    real, asked = subprocess.run, []

    def run(cmd, *a, **kw):
        if all(w in cmd for w in words):
            asked.append(cmd)
            cmd = [sys.executable, "-c", "import os\nwhile True: os.write(1, b'x' * 65536)"]
            kw = {**kw, "timeout": 60}
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    refused(repo, rev)
    assert asked


@pytest.mark.parametrize("n", [99, 100, 101])
def test_the_limit_is_exact(repo, monkeypatch, n):
    commit(repo, "T-1: a", {F: "x" * n})
    oid = git(repo, "rev-parse", f"HEAD:{F}")
    monkeypatch.setattr(commit_records, "MOST_OUTPUT", 100)
    for ask, error in ((lambda: commit_records._git(repo.path, ["cat-file", "blob", oid]), commit_records.TooMuch),
                       (lambda: vl._git_raw(repo.path, "cat-file", "blob", oid), vl.HistoryUnreadable)):
        if n > 100:
            with pytest.raises(error):
                ask()
        else:
            assert ask() == b"x" * n


def test_content_over_the_limit_is_not_compared(repo, monkeypatch):
    rev = reviewed(repo)
    commit(repo, "T-3: far", {F: FAR})
    monkeypatch.setattr(commit_records, "MOST_CONTENT", len(BASE + WORK + FAR) - 1)
    monkeypatch.setattr(commit_records, "hunks", lambda *a: pytest.fail("compared"))
    refused(repo, rev, "bytes is more than the")


def test_content_at_the_limit_is_compared(repo, monkeypatch):
    rev = reviewed(repo)
    commit(repo, "T-3: far", {F: FAR})
    monkeypatch.setattr(commit_records, "MOST_CONTENT", len(BASE + WORK + FAR))
    assert stale(repo, rev) is None


def test_a_configuration_over_the_limit_is_unreadable(repo, monkeypatch):
    commit(repo, "T-1: a", {".framework.yaml": "a: b\n" * 1000})
    rev = reviewed(repo)
    commit(repo, "T-3: unrelated", {Z: "1\n"})
    assert stale(repo, rev) is None
    monkeypatch.setattr(commit_records, "MOST_CONTENT", 4999)
    refused(repo, rev, "bytes is more than the")


def test_of_a_large_binary_file_only_the_start_is_read(repo, monkeypatch):
    """That it is not text is all there is to know: it is no longer the same, and no limit on content is met."""
    big = "\0" + "x" * 4_000_000
    commit(repo, "T-1: a", {F: big})
    rev = commit(repo, f"{TID}: work", {F: big + "y"}, who=MINE)
    commit(repo, "T-3: other", {F: big + "z"})
    monkeypatch.setattr(commit_records, "MOST_CONTENT", 1000)
    read, real = [], commit_records.answer
    monkeypatch.setattr(commit_records, "answer", lambda *a, **kw: read.append(real(*a, **kw)) or read[-1])
    tracemalloc.start()
    try:
        assert "has no lines to compare" in why(repo, rev)
        assert tracemalloc.get_traced_memory()[1] < 3_000_000
    finally:
        tracemalloc.stop()
    assert max(len(cp.stdout) for cp in read) <= 8001


@pytest.mark.parametrize("size", [0, 5, 8000, 8001, 9000])
def test_the_start_of_a_file(repo, size):
    commit(repo, "T-1: a", {F: "x" * size})
    oid = git(repo, "rev-parse", f"HEAD:{F}")
    assert commit_records.start(repo.path, oid, size, 8000) == b"x" * min(size, 8000)
    for wrong in {size + 1, 7000} if size <= 8000 else {7000}:
        with pytest.raises(commit_records.HistoryRecordError):
            commit_records.start(repo.path, oid, wrong, 8000)
    with pytest.raises(subprocess.CalledProcessError):
        commit_records.start(repo.path, "1" * 40, size, 8000)


def test_out_of_memory_is_unreadable(repo, monkeypatch):
    rev = reviewed(repo)
    commit(repo, "T-3: far", {F: FAR})
    monkeypatch.setattr(vl, "_listing", lambda *a: (_ for _ in ()).throw(MemoryError()))
    refused(repo, rev, "memory")


# ── a listing of paths that came with a warning ──────────────────────────────


def test_paths_that_came_with_a_warning_are_refused(repo, monkeypatch):
    rev = reviewed(repo)
    commit(repo, "T-3: far", {F: FAR})
    real = subprocess.run

    def run(cmd, *a, **kw):
        cp = real(cmd, *a, **kw)
        if "--stdin" in cmd:
            cp.stderr = b"warning: something was left out\n"
        return cp
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    with pytest.raises(commit_records.HistoryRecordError, match="warned"):
        commit_records.paths(repo.path, [rev])
    refused(repo, rev)


# ── M5: what was not counted is said ─────────────────────────────────────────


def test_the_listing_is_of_the_tasks_own_commits(repo):
    rev = reviewed(repo)
    assert vl.disregarded(repo.path, TID, rev) == [] and vl._disregarded_text(repo.path, TID, rev) == ""
    a = commit(repo, f"{TID}: records", {STATE: "1\n"})
    b = commit(repo, f"{TID}: nothing", {})
    commit(repo, f"T-2: about {TID}", {STATE: "2\n"})
    assert [(c.sha, p) for c, p, own in vl.disregarded(repo.path, TID, rev) if own] == [(b, []), (a, [STATE])]
    assert f"not counted: {b[:9]} (no file), {a[:9]} ({STATE})" in vl._disregarded_text(repo.path, TID, rev)


def test_a_listing_that_cannot_be_read_is_said(repo):
    reviewed(repo)
    assert "could not be read" in vl._disregarded_text(repo.path, TID, "1" * 40)
