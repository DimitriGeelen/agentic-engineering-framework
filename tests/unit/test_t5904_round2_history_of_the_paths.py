"""T-5904 round 2 — a green is stale when the reviewed work may no longer ship, whatever its files are called
by then, however it was undone, and only for merges that git did not make of the reviewed files by itself.
"""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo, walk  # noqa: F401
from test_t5904_staleness import (BASE, BOTH, F, G, MINE, THEIRS, WORK, branch, commit, git, merged,  # noqa: F401
                                  no_kept_merges, reviewed, stale, two_sides, why)

from lib import commit_records
from lib import verdict_ledger as vl

H, Z = "lib/c.py", "src/z.py"
LONG = "".join(f"line {i}\n" for i in range(40))


def unreadable(repo, rev: str) -> bool:
    got = stale(repo, rev)
    return bool(got) and isinstance(got[1], vl.Unreadable)


# ── R1: the paths have a history before the review, and an old name can come back ──


def renamed_before(repo) -> tuple[str, str]:
    """(the task's commit, R): somebody else moved the task's file twice before the review."""
    mine = reviewed(repo)
    commit(repo, "T-3: move", {F: None, G: WORK})
    return mine, commit(repo, "T-3: move on", {G: None, H: WORK})


def test_a_file_renamed_before_the_review_is_reviewed_under_its_new_name(repo, walk):
    mine, rev = renamed_before(repo)
    assert stale(repo, rev) is None
    commit(repo, "T-3: rewrite", {H: BASE + "# x\n"})
    assert stale(repo, rev) is None                             # still: later work of others
    commit(repo, f"T-3: adjust {TID}", {H: BASE})
    assert H in why(repo, rev) and "names" in why(repo, rev)


def test_a_revert_after_a_rename_before_the_review_is_stale(repo, walk):
    mine, rev = renamed_before(repo)
    git(repo, "revert", "--no-edit", mine)                      # git applies it to the new name
    git(repo, "commit", "-q", "--amend", "-m", f"Undo\n\nThis reverts commit {mine}.")
    assert git(repo, "show", f"HEAD:{H}") == BASE.strip()
    assert "reverts" in why(repo, rev)


def test_a_merge_that_drops_the_work_after_a_rename_before_the_review_is_stale(repo, walk):
    mine, rev = renamed_before(repo)
    side = branch(repo, rev, "T-3: side", {Z: "1\n"})
    commit(repo, "T-3: main", {Z + "2": "1\n"})
    merged(repo, side, {H: BASE})
    assert H in why(repo, rev) and "git's own merge" in why(repo, rev)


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
    assert "reverts" in why(repo, rev)


def test_a_revert_that_keeps_the_side_with_the_work_is_not_stale(repo, walk):
    """`-m 2`: what the other side had is taken back, the reviewed work stays."""
    rev = two_sides(repo, THEIRS)
    m = merged(repo, rev, message="Merge branch 'side'")
    git(repo, "revert", "-m2", "--no-edit", m)
    assert git(repo, "show", f"HEAD:{F}") == WORK.strip()
    commit(repo, "T-3: later", {F: WORK + "# x\n"})
    assert stale(repo, rev) is None


def test_the_revert_of_a_merge_without_the_tasks_work_is_not_stale(repo, walk):
    rev = reviewed(repo)
    side = branch(repo, rev, "T-3: side", {F: BOTH})
    commit(repo, "T-3: main", {Z: "1\n"})
    m = merged(repo, side)
    git(repo, "revert", "-m1", "--no-edit", m)
    commit(repo, "T-3: later", {F: WORK + "# x\n"})
    assert stale(repo, rev) is None


def test_a_revert_that_names_nothing_here_is_unreadable(repo, walk):
    rev = reviewed(repo)
    commit(repo, f"Undo\n\nThis reverts commit {'e' * 40}.", {F: BASE})
    assert unreadable(repo, rev)
    commit(repo, f"T-3: about {TID}", {F: BASE + "# x\n"})       # another commit still gives the answer
    assert "names" in why(repo, rev)


def test_a_revert_to_what_is_no_parent_is_unreadable(repo, walk):
    rev, m = delivered(repo)
    commit(repo, f"Undo\n\nThis reverts commit {m}, reversing\nchanges made to {git(repo, 'rev-parse', m + '~2')}.",
           {F: BASE})
    assert unreadable(repo, rev)


def test_a_revert_of_a_commit_no_branch_has_any_more_is_read(repo, walk):
    """The task's commit was amended; the revert names the one before."""
    commit(repo, "T-1: a", {F: BASE})
    old = commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    git(repo, "commit", "-q", "--amend", "-m", f"{TID}: work, again", who=MINE)
    rev = git(repo, "rev-parse", "HEAD")
    commit(repo, f"Undo\n\nThis reverts commit {old}.", {F: BASE})
    assert "reverts" in why(repo, rev)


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
    assert F in why(repo, rev) and "merge" in why(repo, rev)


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
    assert "conflict" in why(repo, rev)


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
    assert F in why(repo, rev) and "git's own merge" in why(repo, rev)


def test_a_conflict_in_the_reviewed_file_too_is_stale(repo, walk):
    rev, side = with_conflict_elsewhere(repo, BASE.replace("    one()\n", "    uno()\n"))
    merged(repo, side, {Z: "both\n", F: WORK.replace("one()", "uno()")})
    assert F in why(repo, rev) and "conflict" in why(repo, rev)


def test_the_tasks_own_merge_of_main_does_not_make_mains_files_reviewed(repo, walk):
    base = commit(repo, "T-1: a", {F: BASE, Z: "0\n"})
    work = branch(repo, base, f"{TID}: work", {F: WORK}, who=MINE)
    commit(repo, "T-3: z", {Z: "1\n"})
    git(repo, "checkout", "-q", "--detach", work)
    rev = merged(repo, "main", who=MINE, message=f"{TID}: merge main")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", rev)
    commit(repo, f"T-3: z, after {TID}", {Z: "2\n"})
    assert stale(repo, rev) is None
    commit(repo, f"T-3: a, after {TID}", {F: BASE})
    assert F in why(repo, rev)


@pytest.mark.parametrize("by_hand", [False, True])
def test_a_later_merge_that_names_the_task_is_judged_by_its_result(repo, walk, by_hand):
    rev = two_sides(repo, THEIRS)
    merged(repo, rev, {F: THEIRS} if by_hand else None, message=f"{TID}: merge the branch")
    assert bool(stale(repo, rev)) is by_hand
    if by_hand:
        assert F in why(repo, rev)


# ── R5: a reviewed file that goes away without a rename ──────────────────────


@pytest.mark.parametrize("steps", {
    "deleted": [{F: None}],
    "copied, then deleted": [{G: WORK}, {F: None}],
    "moved onto another file": [{F: None, Z: WORK}],
    "moved and rewritten": [{F: None, G: LONG + "    check()\n"}],
    "renamed, then deleted": [{F: None, G: WORK}, {G: None}],
    "moved away and back, then deleted": [{F: None, G: WORK}, {G: None, F: WORK}, {F: None}],
    "renamed, a stub left, then deleted": [{F: None, G: WORK}, {F: "stub\n"}, {G: None}],
}.items(), ids=lambda x: x[0])
def test_a_reviewed_file_that_is_gone_is_stale(repo, walk, steps):
    commit(repo, "T-0: z", {Z: LONG})
    rev = reviewed(repo)
    for files in steps[1]:
        commit(repo, "T-3: tidy up", files)
    assert "is gone" in why(repo, rev)


def test_a_file_the_task_itself_removed_is_not_missed(repo, walk):
    commit(repo, "T-1: a", {F: BASE, Z: "1\n"})
    rev = commit(repo, f"{TID}: drop it", {F: None, Z: "2\n"}, who=MINE)
    commit(repo, "T-3: later", {Z: "3\n"})
    assert stale(repo, rev) is None


def test_a_file_that_went_away_before_the_review_is_looked_for_everywhere(repo, walk):
    """Copied, then deleted: git names no successor, so every later change is asked what it says."""
    mine = reviewed(repo)
    commit(repo, "T-3: copy", {G: WORK})
    rev = commit(repo, "T-3: delete", {F: None})
    commit(repo, "T-3: later", {G: WORK + "# x\n"})
    assert stale(repo, rev) is None
    commit(repo, f"Undo\n\nThis reverts commit {mine}.", {G: BASE})
    assert "reverts" in why(repo, rev)


# ── what is read, and what is not an answer ──────────────────────────────────


def test_the_conflicted_paths_are_read_as_they_are(repo):
    odd = "src/new\nline é.py"
    base = commit(repo, "T-1: a", {odd: "0\n", F: BASE})
    one, two = (branch(repo, base, f"T-3: {n}", {odd: n, F: t}) for n, t in (("1\n", WORK), ("2\n", THEIRS)))
    tree, conflicts = commit_records.clean_merge(repo.path, one, two)
    assert conflicts == {odd}
    assert git(repo, "show", f"{tree}:{F}") == BOTH.strip()


@pytest.mark.parametrize("sub", ["check-attr", "hash-object", "--disambiguate", "--octopus", "--show-toplevel"])
def test_a_failed_read_is_unreadable(repo, monkeypatch, sub):
    import subprocess
    rev, m = delivered(repo)
    commit(repo, f"T-3: undo\n\nThis reverts commit {git(repo, 'rev-parse', m + '^1')}.", {F: BOTH})
    assert stale(repo, rev) is None
    real = subprocess.run

    def run(cmd, *a, **kw):
        if any(str(w).startswith(sub) for w in cmd):
            return subprocess.CompletedProcess(cmd, 128, b"", b"fatal: x")
        return real(cmd, *a, **kw)
    vl._GIT_MEMO.clear(), vl._CLEAN_MERGES.clear(), vl._REVIEWED_BY.clear()
    monkeypatch.setattr(subprocess, "run", run)
    assert unreadable(repo, rev)
