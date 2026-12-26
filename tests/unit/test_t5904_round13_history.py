"""T-5904 round 13 — a copy of a reviewed or removed file is told from every state there was before it: Q1, and the
registers by name: Q4 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, LONG, Z
from test_t5904_round11_history import B, NAMES, UNRELATED, entry, says
from test_t5904_staleness import MINE, branch, commit, merged, no_kept_merges, stale  # noqa: F401

from lib import commit_records
from lib import verdict_ledger as vl

LINES = LONG.splitlines(keepends=True)


def alike(own: int) -> str:
    """LONG with its last `own` lines replaced."""
    return "".join(LINES[:-own]) + "".join(f"alone_{i} = {i * 7}\n" for i in range(own))


NEAR, FAR = alike(6), alike(12)                         # about 90 % and 80 % like LONG
EDITED = LONG.replace("value_7 =", "value_seven =")
TEXTS = pytest.mark.parametrize("text", [LONG, EDITED, FAR], ids=["identical", "lightly edited", "80 %"])


def removed(repo, sibling: str = NEAR) -> str:
    commit(repo, "T-1: a", {Z: LONG, B: sibling})
    return commit(repo, f"{TID}: remove", {Z: None}, who=MINE)


def reviewed_beside(repo, sibling: str = NEAR) -> str:
    commit(repo, "T-1: a", {Z: LONG.replace("value_3 =", "value_three ="), B: sibling})
    return commit(repo, f"{TID}: work", {Z: LONG}, who=MINE)


SOURCES = pytest.mark.parametrize("at", [removed, reviewed_beside])


def test_how_alike_they_are(repo):
    commit(repo, "T-1: a", {Z: LONG, B: NEAR, H: FAR, "u.py": UNRELATED})
    z, b, h, u = (entry(repo, p) for p in (Z, B, H, "u.py"))
    got = commit_records.made_from(repo.path, [z], [b, h, u])
    assert u not in got and 95 > got[b][1] > 85 > got[h][1] > 75


# ── Q1: replaced after the review ────────────────────────────────────────────


@SOURCES
@TEXTS
def test_a_sibling_somebody_replaced_after_the_review_becomes_a_copy(repo, at, text):
    rev = at(repo)
    commit(repo, "T-9: replace", {B: UNRELATED})
    assert stale(repo, rev) is None
    says(repo, rev, commit(repo, NAMES, {B: text}))


@SOURCES
def test_a_merge_makes_the_copy(repo, at):
    rev = at(repo)
    base = commit(repo, "T-9: replace", {B: UNRELATED})
    side = branch(repo, base, "T-3: side", {H: "1\n"})
    commit(repo, "T-3: main", {"other/y.py": "1\n"})
    assert stale(repo, rev) is None
    says(repo, rev, merged(repo, side, {B: FAR}, message=NAMES))


@SOURCES
def test_it_is_brought_closer_than_just_before_but_not_than_at_the_review(repo, at):
    rev = at(repo)
    commit(repo, "T-9: away", {B: alike(25)})
    says(repo, rev, commit(repo, NAMES, {B: FAR}))


# ── Q1: replaced before the review ───────────────────────────────────────────


@pytest.mark.parametrize("sibling", [LONG, NEAR], ids=["was the file itself", "was like it"])
@TEXTS
def test_a_sibling_somebody_replaced_before_the_review_becomes_what_was_removed(repo, sibling, text):
    removed(repo, sibling)
    rev = commit(repo, "T-9: replace", {B: UNRELATED})
    says(repo, rev, commit(repo, NAMES, {B: text}))


@TEXTS
def test_a_sibling_somebody_replaced_before_the_review_becomes_a_copy_of_the_reviewed_file(repo, text):
    reviewed_beside(repo)
    rev = commit(repo, "T-9: replace", {B: UNRELATED})
    says(repo, rev, commit(repo, NAMES, {B: text}))


@TEXTS
def test_silently_and_then_touched_by_a_commit_that_names_the_task(repo, text):
    removed(repo, LONG)
    rev = commit(repo, "T-9: replace", {B: UNRELATED})
    commit(repo, "T-2: silently", {B: text})
    assert stale(repo, rev) is None
    says(repo, rev, commit(repo, f"T-2: on, see {TID}", {B: text + "# more\n"}))


# ── Q1: what stands ──────────────────────────────────────────────────────────


@SOURCES
@pytest.mark.parametrize("text", [FAR, NEAR + "# more\n", UNRELATED, None],
                         ids=["less alike", "a line more", "unrelated", "gone"])
def test_a_sibling_that_stayed_alike_and_is_not_brought_closer_stands(repo, at, text):
    at(repo)
    rev = commit(repo, "T-9: on", {H: "1\n"})
    commit(repo, NAMES, {B: text})
    assert stale(repo, rev) is None


@SOURCES
def test_a_sibling_taken_further_away_step_by_step_stands(repo, at):
    rev = at(repo)
    commit(repo, "T-9: away", {B: FAR})
    commit(repo, NAMES, {B: alike(20)})
    assert stale(repo, rev) is None


@SOURCES
def test_unrelated_content_over_unrelated_content_stands(repo, at):
    rev = at(repo)
    commit(repo, "T-9: replace", {B: UNRELATED})
    commit(repo, NAMES, {B: UNRELATED + "one_more()\n"})
    assert stale(repo, rev) is None


# ── Q4 ───────────────────────────────────────────────────────────────────────


def test_the_registers_by_name():
    """The files the ruling of 2026-12-26 names, and no other: what is in here is exempt twice."""
    assert vl._PROJECT_REGISTERS == {
        ".context/concerns.yaml",
        ".context/project/assumptions.yaml",
        ".context/project/concerns.yaml",
        ".context/project/decisions.yaml",
        ".context/project/learnings.yaml",
        ".context/project/patterns.yaml",
        ".context/project/practices.yaml",
    }
