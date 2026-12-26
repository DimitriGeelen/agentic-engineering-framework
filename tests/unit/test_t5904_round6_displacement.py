"""T-5904 round 6 — work of the task that others displaced before the review, and work after it: H1-H3 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, LONG, Z
from test_t5904_staleness import (BASE, F, FAR, G, MINE, WORK, branch, commit, git, merged,  # noqa: F401
                                  no_kept_merges, reviewed, stale, why)

from lib import verdict_ledger as vl

LINES = [f"line {i}\n" for i in range(200)]
BLOCK = [f"check_{i}()\n" for i in range(12)]                       # what the task adds, at line 20
WITH = [*LINES[:20], *BLOCK, *LINES[20:]]
BOTH = [*WITH[:150], "more()\n", *WITH[150:]]                       # and what it adds later, far away
ONLY_MORE = [*LINES[:138], "more()\n", *LINES[138:]]


def text(lines: list[str]) -> str:
    return "".join(lines)


def displaced(repo, rev: str, path: str = F) -> None:
    """Nothing is wrong at `rev`, nor after a record; any other change makes the green stale, because of `path`."""
    assert stale(repo, rev) is None
    commit(repo, "T-3: a record", {".context/working/x": "1\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: elsewhere", {Z: "elsewhere\n"})
    assert f"{path} did not keep all that {TID}" in why(repo, rev)


# ── H1: work that is not in its place any more ───────────────────────────────


@pytest.mark.parametrize("files", [{H: text(BLOCK)}, {G: LONG + text(BLOCK)}, {}],
                         ids=["a small new file", "a file that was there", "nowhere"])
def test_a_part_that_others_took_out_before_the_review(repo, files):
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    commit(repo, f"{TID}: work", {F: text(WITH)}, who=MINE)
    displaced(repo, commit(repo, "T-3: split", {F: text(LINES), **files}))


@pytest.mark.parametrize("renamed", [True, False])
def test_only_the_later_of_two_changes_is_left(repo, renamed):
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    commit(repo, f"{TID}: check", {F: text(WITH)}, who=MINE)
    commit(repo, f"{TID}: more", {F: text(BOTH)}, who=MINE)
    to = {F: None, H: text(ONLY_MORE)} if renamed else {F: text(ONLY_MORE)}
    displaced(repo, commit(repo, "T-3: split", {**to, G: LONG + text(BLOCK)}))


def test_the_earlier_change_is_gone_before_the_later_one(repo):
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    commit(repo, f"{TID}: check", {F: text(WITH)}, who=MINE)
    commit(repo, "T-3: split", {F: text(LINES), G: LONG + text(BLOCK)})
    displaced(repo, commit(repo, f"{TID}: more", {F: text(ONLY_MORE)}, who=MINE))


def test_an_earlier_change_is_followed_through_the_tasks_own_rename(repo):
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    commit(repo, f"{TID}: check", {F: text(WITH)}, who=MINE)
    commit(repo, f"{TID}: move", {F: None, H: text(BOTH)}, who=MINE)
    displaced(repo, commit(repo, "T-3: split", {H: text(ONLY_MORE), G: LONG + text(BLOCK)}), H)


def test_a_copy_does_not_place_what_is_gone(repo):
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    commit(repo, f"{TID}: work", {F: text(WITH)}, who=MINE)
    displaced(repo, commit(repo, "T-3: move", {F: None, "attic/a.py": text(WITH), G: LONG + text(BLOCK)}))


@pytest.mark.parametrize("moved", [True, False])
def test_a_file_the_task_deletes_after_others_took_from_it(repo, moved):
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    commit(repo, f"{TID}: work", {F: text(WITH)}, who=MINE)
    if moved:
        commit(repo, "T-3: split", {F: text(LINES), G: LONG + text(BLOCK)})
    rev = commit(repo, f"{TID}: not needed", {F: None}, who=MINE)
    if moved:
        displaced(repo, rev)
    else:                                   # what it deletes is all its own doing
        commit(repo, "T-3: elsewhere", {Z: "1\n"})
        assert stale(repo, rev) is None


def test_a_file_that_was_gone_when_the_task_made_it_again(repo):
    commit(repo, "T-1: a", {F: BASE, G: LONG})
    commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    commit(repo, "T-3: move", {F: None, G: LONG + WORK})
    displaced(repo, commit(repo, f"{TID}: again", {F: "other()\n"}, who=MINE))


def dated(repo, monkeypatch, when: int) -> None:
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_DATE", f"{when} +0000")


@pytest.mark.parametrize("dates", [(1700000000, 1800000000), (1800000000, 1700000000)], ids=["in order", "skewed"])
@pytest.mark.parametrize("dropped", [True, False])
def test_parallel_branches_of_the_task_whatever_their_dates(repo, monkeypatch, dates, dropped):
    """One branch adds the block, others take it out there; the other branch adds the rest."""
    base = commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    dated(repo, monkeypatch, dates[0])
    one = branch(repo, base, f"{TID}: check", {F: text(WITH)}, who=MINE)
    dated(repo, monkeypatch, dates[1])
    two = branch(repo, base, f"{TID}: more", {F: text(ONLY_MORE)}, who=MINE)
    monkeypatch.delenv("GIT_AUTHOR_DATE"), monkeypatch.delenv("GIT_COMMITTER_DATE")
    if dropped:
        one = branch(repo, one, "T-3: split", {F: text(LINES), G: LONG + text(BLOCK)})
    git(repo, "merge", "-q", "--ff-only", one)
    rev = merged(repo, two)
    assert git(repo, "show", f"{rev}:{F}") == text(ONLY_MORE if dropped else BOTH).strip()
    if dropped:
        displaced(repo, rev)
    else:
        commit(repo, "T-3: elsewhere", {Z: "1\n"})
        assert stale(repo, rev) is None


def test_a_clock_that_ran_backwards_does_not_change_what_came_last(repo, monkeypatch):
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    dated(repo, monkeypatch, 1900000000)
    commit(repo, f"{TID}: check", {F: text(WITH)}, who=MINE)
    dated(repo, monkeypatch, 1600000000)
    rev = commit(repo, f"{TID}: drop the file", {F: None}, who=MINE)
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None


def test_a_line_of_history_without_a_later_commit_of_the_task_counts(repo):
    """The task went on on one branch, others took its block out on another, and the merge took that."""
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    one = commit(repo, f"{TID}: check", {F: text(WITH)}, who=MINE)
    side = branch(repo, one, "T-3: split", {F: text(LINES), G: LONG + text(BLOCK)})
    commit(repo, f"{TID}: more", {F: text(BOTH)}, who=MINE)
    displaced(repo, merged(repo, side))


@pytest.mark.parametrize("by", ["others, far away", "the task", "nobody"])
def test_work_that_stayed_in_its_place_is_placed(repo, by):
    commit(repo, "T-1: a", {F: text(LINES)})
    rev = commit(repo, f"{TID}: check", {F: text(WITH)}, who=MINE)
    if by == "others, far away":
        rev = commit(repo, "T-3: far", {F: text([*WITH[:120], "far()\n", *WITH[120:]])})
    elif by == "the task":
        rev = commit(repo, f"{TID}: undo", {F: text(ONLY_MORE)}, who=MINE)
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None


def test_what_is_unplaced_does_not_depend_on_following_moves(repo):
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    commit(repo, f"{TID}: work", {F: text(WITH), G: LONG + "work()\n"}, who=MINE)
    rev = commit(repo, "T-3: split", {F: text(LINES), H: text(BLOCK), "attic/b.py": LONG + "work()\n", G: None})
    there = vl._listing(repo.path, rev)
    slow, fast = (vl._reviewed_change(repo.path, TID, rev, vl._NOT_WORK, there, follow) for follow in (True, False))
    assert slow.unplaced == fast.unplaced == {F, G} and "attic/b.py" in slow.files and "attic/b.py" not in fast.files


def test_commits_missing_from_the_listing_of_the_history_are_unreadable(repo, monkeypatch):
    commit(repo, "T-1: a", {F: BASE})
    mine = commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    rev = commit(repo, "T-3: far", {F: FAR})
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    real = vl.commit_records.ids_with_parents
    monkeypatch.setattr(vl.commit_records, "ids_with_parents",
                        lambda *a: [r for r in real(*a) if r[0] != mine])
    assert isinstance(stale(repo, rev)[1], vl.Unreadable)


# ── H2: work of the task after the review ────────────────────────────────────


@pytest.mark.parametrize("to", [{G: LONG + "new()\n"}, {H: "new()\n"}, {Z: "elsewhere\n"}],
                         ids=["a file that was there", "a small new file", "gone"])
def test_owned_work_after_the_review_that_was_restored_in_place(repo, to):
    commit(repo, "T-1: b", {G: LONG})
    rev = reviewed(repo)
    sha = commit(repo, f"{TID}: new", {F: WORK + "new()\n"}, who=MINE)
    commit(repo, "T-3: put it elsewhere", {F: WORK, **to})
    assert f"work changed after reviewed revision {rev[:9]} (commit {sha[:9]}" in why(repo, rev)


def test_records_of_the_task_after_the_review_are_no_work(repo):
    rev = reviewed(repo)
    commit(repo, f"{TID}: record", {".context/working/x": "1\n"}, who=MINE)
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None


# ── H3: commits before the review that only mention the task ─────────────────


@pytest.mark.parametrize("own", [True, False], ids=["beside work of its own", "nothing of its own"])
def test_a_commit_before_the_review_that_only_mentions_the_task(repo, own):
    commit(repo, "T-1: a", {F: BASE, G: LONG})
    if own:
        commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    displaced(repo, commit(repo, f"T-2: deliver\n\nThis is the work of {TID}.", {G: LONG + "work()\n"}), G)


def test_a_mention_that_changed_only_records_displaces_nothing(repo):
    reviewed(repo)
    rev = commit(repo, f"T-2: note\n\nabout {TID}", {".context/working/x": "1\n"})
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None


def test_a_mention_on_a_branch_that_is_not_in_the_review_displaces_nothing(repo):
    rev = reviewed(repo)
    branch(repo, rev, f"T-2: aside\n\nabout {TID}", {G: "1\n"})
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None


def test_a_merge_that_mentions_the_task_counts_against_every_parent(repo):
    rev = reviewed(repo)
    side = branch(repo, rev, "T-3: side", {G: "1\n"})
    commit(repo, "T-3: main", {H: "1\n"})
    displaced(repo, merged(repo, side, message=f"T-2: merge\n\nneeds {TID}"), H)
