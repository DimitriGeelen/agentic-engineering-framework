"""T-5904 round 8 — what the environment says about differences, answers that cannot be read, and the whole id of the
reviewed revision: K4-K6 (task file)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import G, Z
from test_t5904_round6_answers import unreadable
from test_t5904_staleness import (BASE, F, FAR, MINE, WORK, commit, git, no_kept_merges,  # noqa: F401
                                  reviewed, stale, why)

from lib import commit_records
from lib import verdict_ledger as vl


# ── K4: lines around a difference ────────────────────────────────────────────


@pytest.mark.parametrize("value", ["-u3", "--unified=9", "-u0"])
def test_the_environment_does_not_widen_a_difference(repo, monkeypatch, value):
    rev = reviewed(repo)
    commit(repo, "T-3: far", {F: FAR})
    a, b = (git(repo, "rev-parse", f"{r}:{F}") for r in (rev, "HEAD"))
    want = commit_records.hunks(repo.path, a, b)
    monkeypatch.setenv("GIT_DIFF_OPTS", value)
    assert "GIT_DIFF_OPTS" not in commit_records.env()
    assert commit_records.hunks(repo.path, a, b) == want
    assert stale(repo, rev) is None


# ── K5: an answer that cannot be read ────────────────────────────────────────


def test_what_cannot_be_read_is_a_failed_run():
    assert commit_records.HistoryRecordError.__mro__[1] is subprocess.SubprocessError
    assert issubclass(commit_records.HistoryRecordError, vl.RUN_ERRORS)
    assert not issubclass(commit_records.HistoryRecordError, vl.HistoryUnreadable)


def later_work(repo) -> str:
    """A review and a change after it for which each of the readers below is asked."""
    reviewed(repo)
    rev = commit(repo, "T-3: copy, and go on", {F: FAR, G: WORK})
    commit(repo, "T-3: more", {G: FAR, Z: "1\n"})
    return rev


@pytest.mark.parametrize("reader, answer", [
    ("common_ancestor", b""), ("common_ancestor", b"nonsense\n"),
    ("sizes", b""), ("sizes", b"nonsense\n"),
    ("moves", b"R100\0a"), ("moves", b"X\0a\0b\0"),
    ("hunks", b""), ("hunks", b"nonsense\n")])
def test_a_malformed_answer_is_the_typed_refusal(repo, monkeypatch, reader, answer):
    rev = later_work(repo)
    assert stale(repo, rev) is None
    vl._REVIEWED.clear(), vl._MOVES.clear(), vl._HOLDS.clear()
    raised, real, run = [], getattr(commit_records, reader), subprocess.run

    def answered(cmd, *a, **kw):
        cp = run(cmd, *a, **kw)
        return cp if "rev-parse" in cmd else subprocess.CompletedProcess(cmd, 0, answer, b"")

    def asked(*a, **kw):                                # only what this reader is told is malformed
        with monkeypatch.context() as m:
            m.setattr(subprocess, "run", answered)
            m.setattr(commit_records, "_run", answered)
            try:
                return real(*a, **kw)
            except Exception as e:
                raised.append(type(e))
                raise
    monkeypatch.setattr(commit_records, reader, asked)
    unreadable(repo, rev)
    assert raised == [commit_records.HistoryRecordError]


def test_it_is_caught_by_name(repo, monkeypatch):
    """Whatever it derives from."""
    rev = later_work(repo)
    other = type("HistoryRecordError", (Exception,), {})
    monkeypatch.setattr(commit_records, "HistoryRecordError", other)

    def fail(*a, **kw):
        raise other("x")
    monkeypatch.setattr(vl, "_stale_since", fail)
    unreadable(repo, rev)


# ── K6: the whole id ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("n", [4, 7, 12, 39])
def test_the_start_of_an_id_is_refused(repo, n):
    rev = reviewed(repo)
    assert stale(repo, rev) is None
    assert "not the whole id of a commit" in unreadable(repo, rev[:n])


def test_a_branch_named_like_the_start_of_its_own_commit_is_refused(repo):
    rev = reviewed(repo)
    git(repo, "branch", rev[:7])
    assert "not the whole id of a commit" in unreadable(repo, rev[:7])


def test_a_branch_named_like_a_whole_id_does_not_stand_for_it(repo):
    """git warns about such a name, and a read that warns is refused."""
    rev = reviewed(repo)
    git(repo, "update-ref", "refs/heads/" + "a" * 40, rev)
    unreadable(repo, "a" * 40)
    commit(repo, "T-3: undo", {F: BASE})
    assert "no longer has" in why(repo, rev)
    git(repo, "update-ref", f"refs/heads/{rev}", "HEAD")
    unreadable(repo, rev)


@pytest.mark.parametrize("n", [41, 63, 64])
def test_a_longer_id_is_refused(repo, n):
    rev = reviewed(repo)
    unreadable(repo, rev + "0" * (n - len(rev)))


def test_in_a_repository_of_longer_ids_the_start_of_one_is_refused(tmp_path):
    def run(*args):
        return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *args], cwd=tmp_path, check=True,
                              capture_output=True, text=True).stdout.strip()
    try:
        run("init", "-q", "--object-format=sha256")
    except subprocess.CalledProcessError:
        pytest.skip("this git has no sha256 repositories")
    run("commit", "-q", "--allow-empty", "-m", f"{TID}: x")
    rev = run("rev-parse", "HEAD")
    assert len(rev) == 64
    base = vl._Base(tmp_path, TID, "")
    assert vl._stale_fault(base, {"revision": rev}) is None
    got = vl._stale_fault(base, {"revision": rev[:40]})
    assert isinstance(got[1], vl.Unreadable) and "names another commit" in got[1]


def test_every_recorded_revision_is_a_whole_id():
    ledger = Path(__file__).resolve().parents[2] / vl.VERDICTS
    if not ledger.is_file():
        pytest.skip("no ledger here")
    rows = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert not [r["revision"] for r in rows if r.get("revision") and not vl._REVISION_RE.fullmatch(r["revision"])]
