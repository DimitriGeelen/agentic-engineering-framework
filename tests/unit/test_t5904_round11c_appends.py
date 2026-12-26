"""T-5904 round 11c — in a register of the project, what is only added after the last line of the reviewed change does
not adjoin it (operator ruling 2026-12-26): N6 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round11b_registers import LEARNINGS, REGISTERS, delivered, entries
from test_t5904_staleness import BASE, F, MINE, WORK, commit, no_kept_merges, reviewed, stale, why  # noqa: F401

MESSAGES = pytest.mark.parametrize("message", [f"{TID}: note", f"T-2: note, see {TID}", "T-2: note"],
                                   ids=["its own", "names it", "another task"])


def last(repo, path: str = LEARNINGS, text: str = entries(1, 2)) -> str:
    """The task delivers L-2, which ends the file at the reviewed revision."""
    commit(repo, "T-1: a", {F: BASE, path: entries(1)})
    return commit(repo, f"{TID}: work", {F: WORK, path: text}, who=MINE)


# ── what stands ──────────────────────────────────────────────────────────────


@MESSAGES
@pytest.mark.parametrize("path", REGISTERS)
def test_an_append_after_the_delivered_entry_stands(repo, path, message):
    rev = last(repo, path)
    commit(repo, message, {path: entries(1, 2, 3)})
    assert stale(repo, rev) is None
    commit(repo, message, {path: entries(1, 2, 3, 4)})
    assert stale(repo, rev) is None


@MESSAGES
def test_an_append_after_one_that_others_made_before_the_review_stands(repo, message):
    rev = delivered(repo)               # L-3, of another task, was appended before the review
    commit(repo, message, {LEARNINGS: entries(1, 2, 3, 4)})
    assert stale(repo, rev) is None


@MESSAGES
def test_an_append_to_a_register_the_task_made_stands(repo, message):
    commit(repo, "T-1: a", {F: BASE})
    rev = commit(repo, f"{TID}: work", {F: WORK, LEARNINGS: entries(2)}, who=MINE)
    commit(repo, message, {LEARNINGS: entries(2, 3)})
    assert stale(repo, rev) is None


def test_an_entry_added_right_after_the_delivered_one_amid_others_stands(repo):
    commit(repo, "T-1: a", {F: BASE, LEARNINGS: entries(1, 9)})
    rev = commit(repo, f"{TID}: work", {F: WORK, LEARNINGS: entries(1, 2, 9)}, who=MINE)
    commit(repo, "T-2: note", {LEARNINGS: entries(1, 2, 3, 9)})
    assert stale(repo, rev) is None


def test_an_append_that_begins_like_the_delivered_entry_stands(repo):
    rev = last(repo)
    commit(repo, "T-2: note", {LEARNINGS: entries(1, 2) + entries(2).removeprefix("learnings:\n")})
    assert stale(repo, rev) is None


# ── what does not ────────────────────────────────────────────────────────────


INSIDE = entries(1, 2).replace("  task: T-2\n", "  note: put in\n  task: T-2\n")
CHANGED = {"edited": entries(1, 2, L2="something else"), "edited, with an append": entries(1, 2, 3, L2="something else"),
           "its last line edited, with an append": entries(1, 2, 3).replace("task: T-2\n", "task: T-8\n"),
           "a line put in": INSIDE, "a line put in, with an append": INSIDE + "- id: L-3\n",
           "its last line gone": entries(1, 2).removesuffix("  task: T-2\n"), "dropped": entries(1),
           "another in its place": entries(1, 3), "one put before it": entries(1, 3, 2)}


@MESSAGES
@pytest.mark.parametrize("text", CHANGED.values(), ids=CHANGED)
def test_a_change_of_the_delivered_entry_is_stale(repo, message, text):
    rev = last(repo)
    commit(repo, message, {LEARNINGS: text})
    assert f"{LEARNINGS} no longer has" in why(repo, rev)


@pytest.mark.parametrize("text", [entries(2, 3, L2="something else"), entries(3, 2), INSIDE, ""],
                         ids=["edited", "one put before it", "a line put in", "emptied"])
def test_a_change_in_a_register_the_task_made_is_stale(repo, text):
    commit(repo, "T-1: a", {F: BASE})
    rev = commit(repo, f"{TID}: work", {F: WORK, LEARNINGS: entries(2)}, who=MINE)
    commit(repo, "T-2: note", {LEARNINGS: text})
    assert f"{LEARNINGS} no longer has" in why(repo, rev)


def test_an_entry_put_where_the_task_removed_the_last_one_is_stale(repo):
    """There is no reviewed line it could come after; the place itself is what was reviewed."""
    commit(repo, "T-1: a", {F: BASE, LEARNINGS: entries(1, 2)})
    rev = commit(repo, f"{TID}: work", {F: WORK, LEARNINGS: entries(1)}, who=MINE)
    commit(repo, "T-2: note", {LEARNINGS: entries(1, 3)})
    assert f"{LEARNINGS} no longer has" in why(repo, rev)


@pytest.mark.parametrize("path", ["src/list.yaml", ".context/arcs/x.yaml", ".context/project/controls.yaml",
                                  "docs/.context/project/learnings.yaml", LEARNINGS + ".bak"])
def test_the_same_append_to_any_other_file_is_stale(repo, path):
    rev = last(repo, path)
    commit(repo, "T-2: note", {path: entries(1, 2, 3)})
    assert f"{path} no longer has" in why(repo, rev)


def test_an_append_to_any_other_file_the_task_made_is_stale(repo):
    commit(repo, "T-1: a", {F: BASE})
    rev = commit(repo, f"{TID}: work", {"src/list.yaml": entries(2)}, who=MINE)
    commit(repo, "T-2: note", {"src/list.yaml": entries(2, 3)})
    assert "all of it was new" in why(repo, rev)


def test_a_reviewed_line_elsewhere_is_still_strict(repo):
    rev = reviewed(repo)
    commit(repo, "T-2: next to it", {F: WORK.replace("    check()\n", "    check()\n    more()\n")})
    assert f"{F} no longer has" in why(repo, rev)
