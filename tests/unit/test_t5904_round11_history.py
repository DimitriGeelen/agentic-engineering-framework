"""T-5904 round 11 — a file made from a reviewed or removed one under a name that had been used before, what comes before
the question of the task's later commits, and the places that are compared now: N1, N3, N5 (task file)."""
from __future__ import annotations

import os

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, LONG, Z
from test_t5904_staleness import (BASE, F, MINE, WORK, branch, commit, git, merged, no_kept_merges,  # noqa: F401
                                  reviewed, stale, why)

from lib import commit_records
from lib import verdict_ledger as vl

B = "core/b.py"                                         # the name that was in use before
UNRELATED = "".join(f"other_{i}()\n" for i in range(30))
EDITED = LONG.replace("value_7 =", "value_seven =")
NAMES = f"T-2: bring it back, undoes {TID}"
MADE = pytest.mark.parametrize("text", [LONG, EDITED], ids=["identical", "lightly edited"])


def after_a_removal(repo, drop: bool = True) -> str:
    """The task takes Z away beside an unrelated B; with `drop` somebody else deletes B before the review."""
    commit(repo, "T-1: a", {F: BASE, Z: LONG, B: UNRELATED})
    commit(repo, f"{TID}: remove", {Z: None}, who=MINE)
    return commit(repo, "T-9: on", {B: None} if drop else {H: "1\n"})


def with_a_long_file(repo) -> str:
    """The task's file is Z; B is unrelated and there at the review."""
    commit(repo, "T-1: a", {Z: LONG.replace("value_3 =", "value_three ="), B: UNRELATED})
    return commit(repo, f"{TID}: work", {Z: LONG}, who=MINE)


def says(repo, rev: str, sha: str, path: str = B) -> None:
    assert f"commit {sha[:9]}, made after reviewed revision {rev[:9]}, touches {path} and names {TID}" in why(repo, rev)


# ── N1: a removed file ───────────────────────────────────────────────────────


@MADE
def test_a_removed_file_comes_back_under_a_name_that_was_in_use(repo, text):
    rev = after_a_removal(repo)
    says(repo, rev, commit(repo, NAMES, {B: text}))


@MADE
@pytest.mark.parametrize("then", [None, LONG + "# more\n"], ids=["dropped", "touched"])
def test_a_later_commit_that_names_the_task_on_that_file(repo, text, then):
    rev = after_a_removal(repo)
    commit(repo, "T-2: silently", {B: text})
    assert stale(repo, rev) is None
    says(repo, rev, commit(repo, f"T-2: on, see {TID}", {B: then, H: "1\n"}))


@MADE
def test_a_removed_file_is_written_over_one_that_never_went_away(repo, text):
    rev = after_a_removal(repo, drop=False)
    says(repo, rev, commit(repo, NAMES, {B: text}))


@MADE
def test_a_removed_file_that_was_already_under_the_other_name_at_the_review(repo, text):
    after_a_removal(repo)
    rev = commit(repo, "T-9: put it there", {B: text})
    assert stale(repo, rev) is None
    says(repo, rev, commit(repo, f"T-2: on, see {TID}", {B: text + "# more\n"}))


def test_a_merge_that_names_the_task_brings_a_removed_file_back(repo):
    rev = after_a_removal(repo)
    side = branch(repo, rev, "T-2: silently", {B: LONG})
    commit(repo, "T-3: on", {H: "1\n"})
    says(repo, rev, merged(repo, side, message=NAMES))


# ── N1: a reviewed file ──────────────────────────────────────────────────────


@MADE
def test_a_copy_of_a_reviewed_file_under_a_name_deleted_after_the_review(repo, text):
    rev = with_a_long_file(repo)
    commit(repo, "T-9: drop", {B: None})
    assert stale(repo, rev) is None
    says(repo, rev, commit(repo, f"T-2: copy, as {TID}", {B: text}))


@MADE
@pytest.mark.parametrize("then", [None, LONG + "# more\n"], ids=["dropped", "touched"])
def test_a_later_commit_that_names_the_task_on_that_copy(repo, text, then):
    rev = with_a_long_file(repo)
    commit(repo, "T-9: drop", {B: None})
    commit(repo, "T-2: silently", {B: text})
    assert stale(repo, rev) is None
    says(repo, rev, commit(repo, f"T-2: on, see {TID}", {B: then, H: "1\n"}))


@MADE
def test_a_copy_of_a_reviewed_file_written_over_another(repo, text):
    rev = with_a_long_file(repo)
    says(repo, rev, commit(repo, f"T-2: copy, as {TID}", {B: text}))


# ── N1: what is not made from one ────────────────────────────────────────────


@pytest.mark.parametrize("at", [after_a_removal, with_a_long_file])
def test_unrelated_content_under_a_name_that_was_in_use_stands(repo, at):
    rev = at(repo)
    if at is with_a_long_file:
        commit(repo, "T-9: drop", {B: None})
    commit(repo, NAMES, {B: UNRELATED})
    assert stale(repo, rev) is None


def test_a_file_that_was_like_the_reviewed_one_beside_it_stands(repo):
    commit(repo, "T-1: a", {Z: LONG.replace("value_3 =", "value_three ="), B: EDITED})
    rev = commit(repo, f"{TID}: work", {Z: LONG}, who=MINE)
    commit(repo, NAMES, {B: EDITED + "# more\n"})
    assert stale(repo, rev) is None


def test_that_file_put_back_after_it_was_gone_is_refused(repo):
    """Absent before the commit is new, whatever was there at the review: too much rather than too little."""
    commit(repo, "T-1: a", {Z: LONG.replace("value_3 =", "value_three ="), B: EDITED})
    rev = commit(repo, f"{TID}: work", {Z: LONG}, who=MINE)
    commit(repo, "T-9: drop", {B: None})
    says(repo, rev, commit(repo, NAMES, {B: EDITED, H: "1\n"}))


# ── N1: the comparison itself ────────────────────────────────────────────────


def entry(repo, path: str, rev: str = "HEAD") -> tuple[str, str]:
    mode, _, oid = git(repo, "ls-tree", rev, "--", path).split("\t")[0].split(" ")
    return mode, oid


def test_the_comparison_writes_nothing_to_the_repository(repo):
    commit(repo, "T-1: a", {Z: LONG, B: EDITED, H: UNRELATED})
    a, b, c = (entry(repo, p) for p in (Z, B, H))

    def objects():
        return sorted(os.path.join(d, f) for d, _, fs in os.walk(repo.path / ".git") for f in fs)
    before = objects()
    got = commit_records.made_from(repo.path, [a, c], [a, b])
    assert got == {a: (a, 100), b: (a, got[b][1])} and 90 < got[b][1] < 100
    assert commit_records.made_from(repo.path, [c], [a, b]) == {} == commit_records.made_from(repo.path, [], [a])
    assert objects() == before


def test_links_and_submodules_are_compared_as_such(repo):
    os.symlink("somewhere/else", repo.path / "link")
    commit(repo, "T-1: a", {Z: LONG})
    link, sub = entry(repo, "link"), ("160000", "1" * 40)
    assert link[0] == "120000"
    assert commit_records.made_from(repo.path, [link, sub, entry(repo, Z)], [link, sub]) == {link: (link, 100),
                                                                                                  sub: (sub, 100)}


@pytest.mark.parametrize("word", ["mktree", "--git-path"])
def test_a_comparison_that_cannot_be_made_is_refused(repo, monkeypatch, word):
    rev = with_a_long_file(repo)
    commit(repo, f"T-2: on, see {TID}", {H: UNRELATED})
    assert stale(repo, rev) is None
    real = commit_records.answer

    def answer(root, args, *a, **kw):
        cp = real(root, args, *a, **kw)
        if word in args and (word != "--git-path" or "objects" in args):
            cp.returncode = 1
        return cp
    monkeypatch.setattr(commit_records, "answer", answer)
    got = stale(repo, rev)
    assert got and isinstance(got[1], vl.Unreadable), got


def test_no_room_for_the_comparison_is_refused(repo, monkeypatch):
    rev = with_a_long_file(repo)
    commit(repo, f"T-2: on, see {TID}", {H: UNRELATED})

    def full(*a, **kw):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(commit_records.tempfile, "TemporaryDirectory", full)
    got = stale(repo, rev)
    assert got and isinstance(got[1], vl.Unreadable), got


def test_a_changed_file_git_then_lists_nowhere_is_refused(repo, monkeypatch):
    rev = with_a_long_file(repo)
    commit(repo, f"T-2: on, see {TID}", {H: UNRELATED})
    real = vl._entries
    monkeypatch.setattr(vl, "_entries", lambda root, at, paths: {f: e for f, e in real(root, at, paths).items() if f != H})
    got = stale(repo, rev)
    assert got and isinstance(got[1], vl.Unreadable) and "neither in it nor before it" in got[1], got


# ── N3: what comes first ─────────────────────────────────────────────────────


@pytest.mark.parametrize("work", ["an empty commit", "a change and its revert"])
def test_the_same_tree_is_asked_about_first(repo, work):
    rev = reviewed(repo)
    if work == "an empty commit":
        commit(repo, f"{TID}: nothing", {}, who=MINE)
    else:
        commit(repo, f"{TID}: there", {F: BASE}, who=MINE)
        git(repo, "revert", "--no-edit", "HEAD")
    commit(repo, "T-3: records", {".context/working/x": "1\n", "dist/x": "1\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: unrelated", {Z: "1\n"})
    assert f"{TID} work changed after reviewed revision {rev[:9]}" in why(repo, rev)


# ── N5: places that verbs write and people edit ──────────────────────────────

ARCS_AND_ANSWERS = [".context/arcs/x.yaml", ".context/qa/x.md"]
EDITED_BY_HAND = [*ARCS_AND_ANSWERS, ".context/concerns.yaml",
                  *(f".context/project/{n}.yaml" for n in ("assumptions", "concerns", "decisions", "learnings",
                                                           "patterns", "practices"))]


@pytest.mark.parametrize("path", EDITED_BY_HAND)
def test_arcs_answers_and_registers_are_compared(repo, path):
    commit(repo, "T-1: a", {path: BASE})
    rev = commit(repo, f"{TID}: work", {path: WORK}, who=MINE)
    commit(repo, "T-3: undo", {path: BASE})
    assert f"{path} no longer has" in why(repo, rev)


@pytest.mark.parametrize("path", ARCS_AND_ANSWERS)      # the registers: round 11b
def test_a_later_commit_of_the_task_on_one_of_them_counts(repo, path):
    rev = reviewed(repo)
    commit(repo, f"{TID}: note", {path: "1\n"}, who=MINE)
    assert f"touches {path}" in why(repo, rev)
