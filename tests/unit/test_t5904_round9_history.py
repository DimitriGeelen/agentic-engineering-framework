"""T-5904 round 9 — a file the task took away and others brought back before the review, what counts as something to
compare with, and commits of the task after the review that change no file: L1-L3 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import G, H, LONG, Z
from test_t5904_staleness import (BASE, F, MINE, WORK, branch, commit, git, merged, no_kept_merges,  # noqa: F401
                                  reviewed, stale, why)

from lib import verdict_ledger as vl

STATE = ".context/working/x"
OTHERS = LONG + "theirs()\n"
LATER = pytest.mark.parametrize("later", [Z, H], ids=["the file itself", "an unrelated file"])


def start(repo) -> None:
    commit(repo, "T-1: a", {F: BASE, Z: LONG})


def delete(repo) -> str:
    return commit(repo, f"{TID}: remove", {Z: None}, who=MINE)


def unplaced(repo, rev: str) -> frozenset[str]:
    return vl._reviewed_change(repo.path, TID, rev, vl._NOT_WORK, vl._listing(repo.path, rev)).unplaced


def not_kept(repo, rev: str, later: str) -> None:
    """The removal did not stand up to `rev`: the green does until anything that ships changes."""
    assert unplaced(repo, rev) == {Z}
    assert stale(repo, rev) is None
    commit(repo, "T-3: a record", {STATE: "later\n"})
    assert stale(repo, rev) is None
    now = (repo.path / Z).read_text()
    commit(repo, "T-3: later", {later: "later()\n" + now})     # far from anything the task or others changed
    said = why(repo, rev)
    assert f"{Z} did not keep all that {TID}" in said or later == Z and f"{Z} is not as reviewed" in said


# ── L1: a removal that others undid before the review ────────────────────────


@LATER
@pytest.mark.parametrize("text", [LONG, OTHERS], ids=["identical", "other content"])
def test_a_removed_file_that_was_restored(repo, later, text):
    start(repo)
    delete(repo)
    not_kept(repo, commit(repo, "T-3: restore", {Z: text}), later)


@LATER
def test_a_removed_file_that_a_merge_kept(repo, later):
    """A modify/delete conflict, resolved by keeping the file."""
    start(repo)
    side = branch(repo, "HEAD", "T-3: edit", {Z: OTHERS})
    delete(repo)
    git(repo, "merge", "-q", "--no-ff", "--no-commit", side, ok=False)
    assert git(repo, "ls-files", "-u")                  # it is a conflict
    not_kept(repo, commit(repo, "Merge branch 'x'", {Z: OTHERS}), later)


@LATER
@pytest.mark.parametrize("last", [None, OTHERS + "mine()\n"], ids=["removed again", "edited"])
def test_a_removed_file_that_was_restored_between_two_commits_of_the_task(repo, later, last):
    start(repo)
    delete(repo)
    commit(repo, "T-3: restore", {Z: OTHERS})
    rev = commit(repo, f"{TID}: again", {Z: last}, who=MINE)
    assert unplaced(repo, rev) == {Z}
    commit(repo, "T-3: later", {later: LONG + "\n\n\nlater()\n"})
    assert why(repo, rev)


@LATER
def test_the_old_name_of_a_renamed_file_that_was_restored(repo, later):
    start(repo)
    commit(repo, f"{TID}: rename", {Z: None, G: LONG}, who=MINE)
    not_kept(repo, commit(repo, "T-3: restore", {Z: LONG}), later)


def test_a_removal_that_stands_is_kept(repo):
    start(repo)
    rev = delete(repo)
    commit(repo, "T-3: later", {H: "1\n"})
    assert unplaced(repo, rev) == frozenset() and stale(repo, rev) is None


@pytest.mark.parametrize("how", ["in line", "merged with its removal as a parent"])
@pytest.mark.parametrize("text", [LONG, OTHERS], ids=["identical", "other content"])
def test_a_file_the_task_itself_made_again_is_kept(repo, how, text):
    start(repo)
    gone = delete(repo)
    if how == "in line":
        rev = commit(repo, f"{TID}: again", {Z: text}, who=MINE)
    else:                                               # both the removal and what followed it are next to the merge
        rev = merged(repo, branch(repo, gone, f"{TID}: again", {Z: text}, who=MINE))
        assert git(repo, "rev-parse", "HEAD^1") == gone
    commit(repo, "T-3: later", {H: "1\n"})
    assert unplaced(repo, rev) == frozenset() and stale(repo, rev) is None


@LATER
def test_what_the_task_made_again_is_displaced_like_any_work(repo, later):
    """The removal is not asked about then; what followed it is."""
    start(repo)
    gone = delete(repo)
    side = branch(repo, gone, f"{TID}: again", {Z: OTHERS}, who=MINE)
    not_kept(repo, merged(repo, side, {Z: LONG}), later)


@LATER
def test_a_removal_beside_work_of_the_task_on_the_file(repo, later):
    """Neither descends from the other, so both are asked about."""
    start(repo)
    side = branch(repo, "HEAD", f"{TID}: edit", {Z: OTHERS}, who=MINE)
    delete(repo)
    not_kept(repo, merged(repo, side, {Z: OTHERS}), later)


# ── L2: what counts as something to compare with ─────────────────────────────

E1, E2 = ("100644", "1" * 40), ("100644", "2" * 40)


@pytest.mark.parametrize("files, removed, found", [
    ({}, (), False), ({F: ((E1,), E1)}, (), False), ({F: ((E1,), E1), G: ((E2, E2), E2)}, (), False),
    ({F: ((E1, E2), E1)}, (), True), ({F: ((None,), E1)}, (), True), ({F: ((E1,), E1), G: ((E1,), E2)}, (), True),
    ({}, (Z,), True), ({F: ((E1,), E1)}, (Z,), True)])
def test_only_a_difference_is_something_to_compare_with(repo, monkeypatch, files, removed, found):
    rev = reviewed(repo)
    monkeypatch.setattr(vl, "_change_of", lambda *a: vl._Reviewed(files, frozenset(removed), frozenset()))
    assert vl._reviewed_change(repo.path, TID, rev, vl._NOT_WORK, vl._listing(repo.path, rev)).found is found


def test_a_change_without_a_difference_is_stale_after_any_later_one(repo, monkeypatch):
    rev = reviewed(repo)
    same = vl._listing(repo.path, rev)[F]
    monkeypatch.setattr(vl, "_change_of", lambda *a: vl._Reviewed({F: ((same,), same)}, frozenset(), frozenset()))
    commit(repo, "T-3: later", {H: "1\n"})
    assert f"no reviewed change of {TID} can be told" in why(repo, rev)


# ── L3: a commit of the task after the review that changes no file ───────────


@pytest.mark.parametrize("message", [f"{TID}: follow-up", f"fixup! {TID}: work"])
@pytest.mark.parametrize("first", [True, False], ids=["before", "after"])
def test_an_empty_commit_of_the_task_is_stale_with_any_later_change(repo, message, first):
    rev = reviewed(repo)
    if not first:
        commit(repo, "T-3: later", {H: "1\n"})
    sha = commit(repo, message, {})
    if first:
        assert stale(repo, rev) is None                 # all that ships is as it was reviewed
        commit(repo, "T-3: later", {H: "1\n"})
    assert (f"{TID} work changed after reviewed revision {rev[:9]} (commit {sha[:9]} changes no file)"
            in why(repo, rev))


def test_an_empty_commit_of_the_task_when_all_that_ships_is_as_reviewed(repo):
    rev = reviewed(repo)
    commit(repo, f"{TID}: follow-up", {})
    commit(repo, "T-3: there", {F: WORK + "x\n"})
    commit(repo, "T-3: and back", {F: WORK, STATE: "1\n"})
    assert stale(repo, rev) is None


def test_the_records_of_the_task_do_not_count(repo):
    """The commit that records the verdict is one, so no green would ever stand otherwise."""
    rev = reviewed(repo)
    commit(repo, f"{TID}: the verdict", {STATE: "1\n"}, who=MINE)
    commit(repo, "T-3: later", {H: "1\n"})
    assert stale(repo, rev) is None


def test_an_empty_commit_that_only_names_the_task_does_not_count(repo):
    rev = reviewed(repo)
    commit(repo, f"T-2: note\n\nabout {TID}", {})
    commit(repo, "T-3: later", {H: "1\n"})
    assert stale(repo, rev) is None
