"""T-5904 round 5 — what of a review must be at HEAD, and where: G1-G3, G5, G8 (task file)."""
from __future__ import annotations

import re
import subprocess

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_staleness import (BASE, F, FAR, G, MINE, THEIRS, WORK, branch, commit, git, merged,  # noqa: F401
                                  no_kept_merges, reviewed, stale, why)

from lib import verdict_ledger as vl

H, Z = "lib/c.py", "src/z.py"
LONG = "".join(f"value_{i} = {i * 7}\n" for i in range(60))


def answering(monkeypatch, change, *words: str) -> None:
    """The stdout of every git call with all of `words` goes through `change`."""
    real = subprocess.run

    def run(cmd, *a, **kw):
        if not all(w in cmd for w in words):
            return real(cmd, *a, **kw)
        cp = real(cmd, *a, **({**kw, "stdout": subprocess.PIPE} if "stdout" in kw else kw))     # not into the pipe given
        return subprocess.CompletedProcess(cmd, cp.returncode, change(cp.stdout), cp.stderr)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(vl.commit_records, "_run", run)


# ── G1: a reviewed file is where it was reviewed ─────────────────────────────


@pytest.mark.parametrize("files", [
    {G: LONG + THEIRS, "attic/a.py": WORK}, {"src/new.py": LONG + THEIRS, "attic/a.py": WORK}, {"src/new.py": WORK},
    {}], ids=["into a file that was there", "into an unlike new one", "a pure rename", "deleted"])
def test_a_reviewed_file_that_is_gone_is_stale(repo, files):
    commit(repo, "T-1: b", {G: LONG})
    rev = reviewed(repo)
    commit(repo, "T-3: move", {F: None, **files})
    assert f"{F}, reviewed at {rev[:9]}, is gone" in why(repo, rev)


def test_a_file_the_task_made_that_is_gone_is_stale(repo):
    rev = commit(repo, f"{TID}: new", {F: WORK}, who=MINE)
    commit(repo, "T-3: move", {F: None, G: WORK})
    assert "is gone" in why(repo, rev)


def test_a_directory_in_the_place_of_a_reviewed_file_is_stale(repo):
    commit(repo, "T-1: a", {"src/a": BASE})
    rev = commit(repo, f"{TID}: work", {"src/a": WORK}, who=MINE)
    commit(repo, "T-3: away", {"src/a": None})
    commit(repo, "T-3: a package", {"src/a/b.py": WORK})
    assert "src/a, reviewed" in why(repo, rev) and "is gone" in why(repo, rev)


# ── G2: every reviewed path is looked at ─────────────────────────────────────


@pytest.mark.parametrize("files", [{F: THEIRS}, {F: None}, {F: FAR}], ids=["dropped", "deleted", "far"])
def test_a_difference_that_leaves_out_the_reviewed_file_is_not_believed(repo, monkeypatch, files):
    rev = reviewed(repo)
    head = commit(repo, "T-3: edit", {**files, Z: "1\n"})
    answering(monkeypatch, lambda out: re.sub(rb":[^\0]*\0" + F.encode() + b"\0", b"", out), "diff-tree", "--no-abbrev", head)
    got = stale(repo, rev)
    assert got and isinstance(got[1], vl.Unreadable) and "answered two ways" in got[1]


def test_the_reviewed_paths_are_compared_whatever_is_said_to_have_changed(repo):
    was = vl._Reviewed({F: ((("100644", "a" * 40),), ("120000", "b" * 40))}, frozenset({G}), frozenset())
    then = {F: ("120000", "b" * 40)}
    assert vl._not_at(repo.path, "r", was, then) == ""
    assert F in vl._not_at(repo.path, "r", was, {F: ("120000", "c" * 40)})
    assert "is gone" in vl._not_at(repo.path, "r", was, {})
    assert "there again" in vl._not_at(repo.path, "r", was, {**then, G: ("100644", "c" * 40)})


# ── G3: work that others moved before the review ─────────────────────────────

BIG = [f"line {i}\n" for i in range(240)]
CHECKED = [*BIG[:10], "check()\n", *BIG[10:]]
SECOND = [*CHECKED[:200], "more()\n", *CHECKED[200:]]


@pytest.mark.parametrize("when", ["after both", "between"])
def test_a_split_before_the_review_is_followed(repo, when):
    """The part with the first edit went to a new file; the task's last edit stayed."""
    commit(repo, "T-1: a", {F: "".join(BIG)})
    commit(repo, f"{TID}: check", {F: "".join(CHECKED)}, who=MINE)
    if when == "after both":
        commit(repo, f"{TID}: more", {F: "".join(SECOND)}, who=MINE)
    rev = commit(repo, "T-3: split", {G: "".join(CHECKED[:130]), F: "".join((SECOND if when == "after both" else
                                                                          CHECKED)[130:])})
    if when == "between":
        rev = commit(repo, f"{TID}: more", {F: "".join(SECOND[130:])}, who=MINE)
    if when == "after both":
        commit(repo, "T-3: far", {G: "".join([*CHECKED[:60], "x\n", *CHECKED[60:130]])})
        assert f"{F} did not keep" in why(repo, rev)            # round 6
    commit(repo, "T-3: drop", {G: "".join(BIG[:129])})
    assert f"{G} no longer has" in why(repo, rev)


# ── G5: what is left out of the check ────────────────────────────────────────

KIT = "docs/kit/records/"


def declare(repo, value: str, message: str = "T-0: declare") -> str:
    return commit(repo, message, {".framework.yaml": f"RELEASE_ARTIFACT_PATHS: {value}\n"})


@pytest.mark.parametrize("before, after", [(True, True), (False, True), (True, False)])
def test_only_what_is_declared_at_both_ends_is_left_out(repo, before, after):
    declare(repo, KIT if before else "docs/other/x/")
    commit(repo, "T-1: a", {F: BASE, KIT + "x": BASE})
    rev = commit(repo, f"{TID}: work", {F: WORK, KIT + "x": WORK}, who=MINE)
    declare(repo, KIT if after else "docs/other/y/")
    commit(repo, "T-3: x", {KIT + "x": THEIRS})
    assert bool(stale(repo, rev)) is not (before and after)


def test_an_uncommitted_declaration_does_not_count(repo):
    commit(repo, "T-1: a", {KIT + "x": BASE})
    rev = commit(repo, f"{TID}: work", {KIT + "x": WORK}, who=MINE)
    commit(repo, "T-3: x", {KIT + "x": THEIRS})
    (repo.path / ".framework.yaml").write_text(f"RELEASE_ARTIFACT_PATHS: {KIT}\n")
    assert KIT + "x" in why(repo, rev)


@pytest.mark.parametrize("path, out", [("VERSION", True), ("VERSION_check.py", False), ("VERSION/x", True),
                                       ("dist/x", True), ("dist", False), ("distx/y", False), ("src/VERSION", False)])
def test_an_exclusion_ends_at_a_boundary(path, out):
    assert vl._left_out(path, ("VERSION", "dist/")) is out


def test_a_look_alike_of_an_exclusion_is_checked(repo, monkeypatch):
    monkeypatch.setattr(vl, "_RELEASE_ARTIFACTS", ("VERSION",))
    commit(repo, "T-1: a", {"VERSION_check.py": BASE, "VERSION": "1\n"})
    rev = commit(repo, f"{TID}: work", {"VERSION_check.py": WORK, "VERSION": "2\n"}, who=MINE)
    commit(repo, "T-3: release", {"VERSION": "3\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: drop", {"VERSION_check.py": THEIRS})
    assert "VERSION_check.py no longer has" in why(repo, rev)


# ── G8: a merge of the task after the review ─────────────────────────────────


@pytest.mark.parametrize("silent", [False, True])
def test_what_a_merge_of_the_task_adds_is_new_work(repo, monkeypatch, silent):
    rev = reviewed(repo)
    side = branch(repo, rev, "T-3: side", {Z: "1\n"})
    commit(repo, "T-3: main", {H: "1\n"})
    m = merged(repo, side, {G: "new()\n"}, who=MINE, message=f"{TID}: merge")
    if silent:
        answering(monkeypatch, lambda out: b"", "--cc")
    assert f"commit {m[:9]} touches" in why(repo, rev)


def test_a_merge_of_the_task_counts_against_every_parent(repo):
    """All that it differs in, also what it took from one side as it was: an accepted cost."""
    rev = reviewed(repo)
    side = branch(repo, rev, "T-3: side", {Z: "1\n"})
    commit(repo, "T-3: main", {H: "1\n"})
    merged(repo, side, message=f"{TID}: merge")
    assert "work changed after" in why(repo, rev)
    git(repo, "commit", "-q", "--amend", "-m", "Merge branch 'side'")
    assert stale(repo, rev) is None
