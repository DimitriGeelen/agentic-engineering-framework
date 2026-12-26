"""T-5904 round 6 — answers of git that are missing, short or limited: H4-H7 (task file)."""
from __future__ import annotations

import subprocess

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, LONG, Z, answering
from test_t5904_staleness import (F, FAR, G, MINE, WORK, commit, git, no_kept_merges,  # noqa: F401
                                  reviewed, stale, why)

from lib import commit_records
from lib import verdict_ledger as vl


def unreadable(repo, rev: str) -> str:
    got = stale(repo, rev)
    assert got and got[0] == "stale-review" and isinstance(got[1], vl.Unreadable), got
    return got[1]


# ── H4: an object that is not there ──────────────────────────────────────────


@pytest.mark.parametrize("mode", ["100644", "100755", "120000", "160000"])
def test_only_what_a_submodule_points_at_may_be_missing(repo, mode):
    gone = "e" * 40
    if mode == "160000":
        assert commit_records.sizes(repo.path, [(mode, gone)]) == {gone: 0}
        return
    for entries in ([(mode, gone)], [(mode, gone), ("160000", gone)]):
        with pytest.raises(commit_records.HistoryRecordError, match="is not in the repository"):
            commit_records.sizes(repo.path, entries)


def test_a_file_whose_content_is_missing_is_unreadable(repo):
    """What git would look for moves in is not there; no candidate is dropped in silence."""
    reviewed(repo)
    rev = commit(repo, "T-3: copy, and go on", {F: FAR, G: WORK, H: LONG})
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None
    vl._REVIEWED.clear(), vl._MOVES.clear(), vl._HOLDS.clear()
    oid = git(repo, "rev-parse", f"{rev}:{H}")
    (repo.path / ".git/objects" / oid[:2] / oid[2:]).unlink()
    unreadable(repo, rev)
    with pytest.raises(commit_records.HistoryRecordError, match="is not in the repository"):
        vl._copies(repo.path, f"{rev}^", rev, {F: vl._listing(repo.path, f"{rev}^")[F]}, vl._listing(repo.path, rev))


# ── H5: one answer for each commit ───────────────────────────────────────────


@pytest.mark.parametrize("change", [lambda got: got[:-1], lambda got: [*got, []], lambda got: []],
                         ids=["one short", "one too many", "none"])
def test_paths_for_another_number_of_commits_are_refused(repo, monkeypatch, change):
    rev = reviewed(repo)
    sha = commit(repo, f"{TID}: more", {F: FAR}, who=MINE)
    listed = commit_records.read(repo.path, [rev, sha])
    real = commit_records.paths
    monkeypatch.setattr(commit_records, "paths", lambda *a, **kw: change(real(*a, **kw)))
    with pytest.raises(vl.HistoryUnreadable, match="got the paths of"):
        vl._commit_paths(repo.path, listed)
    unreadable(repo, rev)


def test_a_short_answer_about_the_work_before_the_review_is_unreadable(repo, monkeypatch):
    rev = reviewed(repo)
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None
    vl._REVIEWED.clear()
    real = commit_records.paths
    monkeypatch.setattr(commit_records, "paths", lambda *a, **kw: real(*a, **kw)[:-1])
    unreadable(repo, rev)


def test_a_changed_file_that_is_listed_nowhere_is_unreadable(repo, monkeypatch):
    reviewed(repo)
    rev = commit(repo, f"{TID}: far", {F: FAR}, who=MINE)
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None
    vl._REVIEWED.clear()
    answering(monkeypatch, lambda out: b"", "--literal-pathspecs", "ls-tree")
    unreadable(repo, rev)


# ── H6: what can go wrong is a refusal ───────────────────────────────────────


@pytest.mark.parametrize("cause", ["a long command", "the environment"])
def test_a_git_read_that_cannot_be_started_raises_what_it_says(repo, monkeypatch, cause):
    if cause == "the environment":
        monkeypatch.setenv("GIT_CONFIG_COUNT", "many")
    with pytest.raises(vl.HistoryUnreadable):
        vl._git_raw(repo.path, "log", *(["x" * 140_000] if cause == "a long command" else []))


FORCED = [OSError(7, "Argument list too long"), PermissionError(13, "no"), FileNotFoundError(2, "git"),
          subprocess.TimeoutExpired(["git"], 1), subprocess.CalledProcessError(128, ["git"]),
          commit_records.HistoryRecordError("x"), vl.HistoryUnreadable("x"), vl.Unmatchable("x"),
          ValueError("embedded null byte"), UnicodeDecodeError("ascii", b"\xff", 0, 1, "x")]


@pytest.mark.parametrize("where", ["_git_raw", "_commits", "_commit_paths", "_entries", "_reviewed_change", "_not_at",
                                   "_in_line", "_naming"])
def test_whatever_is_raised_is_a_refusal(repo, monkeypatch, where):
    rev = reviewed(repo)
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None
    for error in FORCED:
        vl._REVIEWED.clear()

        def fail(*a, _error=error, **kw):
            raise _error
        with monkeypatch.context() as m:
            m.setattr(vl, where, fail)
            unreadable(repo, rev)


def test_a_revision_that_cannot_be_an_argument_is_a_refusal(repo):
    reviewed(repo)
    unreadable(repo, "a\0b")


# ── H7: how many files git compares ──────────────────────────────────────────


@pytest.mark.parametrize("config", ["diff.renameLimit", "merge.renameLimit"])
def test_a_configured_limit_does_not_hide_a_move(repo, config):
    """Several files, none of them moved as it was, so git has to compare each with each."""
    texts = {i: "".join(f"{i} value {n} {n * i}\n" for n in range(40)) for i in range(1, 6)}
    old = commit(repo, "T-1: a", {f"src/{i}.py": t for i, t in texts.items()})
    new = commit(repo, "T-3: move", {f"src/{i}.py": None for i in texts}
                 | {f"lib/m{i}.py": t + "end\n" for i, t in texts.items()})
    git(repo, "config", config, "1")
    want = {(f"src/{i}.py", f"lib/m{i}.py") for i in texts}
    plain = git(repo, "diff", "-M", "--name-status", "--diff-filter=R", old, new)
    assert bool(plain) is (config != "diff.renameLimit")        # git itself would have skipped it
    assert set(commit_records.moves(repo.path, old, new)) == want
    assert set(commit_records.moves(repo.path, old, new, unchanged=True)) == want


def test_a_configured_limit_does_not_hide_a_copy_made_before_the_review(repo):
    texts = {i: "".join(f"{i} value {n} {n * i}\n" for n in range(40)) for i in range(1, 6)}
    git(repo, "config", "diff.renameLimit", "1")
    commit(repo, "T-1: a", {f"src/{i}.py": t for i, t in texts.items()})
    commit(repo, f"{TID}: work", {f"src/{i}.py": "work()\n" + t for i, t in texts.items()}, who=MINE)
    rev = commit(repo, "T-3: copy, and go on", {f"src/{i}.py": "work()\n" + t + "x\n" for i, t in texts.items()}
                 | {f"lib/{i}.py": "work()\n" + t + "end\n" for i, t in texts.items()})
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: drop", {"lib/3.py": texts[3] + "end\n"})
    assert "lib/3.py no longer has" in why(repo, rev)
