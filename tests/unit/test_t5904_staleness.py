"""T-5904 — a green is stale when the reviewed work may no longer ship: decided by who made a later
change, by whether the reviewed revision is still in the history, and by git's own merge.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from test_t5892_commit_record_framing import TID, Repo, fresh_memos, repo, walk  # noqa: F401

from lib import commit_records
from lib import verdict_ledger as vl

F, G = "src/a.py", "src/b.py"
BASE = "def run():\n    one()\n    two()\n    three()\n\n\ndef unused():\n    four()\n    five()\n"
WORK = BASE.replace("    one()\n", "    check()\n    one()\n")        # what the task adds
MINE, OTHER = "Mallory", "Olga"                                       # the task's producer, somebody else


@pytest.fixture(autouse=True)
def no_kept_merges():
    vl._CLEAN_MERGES.clear()


def git(repo: Repo, *args: str, who: str = OTHER, ok: bool = True) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": who, "GIT_AUTHOR_EMAIL": f"{who.lower()}@x",
           "GIT_COMMITTER_NAME": who, "GIT_COMMITTER_EMAIL": f"{who.lower()}@x"}
    cp = subprocess.run(["git", *args], cwd=repo.path, capture_output=True, text=True, env=env,
                        errors="surrogateescape")
    assert not ok or cp.returncode == 0, cp.stderr
    return cp.stdout.strip()


def commit(repo: Repo, message: str, files: dict[str, str | None], who: str = OTHER) -> str:
    """An ordinary commit; None deletes the file."""
    repo.write({f: t for f, t in files.items() if t is not None})
    for f, t in files.items():
        if t is None:
            (repo.path / f).unlink()
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message, who=who)
    return git(repo, "rev-parse", "HEAD")


def reviewed(repo: Repo, text: str = WORK) -> str:
    commit(repo, "T-1: a", {F: BASE})
    return commit(repo, f"{TID}: work", {F: text}, who=MINE)


def stale(repo: Repo, rev: str):
    return vl._stale_fault(vl._Base(repo.path, TID, ""), {"revision": rev})


def why(repo: Repo, rev: str) -> str:
    """The reason the green at `rev` is stale; it must be an answer, not a failed read."""
    got = stale(repo, rev)
    assert got and got[0] == "stale-review" and not isinstance(got[1], vl.Unreadable), got
    return got[1]


def merged(repo: Repo, other: str, files: dict[str, str | None] | None = None, who: str = OTHER,
           message: str = "Merge branch 'x'") -> str:
    """git's merge of `other` into HEAD, its result then edited with `files`."""
    git(repo, "merge", "-q", "--no-ff", "--no-commit", other, who=who, ok=files is None)
    return commit(repo, message, files or {}, who=who)


def branch(repo: Repo, at: str, message: str, files: dict[str, str | None], who: str = OTHER) -> str:
    """A commit on top of `at`, on no branch HEAD is on."""
    git(repo, "checkout", "-q", "--detach", at)
    sha = commit(repo, message, files, who)
    git(repo, "checkout", "-q", "main")
    return sha


# ── who made the later change (a) ────────────────────────────────────────────


@pytest.mark.parametrize("message", ["T-3: rewrite", "tidy up", "T-3: gone"])
def test_an_edit_by_somebody_else_is_not_stale(repo, walk, message):
    rev = reviewed(repo)
    commit(repo, message, {F: None if "gone" in message else "nothing left\n"})
    assert stale(repo, rev) is None


@pytest.mark.parametrize("message", ["T-3: rewrite", "tidy up"])
def test_a_producer_under_another_id_or_none_is_stale(repo, walk, message):
    rev = reviewed(repo)
    sha = commit(repo, message, {F: BASE}, who=MINE)
    assert sha[:9] in why(repo, rev) and "producer" in why(repo, rev)


@pytest.mark.parametrize("role", ["AUTHOR", "COMMITTER"])
@pytest.mark.parametrize("part", ["NAME", "EMAIL"])
def test_either_identity_and_either_part_of_it_counts(repo, monkeypatch, role, part):
    rev = reviewed(repo)
    repo.write({F: BASE})
    env = {**os.environ, **{f"GIT_{r}_{p}": "olga" for r in ("AUTHOR", "COMMITTER") for p in ("NAME", "EMAIL")},
           f"GIT_{role}_{part}": {"NAME": MINE, "EMAIL": "mallory@x"}[part]}
    subprocess.run(["git", "commit", "-qam", "T-3: x"], cwd=repo.path, check=True, env=env)
    assert "producer" in why(repo, rev)


def test_a_name_without_ascii_letters_is_compared_too(repo):
    commit(repo, "T-1: a", {F: BASE})
    rev = commit(repo, f"{TID}: work", {F: WORK}, who="李雷")
    git(repo, "-c", "user.name=x", "commit", "-q", "--allow-empty", "-m", "T-3: x", who="李雷")
    repo.write({F: BASE})
    git(repo, "commit", "-qam", "T-3: y", who="李雷")
    assert "producer" in why(repo, rev)


def test_a_plain_revert_is_stale_whoever_makes_it(repo, walk):
    rev = reviewed(repo)
    git(repo, "revert", "--no-edit", rev)
    assert TID in git(repo, "log", "-1", "--format=%B")
    assert stale(repo, rev)
    git(repo, "commit", "-q", "--amend", "-m", f"Undo it\n\nThis reverts commit {rev}.")
    assert "reverts" in why(repo, rev)
    git(repo, "commit", "-q", "--amend", "-m", f"Undo it\n\nThis reverts commit {rev[:10]} (work, 2026-01-01).")
    assert "reverts" in why(repo, rev)


def test_a_revert_of_somebody_elses_commit_is_not_stale(repo, walk):
    commit(repo, "T-1: a", {F: BASE})
    rev = commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    theirs = commit(repo, "T-3: more", {F: WORK + "\n# more\n"})
    commit(repo, "T-3: and more", {F: WORK + "\n# more\n# and more\n"})
    commit(repo, f"T-3: undo\n\nThis reverts commit {theirs}.", {F: WORK + "\n# and more\n"})
    assert stale(repo, rev) is None


@pytest.mark.parametrize("message", [f"fixup! {TID}: work", f"fix({TID}): x", f"{TID} work", f"T-3: x\n\nafter {TID}"])
def test_a_commit_that_names_the_task_is_stale_whoever_makes_it(repo, walk, message):
    rev = reviewed(repo)
    sha = commit(repo, message, {F: BASE})
    assert sha[:9] in why(repo, rev)


def test_what_does_not_touch_the_reviewed_paths_does_not_count(repo, walk):
    rev = reviewed(repo)
    commit(repo, f"T-3: x\n\nafter {TID}", {G: "1\n"}, who=MINE)
    commit(repo, "T-3: rewrite", {F: "x\n"})
    assert stale(repo, rev) is None


def test_work_of_the_task_on_a_new_path_was_never_reviewed(repo, walk):
    rev = reviewed(repo)
    commit(repo, f"{TID}: more", {G: "1\n"})
    assert G in why(repo, rev)


def test_a_change_that_was_put_back_is_not_stale(repo, walk):
    rev = reviewed(repo)
    commit(repo, "T-3: x", {F: BASE}, who=MINE)
    commit(repo, "T-3: put back", {F: WORK}, who=MINE)
    assert stale(repo, rev) is None


# ── the reviewed revision left the history (b) ───────────────────────────────


@pytest.mark.parametrize("how", ["reset", "squash", "never-merged"])
def test_a_reviewed_revision_that_is_not_in_the_history_is_stale(repo, walk, how):
    base = commit(repo, "T-1: a", {F: BASE})
    rev = commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    git(repo, "branch", "kept", rev)
    git(repo, "reset", "-q", "--hard", base)
    if how == "squash":
        commit(repo, "T-3: squashed", {F: WORK})
    if how == "never-merged":
        commit(repo, "T-3: other", {G: "1\n"})
    assert "not in the history" in why(repo, rev)


# ── renames ──────────────────────────────────────────────────────────────────


def test_a_rename_by_somebody_else_is_followed(repo, walk):
    rev = reviewed(repo)
    commit(repo, "T-3: move", {F: None, G: WORK})
    assert stale(repo, rev) is None
    commit(repo, "T-3: move on", {G: None, "lib/c.py": WORK + "# moved\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-4: drop it", {"lib/c.py": BASE}, who=MINE)
    assert "lib/c.py" in why(repo, rev)


def test_a_rename_then_a_merge_that_drops_the_work_is_stale(repo, walk):
    rev = reviewed(repo)
    old = branch(repo, rev, "T-3: old side", {"src/z.py": "1\n"})
    commit(repo, "T-3: move", {F: None, G: WORK})
    merged(repo, old, {G: BASE})
    assert G in why(repo, rev) and "merge" in why(repo, rev)


# ── merges (c) ───────────────────────────────────────────────────────────────


def two_sides(repo: Repo, main: str) -> str:
    """The task's work reviewed on a branch of its own; main has `main`. HEAD is main."""
    base = commit(repo, "T-1: a", {F: BASE})
    rev = branch(repo, base, f"{TID}: work", {F: WORK}, who=MINE)
    commit(repo, "T-3: other", {F: main})
    return rev


THEIRS = BASE.replace("five()", "FIVE()")
BOTH = WORK.replace("five()", "FIVE()")


def test_gits_own_merge_is_not_stale(repo, walk):
    rev = two_sides(repo, THEIRS)
    merged(repo, rev)
    assert git(repo, "show", f"HEAD:{F}") == BOTH.strip()
    assert stale(repo, rev) is None


@pytest.mark.parametrize("result", {
    "dropped": THEIRS,
    "moved": THEIRS.replace("    four()\n", "    check()\n    four()\n"),
    "neutralised": BOTH.replace("    check()\n", "    return\n    check()\n"),
    "reordered": BOTH.replace("    check()\n    one()\n", "    one()\n    check()\n"),
    "deleted": None}.items(), ids=lambda x: x[0])
def test_a_merge_edited_by_hand_is_stale(repo, walk, result):
    rev = two_sides(repo, THEIRS)
    sha = merged(repo, rev, {F: result[1]})
    assert sha[:9] in why(repo, rev) and "git's own merge" in why(repo, rev)


def test_a_merge_that_resolved_a_conflict_is_stale(repo, walk):
    rev = two_sides(repo, BASE.replace("    one()\n", "    uno()\n"))
    merged(repo, rev, {F: WORK.replace("one()", "uno()")})
    assert "conflict" in why(repo, rev)


def test_a_merge_of_more_than_two_parents_is_stale(repo, walk):
    rev = two_sides(repo, THEIRS)
    third = branch(repo, "main", "T-3: third", {G: "1\n"})
    tree = git(repo, "merge-tree", "--write-tree", "main", rev)
    git(repo, "update-ref", "HEAD", git(repo, "commit-tree", tree, "-p", "main", "-p", rev, "-p", third, "-m", "x"))
    assert "3 parents" in why(repo, rev)


def test_a_merge_away_from_the_reviewed_paths_is_not_asked(repo, walk, monkeypatch):
    rev = reviewed(repo)
    side = branch(repo, rev, "T-3: side", {G: "1\n"})
    commit(repo, "T-3: main", {G: "2\n"})
    merged(repo, side, {G: "3\n"})
    commit(repo, "T-3: later", {F: THEIRS})
    monkeypatch.setattr(commit_records, "clean_merge", lambda *a: pytest.fail("asked"))
    assert stale(repo, rev) is None


@pytest.mark.parametrize("kind", ["binary", "submodule"])
def test_an_entry_edited_after_the_review_then_dropped_by_a_merge_is_stale(repo, walk, kind):
    """Somebody builds on the reviewed entry; a merge then takes the version from before the review."""
    def put(value: str, message: str, who: str = OTHER) -> str:
        if kind == "binary":
            return commit(repo, message, {F: f"a\0{value * 40}\n"}, who)
        git(repo, "update-index", "--add", "--cacheinfo", f"160000,{value * 40},{F}")
        git(repo, "commit", "-q", "-m", message, who=who)
        return git(repo, "rev-parse", "HEAD")
    base = put("a", "T-1: a")
    rev = put("b", f"{TID}: work", MINE)
    newer = put("c", "T-3: newer")
    assert stale(repo, rev) is None
    behind = git(repo, "commit-tree", f"{base}^{{tree}}", "-p", base, "-m", "T-3: behind")
    tree = git(repo, "rev-parse", f"{base}^{{tree}}")
    git(repo, "update-ref", "HEAD", git(repo, "commit-tree", tree, "-p", newer, "-p", behind, "-m", "T-3: merge"))
    assert "git's own merge" in why(repo, rev)


def test_what_an_owned_merge_kept_out_is_reviewed_work_too(repo, walk):
    """The task's only commit is a merge that equals its first parent."""
    base = commit(repo, "T-1: a", {G: "1\n"})
    side = branch(repo, base, "T-3: side", {"src/z.py": "1\n"})
    commit(repo, "T-3: adds", {F: WORK})
    rev = merged(repo, side, {"src/z.py": None}, who=MINE, message=f"{TID}: merge, keep main")
    commit(repo, "T-3: z after all", {"src/z.py": "2\n"}, who=MINE)
    assert "src/z.py" in why(repo, rev)


@pytest.mark.parametrize("attrs, conflict", [(f"{F} merge=union\n", False), ("", True)])
def test_the_attributes_are_the_committed_ones_of_the_first_parent(repo, attrs, conflict):
    commit(repo, "T-1: a", {F: BASE, ".gitattributes": attrs})
    base = git(repo, "rev-parse", "HEAD")
    one = branch(repo, base, "T-3: 1", {F: BASE.replace("one()", "uno()")})
    two = branch(repo, base, "T-3: 2", {F: BASE.replace("one()", "eins()")})
    if [int(n) for n in git(repo, "version").split()[2].split(".")[:2]] < [2, 41]:
        pytest.skip("git before 2.41 reads the attributes of the working tree")
    (repo.path / ".gitattributes").write_text("" if attrs else f"{F} merge=union\n")
    assert (commit_records.clean_merge(repo.path, one, two) == "") is conflict


# ── which paths ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", [":(top)a.py", "src/*.py", "src/new\nline.py", "src/caf\udce9.py", "-x.py"])
def test_any_path_is_compared_as_it_is(repo, walk, name):
    base = commit(repo, "T-1: a", {name: BASE, "src/zz.py": "1\n"})
    rev = branch(repo, base, f"{TID}: work", {name: WORK}, who=MINE)
    commit(repo, "T-3: other", {name: THEIRS})
    commit(repo, "T-3: another file", {"src/zz.py": "2\n"}, who=MINE)
    merged(repo, rev)
    assert stale(repo, rev) is None
    commit(repo, "T-3: move", {name: None, f"{name}2": BOTH})
    assert stale(repo, rev) is None
    git(repo, "commit", "-q", "--amend", "-m", "T-3: move", "--reset-author", who=MINE)
    assert "producer" in why(repo, rev)


def test_a_project_below_the_top_of_its_repository(repo, walk):
    rev = commit(repo, f"{TID}: work", {f"proj/{F}": WORK, F: WORK}, who=MINE)

    def ask():
        return vl._stale_fault(vl._Base(repo.path / "proj", TID, ""), {"revision": rev})
    commit(repo, "T-3: x", {f"proj/{F}": BASE})
    assert ask() is None
    commit(repo, "T-3: y", {f"proj/{F}": BASE + "#\n"}, who=MINE)
    assert ask() and f"proj/{F}" in ask()[1]


def test_more_paths_than_git_is_given_by_name(repo):
    many = {f"src/{i}.py": f"{i}\n" for i in range(501)}
    rev = commit(repo, f"{TID}: work", many, who=MINE)
    commit(repo, "T-3: x", {f: t + "#\n" for f, t in many.items()})
    assert stale(repo, rev) is None
    commit(repo, "T-3: y", {"src/7.py": "y\n"}, who=MINE)
    assert "src/7.py" in why(repo, rev)


# ── no answer is not "not stale", and says so by its type (U5) ───────────────


def failing(monkeypatch, sub: str, error: Exception | int) -> None:
    """Every `git <sub>` fails; `sub` may name an option too."""
    real = subprocess.run

    def run(cmd, *a, **kw):
        if cmd[0] == "git" and all(w in cmd for w in sub.split()):
            if isinstance(error, Exception):
                raise error
            return subprocess.CompletedProcess(cmd, error, b"" if not kw.get("text") else "",
                                               b"fatal: x" if not kw.get("text") else "fatal: x")
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)


@pytest.mark.parametrize("error", [128, 1, subprocess.TimeoutExpired(["git"], 1), PermissionError(13, "no")],
                         ids=["128", "1", "timeout", "permission"])
@pytest.mark.parametrize("sub", ["merge-base", "merge-tree", "diff-tree --diff-filter=R", "diff-tree --diff-filter=D",
                                 "ls-tree --full-tree", "diff-tree --name-only"])
def test_a_failed_read_is_unreadable(repo, monkeypatch, sub, error):
    rev = two_sides(repo, THEIRS)
    merged(repo, rev)
    commit(repo, "T-3: move", {F: None, G: BOTH})
    assert stale(repo, rev) is None
    fresh = vl._Base(repo.path, TID, "")
    assert not fresh.prod[1]
    for memo in (vl._GIT_MEMO, vl._CLEAN_MERGES):
        memo.clear()
    failing(monkeypatch, sub, error)
    got = vl._stale_fault(fresh, {"revision": rev})
    assert got and got[0] == "stale-review" and isinstance(got[1], vl.Unreadable)


def test_unreadable_producers_and_names_are_unreadable(repo, monkeypatch):
    rev = reviewed(repo)
    repo.commit("T-3: x\n", {F: BASE}, who="Caf\udce9 <c@x>")
    assert isinstance(stale(repo, rev)[1], vl.Unreadable)
    monkeypatch.setattr(vl, "producers_checked", lambda *a: (set(), vl.Unreadable("no")))
    assert isinstance(stale(repo, rev)[1], vl.Unreadable)


def test_a_revision_that_is_not_there_is_no_answer(repo):
    reviewed(repo)
    assert isinstance(stale(repo, "f" * 40)[1], vl.Unreadable)


def test_nothing_in_the_project_changes(repo):
    rev = two_sides(repo, THEIRS)
    merged(repo, rev)
    before = git(repo, "status", "--porcelain"), git(repo, "for-each-ref"), sorted(Path(repo.path).glob("*"))
    assert stale(repo, rev) is None
    assert before == (git(repo, "status", "--porcelain"), git(repo, "for-each-ref"), sorted(Path(repo.path).glob("*")))
