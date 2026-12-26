"""T-5904 round 10 — files made from ones the task took away, which later commits of the task count, and which paths are
framework state: M1-M4 and M7 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, LONG, Z
from test_t5904_staleness import (BASE, F, MINE, WORK, branch, commit, merged, no_kept_merges,  # noqa: F401
                                  reviewed, stale, why)

from lib import task_commits
from lib import verdict_ledger as vl

STATE = ".context/working/x"
NEW = "lib/again.py"
EDITED = LONG.replace("value_7 =", "value_seven =")
NAMES = f"T-2: bring it back, undoes {TID}"


def removed(repo, mixed: bool, before: str = "") -> str:
    """The task takes Z away; with `mixed` it also changes F. With `before` it empties Z to that first."""
    commit(repo, "T-1: a", {F: BASE, Z: LONG})
    if before:
        commit(repo, f"{TID}: empty it", {Z: before}, who=MINE)
    return commit(repo, f"{TID}: remove", {Z: None, **({F: WORK} if mixed else {})}, who=MINE)


# ── M1: a file made from one the task took away ──────────────────────────────


@pytest.mark.parametrize("text", [LONG, EDITED], ids=["identical", "lightly edited"])
@pytest.mark.parametrize("mixed", [False, True], ids=["deletion only", "mixed"])
def test_a_removed_file_that_comes_back_under_a_new_name(repo, mixed, text):
    rev = removed(repo, mixed)
    sha = commit(repo, NAMES, {NEW: text})
    assert f"commit {sha[:9]}, made after reviewed revision {rev[:9]}, touches {NEW} and names {TID}" in why(repo, rev)


@pytest.mark.parametrize("mixed", [False, True], ids=["deletion only", "mixed"])
def test_a_file_made_from_a_removed_one_before_the_commit_that_names_the_task(repo, mixed):
    rev = removed(repo, mixed)
    commit(repo, "T-2: bring it back", {NEW: LONG})
    assert stale(repo, rev) is None                     # nobody names the task, and the file is not back in its place
    commit(repo, f"T-2: drop it, see {TID}", {NEW: None, H: "1\n"})
    assert f"touches {NEW}" in why(repo, rev)


def test_a_merge_that_names_the_task_brings_it_back(repo):
    rev = removed(repo, False)
    side = branch(repo, rev, "T-2: bring it back", {NEW: LONG})
    commit(repo, "T-3: on", {H: "1\n"})
    merged(repo, side, message=NAMES)
    assert f"touches {NEW}" in why(repo, rev)


def test_a_removed_file_as_it_was_before_the_task_emptied_it(repo):
    rev = removed(repo, False, before="# nothing here\n")
    commit(repo, NAMES, {NEW: LONG})
    assert f"touches {NEW}" in why(repo, rev)


def test_a_file_only_the_task_had_made_and_took_away(repo):
    commit(repo, "T-1: a", {F: BASE})
    commit(repo, f"{TID}: add", {Z: LONG}, who=MINE)
    rev = commit(repo, f"{TID}: remove, and go on", {Z: None, F: WORK}, who=MINE)
    commit(repo, NAMES, {NEW: LONG})
    assert f"touches {NEW}" in why(repo, rev)


@pytest.mark.parametrize("message, files", [
    (NAMES, {NEW: "something()\nelse_entirely()\n"}), ("T-2: bring it back", {NEW: LONG})],
    ids=["another file", "no mention"])
def test_what_is_not_made_from_it_or_does_not_name_the_task_stands(repo, message, files):
    rev = removed(repo, True)
    commit(repo, message, files)
    assert stale(repo, rev) is None


def test_a_file_that_was_there_beside_the_removed_one_is_not_made_from_it(repo):
    commit(repo, "T-1: a", {F: BASE, Z: LONG, H: LONG})
    rev = commit(repo, f"{TID}: remove", {Z: None}, who=MINE)
    commit(repo, f"T-2: go on, see {TID}", {H: EDITED})
    assert stale(repo, rev) is None


# ── M2, M7: later commits of the task ────────────────────────────────────────

DIST, KIT = "dist/x.js", "docs/kit/records/1.yaml"


def declared(repo) -> str:
    commit(repo, "T-1: declare", {".framework.yaml": "RELEASE_ARTIFACT_PATHS: docs/kit/records/\n"})
    return reviewed(repo)


OWN = pytest.mark.parametrize("message", [f"{TID}: follow-up", f"fixup! {TID}: work"])


@OWN
@pytest.mark.parametrize("files, counts", [
    ({STATE: "1\n"}, None), ({STATE: "1\n", H: "1\n"}, H), ({STATE: "1\n", F: WORK + "\n\nmore()\n"}, F), ({}, "changes no file"),
    ({DIST: "1\n"}, None), ({KIT: "1\n"}, None), ({STATE: "1\n", DIST: "1\n", KIT: "1\n"}, None),
    ({DIST: "1\n", H: "1\n"}, H), ({STATE: "1\n", KIT: "1\n", H: "1\n"}, H), ({"docs/kit/x": "1\n"}, "docs/kit/x")],
    ids=["state", "state and a file", "state and a reviewed file", "nothing", "dist", "declared",
         "state, dist and declared", "dist and a file", "state, declared and a file", "beside the declared"])
def test_a_later_commit_of_the_task_with_an_unrelated_change(repo, message, files, counts):
    rev = declared(repo)
    sha = commit(repo, message, files, who=MINE)
    commit(repo, "T-3: unrelated", {Z: "1\n"})
    if counts is None:
        assert stale(repo, rev) is None
    else:
        said = why(repo, rev)
        assert f"{TID} work changed after reviewed revision" in said and sha[:9] in said and counts in said


@pytest.mark.parametrize("path", [DIST, KIT])
def test_only_release_artifacts_changed(repo, path):
    """By another task that names this one, and by this task (operator ruling 2026-12-26, T-4779)."""
    rev = declared(repo)
    commit(repo, f"T-3: release 1\n\nShips {TID}", {path: "1\n"})
    assert stale(repo, rev) is None
    commit(repo, f"{TID}: patch", {path: "2\n"}, who=MINE)
    assert stale(repo, rev) is None


OTHER = "T-3"


@pytest.mark.parametrize("message", [f"{TID}, {OTHER}: release 1", f"release 1\n\nShips {TID} and {OTHER}"])
@pytest.mark.parametrize("later", [False, True], ids=["last", "and a change after it"])
def test_a_release_of_two_tasks_leaves_both_greens(repo, message, later):
    """One release commit that is the work of both; it counts only when it also touches what was reviewed."""
    declared(repo)
    rev = commit(repo, f"{OTHER}: work", {H: LONG})     # both are reviewed here

    def of(tid: str):
        return vl._stale_fault(vl._Base(repo.path, tid, ""), {"revision": rev})
    commit(repo, message, {DIST: "1\n", KIT: "1\n"})
    if later:
        commit(repo, "T-4: unrelated", {Z: "1\n"})
    assert of(TID) is None and of(OTHER) is None
    commit(repo, message, {DIST: "2\n", KIT: "2\n", F: WORK + "\n\nmore()\n"})
    for t in (TID, OTHER):
        said = of(t)
        assert said[0] == "stale-review" and f"{t} work changed after" in said[1] and f"touches {F}" in said[1]


def test_a_later_merge_of_the_task_that_differs_in_state_only(repo):
    rev = reviewed(repo)
    side = branch(repo, rev, "T-3: records", {STATE: "1\n"})
    commit(repo, "T-3: records too", {STATE + "2": "1\n"})
    merged(repo, side, message=f"{TID}: merge")
    commit(repo, "T-3: unrelated", {Z: "1\n"})
    assert stale(repo, rev) is None


def test_all_that_ships_is_as_reviewed(repo):
    """No question is asked then, whatever the task's later commits did."""
    rev = declared(repo)
    commit(repo, f"{TID}: nothing", {}, who=MINE)
    commit(repo, f"{TID}: there", {F: BASE, DIST: "1\n", KIT: "1\n"}, who=MINE)
    commit(repo, f"{TID}: and back", {F: WORK, DIST: None, KIT: None, STATE: "1\n"}, who=MINE)
    assert stale(repo, rev) is None


# ── M3: what is framework state ──────────────────────────────────────────────

AUTHORED = [".tasks/templates/default.md", ".tasks/workflow/x.md", ".context/project/workflows/x.yaml",
            ".context/project/governance.yaml", ".context/cron-registry.yaml", ".context/designer/projects/p/v1.bpmn",
            ".context/something-new/x", ".context/working.md", ".tasks/activex"]


@pytest.mark.parametrize("path", AUTHORED)
def test_authored_files_in_the_state_trees_are_work(repo, path):
    commit(repo, "T-1: a", {path: BASE})
    rev = commit(repo, f"{TID}: work", {path: WORK}, who=MINE)
    commit(repo, "T-3: unrelated", {Z: "1\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: undo", {path: BASE})
    assert f"{path} no longer has" in why(repo, rev)


@pytest.mark.parametrize("path", AUTHORED)
def test_a_later_commit_of_the_task_on_an_authored_file_counts(repo, path):
    rev = reviewed(repo)
    commit(repo, f"{TID}: more", {path: "1\n"}, who=MINE)
    assert f"touches {path}" in why(repo, rev)


@pytest.mark.parametrize("entry", vl._NOT_WORK)
def test_state_is_not_work(repo, entry):
    path = entry + "x" if entry.endswith("/") else entry
    rev = reviewed(repo)
    commit(repo, f"{TID}: records", {path: "1\n"}, who=MINE)
    assert stale(repo, rev) is None
    commit(repo, "T-3: unrelated", {Z: "1\n"})
    assert stale(repo, rev) is None


def test_the_whole_trees_are_not_state():
    assert not {".context/", ".tasks/", ".context", ".tasks"} & {*vl._NOT_WORK}
    assert all(e.startswith((".context/", ".tasks/")) for e in vl._NOT_WORK)


def test_no_release_artifact_may_be_declared_in_the_state_trees(repo):
    entries = ".context/designer/projects/ .tasks/templates/x/ .context/working/y/"
    commit(repo, "T-1: declare", {".framework.yaml": f"RELEASE_ARTIFACT_PATHS: {entries}\n"})
    ok, bad = vl.declared_release_artifacts(repo.path)
    assert ok == () and [e for e, _ in bad] == entries.split()


# ── M4: the task in any place of the list a subject opens with ───────────────

LISTS = [f"T-2, {TID}: add", f"T-2/{TID}: add", f"T-2 & {TID}: add", f"T-2, T-4 and {TID}: add", f"{TID}, T-2: add"]


@pytest.mark.parametrize("message", LISTS)
@pytest.mark.parametrize("files", [{H: "1\n"}, {}], ids=["an unrelated file", "empty"])
def test_a_subject_that_lists_the_task_anywhere_is_its_work(repo, message, files):
    assert task_commits.owns(message, TID)
    rev = reviewed(repo)
    sha = commit(repo, message, files)
    commit(repo, "T-3: unrelated", {Z: "1\n"})
    assert f"{TID} work changed after reviewed revision {rev[:9]} (commit {sha[:9]}" in why(repo, rev)


def test_a_subject_that_only_mentions_the_task_after_its_list_is_not(repo):
    message = f"T-2: add, after {TID}"
    assert not task_commits.owns(message, TID)
    rev = reviewed(repo)
    commit(repo, message, {H: "1\n"})
    assert stale(repo, rev) is None
