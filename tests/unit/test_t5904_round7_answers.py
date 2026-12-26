"""T-5904 round 7 — what a recorded revision may be, and files that became directories: J3, J4 (task file)."""
from __future__ import annotations

import hashlib
import subprocess

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import LONG, Z, answering
from test_t5904_round6_answers import unreadable
from test_t5904_staleness import (BASE, F, FAR, G, MINE, WORK, commit, git, no_kept_merges,  # noqa: F401
                                  reviewed, stale, why)

from lib import verdict_ledger as vl


# ── J3: the form of the recorded revision ────────────────────────────────────


@pytest.mark.parametrize("later", [True, False], ids=["a change after it", "nothing after it"])
@pytest.mark.parametrize("rev", ["HEAD", "main", "HEAD~0", "@", "refs/heads/main", "", "abc", "v1", "g" * 40, "0" * 65,
                                 "main\n", "--all"])
def test_a_revision_that_is_not_an_id_is_refused(repo, rev, later):
    reviewed(repo)
    git(repo, "tag", "v1")
    if later:
        commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert "not the id of a commit" in unreadable(repo, rev)


def test_an_id_in_another_case_or_with_an_end_of_line_is_refused(repo):
    rev = reviewed(repo)
    for form in (rev.upper() if rev.upper() != rev else rev + "A", rev + "\n", f"{rev}^", f" {rev}"):
        assert "not the id of a commit" in unreadable(repo, form)


def test_a_branch_whose_name_looks_like_an_id_is_refused(repo):
    reviewed(repo)
    git(repo, "branch", "beef0")
    commit(repo, "T-3: undo", {F: BASE})
    assert "another commit" in unreadable(repo, "beef0")


def test_the_id_of_a_tag_is_refused(repo):
    reviewed(repo)
    git(repo, "tag", "-a", "v1", "-m", "x")
    assert "another commit" in unreadable(repo, git(repo, "rev-parse", "v1"))


@pytest.mark.parametrize("n", [7, 12, 39])
def test_an_abbreviated_id_is_the_commit_it_names(repo, n):
    commit(repo, "T-1: b", {G: LONG})
    rev = reviewed(repo)
    assert stale(repo, rev[:n]) is None
    commit(repo, "T-3: far", {F: FAR})
    assert stale(repo, rev[:n]) is None
    commit(repo, "T-3: undo", {F: BASE})
    assert why(repo, rev[:n]) == why(repo, rev)


def test_an_abbreviation_of_two_commits_is_refused(repo):
    rev = reviewed(repo)
    if len(rev) != 40:
        pytest.skip("another object format")
    raw = subprocess.run(["git", "cat-file", "commit", rev], cwd=repo.path, capture_output=True, check=True).stdout
    twin = next(b for i in range(3_000_000) if hashlib.sha1(
        b"commit %d\0" % len(b := raw + b"%d\n" % i) + b).hexdigest()[:4] == rev[:4])
    assert stale(repo, rev[:4]) is None
    subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin"], cwd=repo.path, input=twin, check=True,
                   capture_output=True)
    unreadable(repo, rev[:4])
    assert stale(repo, rev) is None


def test_the_reviewed_revision_missing_from_its_own_history_is_unreadable(repo, monkeypatch):
    reviewed(repo)
    rev = commit(repo, "T-3: far", {F: FAR})
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    real = vl.commit_records.ids_with_parents
    monkeypatch.setattr(vl.commit_records, "ids_with_parents", lambda *a: [r for r in real(*a) if r[0] != rev])
    unreadable(repo, rev)


# ── J4: a file where there was a directory, and the other way round ──────────


def test_what_lies_below_a_path_that_was_asked_for_is_left_out(repo):
    commit(repo, "T-1: a", {"src/a/b.py": "1\n", "src/a/c.py": "1\n", "src/a/d/e.py": "1\n", "src/ab": "1\n"})
    assert vl._entries(repo.path, "HEAD", ["src/a", "src/a/b.py"]).keys() == {"src/a/b.py"}
    assert vl._entries(repo.path, "HEAD", ["src/a", "src/a/d/e.py", "src/ab"]).keys() == {"src/a/d/e.py", "src/ab"}


@pytest.mark.parametrize("row", ["src/ab", "src/a.py", "src", "other"])
def test_any_other_path_that_was_not_asked_for_is_refused(repo, monkeypatch, row):
    commit(repo, "T-1: a", {"src/a/b.py": "1\n"})
    extra = f"100644 blob {'a' * 40}\t{row}\0".encode()
    answering(monkeypatch, lambda out: out + extra, "--literal-pathspecs", "ls-tree")
    with pytest.raises(vl.HistoryUnreadable, match="not asked for"):
        vl._entries(repo.path, "HEAD", ["src/a", "src/a/b.py"])


def test_a_file_that_became_a_directory_others_add_to(repo):
    commit(repo, "T-1: a", {F: BASE})
    commit(repo, f"{TID}: work", {F: WORK, "src/p": "1\n"}, who=MINE)
    commit(repo, f"{TID}: away", {"src/p": None}, who=MINE)
    commit(repo, f"{TID}: a package", {"src/p/b.py": "1\n"}, who=MINE)
    commit(repo, "T-3: a sibling", {"src/p/c.py": "1\n"})
    rev = commit(repo, f"{TID}: not needed", {"src/p/b.py": None}, who=MINE)
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None


def test_a_directory_others_had_files_in_that_became_a_file(repo):
    commit(repo, "T-1: a", {"src/p/b.py": BASE, "src/p/c.py": LONG})
    commit(repo, f"{TID}: not needed", {"src/p/b.py": None}, who=MINE)
    commit(repo, "T-3: away", {"src/p/c.py": None})
    (repo.path / "src/p").rmdir()
    commit(repo, "T-3: one file", {"src/p": BASE})
    rev = commit(repo, f"{TID}: work", {"src/p": WORK}, who=MINE)
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: undo", {"src/p": BASE})
    assert "src/p is not as reviewed" in why(repo, rev)
