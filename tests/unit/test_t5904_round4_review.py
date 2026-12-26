"""T-5904 round 4 — the findings of the independent review of the content check, F1-F9 (task file)."""
from __future__ import annotations

import errno
import os
import subprocess

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_staleness import (BASE, F, FAR, G, MINE, THEIRS, WORK, branch, commit, git, merged,  # noqa: F401
                                  no_kept_merges, reviewed, stale, two_sides, why)

from lib import commit_records
from lib import verdict_ledger as vl

H, Z = "lib/c.py", "src/z.py"
UNRELATED = "".join(f"value_{i} = {i * 7}\n" for i in range(30))


def entry(repo, message: str, path: str, mode: str, text: str | None = None, who: str = "Olga") -> str:
    """A commit that gives `path` the type `mode`, and the content `text` or the one it has."""
    if text is not None:
        (repo.path / "blob").write_text(text)
        oid = git(repo, "hash-object", "-w", "blob")
        (repo.path / "blob").unlink()
    else:
        oid = git(repo, "rev-parse", f"HEAD:{path}")
    git(repo, "update-index", "--add", "--cacheinfo", f"{mode},{oid},{path}")
    git(repo, "commit", "-q", "-m", message, who=who)
    git(repo, "reset", "-q", "--hard")
    return git(repo, "rev-parse", "HEAD")


# ── F1, F2: what kind of thing a path is ─────────────────────────────────────


@pytest.mark.parametrize("was, now", [("100644", "120000"), ("120000", "100644")])
@pytest.mark.parametrize("made", [True, False], ids=["made by the task", "changed by it"])
def test_another_type_with_the_same_content_is_stale(repo, was, now, made):
    if not made:
        entry(repo, "T-1: a", F, was, "old")
    rev = entry(repo, f"{TID}: work", F, was, "target", MINE)
    assert stale(repo, rev) is None
    entry(repo, "T-3: retype", F, now)
    assert f"has mode {now}, not {was}" in why(repo, rev)


@pytest.mark.parametrize("before, then, now, holds", [
    (("120000", "a"), ("100644", "a"), ("100644", "b"), False),         # the task made a file of a link
    (("100644", "a"), ("100644", "a"), ("120000", "a"), False),
    (("120000", "a"), ("120000", "a"), ("120000", "b"), False),
    (("160000", "a"), ("160000", "b"), ("100644", "b"), False),
    (("100644", "a"), ("100644", "a"), ("100755", "b"), True),          # nothing reviewed there
    (("100644", "a"), ("100644", "b"), ("100755", "b"), True),
    (("100644", "a"), ("100755", "a"), ("100644", "a"), False),
    (None, ("100644", "a"), ("100755", "a"), False),
    (None, ("120000", "a"), ("120000", "a"), True)])
def test_what_stands(repo, before, then, now, holds):
    assert (vl._lost(repo.path, before, then, now) == "") is holds


def test_a_type_change_after_an_answer_in_the_same_process(repo):
    rev = reviewed(repo)
    commit(repo, "T-3: far", {F: FAR})
    assert stale(repo, rev) is None             # this answer is kept
    entry(repo, "T-3: a link", F, "120000")
    assert "has mode 120000" in why(repo, rev)


def test_the_kept_answers_tell_types_apart(repo):
    rev = reviewed(repo)
    old = ("100644", git(repo, "rev-parse", f"{rev}^:{F}"))
    then = ("100644", git(repo, "rev-parse", f"{rev}:{F}"))
    far = git(repo, "rev-parse", f"{commit(repo, 'T-3: far', {F: FAR})}:{F}")
    assert vl._lost(repo.path, old, then, ("100644", far)) == ""
    assert vl._lost(repo.path, ("120000", old[1]), then, ("100644", far)) != ""


# ── F3: what the task undid ──────────────────────────────────────────────────


@pytest.mark.parametrize("moved", ["", "by the task", "by others"])
def test_a_line_the_task_restored_is_protected(repo, moved):
    commit(repo, "T-1: a", {F: WORK, Z: "1\n"})
    commit(repo, f"{TID}: begin", {Z: "2\n"}, who=MINE)
    commit(repo, "T-3: drop the check", {F: BASE})
    rev = commit(repo, f"{TID}: restore it", {F: WORK}, who=MINE)
    at = F
    if moved:
        by = (f"{TID}: move", MINE) if moved == "by the task" else ("T-3: move",)
        rev, at = commit(repo, by[0], {F: None, G: WORK}, *by[1:]), G
    commit(repo, "T-3: far", {at: FAR})
    assert bool(stale(repo, rev)) is (moved == "by others")     # round 6
    commit(repo, "T-3: drop it again", {at: THEIRS})
    assert f"{at} no longer has" in why(repo, rev)


def test_a_file_the_task_took_away_is_protected_whoever_made_it(repo):
    commit(repo, f"{TID}: begin", {Z: "2\n"}, who=MINE)
    commit(repo, "T-3: debug", {G: UNRELATED})
    rev = commit(repo, f"{TID}: no debug", {G: None}, who=MINE)
    assert stale(repo, rev) is None
    commit(repo, "T-3: debug again", {G: UNRELATED})
    assert f"{G}, which the change" in why(repo, rev) and "there again" in why(repo, rev)


@pytest.mark.parametrize("by_others", [True, False])
def test_a_file_the_task_took_away_twice(repo, by_others):
    """Whoever had added it: the review was of a tree without it (round 8)."""
    commit(repo, f"{TID}: add", {G: UNRELATED}, who=MINE)
    commit(repo, f"{TID}: take out", {G: None, Z: "1\n"}, who=MINE)
    commit(repo, "T-3: add" if by_others else f"{TID}: add", {G: "x\n"})
    rev = commit(repo, f"{TID}: take out again", {G: None}, who=MINE)
    commit(repo, "T-3: g", {G: "y\n"})
    assert f"{G}, which the change reviewed at {rev[:9]} took away" in why(repo, rev)


@pytest.mark.parametrize("by_others", [True, False])
def test_a_task_that_owns_the_first_commit(repo, by_others):
    """There is nothing before its work, so all that is there is new, and what it took away stays away."""
    git(repo, "checkout", "-q", "--orphan", "root")
    git(repo, "rm", "-rfq", ".")
    commit(repo, f"{TID}: root", {F: WORK}, who=MINE)
    commit(repo, "T-3: debug" if by_others else f"{TID}: debug", {G: UNRELATED})
    rev = commit(repo, f"{TID}: no debug", {G: None}, who=MINE)
    assert stale(repo, rev) is None
    commit(repo, "T-3: debug again", {G: UNRELATED})
    assert f"{G}, which the change reviewed at {rev[:9]} took away" in why(repo, rev)
    commit(repo, "T-3: no", {G: None, F: FAR})
    assert "all of it was new" in why(repo, rev)


# ── F4: several files go on for one ──────────────────────────────────────────


@pytest.mark.parametrize("keeps", [True, False])
@pytest.mark.parametrize("copy", ["attic/a.py", "zz/a.py"])
def test_every_file_made_from_a_reviewed_one_must_have_the_change(repo, keeps, copy):
    """Before the review; a file that goes away after it is stale (round 5)."""
    reviewed(repo)
    rev = commit(repo, "T-3: two copies, and go on", {F: FAR, "src/new.py": WORK, copy: WORK})
    commit(repo, "T-3: rewrite", {"src/new.py": FAR if keeps else THEIRS})
    if keeps:
        assert stale(repo, rev) is None
    else:
        assert "src/new.py no longer has" in why(repo, rev)


# ── F5: a file that looks like one somebody deleted ──────────────────────────


@pytest.mark.parametrize("text", [WORK, FAR], ids=["identical", "similar"])
def test_a_new_file_is_new_however_much_it_is_like_a_deleted_one(repo, text):
    commit(repo, "T-1: a", {F: WORK})
    commit(repo, f"{TID}: begin", {Z: "1\n"}, who=MINE)
    commit(repo, "T-3: delete", {F: None})
    rev = commit(repo, f"{TID}: a new file", {G: text}, who=MINE)
    assert stale(repo, rev) is None
    commit(repo, "T-3: edit", {G: text + "# x\n"})
    assert f"{G} is not as reviewed, and all of it was new" in why(repo, rev)


def test_a_file_the_task_itself_moved_is_not_new(repo):
    commit(repo, "T-1: a", {F: BASE})
    commit(repo, f"{TID}: move", {F: None, G: BASE}, who=MINE)
    rev = commit(repo, f"{TID}: and on", {G: None, H: WORK}, who=MINE)
    commit(repo, "T-3: far", {H: FAR})
    assert stale(repo, rev) is None
    commit(repo, "T-3: drop", {H: THEIRS})
    assert f"{H} no longer has" in why(repo, rev)


# ── F6: what a path is relative to ───────────────────────────────────────────


@pytest.mark.parametrize("how", ["config", "parameters"])
def test_a_project_below_the_top_with_relative_paths_set(repo, monkeypatch, how):
    commit(repo, "T-1: a", {f"proj/{F}": BASE, G: BASE})
    rev = commit(repo, f"{TID}: work", {f"proj/{F}": WORK, G: WORK}, who=MINE)
    if how == "config":
        git(repo, "config", "diff.relative", "true")
    else:
        monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'diff.relative=true'")

    def ask():
        return vl._stale_fault(vl._Base(repo.path / "proj", TID, ""), {"revision": rev})
    commit(repo, "T-3: far", {f"proj/{F}": FAR})
    assert ask() is None
    commit(repo, "T-3: drop", {f"proj/{F}": THEIRS})
    assert f"proj/{F} no longer has" in ask()[1]
    commit(repo, "T-3: back, and drop outside", {f"proj/{F}": WORK, G: BASE})
    assert f"{G} no longer has" in ask()[1]


def test_every_question_about_paths_is_asked_at_the_top(repo, monkeypatch):
    commit(repo, "T-1: a", {f"proj/{F}": BASE})
    commit(repo, f"{TID}: work", {f"proj/{F}": WORK}, who=MINE)
    rev = commit(repo, "T-3: move", {f"proj/{F}": FAR, f"proj/{G}": WORK})
    side = branch(repo, rev, "T-3: side", {Z: "1\n"})
    commit(repo, "T-3: main", {H: "1\n"})
    merged(repo, side)
    asked, real = [], subprocess.run

    def run(cmd, *a, **kw):
        asked.append((cmd, kw.get("cwd")))
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    assert vl._stale_fault(vl._Base(repo.path / "proj", TID, ""), {"revision": rev}) is None
    diffs = [(cmd, cwd) for cmd, cwd in asked if "diff-tree" in cmd]
    assert {"--raw", "--no-abbrev", "--name-status"} <= {w for cmd, _ in diffs for w in cmd}
    assert all("--no-relative" in cmd for cmd, _ in diffs)
    top = str(repo.path.resolve())
    assert all(os.path.realpath(cwd) == top for _, cwd in diffs)


# ── F7: nothing is an answer only when it is true ────────────────────────────


def silent(monkeypatch, *words: str) -> None:
    """Every git call with all of `words` succeeds and says nothing."""
    real = subprocess.run

    def run(cmd, *a, **kw):
        if all(any(w in part for part in cmd) for w in words):
            return subprocess.CompletedProcess(cmd, 0, b"", b"")
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)


def test_an_empty_difference_is_not_believed(repo, monkeypatch):
    rev = reviewed(repo)
    head = commit(repo, "T-3: drop", {F: BASE})
    silent(monkeypatch, "diff-tree", "--no-abbrev", rev, head)
    got = stale(repo, rev)
    assert got and isinstance(got[1], vl.Unreadable) and "answered two ways" in got[1]


def test_a_difference_without_the_reviewed_file_is_not_believed(repo, monkeypatch):
    """The answer has only what is left out of the check; the listings say more."""
    rev = reviewed(repo)
    head = commit(repo, "T-3: drop", {F: BASE, ".context/working/x": "1\n"})
    real = subprocess.run

    def run(cmd, *a, **kw):
        if "diff-tree" in cmd and "--no-abbrev" in cmd and head in cmd:
            return subprocess.CompletedProcess(cmd, 0, b".context/working/x\0", b"")
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    assert isinstance(stale(repo, rev)[1], vl.Unreadable)


def test_no_commit_after_the_review_is_not_believed(repo, monkeypatch):
    rev = reviewed(repo)
    head = commit(repo, f"T-3: far, see {TID}", {F: FAR})
    vl._COMMITS_MEMO.clear()
    silent(monkeypatch, "rev-list", f"{rev}..{head}")
    assert isinstance(stale(repo, rev)[1], vl.Unreadable)


@pytest.mark.parametrize("files", [{}, {".context/working/x": "1\n"}], ids=["the same tree", "only records"])
def test_no_difference_is_no_fault(repo, files):
    rev = reviewed(repo)
    commit(repo, "T-3: nothing", files)
    assert stale(repo, rev) is None


# ── F8: a later merge that names the task ────────────────────────────────────


@pytest.mark.parametrize("message", [f"T-4: merge\n\nneeds {TID}", f"Merge branch 'x'\n\nsee {TID}", f"{TID}: merge"])
@pytest.mark.parametrize("first", [True, False], ids=["main unchanged", "main changed it"])
def test_a_merge_that_names_the_task_counts_against_any_parent(repo, message, first):
    """The merge has one parent's version of the reviewed file as it is; the edit in it is far from the work."""
    rev = reviewed(repo)
    edit, other = {F: FAR}, {Z: "1\n"}
    side = branch(repo, rev, "T-3: side", edit if first else other)
    commit(repo, "T-3: main", other if first else edit)
    m = merged(repo, side, message=message)
    assert f"commit {m[:9]}" in why(repo, rev)
    git(repo, "commit", "-q", "--amend", "-m", "Merge branch 'x'")
    assert stale(repo, rev) is None


def test_a_merge_that_names_the_task_and_brings_in_a_move(repo):
    rev = reviewed(repo)
    side = branch(repo, rev, "T-3: move", {F: None, G: WORK})
    commit(repo, "T-3: main", {Z: "1\n"})
    m = merged(repo, side, message=f"T-4: merge\n\nneeds {TID}")
    assert f"commit {m[:9]}" in why(repo, rev)


def test_a_merge_that_names_the_task_and_leaves_its_files_alone(repo):
    rev = reviewed(repo)
    side = branch(repo, rev, "T-3: side", {Z: "1\n"})
    commit(repo, "T-3: main", {H: "1\n"})
    merged(repo, side, message=f"T-4: merge\n\nneeds {TID}")
    assert stale(repo, rev) is None


# ── F9: how much fits on a command line ──────────────────────────────────────


def test_groups_of_paths_fit_on_a_command_line():
    names = [f"{'d' * 200}/{i}" for i in range(3000)]
    got = list(vl._batches(names))
    assert [f for some in got for f in some] == names
    assert all(len(some) <= 400 and sum(map(len, some)) < 200_000 for some in got)
    assert list(vl._batches([])) == []
    with pytest.raises(vl.HistoryUnreadable):
        list(vl._batches(["y", "x" * 300_000]))


def test_the_sources_are_given_in_groups_too(repo, monkeypatch):
    old = commit(repo, "T-1: a", {F: WORK, G: UNRELATED})
    new = commit(repo, "T-3: copy", {H: WORK, Z: UNRELATED})
    monkeypatch.setattr(vl, "_batches", lambda paths, *a: ([p] for p in paths))
    sizes, real = [], commit_records.moves
    monkeypatch.setattr(commit_records, "moves", lambda r, a, b, *spec, **kw: sizes.append(len(spec)) or real(
        r, a, b, *spec, **kw))
    assert vl._made_from(repo.path, old, new, [F, G], [H, Z]) == {H: [F], Z: [G]}
    assert sizes == [2] * 4


@pytest.mark.parametrize("sub", ["--find-copies-harder", "ls-tree", "--no-abbrev"])
def test_too_long_a_command_line_is_unreadable(repo, monkeypatch, sub):
    reviewed(repo)
    rev = commit(repo, "T-3: move", {F: None, G: WORK})
    commit(repo, "T-3: far", {G: FAR})
    real = subprocess.run

    def run(cmd, *a, **kw):
        if sub in cmd:
            raise OSError(errno.E2BIG, "Argument list too long")
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    got = stale(repo, rev)
    assert got and isinstance(got[1], vl.Unreadable) and "Argument list too long" in got[1]
