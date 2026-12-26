"""T-5904 round 13 — nothing stays open when a reader cannot be made, and nobody waits without end for what git started:
Q2, Q3 (task file)."""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import threading
import time

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round12_answers import needs_proc, pipes, refused, two_places
from test_t5904_staleness import no_kept_merges, why  # noqa: F401

from lib import commit_records

# ── Q2: the reader is not even made ──────────────────────────────────────────


def no_reader(monkeypatch, fault: BaseException) -> None:
    def init(self, *a, **kw):
        raise fault
    monkeypatch.setattr(threading.Thread, "__init__", init)


FAULTS = pytest.mark.parametrize("fault", [MemoryError(), RuntimeError("x")], ids=lambda e: type(e).__name__)


@FAULTS
def test_no_reader_is_the_typed_reason(repo, monkeypatch, fault):
    rev = two_places(repo)
    no_reader(monkeypatch, fault)
    refused(repo, rev)


@needs_proc
@pytest.mark.parametrize("fault", [MemoryError(), RuntimeError("x"), KeyboardInterrupt()],
                         ids=lambda e: type(e).__name__)
def test_no_reader_leaves_no_pipe_open(repo, monkeypatch, fault):
    before = pipes()
    no_reader(monkeypatch, fault)
    for _ in range(3):
        with pytest.raises(commit_records.HistoryRecordError if isinstance(fault, RuntimeError) else type(fault)):
            commit_records.answer(repo.path, ["version"])
    assert pipes() == before


# ── Q3: something git started holds the answer open ──────────────────────────


@pytest.fixture
def child(tmp_path):
    """Where a fake git writes the id of the process it leaves behind; that one is ended after the test."""
    at = tmp_path / "child"
    yield at
    if at.exists():
        try:
            os.kill(int(at.read_text()), signal.SIGKILL)
        except ProcessLookupError:
            pass


def fake_git(monkeypatch, tmp_path, child, then: str, only: str = "", session: str = "") -> None:
    """git leaves a sleeping process that holds its stdout, says something, and goes on with `then`; with `only`, just
    when that is among its arguments, and is the real one else."""
    real = shutil.which("git")
    at = tmp_path / "bin"
    at.mkdir()
    other = f'case " $* " in *" {only} "*) ;; *) exec {real} "$@";; esac' if only else ""
    (at / "git").write_text(f"#!/bin/sh\n{other}\n{session} sh -c 'echo $$ > {child}; exec sleep 300' 2>/dev/null &\n"
                            f"while ! [ -s {child} ]; do sleep 0.02; done\necho said\n{then}\n")
    (at / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{at}:{os.environ['PATH']}")
    monkeypatch.setattr(commit_records, "_REST", 1)


def ended(child) -> bool:
    """Whether the process left behind ends, soon."""
    pid = int(child.read_text())
    for _ in range(100):
        try:
            os.kill(pid, 0)
            with open(f"/proc/{pid}/stat") as f:        # ended, and nobody has asked how yet
                if f.read().rsplit(")", 1)[1].split()[0] == "Z":
                    return True
        except (ProcessLookupError, FileNotFoundError):
            return True
        time.sleep(0.05)
    return False


@needs_proc
def test_git_that_does_not_end_is_ended_with_what_it_started(repo, tmp_path, monkeypatch, child):
    before, began = pipes(), time.monotonic()
    fake_git(monkeypatch, tmp_path, child, "wait")
    with pytest.raises(subprocess.TimeoutExpired):
        commit_records.answer(repo.path, ["version"], timeout=2)
    assert time.monotonic() - began < 20
    assert ended(child) and pipes() == before


@needs_proc
def test_git_that_ended_and_left_something_behind_gave_no_answer(repo, tmp_path, monkeypatch, child):
    before, began = pipes(), time.monotonic()
    fake_git(monkeypatch, tmp_path, child, "exit 0")
    with pytest.raises(commit_records.HistoryRecordError, match="still holds its answer open"):
        commit_records.answer(repo.path, ["version"], timeout=60)
    assert time.monotonic() - began < 20
    assert ended(child) and pipes() == before


@needs_proc
@pytest.mark.skipif(not shutil.which("setsid"), reason="no setsid")
@pytest.mark.parametrize("then", ["exit 0", "wait"], ids=["git ended", "git did not"])
def test_what_left_the_group_is_not_waited_for(repo, tmp_path, monkeypatch, child, then):
    began = time.monotonic()
    fake_git(monkeypatch, tmp_path, child, then, session="setsid")
    with pytest.raises(commit_records.HistoryRecordError, match="still holds its answer open"):
        commit_records.answer(repo.path, ["version"], timeout=2)
    assert time.monotonic() - began < 20


@needs_proc
def test_it_is_the_typed_reason(repo, tmp_path, monkeypatch, child):
    rev = two_places(repo)
    fake_git(monkeypatch, tmp_path, child, "exit 0", only="-U0")
    refused(repo, rev)
    assert ended(child)


@needs_proc
def test_an_interrupt_ends_git_too(repo, tmp_path, monkeypatch, child):
    fake_git(monkeypatch, tmp_path, child, "wait")
    real = subprocess.Popen.communicate

    def communicate(self, *a, **kw):
        while not (child.exists() and child.read_text().strip()):
            time.sleep(0.02)
        raise KeyboardInterrupt
    monkeypatch.setattr(subprocess.Popen, "communicate", communicate)
    with pytest.raises(KeyboardInterrupt):
        commit_records.answer(repo.path, ["version"])
    monkeypatch.setattr(subprocess.Popen, "communicate", real)
    assert ended(child)


def test_git_is_in_a_group_of_its_own_and_answers_as_before(repo, monkeypatch):
    cp = commit_records.answer(repo.path, ["hash-object", "--stdin"], b"x\n")
    assert cp.returncode == 0 and cp.stdout == b"587be6b4c3f93f93c489c0111bba5596147a26cb\n" and cp.stderr == b""
    assert cp.group != os.getpgrp()
    cp = commit_records.answer(repo.path, ["cat-file", "blob", "0" * 40])
    assert cp.returncode == 128 and cp.stdout == b"" and cp.stderr


def test_nothing_is_fetched_to_answer(monkeypatch):
    monkeypatch.setenv("GIT_NO_LAZY_FETCH", "0")
    assert commit_records.env()["GIT_NO_LAZY_FETCH"] == "1"
