"""T-5904 round 8 — what the task made and took away again, a history without anything to compare with, and which
commits are asked about: K1-K3 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import G, H, LONG, Z
from test_t5904_staleness import (BASE, F, MINE, WORK, branch, commit, merged, no_kept_merges,  # noqa: F401
                                  reviewed, stale, why)

from lib import commit_records, task_commits
from lib import verdict_ledger as vl

STATE = ".context/working/x"


# ── K1: a file the task added and then deleted ───────────────────────────────


def added_and_deleted(repo) -> str:
    reviewed(repo)
    commit(repo, f"{TID}: add", {Z: LONG}, who=MINE)
    rev = commit(repo, f"{TID}: remove", {Z: None}, who=MINE)
    commit(repo, "T-3: elsewhere", {H: "1\n"})
    assert stale(repo, rev) is None                     # it is still away
    return rev


@pytest.mark.parametrize("text", [LONG, "another\n"], ids=["the same", "another text"])
@pytest.mark.parametrize("how", ["mention", "unrelated", "merge"])
def test_a_file_the_task_made_and_deleted_is_there_again(repo, how, text):
    rev = added_and_deleted(repo)
    if how == "merge":
        merged(repo, branch(repo, rev, "T-3: aside", {Z: text}))
    else:
        commit(repo, f"T-2: bring back what {TID} dropped" if how == "mention" else "T-3: a file", {Z: text})
    said = why(repo, rev)
    assert Z in said and (f"names {TID}" if how == "mention" else "took away, is there again") in said


def test_a_mention_that_brought_it_back_counts_when_it_is_away_again(repo):
    rev = added_and_deleted(repo)
    sha = commit(repo, f"T-2: bring back what {TID} dropped", {Z: LONG})
    commit(repo, "T-3: away", {Z: None})
    assert f"commit {sha[:9]}" in why(repo, rev)


def test_a_file_made_and_deleted_is_all_the_task_did(repo):
    """Then that is the reviewed change, and there is something to compare with."""
    commit(repo, "T-1: a", {F: BASE})
    commit(repo, f"{TID}: add", {Z: LONG}, who=MINE)
    rev = commit(repo, f"{TID}: remove", {Z: None}, who=MINE)
    commit(repo, "T-3: elsewhere", {H: "1\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: back", {Z: "1\n"})
    assert "is there again" in why(repo, rev)


# ── K2: nothing of the task's that ships ─────────────────────────────────────


@pytest.mark.parametrize("files", [{STATE: "1\n"}, {}], ids=["framework state", "no change"])
def test_own_commits_that_changed_nothing_that_ships_are_nothing_to_compare_with(repo, files):
    commit(repo, "T-1: a", {F: BASE})
    commit(repo, f"{TID}: a record", files, who=MINE)
    rev = commit(repo, f"{TID}: another", files and {STATE: "2\n"}, who=MINE)
    commit(repo, "T-3: a record", {STATE: "3\n"})
    assert stale(repo, rev) is None                     # nothing that ships changed since
    commit(repo, "T-3: elsewhere", {H: "1\n"})
    assert f"no reviewed change of {TID} can be told in the history of reviewed revision {rev[:9]}" in why(repo, rev)


# ── K3: which commits are asked about ────────────────────────────────────────

OWNED = [f"{TID}: x", f"  {TID} : x", f"\n\n{TID}: x", f"{TID}\n: x", f"T-3,\n{TID}: x", f"{TID}, T-3: x",
         f"T-3 & {TID}: x", f"T-3/{TID}: x", f"T-3+{TID}: x", f"T-3 and {TID}: x", f"T-3and{TID}: x",
         f"T-3 and{TID}:x", f"{TID}and T-3: x", f"{TID}:"]


def made(message: str) -> commit_records.Commit:
    who = (b"x", b"x@x")
    return commit_records.Commit("a" * 40, who, who, None, message.encode(), "utf-8")


@pytest.mark.parametrize("message", OWNED)
def test_a_commit_the_task_owns_is_asked_about(message):
    c = made(message)
    assert task_commits.owns(c.subject_bytes, TID)
    assert vl._is_task_work(c, TID) and vl._concerns(c, TID)
    assert TID.encode() in c.body and task_commits.names(c, TID)


@pytest.mark.parametrize("message", [f"fixup! {TID}: x", f"squash\n\n{TID}: x", f"fix({TID}): x", f"T-3: x\n\nafter {TID}",
                                     f"\u00e9{TID}: x"])
def test_a_commit_that_names_the_task_is_asked_about(message):
    assert vl._concerns(made(message), TID)


@pytest.mark.parametrize("message", ["T-3: x", f"{TID}0: x", f"xT-3{TID[2:]}: x", ""])
def test_any_other_commit_is_not(message):
    assert not vl._concerns(made(message), TID) and not vl._is_task_work(made(message), TID)


@pytest.mark.parametrize("message", OWNED[1:])
def test_an_owned_commit_counts_before_and_after_the_review(repo, message):
    commit(repo, "T-1: a", {F: BASE})
    rev = commit(repo, message, {F: WORK}, who=MINE)
    commit(repo, "T-3: elsewhere", {H: "1\n"})
    assert stale(repo, rev) is None                     # its work is found
    sha = commit(repo, message, {G: "1\n"})
    assert f"{TID} work changed after reviewed revision {rev[:9]} (commit {sha[:9]}" in why(repo, rev)


def test_one_question_is_asked_on_both_sides(repo, monkeypatch):
    rev = reviewed(repo)
    sha = commit(repo, "T-3: elsewhere", {H: "1\n"})
    asked, real = set(), vl._concerns
    monkeypatch.setattr(vl, "_concerns", lambda c, tid: (asked.add(c.sha), real(c, tid))[1])
    assert stale(repo, rev) is None
    assert {rev, sha} <= asked
