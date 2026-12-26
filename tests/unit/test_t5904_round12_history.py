"""T-5904 round 12 — a removed or reviewed file written over one that was somewhat like it, and a line put between two
reviewed places of a register: P3, P4 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, LONG, Z
from test_t5904_round11_history import B, NAMES, entry, says
from test_t5904_round11b_registers import LEARNINGS, REGISTERS, entries
from test_t5904_staleness import BASE, F, MINE, WORK, commit, no_kept_merges, stale, why  # noqa: F401

from lib import commit_records

LINES = LONG.splitlines(keepends=True)
SIBLING = "".join(LINES[:34]) + "".join(f"alone_{i} = {i * 7}\n" for i in range(34, 60))         # about 55 % alike
EDITED = LONG.replace("value_7 =", "value_seven =")
SHUFFLED = "".join(reversed(LINES))
MADE = pytest.mark.parametrize("text", [LONG, EDITED], ids=["identical", "lightly edited"])


def removed(repo, sibling: str = SIBLING) -> str:
    commit(repo, "T-1: a", {Z: LONG, B: sibling})
    return commit(repo, f"{TID}: remove", {Z: None}, who=MINE)


def reviewed_beside(repo, sibling: str = SIBLING) -> str:
    commit(repo, "T-1: a", {Z: LONG.replace("value_3 =", "value_three ="), B: sibling})
    return commit(repo, f"{TID}: work", {Z: LONG}, who=MINE)


SOURCES = pytest.mark.parametrize("at", [removed, reviewed_beside])


# ── P3 ───────────────────────────────────────────────────────────────────────


def test_the_sibling_is_somewhat_alike(repo):
    commit(repo, "T-1: a", {Z: LONG, B: SIBLING, H: EDITED})
    z, b, h = (entry(repo, p) for p in (Z, B, H))
    got = commit_records.made_from(repo.path, [z], [z, b, h])
    assert {src for src, _ in got.values()} == {z}
    assert got[z][1] == 100 > got[h][1] > 90 > 65 > got[b][1] >= 50


@SOURCES
@MADE
def test_it_is_written_over_a_sibling_that_was_somewhat_alike(repo, at, text):
    rev = at(repo)
    says(repo, rev, commit(repo, NAMES, {B: text}))


@SOURCES
@MADE
def test_a_later_commit_that_names_the_task_on_the_sibling_written_over(repo, at, text):
    rev = at(repo)
    commit(repo, "T-2: silently", {B: text})
    assert stale(repo, rev) is None
    says(repo, rev, commit(repo, f"T-2: on, see {TID}", {B: text + "# more\n"}))


@SOURCES
def test_the_same_lines_in_another_order_become_the_file_itself(repo, at):
    """git calls both wholly alike; only one is the file."""
    rev = at(repo, SHUFFLED)
    says(repo, rev, commit(repo, NAMES, {B: LONG}))


@SOURCES
@pytest.mark.parametrize("text", [SIBLING + "# more\n", SIBLING.replace("alone_40 =", "alone_forty ="),
                                  SIBLING.replace("value_7 =", "value_seven =")],
                         ids=["a line more", "a line of its own changed", "a common line changed"])
def test_a_sibling_that_is_no_more_alike_than_before_stands(repo, at, text):
    rev = at(repo)
    commit(repo, NAMES, {B: text})
    assert stale(repo, rev) is None


# ── P4 ───────────────────────────────────────────────────────────────────────


ENTRY = "- id: L-2\n  learning: a\n  source: s\n  origin: o\n  status: open\n"
DONE = ENTRY.replace("learning: a", "learning: b").replace("status: open", "status: done")
MESSAGES = pytest.mark.parametrize("message", [f"{TID}: note", f"T-2: note, see {TID}", "T-2: note"],
                                   ids=["its own", "names it", "another task"])


def two_hunks(repo, path: str = LEARNINGS) -> str:
    """The task changes the second and the last line of the last entry; those between stay."""
    commit(repo, "T-1: a", {F: BASE, path: entries(1) + ENTRY})
    return commit(repo, f"{TID}: work", {F: WORK, path: entries(1) + DONE}, who=MINE)


@MESSAGES
@pytest.mark.parametrize("path", REGISTERS)
def test_a_line_after_the_first_of_two_reviewed_places_is_stale(repo, path, message):
    rev = two_hunks(repo, path)
    commit(repo, message, {path: entries(1) + DONE.replace("  source:", "  status: void\n  source:")})
    assert f"{path} no longer has reviewed lines" in why(repo, rev)


@MESSAGES
@pytest.mark.parametrize("path", REGISTERS)
def test_an_append_after_the_last_of_two_reviewed_places_stands(repo, path, message):
    rev = two_hunks(repo, path)
    commit(repo, message, {path: entries(1) + DONE + "- id: L-3\n  learning: c\n"})
    assert stale(repo, rev) is None


def test_a_line_after_the_first_of_two_with_an_append_is_stale(repo):
    rev = two_hunks(repo)
    commit(repo, "T-2: note", {LEARNINGS: entries(1) + DONE.replace("  source:", "  x: y\n  source:") + "- id: L-3\n"})
    assert "no longer has reviewed lines" in why(repo, rev)


def test_a_place_only_one_of_the_tasks_commits_shows_is_the_last_one_too(repo):
    """The second commit puts back a line another task had changed: from before the task's first commit nothing is seen
    to change there, from before the second one it is."""
    commit(repo, "T-1: a", {F: BASE, LEARNINGS: entries(1) + ENTRY})
    first = ENTRY.replace("learning: a", "learning: b")
    commit(repo, f"{TID}: work", {F: WORK, LEARNINGS: entries(1) + first}, who=MINE)
    commit(repo, "T-9: close it", {LEARNINGS: entries(1) + DONE})
    rev = commit(repo, f"{TID}: open again", {LEARNINGS: entries(1) + first}, who=MINE)
    commit(repo, "T-2: note", {LEARNINGS: entries(1) + first.replace("  source:", "  x: y\n  source:")})
    assert "no longer has reviewed lines" in why(repo, rev)


def test_an_append_after_that_place_stands(repo):
    commit(repo, "T-1: a", {F: BASE, LEARNINGS: entries(1) + ENTRY})
    first = ENTRY.replace("learning: a", "learning: b")
    commit(repo, f"{TID}: work", {F: WORK, LEARNINGS: entries(1) + first}, who=MINE)
    commit(repo, "T-9: close it", {LEARNINGS: entries(1) + DONE})
    rev = commit(repo, f"{TID}: open again", {LEARNINGS: entries(1) + first}, who=MINE)
    commit(repo, "T-2: note", {LEARNINGS: entries(1) + first + "- id: L-3\n"})
    assert stale(repo, rev) is None
