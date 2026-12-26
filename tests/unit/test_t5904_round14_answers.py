"""T-5904 round 14 — every git call of the staleness answer is ended with what it started, a group is only ended while its
id is its own, and text that does not decode is a refusal: R3, R4, R5 (task file)."""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import time

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round12_answers import needs_proc, pipes, refused, two_places
from test_t5904_round13_answers import child, ended, fake_git  # noqa: F401
from test_t5904_staleness import F, MINE, WORK, commit, no_kept_merges, reviewed  # noqa: F401

from lib import commit_records
from lib import verdict_ledger as vl

# ── R3: the short answers ────────────────────────────────────────────────────


def in_time(monkeypatch, seconds: int = 2) -> None:
    """No git call may take longer."""
    real = commit_records._run
    monkeypatch.setattr(commit_records, "_run", lambda cmd, *a, **kw: real(cmd, *a, **{**kw, "timeout": seconds}))


CALLS = pytest.mark.parametrize("only, ask", [
    ("merge-base --is-ancestor", lambda at: vl._git_out(at, "merge-base", "--is-ancestor", "HEAD~1", "HEAD")),
    ("merge-base --octopus", lambda at: commit_records.common_ancestor(at, ["HEAD~1", "HEAD"])),
    ("rev-parse -q --verify HEAD", commit_records.require_complete_history),
], ids=["_git_out", "common_ancestor", "HEAD"])
THEN = pytest.mark.parametrize("then", ["exit 0", "wait"], ids=["git ended", "git did not"])


@needs_proc
@CALLS
@THEN
def test_a_short_answer_that_is_held_open(repo, tmp_path, monkeypatch, child, only, ask, then):
    two_places(repo)
    before, began = pipes(), time.monotonic()
    fake_git(monkeypatch, tmp_path, child, then, only=only)
    in_time(monkeypatch)
    with pytest.raises(subprocess.TimeoutExpired):
        ask(repo.path)
    assert time.monotonic() - began < 20
    assert ended(child) and pipes() == before


@needs_proc
@CALLS
def test_it_is_the_typed_reason(repo, tmp_path, monkeypatch, child, only, ask):
    rev = two_places(repo)
    fake_git(monkeypatch, tmp_path, child, "exit 0", only=only)
    in_time(monkeypatch)
    assert "timed out" in refused(repo, rev)
    assert ended(child)


# ── R4: text that does not decode ────────────────────────────────────────────


@pytest.mark.parametrize("at_review", [True, False], ids=["at the review", "since"])
def test_a_framework_yaml_that_is_not_utf_8_is_a_refusal(repo, at_review):
    bad = b"RELEASE_ARTIFACT_PATHS: dist/caf\xe9/\n"
    (repo.path / ".framework.yaml").write_bytes(bad if at_review else b"PORT: 1\n")
    rev = reviewed(repo)
    (repo.path / ".framework.yaml").write_bytes(b"PORT: 1\n" if at_review else bad)
    commit(repo, "T-3: on", {"other.py": "1\n"})
    with pytest.raises(vl.UndecodableOutput):
        vl.declared_release_artifacts(repo.path, rev if at_review else "HEAD")
    assert "git cannot say" in refused(repo, rev)


def test_what_it_derives_from():
    assert issubclass(vl.UndecodableOutput, vl.HistoryUnreadable)
    assert issubclass(vl.UndecodableOutput, commit_records.HistoryRecordError)


# ── R5: whose group it is ────────────────────────────────────────────────────


@pytest.fixture
def signalled(monkeypatch) -> list[bool]:
    """For each group that is ended: whether its leader is still there, a child of ours that nobody has reaped."""
    got: list[bool] = []
    real = os.killpg

    def killpg(group, sig):
        try:
            got.append(sig == signal.SIGKILL and os.waitid(os.P_PID, group, os.WEXITED | os.WNOWAIT | os.WNOHANG) is not False)
        except ChildProcessError:
            got.append(False)
        real(group, sig)
    monkeypatch.setattr(os, "killpg", killpg)
    return got


HELD = commit_records.HistoryRecordError


@needs_proc
@pytest.mark.skipif(not shutil.which("setsid"), reason="no setsid")
@THEN
@pytest.mark.parametrize("session", ["", "setsid"], ids=["in the group", "left it"])
def test_a_group_is_ended_before_git_is_reaped(repo, tmp_path, monkeypatch, child, signalled, then, session):
    fake_git(monkeypatch, tmp_path, child, then, session=session)
    with pytest.raises((HELD, subprocess.TimeoutExpired)):
        commit_records.answer(repo.path, ["version"], timeout=2)
    assert signalled == [True]


@needs_proc
def test_no_group_is_ended_once_git_is_reaped(repo, tmp_path, monkeypatch, child, signalled):
    fake_git(monkeypatch, tmp_path, child, "exit 0")

    def communicate(self, *a, **kw):
        os.waitpid(self.pid, 0)
        self.returncode = 0
        raise KeyboardInterrupt
    monkeypatch.setattr(subprocess.Popen, "communicate", communicate)
    with pytest.raises(HELD, match="still holds its answer open"):
        commit_records.answer(repo.path, ["version"])
    assert signalled == []


@needs_proc
def test_no_group_is_ended_when_the_end_of_git_cannot_be_seen(repo, tmp_path, monkeypatch, child, signalled):
    """A system without `waitid`: the answer is refused all the same."""
    fake_git(monkeypatch, tmp_path, child, "exit 0")
    monkeypatch.delattr(os, "waitid")
    with pytest.raises(HELD, match="still holds its answer open"):
        commit_records.answer(repo.path, ["version"])
    assert signalled == []


@needs_proc
def test_an_interrupt_while_it_is_held_ends_the_group(repo, tmp_path, monkeypatch, child, signalled):
    fake_git(monkeypatch, tmp_path, child, "exit 0")
    real, asked = commit_records._End.held, []

    def held(self):
        asked.append(1)
        if len(asked) == 1:
            raise KeyboardInterrupt
        return real(self)
    monkeypatch.setattr(commit_records._End, "held", held)
    with pytest.raises(KeyboardInterrupt):
        commit_records.answer(repo.path, ["version"])
    assert signalled == [True] and ended(child)


def test_nothing_is_signalled_when_git_just_answers(repo, signalled):
    assert commit_records.answer(repo.path, ["version"]).stdout.startswith(b"git version")
    assert vl._git_out(repo.path, "version")[0] == 0
    assert signalled == []
