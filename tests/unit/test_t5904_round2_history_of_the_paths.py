"""T-5904 round 2 — a green is stale when the reviewed change is no longer at HEAD, whatever its files are called
by then and however it was undone; how a merge or revert came about is not asked (round 3).
"""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo, walk  # noqa: F401
from test_t5904_staleness import (BASE, BOTH, F, FAR, G, MINE, THEIRS, WORK, branch, commit, git, merged,  # noqa: F401
                                  no_kept_merges, reviewed, stale, two_sides, why)

H, Z = "lib/c.py", "src/z.py"
LONG = "".join(f"line {i}\n" for i in range(40))


# ── R1: the paths have a history before the review, and an old name can come back ──


def renamed_before(repo) -> tuple[str, str]:
    """(the task's commit, R): somebody else moved the task's file twice before the review."""
    mine = reviewed(repo)
    commit(repo, "T-3: move", {F: None, G: WORK})
    return mine, commit(repo, "T-3: move on", {G: None, H: WORK})


def test_a_file_renamed_before_the_review_is_reviewed_under_its_new_name(repo, walk):
    mine, rev = renamed_before(repo)
    assert stale(repo, rev) is None
    commit(repo, "T-3: more", {H: FAR})
    assert f"{F} did not keep" in why(repo, rev)                # round 6: gone from its place, found or not
    commit(repo, f"T-3: adjust {TID}", {H: FAR + "# x\n"})
    assert H in why(repo, rev) and "names" in why(repo, rev)


def test_a_revert_after_a_rename_before_the_review_is_stale(repo, walk):
    mine, rev = renamed_before(repo)
    git(repo, "revert", "--no-edit", mine)                      # git applies it to the new name
    git(repo, "commit", "-q", "--amend", "-m", f"Undo\n\nThis reverts commit {mine}.")
    assert git(repo, "show", f"HEAD:{H}") == BASE.strip()
    assert f"{H} no longer has" in why(repo, rev)


def test_a_merge_that_drops_the_work_after_a_rename_before_the_review_is_stale(repo, walk):
    mine, rev = renamed_before(repo)
    side = branch(repo, rev, "T-3: side", {Z: "1\n"})
    commit(repo, "T-3: main", {Z + "2": "1\n"})
    merged(repo, side, {H: BASE})
    assert f"{H} no longer has" in why(repo, rev)


def test_a_rename_on_a_branch_that_began_before_the_work_is_followed(repo, walk):
    base = commit(repo, "T-1: a", {F: BASE})
    side = branch(repo, base, "T-3: move", {F: None, G: BASE})
    commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    rev = merged(repo, side)
    assert git(repo, "show", f"HEAD:{G}") == WORK.strip()
    commit(repo, f"T-3: adjust {TID}", {G: BASE})
    assert G in why(repo, rev)


def test_a_rename_between_two_commits_of_the_task_is_followed(repo, walk):
    renamed_before(repo)
    rev = commit(repo, f"{TID}: more", {Z: "1\n"}, who=MINE)
    commit(repo, f"T-3: adjust {TID}", {H: BASE})
    assert H in why(repo, rev)


@pytest.mark.parametrize("when", ["after", "before"])
def test_an_old_name_that_came_back_does_not_hide_the_new_one(repo, walk, when):
    rev = reviewed(repo)
    commit(repo, "T-3: move", {F: None, G: WORK})
    back = commit(repo, "T-3: a copy where it was", {F: WORK})
    rev = back if when == "before" else rev
    assert stale(repo, rev) is None
    commit(repo, f"T-3: adjust {TID}", {G: BASE})
    assert G in why(repo, rev)


# ── R2: the revert of the merge that brought the work in ─────────────────────


def delivered(repo) -> tuple[str, str]:
    """(R, the merge that brought it in), the merge named by nobody."""
    base = commit(repo, "T-1: a", {F: BASE})
    rev = branch(repo, base, f"{TID}: work", {F: WORK}, who=MINE)
    commit(repo, "T-3: other", {Z: "1\n"})
    return rev, merged(repo, rev, message="Merge branch 'side'")


@pytest.mark.parametrize("how", ["-m1", "-m1 --reference", "short"])
def test_the_revert_of_the_merge_that_brought_the_work_in_is_stale(repo, walk, how):
    rev, m = delivered(repo)
    git(repo, "revert", *(how if how != "short" else "-m1").split(), "--no-edit", m)
    body = git(repo, "log", "-1", "--format=%B")
    assert TID not in body and "reversing" in body
    if how == "short":
        git(repo, "commit", "-q", "--amend", "-m", f"Undo\n\nThis reverts commit {m[:9]}.")   # no parent: the first
    assert "no longer has" in why(repo, rev)


def test_a_revert_that_keeps_the_side_with_the_work_is_not_stale(repo, walk):
    """`-m 2`: what the other side had is taken back, the reviewed work stays."""
    rev = two_sides(repo, THEIRS)
    m = merged(repo, rev, message="Merge branch 'side'")
    git(repo, "revert", "-m2", "--no-edit", m)
    assert git(repo, "show", f"HEAD:{F}") == WORK.strip()
    commit(repo, "T-3: later", {F: FAR})
    assert stale(repo, rev) is None


def test_the_revert_of_a_merge_without_the_tasks_work_is_not_stale(repo, walk):
    rev = reviewed(repo)
    side = branch(repo, rev, "T-3: side", {F: BOTH})
    commit(repo, "T-3: main", {Z: "1\n"})
    m = merged(repo, side)
    git(repo, "revert", "-m1", "--no-edit", m)
    commit(repo, "T-3: later", {F: WORK + "# x\n"})
    assert stale(repo, rev) is None


def test_what_a_message_says_was_reverted_is_not_asked(repo, walk):
    """The content answers, so an id that names nothing here is in nobody's way."""
    rev = reviewed(repo)
    commit(repo, f"Undo\n\nThis reverts commit {'e' * 40}.", {F: FAR})
    assert stale(repo, rev) is None
    commit(repo, f"Undo\n\nThis reverts commit {'e' * 40}.", {F: BASE})
    assert "no longer has" in why(repo, rev)


# ── R3: a merge driver does not make a merge clean ───────────────────────────


@pytest.mark.parametrize("where", [".gitattributes", ".git/info/attributes"])
@pytest.mark.parametrize("driver", ["union", "ours", "mine"])
def test_a_driver_that_gives_up_the_work_is_stale(repo, walk, driver, where):
    for name in ("ours", "mine"):
        git(repo, "config", f"merge.{name}.driver", "true")       # keeps the version it is run on
    commit(repo, "T-0: z", {Z: "1\n"})
    if where == ".gitattributes":
        commit(repo, "T-0: attributes", {where: f"{F} merge={driver}\n"})
    else:
        (repo.path / ".git/info").mkdir(exist_ok=True)
        (repo.path / where).write_text(f"{F} merge={driver}\n")
    rev = two_sides(repo, BASE.replace("    one()\n", "    uno()\n"))
    merged(repo, rev)                                            # no conflict: the driver took care of it
    assert "<<<<" not in git(repo, "show", f"HEAD:{F}")
    assert F in why(repo, rev)


def test_a_driver_that_had_nothing_to_decide_is_not_stale(repo, walk):
    """The clean merge is computed without the attribute, so a text only one side changed is still clean."""
    commit(repo, "T-0: attributes", {".gitattributes": f"{F} merge=union\n"})
    rev, _ = delivered(repo)
    commit(repo, "T-3: later", {F: BOTH})
    side = branch(repo, rev, "T-3: side", {Z + "2": "1\n"})
    merged(repo, side)
    assert stale(repo, rev) is None


def test_a_default_driver_from_the_configuration_is_not_used(repo, walk):
    git(repo, "config", "merge.default", "union")
    rev = two_sides(repo, BASE.replace("    one()\n", "    uno()\n"))
    merged(repo, rev)
    assert F in why(repo, rev)


# ── R4: only the reviewed paths of a merge count ─────────────────────────────


def with_conflict_elsewhere(repo, ours: str = THEIRS) -> str:
    base = commit(repo, "T-1: a", {F: BASE, Z: "0\n"})
    rev = branch(repo, base, f"{TID}: work", {F: WORK}, who=MINE)
    side = branch(repo, rev, "T-3: z", {Z: "side\n"})
    commit(repo, "T-3: other", {F: ours, Z: "main\n"})
    return rev, side


def test_a_conflict_in_another_file_is_not_stale(repo, walk):
    rev, side = with_conflict_elsewhere(repo)
    merged(repo, side, {Z: "both\n"})
    assert git(repo, "show", f"HEAD:{F}") == BOTH.strip()
    assert stale(repo, rev) is None


def test_a_conflict_in_another_file_does_not_excuse_the_reviewed_one(repo, walk):
    rev, side = with_conflict_elsewhere(repo)
    merged(repo, side, {Z: "both\n", F: THEIRS})
    assert f"{F} no longer has" in why(repo, rev)


def test_a_conflict_in_the_reviewed_file_too_is_stale(repo, walk):
    rev, side = with_conflict_elsewhere(repo, BASE.replace("    one()\n", "    uno()\n"))
    merged(repo, side, {Z: "both\n", F: WORK.replace("one()", "uno()")})
    assert f"{F} no longer has" in why(repo, rev)


def test_the_tasks_own_merge_counts_against_every_parent(repo, walk):
    """What the task's merge brought in before the review was part of what was reviewed (round 3)."""
    base = commit(repo, "T-1: a", {F: BASE, Z: "0\n"})
    work = branch(repo, base, f"{TID}: work", {F: WORK}, who=MINE)
    commit(repo, "T-3: z", {Z: "1\n"})
    git(repo, "checkout", "-q", "--detach", work)
    rev = merged(repo, "main", who=MINE, message=f"{TID}: merge main")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", rev)
    commit(repo, "T-3: far", {F: FAR})
    assert stale(repo, rev) is None
    commit(repo, "T-3: z", {Z: "2\n"})
    assert Z in why(repo, rev)


@pytest.mark.parametrize("by_hand", [False, True])
def test_a_later_merge_that_names_the_task_is_judged_by_its_result(repo, walk, by_hand):
    rev = two_sides(repo, THEIRS)
    merged(repo, rev, {F: THEIRS} if by_hand else None, message=f"{TID}: merge the branch")
    assert F in why(repo, rev)                  # main had changed the file too, so it is not as it was reviewed
    git(repo, "reset", "-q", "--hard", "HEAD^")
    git(repo, "revert", "--no-edit", "HEAD")
    merged(repo, rev, {F: THEIRS} if by_hand else None, message=f"{TID}: merge the branch")
    assert bool(stale(repo, rev)) is by_hand


# ── R5: a reviewed file that goes away without a rename ──────────────────────


@pytest.mark.parametrize("steps", {
    "deleted": [{F: None}],
    "moved onto another file": [{F: None, Z: WORK}],
    "moved and rewritten": [{F: None, G: LONG + "    check()\n"}],
    "renamed, then deleted": [{F: None, G: WORK}, {G: None}],
    "moved away and back, then deleted": [{F: None, G: WORK}, {G: None, F: WORK}, {F: None}],
}.items(), ids=lambda x: x[0])
def test_a_reviewed_file_that_is_gone_is_stale(repo, walk, steps):
    commit(repo, "T-0: z", {Z: LONG})
    rev = reviewed(repo)
    for files in steps[1]:
        commit(repo, "T-3: tidy up", files)
    assert "is gone" in why(repo, rev)


def test_copied_then_deleted_is_stale(repo, walk):
    """Round 5: which file goes on for a reviewed one is not decided."""
    rev = reviewed(repo)
    commit(repo, "T-3: copy", {G: WORK})
    assert stale(repo, rev) is None
    commit(repo, "T-3: delete", {F: None})
    assert f"{F}, reviewed at {rev[:9]}, is gone" in why(repo, rev)


def test_a_stub_under_the_old_name_is_stale(repo, walk):
    rev = reviewed(repo)
    commit(repo, "T-3: move", {F: None, G: WORK})
    commit(repo, "T-3: stub", {F: "stub\n"})
    assert F in why(repo, rev)


def test_a_file_the_task_itself_removed_is_not_missed(repo, walk):
    commit(repo, "T-1: a", {F: BASE, Z: LONG})
    rev = commit(repo, f"{TID}: drop it", {F: None, Z: LONG + "work\n"}, who=MINE)
    commit(repo, "T-3: later", {Z: "# x\n" + LONG + "work\n"})
    assert stale(repo, rev) is None


def test_a_file_that_went_away_before_the_review_is_looked_for_everywhere(repo, walk):
    """Copied, then deleted: the task's version and the reviewed revision are compared directly."""
    mine = reviewed(repo)
    commit(repo, "T-3: copy", {G: WORK})
    rev = commit(repo, "T-3: delete", {F: None})
    commit(repo, "T-3: later", {G: FAR})
    assert f"{F} did not keep" in why(repo, rev)                # round 6
    commit(repo, f"Undo\n\nThis reverts commit {mine}.", {G: BASE})
    assert f"{G} no longer has" in why(repo, rev)
