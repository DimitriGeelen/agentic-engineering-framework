"""T-5904 round 7 — later commits that only name the task, whose history is read, and one line of several that
displaces the work: J1, J2, J5 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, LONG, Z
from test_t5904_round6_displacement import BLOCK, BOTH, LINES, ONLY_MORE, WITH, displaced, text
from test_t5904_staleness import (BASE, F, FAR, G, MINE, WORK, branch, commit, git, merged,  # noqa: F401
                                  no_kept_merges, reviewed, stale, why)

from lib import verdict_ledger as vl

NAMED = f"T-2: adjust\n\nneeded for {TID}"


def later(repo, files: dict, merge: bool) -> str:
    """A commit, or a merge of unrelated work, that names the task and makes `files`."""
    if not merge:
        return commit(repo, NAMED, files)
    side = branch(repo, "HEAD", "T-3: side", {"src/side.py": "1\n"})
    commit(repo, "T-3: main", {"src/main.py": "1\n"})
    return merged(repo, side, files, message=NAMED)


# ── J1: after the review, a commit that only names the task ──────────────────


@pytest.mark.parametrize("merge", [False, True], ids=["commit", "merge"])
def test_a_named_change_that_was_restored_in_place_is_stale(repo, merge):
    commit(repo, "T-1: b", {G: LONG})
    rev = reviewed(repo)
    sha = later(repo, {F: WORK + "new()\n"}, merge)
    commit(repo, "T-3: put it elsewhere", {F: WORK, G: LONG + "new()\n"})
    assert f"commit {sha[:9]}, made after reviewed revision {rev[:9]}, touches {F} and names {TID}" in why(repo, rev)


@pytest.mark.parametrize("merge", [False, True], ids=["commit", "merge"])
def test_a_named_commit_that_makes_a_file_from_a_reviewed_one_is_stale(repo, merge):
    rev = reviewed(repo)
    sha = later(repo, {G: WORK + "more()\n"}, merge)
    assert f"commit {sha[:9]}" in why(repo, rev) and f"names {TID}" in why(repo, rev)


@pytest.mark.parametrize("merge", [False, True], ids=["commit", "merge"])
def test_a_named_commit_that_touches_nothing_reviewed_is_not_stale(repo, merge):
    """The narrow rule: naming the task in unrelated work is a cross-reference."""
    commit(repo, "T-1: b", {G: LONG})
    rev = reviewed(repo)
    later(repo, {Z: LONG, G: LONG + "theirs()\n"}, merge)
    assert stale(repo, rev) is None


def test_a_named_change_after_which_all_is_as_reviewed_is_not_stale(repo):
    rev = reviewed(repo)
    commit(repo, NAMED, {F: FAR})
    commit(repo, "T-3: back", {F: WORK})
    assert stale(repo, rev) is None


# ── J2: the history the task's commits are read from ─────────────────────────


@pytest.mark.parametrize("cut", ["after the task's commits", "between two of them"])
def test_a_history_that_is_cut_short_is_unreadable(repo, cut):
    commit(repo, "T-1: a", {F: text(LINES)})
    commit(repo, f"{TID}: check", {F: text(WITH)}, who=MINE)
    second = commit(repo, f"{TID}: more", {F: text(BOTH)}, who=MINE)
    third = commit(repo, "T-3: x", {G: "1\n"})
    rev = commit(repo, "T-3: y", {H: "1\n"})
    for ship in (True, False):                          # nothing after the review, and something
        assert stale(repo, rev) is None
        cut_at = repo.path / ".git" / "shallow"
        cut_at.write_text(f"{third if cut.startswith('after') else second}\n")
        got = stale(repo, rev)
        assert isinstance(got[1], vl.Unreadable) and "shallow" in got[1]
        cut_at.unlink()
        if ship:
            commit(repo, "T-3: elsewhere", {Z: "1\n"})


def test_work_that_only_a_detached_head_reaches_is_protected(repo):
    commit(repo, "T-1: a", {F: BASE})
    git(repo, "checkout", "-q", "--detach")
    rev = commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    commit(repo, "T-3: far", {F: FAR})
    assert stale(repo, rev) is None
    commit(repo, "T-3: undo", {F: BASE})
    assert "no longer has" in why(repo, rev)


def test_work_displaced_on_a_detached_head_is_seen(repo):
    commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    git(repo, "checkout", "-q", "--detach")
    commit(repo, f"{TID}: work", {F: text(WITH)}, who=MINE)
    displaced(repo, commit(repo, "T-3: split", {F: text(LINES), G: LONG + text(BLOCK)}))


def test_the_work_is_read_from_the_history_of_the_review(repo, monkeypatch):
    """Whatever an index of the branches has or lacks."""
    rev = reviewed(repo)
    monkeypatch.setattr(vl, "_all_commit_index", lambda root: {})
    commit(repo, "T-3: undo", {F: BASE})
    assert "no longer has" in why(repo, rev)


def test_the_history_kept_for_one_review_serves_another(repo):
    one = reviewed(repo)
    two = commit(repo, f"{TID}: more", {G: LONG}, who=MINE)
    side = branch(repo, one, f"{TID}: aside", {H: "1\n"}, who=MINE)
    assert [[c.sha for c in vl._naming(repo.path, TID, r)] for r in (two, one, side)] == [[two, one], [one], [side, one]]


@pytest.mark.parametrize("name", ["another task's commits", "a mention that changed only records"])
def test_a_review_without_any_work_of_the_task_before_it_is_stale_after_any_change(repo, name):
    rev = commit(repo, "T-1: a", {F: BASE})
    if name.startswith("a mention"):
        rev = commit(repo, f"T-2: note\n\nabout {TID}", {".context/working/x": "1\n"})
    commit(repo, "T-3: a record", {".context/working/x": "2\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert f"no reviewed change of {TID} can be told in the history of reviewed revision {rev[:9]}" in why(repo, rev)


# ── J5: one line of several displaces the work ───────────────────────────────


def joined(repo, message: str, parents: list[str], files: dict, who: str = "Olga") -> str:
    """A merge of `parents` that has what the first has, but for `files`. Nothing is checked out after it."""
    git(repo, "checkout", "-q", "--detach", parents[0])
    repo.write(files)
    git(repo, "add", "-A")
    tree = git(repo, "write-tree")
    sha = git(repo, "commit-tree", tree, *(a for p in parents for a in ("-p", p)), "-m", message, who=who)
    git(repo, "reset", "-q", "--hard")
    git(repo, "checkout", "-q", "main")
    return sha


def on(repo, sha: str) -> str:
    git(repo, "reset", "-q", "--hard", sha)
    return sha


@pytest.mark.parametrize("dropped", [True, False])
@pytest.mark.parametrize("shape", ["criss-cross", "octopus"])
def test_one_line_takes_the_work_out(repo, shape, dropped):
    base = commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    work = branch(repo, base, f"{TID}: check", {F: text(WITH)}, who=MINE)
    out = {F: text(LINES), G: LONG + text(BLOCK)} if dropped else {Z: "0\n"}
    if shape == "criss-cross":
        other = branch(repo, base, "T-3: other", {H: "1\n"})
        one = joined(repo, "Merge other", [work, other], {H: "1\n"})
        two = joined(repo, "Merge work", [other, work], {F: text(WITH)})
        parents = [one, branch(repo, two, "T-3: split", out)]
    else:
        parents = [branch(repo, work, "T-3: x", {H: "1\n"}), branch(repo, work, "T-3: split", out),
                   branch(repo, base, "T-3: y", {"src/y.py": "1\n"})]
    rev = on(repo, joined(repo, "Merge all", parents, out))
    if dropped:
        displaced(repo, rev)
    else:
        commit(repo, "T-3: elsewhere", {Z: "1\n"})
        assert stale(repo, rev) is None


@pytest.mark.parametrize("shape", ["criss-cross", "octopus"])
def test_work_gone_on_one_line_where_the_task_went_on(repo, shape):
    """The merge has the block again, from the other line; the task's second commit started without it."""
    base = commit(repo, "T-1: a", {F: text(LINES), G: LONG})
    work = branch(repo, base, f"{TID}: check", {F: text(WITH)}, who=MINE)
    kept = branch(repo, work, "T-3: x", {H: "1\n"})
    cut = branch(repo, work, "T-3: split", {F: text(LINES), G: LONG + text(BLOCK)})
    more = branch(repo, cut, f"{TID}: more", {F: text(ONLY_MORE)}, who=MINE)
    if shape == "criss-cross":
        kept, more = (joined(repo, "Merge more", [kept, more], {F: text(BOTH)}),
                      joined(repo, "Merge kept", [more, kept], {F: text(BOTH)}))
        parents = [kept, more]
    else:
        parents = [kept, more, branch(repo, base, "T-3: y", {"src/y.py": "1\n"})]
    displaced(repo, on(repo, joined(repo, "Merge all", parents, {F: text(BOTH)})))


@pytest.mark.parametrize("message", ["Merge branch 'x'", "T-3: merge"])
def test_a_merge_of_others_that_drops_the_work(repo, message):
    commit(repo, "T-1: a", {F: text(LINES)})
    work = commit(repo, f"{TID}: check", {F: text(WITH)}, who=MINE)
    side = branch(repo, work, "T-3: side", {G: LONG})
    commit(repo, "T-3: main", {H: "1\n"})
    displaced(repo, merged(repo, side, {F: text(LINES)}, message=message))
