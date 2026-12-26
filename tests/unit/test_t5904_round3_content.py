"""T-5904 round 3 — a green stands while the exact reviewed change is still at HEAD, however history got there
(operator ruling 2026-12-26). One test for each scenario of the two independent reviews, and the limits.
"""
from __future__ import annotations

import subprocess

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_staleness import (BASE, BOTH, F, FAR, G, MINE, THEIRS, WORK, branch, commit, git, merged,  # noqa: F401
                                  no_kept_merges, reviewed, stale, two_sides, why)

from lib import commit_records
from lib import verdict_ledger as vl

H, Z = "lib/c.py", "src/z.py"
#: Unlike WORK, and long enough for either to be recognised.
UNRELATED = "".join(f"value_{i} = {i * 7}\n" for i in range(30))


# ── the history before the review ────────────────────────────────────────────


@pytest.mark.parametrize("undo", ["revert", "edit", "merge"])
def test_a_rename_before_the_review(repo, undo):
    mine = reviewed(repo)
    rev = commit(repo, "T-3: move", {F: None, G: WORK})
    assert stale(repo, rev) is None
    if undo == "revert":
        git(repo, "revert", "--no-edit", mine)
        git(repo, "commit", "-q", "--amend", "-m", "Undo it")
    elif undo == "edit":
        commit(repo, "T-3: tidy up", {G: BASE})
    else:
        side = branch(repo, rev, "T-3: side", {Z: "1\n"})
        commit(repo, "T-3: main", {H: "1\n"})
        merged(repo, side, {G: BASE})
    assert f"{G} no longer has" in why(repo, rev)


@pytest.mark.parametrize("files", [{F: UNRELATED}, {F: "stub\n"}, {F: WORK}], ids=["unrelated", "stub", "copy"])
def test_the_old_name_was_in_use_again_before_the_review(repo, files):
    reviewed(repo)
    commit(repo, "T-3: move", {F: None, G: WORK})
    rev = commit(repo, "T-3: the old name again", files)
    assert stale(repo, rev) is None
    commit(repo, f"T-3: adjust {TID}", {G: FAR})
    assert G in why(repo, rev) and "names" in why(repo, rev)
    git(repo, "commit", "-q", "--amend", "-m", "T-3: adjust")
    if files[F] == WORK:
        assert stale(repo, rev) is None
    else:                                   # round 6: its own place does not have the work
        assert f"{F} did not keep" in why(repo, rev)
    if files[F] != WORK:                    # else the change is still there, under the old name
        commit(repo, "T-3: drop", {G: BASE})
        assert G in why(repo, rev)


def test_a_file_the_task_made_that_was_renamed_before_the_review(repo):
    commit(repo, f"{TID}: new file", {F: WORK}, who=MINE)
    rev = commit(repo, "T-3: move", {F: None, G: WORK})
    assert stale(repo, rev) is None
    commit(repo, "T-3: drop", {G: BASE})
    assert G in why(repo, rev)


def test_a_change_of_a_file_others_go_on_with_before_the_review(repo):
    """The task's version is not what was reviewed any more; the reviewed revision is."""
    reviewed(repo)
    rev = commit(repo, "T-3: more", {F: FAR})
    commit(repo, "T-3: drop", {F: THEIRS})
    assert F in why(repo, rev)


# ── the history after the review ─────────────────────────────────────────────


def test_an_old_name_restored_after_the_review(repo):
    """The reviewed change is at HEAD under its own name, so later work on the other copy is work of others,
    unless it names the task."""
    rev = reviewed(repo)
    commit(repo, "T-3: move", {F: None, G: WORK})
    commit(repo, "T-3: a copy where it was", {F: WORK})
    commit(repo, "T-3: adjust", {G: BASE})
    assert stale(repo, rev) is None
    git(repo, "commit", "-q", "--amend", "-m", f"T-3: adjust {TID}")
    assert G in why(repo, rev)
    git(repo, "commit", "-q", "--amend", "-m", "T-3: adjust")
    commit(repo, "T-3: here too", {F: BASE})
    assert F in why(repo, rev)


def test_a_rename_cycle_with_a_reused_name(repo):
    rev = reviewed(repo)
    commit(repo, "T-3: away", {F: None, G: WORK})
    commit(repo, "T-3: and back", {G: None, F: WORK})
    commit(repo, "T-3: stub", {G: UNRELATED})
    assert stale(repo, rev) is None
    commit(repo, "T-3: delete", {F: None})
    assert "is gone" in why(repo, rev)


def test_copy_then_delete(repo):
    rev = reviewed(repo)
    commit(repo, "T-3: copy", {G: WORK})
    assert stale(repo, rev) is None
    commit(repo, "T-3: delete", {F: None})
    assert f"{F}, reviewed at {rev[:9]}, is gone" in why(repo, rev)


def test_a_backup_copy_does_not_stand_for_the_file(repo):
    rev = reviewed(repo)
    commit(repo, "T-3: keep the old one, rewrite", {"old/a.py": WORK, F: BASE})
    assert F in why(repo, rev)


# ── reverts ──────────────────────────────────────────────────────────────────


def delivered(repo) -> tuple[str, str]:
    base = commit(repo, "T-1: a", {F: BASE})
    rev = branch(repo, base, f"{TID}: work", {F: WORK}, who=MINE)
    commit(repo, "T-3: other", {Z: "1\n"})
    return rev, merged(repo, rev, message="Merge branch 'side'")


def test_a_revert_of_the_delivering_merge(repo):
    rev, m = delivered(repo)
    git(repo, "revert", "-m1", "--no-edit", m)
    assert TID not in git(repo, "log", "-1", "--format=%B")
    assert F in why(repo, rev)


def test_a_revert_of_a_revert(repo):
    _, m = delivered(repo)
    git(repo, "revert", "-m1", "--no-edit", m)
    git(repo, "revert", "--no-edit", "HEAD")
    rev = git(repo, "rev-parse", "HEAD")
    assert stale(repo, rev) is None
    git(repo, "revert", "--no-edit", rev)
    assert TID not in git(repo, "log", "-1", "--format=%B")
    assert F in why(repo, rev)
    git(repo, "revert", "--no-edit", "HEAD")
    assert stale(repo, rev) is None             # it ships again


@pytest.mark.parametrize("subject", ["Feature batch (#12)", "fixup! " + TID + ": x"])
@pytest.mark.parametrize("own", [True, False], ids=["and a commit of its own", "alone"])
def test_a_revert_of_a_squash_that_names_the_task_in_its_body(repo, subject, own):
    commit(repo, "T-1: a", {F: BASE})
    squash = rev = commit(repo, f"{subject}\n\n* {TID} work\n* T-7 more", {F: WORK})
    if own:
        rev = commit(repo, f"{TID}: far", {F: FAR}, who=MINE)
    assert stale(repo, rev) is None
    git(repo, "revert", "--no-edit", squash)
    git(repo, "commit", "-q", "--amend", "-m", f"Revert it\n\nThis reverts commit {squash}.")
    assert F in why(repo, rev)


def test_an_undo_in_other_words(repo):
    rev = reviewed(repo)
    commit(repo, f"Back out {rev[:9]}", {F: BASE})
    assert F in why(repo, rev)


# ── merges ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("how", ["ours", "theirs"])
def test_a_merge_that_took_one_side_as_a_whole(repo, how):
    rev = two_sides(repo, THEIRS)
    if how == "ours":
        git(repo, "merge", "-q", "-s", "ours", "-m", "Merge branch 'x'", rev)
        assert F in why(repo, rev)
    else:
        merged(repo, rev, {F: WORK})
        assert stale(repo, rev) is None


@pytest.mark.parametrize("keep", [True, False])
def test_a_conflict_resolution(repo, keep):
    """The other side changed the neighbourhood of the reviewed line, not the lines next to it."""
    base = commit(repo, "T-1: a", {F: "a\nb\nc\nd\ne\nf\n"})
    rev = branch(repo, base, f"{TID}: work", {F: "a\nWORK\nb\nc\nd\ne\nf\nx\n"}, who=MINE)
    commit(repo, "T-3: other", {F: "a\nb\nc\nd\ne\nf\ny\n", Z: "1\n"})
    merged(repo, rev, {F: "a\nWORK\nb\nc\nd\ne\nf\nx\n" if keep else "a\nb\nc\nd\ne\nf\ny\n"})
    assert bool(stale(repo, rev)) is not keep


@pytest.mark.parametrize("driver", ["union", "ours"])
def test_a_merge_driver_is_judged_by_what_it_made(repo, driver):
    git(repo, "config", "merge.ours.driver", "true")
    commit(repo, "T-0: attributes", {".gitattributes": f"{F} merge={driver}\n"})
    base = commit(repo, "T-1: a", {F: "a\nold\nb\n"})
    rev = branch(repo, base, f"{TID}: work", {F: "a\nnew\nb\n"}, who=MINE)
    commit(repo, "T-3: other", {F: "a\nolder\nb\n"})
    merged(repo, rev)
    assert ("older" in git(repo, "show", f"HEAD:{F}")) and F in why(repo, rev)


def one_owned_merge(repo) -> str:
    base = commit(repo, "T-1: a", {F: BASE})
    tip = branch(repo, base, "wip", {F: WORK, Z: "1\n"}, who=MINE)
    commit(repo, "T-3: main", {H: "1\n"})
    return merged(repo, tip, who=MINE, message=f"{TID}: deliver")


@pytest.mark.parametrize("undo", ["delete", "revert", "mention", "merge", "far"])
def test_one_clean_owned_merge_is_all_the_task_has(repo, undo):
    rev = one_owned_merge(repo)
    assert stale(repo, rev) is None
    if undo == "delete":
        commit(repo, "T-3: tidy up", {F: None})
    elif undo == "revert":
        git(repo, "revert", "-m1", "--no-edit", rev)
        git(repo, "commit", "-q", "--amend", "-m", "Undo")
    elif undo == "mention":
        commit(repo, f"T-3: see {TID}", {F: FAR})
    elif undo == "merge":
        side = branch(repo, rev, "T-3: side", {"src/x.py": "2\n"})
        commit(repo, "T-3: main", {"src/y.py": "1\n"})
        merged(repo, side, {F: BASE})
    else:
        commit(repo, "T-3: far", {F: FAR})
        assert stale(repo, rev) is None
        return
    assert F in why(repo, rev) or Z in why(repo, rev)


# ── new work of the task after the review ────────────────────────────────────


@pytest.mark.parametrize("then", [{G: None, H: UNRELATED}, {G: None, H: UNRELATED + "# x\n"}, {}, {G: None}],
                         ids=["renamed", "renamed and edited", "as it is", "dropped"])
def test_new_work_of_the_task_on_a_new_file(repo, then):
    rev = reviewed(repo)
    sha = commit(repo, f"{TID}: add", {G: UNRELATED}, who=MINE)
    commit(repo, "T-3: move", then)
    if then == {G: None}:                   # the tree is the reviewed one again
        assert stale(repo, rev) is None
        commit(repo, "T-3: else", {Z: "1\n"})
    assert sha[:9] in why(repo, rev)


def test_new_work_of_the_task_that_went_on_under_another_name(repo):
    """The old name has the reviewed version again; the new work is in the copy."""
    rev = reviewed(repo)
    sha = commit(repo, f"{TID}: more", {F: WORK + "more()\n"}, who=MINE)
    commit(repo, "T-3: move", {F: None, G: WORK + "more()\n"})
    commit(repo, "T-3: back", {F: WORK})
    assert sha[:9] in why(repo, rev)
    commit(repo, "T-3: drop the copy", {G: None, Z: "1\n"})
    assert sha[:9] in why(repo, rev)        # round 6: where it went is not asked
    commit(repo, "T-3: and that", {Z: None})
    assert stale(repo, rev) is None         # the tree is the reviewed one again


def test_unnamed_commits_brought_in_by_the_tasks_own_merge_are_its_work(repo):
    rev = reviewed(repo)
    side = branch(repo, rev, "wip", {G: "1\n"}, who=MINE)
    theirs = branch(repo, rev, "T-3: theirs", {Z: "1\n"})
    commit(repo, "T-3: main", {H: "1\n"})
    merged(repo, theirs, message=f"{TID}: merge T-3's branch")
    assert Z in why(repo, rev) or H in why(repo, rev)       # all of an owned merge counts (round 5)
    git(repo, "commit", "-q", "--amend", "-m", "Merge T-3's branch")
    assert stale(repo, rev) is None
    merged(repo, side, message=f"{TID}: deliver the rest")
    assert G in why(repo, rev)


@pytest.mark.parametrize("main, edit", [(BASE, None), (THEIRS, None), (BASE, {G: "1\n"}), (BASE, {F: BOTH})],
                         ids=["git's", "both sides", "adds", "edits"])
def test_the_tasks_own_delivery_after_the_review(repo, main, edit):
    """Its clean merge into main is no new work; what it adds itself is. When main had changed the reviewed file
    too, the merge names the task and changes that file against a parent, which counts (round 4)."""
    rev = two_sides(repo, main)
    git(repo, "merge", "-q", "--no-ff", "--no-commit", rev)
    commit(repo, f"{TID}: deliver", edit or {}, who=MINE)
    assert bool(stale(repo, rev)) is (bool(edit) or main == THEIRS)


# ── near and far ─────────────────────────────────────────────────────────────

LINES = [f"line {i}\n" for i in range(12)]


def put(at: int, *new: str, drop: int = 0, lines: list[str] = LINES) -> list[str]:
    return [*lines[:at], *new, *lines[at + drop:]]


@pytest.mark.parametrize("edit, gone", {
    "far above": ((0, "x\n"), False), "far below": ((11, "x\n"), False),
    "one line between": ((8, "x\n"), False), "one line changed further on": ((8, "x\n", 1), False),
    "directly below": ((7, "x\n"), True), "directly above": ((6, "x\n"), True),
    "the next line": ((7, "x\n", 1), True), "the line before": ((5, "x\n", 1), True),
    "the line itself": ((6, "x\n", 1), True)}.values(), ids=lambda v: str(v))
@pytest.mark.parametrize("work", ["added", "removed"])
def test_an_edit_next_to_the_reviewed_lines_is_stale_and_one_further_away_is_not(repo, work, edit, gone):
    """The reviewed line is line 6 (from 0); or it was, and the place where it stood is before line 6 now."""
    mine = put(6, "reviewed()\n")
    before, after = (LINES, mine) if work == "added" else (mine, LINES)
    commit(repo, "T-1: a", {F: "".join(before)})
    rev = commit(repo, f"{TID}: work", {F: "".join(after)}, who=MINE)
    (at, new, *drop) = edit
    if work == "removed" and at == 7:
        at = 6                              # directly below the place is the place itself
    commit(repo, "T-3: edit", {F: "".join(put(at, new, drop=drop[0] if drop else 0, lines=after))})
    assert bool(stale(repo, rev)) is gone


def test_a_removed_line_that_comes_back_is_stale(repo):
    commit(repo, "T-1: a", {F: "".join(put(6, "unsafe()\n"))})
    rev = commit(repo, f"{TID}: drop it", {F: "".join(LINES)}, who=MINE)
    commit(repo, "T-3: far", {F: "".join(put(10, "unsafe()\n"))})
    assert stale(repo, rev) is None         # a line like it in another place is not the reviewed change undone
    commit(repo, "T-3: back", {F: "".join(put(6, "unsafe()\n"))})
    assert "at line 7" in why(repo, rev)


def test_a_reviewed_line_that_stands_elsewhere_too_does_not_count(repo):
    """What a line says is not enough; it must be where it was reviewed."""
    commit(repo, "T-1: a", {F: "".join(LINES)})
    rev = commit(repo, f"{TID}: work", {F: "".join(put(3, "check()\n"))}, who=MINE)
    commit(repo, "T-3: move", {F: "".join(put(9, "check()\n"))})
    assert F in why(repo, rev)


def test_any_edit_of_a_file_the_task_made_is_stale(repo):
    """All of its lines were reviewed, so every place in it is next to one."""
    rev = commit(repo, f"{TID}: new file", {F: "".join(LINES)}, who=MINE)
    commit(repo, "T-3: edit", {F: "".join(put(11, "x\n"))})
    assert "all of it was new" in why(repo, rev)


@pytest.mark.parametrize("by_task", [True, False])
def test_a_mode_counts_when_it_was_part_of_the_change(repo, by_task):
    commit(repo, "T-1: a", {F: BASE})
    if by_task:
        git(repo, "update-index", "--chmod=+x", F)
        git(repo, "commit", "-q", "-m", f"{TID}: run it", who=MINE)
        rev = git(repo, "rev-parse", "HEAD")
    else:
        rev = commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    git(repo, "update-index", "--chmod=-x" if by_task else "--chmod=+x", F)
    git(repo, "commit", "-q", "-m", "T-3: mode")
    assert bool(stale(repo, rev)) is by_task


def test_what_the_task_added_and_took_out_before_the_review_stays_out(repo):
    """Protected since round 8: with a file of that name at HEAD something is there that the review did not have."""
    commit(repo, "T-1: a", {F: BASE})
    commit(repo, f"{TID}: work", {F: WORK, Z: "swept in\n"}, who=MINE)
    rev = commit(repo, f"{TID}: take it out", {Z: None}, who=MINE)
    commit(repo, "T-3: elsewhere", {G: "1\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: z", {Z: "1\n"})
    assert f"{Z}, which the change reviewed at {rev[:9]} took away, is there again" in why(repo, rev)


@pytest.mark.parametrize("by_task", [True, False])
def test_a_file_that_was_taken_away_and_comes_back(repo, by_task):
    commit(repo, "T-1: a", {F: BASE, Z: "1\n"})
    rev = commit(repo, f"{TID}: work", {F: WORK, **({Z: None} if by_task else {})}, who=MINE)
    if not by_task:
        rev = commit(repo, "T-3: drop", {Z: None})
    commit(repo, "T-3: back", {Z: "2\n"})
    assert bool(stale(repo, rev)) is by_task


def test_what_was_there_before_the_task_is_not_reviewed(repo):
    commit(repo, "T-1: a", {F: BASE, Z: "1\n"})
    rev = commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    commit(repo, "T-3: other file", {Z: "2\n"})
    assert stale(repo, rev) is None


# ── how git is asked ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("key, value", [("diff.algorithm", "patience"), ("diff.context", "9"), ("diff.external", "false"),
                                        ("diff.renames", "false"), ("diff.interHunkContext", "99"),
                                        ("color.ui", "always"), ("diff.noprefix", "true"), ("diff.renameLimit", "1")])
def test_no_setting_changes_the_answer(repo, key, value):
    commit(repo, "T-0: attributes", {".gitattributes": "* -diff\n"})
    reviewed(repo)
    git(repo, "config", key, value)
    rev = commit(repo, "T-3: copy, and go on", {F: FAR, G: WORK})
    commit(repo, "T-3: far", {G: FAR})
    assert stale(repo, rev) is None
    commit(repo, "T-3: drop", {G: THEIRS})
    assert G in why(repo, rev)


def test_hunks_count_lines_from_zero(repo):
    def blob(text: str) -> str:
        (repo.path / "b").write_text(text)
        return git(repo, "hash-object", "-w", "b")
    a, b, empty = blob("1\n2\n3\n4\n"), blob("1\nX\n3\n4\n5\n"), blob("")
    assert commit_records.hunks(repo.path, a, b) == [((1, 2), (1, 2)), ((4, 4), (4, 5))]
    assert commit_records.hunks(repo.path, empty, a) == [((0, 0), (0, 4))]
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.hunks(repo.path, a, a)           # equal blobs have no answer, and are not asked about


@pytest.mark.parametrize("sub", ["-U0", "blob", "--octopus", "--diff-filter=RC", "--batch-check", "--show-cdup", "HEAD^{commit}"])
@pytest.mark.parametrize("how", ["fails", "says nothing"])
def test_no_answer_is_unreadable(repo, monkeypatch, sub, how):
    """Every question is asked in this history; one git does not answer is never "not stale"."""
    commit(repo, "T-1: a", {F: BASE})
    commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    commit(repo, "T-3: copy, and go on", {F: FAR, G: WORK})
    rev = commit(repo, "T-3: far", {G: FAR})
    side = branch(repo, rev, "T-3: side", {"other/z.py": "1\n"})
    commit(repo, "T-3: main", {"other/y.py": "1\n"})
    merged(repo, side)
    commit(repo, "T-3: on", {G: "# x\n" + FAR})
    assert stale(repo, rev) is None
    if how == "says nothing" and sub in ("--show-cdup", "--diff-filter=RC"):
        pytest.skip("an answer; an empty one about renames is in test_t5904_round5_unplaced.py")
    for memo in (vl._GIT_MEMO, vl._REVIEWED, vl._MOVES, vl._HOLDS):
        memo.clear()
    real = subprocess.run

    def run(cmd, *a, **kw):
        if sub in cmd:
            return subprocess.CompletedProcess(cmd, 128 if how == "fails" else 0, b"", b"fatal: x" if how == "fails" else b"")
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    got = stale(repo, rev)
    assert got and got[0] == "stale-review" and isinstance(got[1], vl.Unreadable), got
