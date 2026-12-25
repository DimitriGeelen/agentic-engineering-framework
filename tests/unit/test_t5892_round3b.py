"""T-5892 round 3b — what a merge drops makes a green stale, other work on the same file does not; and
a commit message that is not text still says which task it names, and blocks nobody else.
"""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, Repo, fresh_memos, repo, walk  # noqa: F401
from test_t5892_round3_history import CARDS, head, merge, side, stale

from lib import commit_records, task_commits
from lib import verdict_ledger as vl

F = "src/a.py"
BASE = "one\ntwo\nthree\nfour\nfive\nsix\n"
WORK = BASE.replace("two\n", "two\ntask line\n")           # what the task adds
OTHER = "zero\n" + BASE.replace("six\n", "6\n")             # what someone else does to the same file
BOTH = "zero\n" + WORK.replace("six\n", "6\n")


def reviewed_on_a_branch(repo: Repo, main: str = OTHER) -> str:
    """The task's change on `side`, reviewed there, while main changed the same file."""
    repo.commit("T-1: a\n", {F: BASE})
    rev = side(repo, f"{TID}: work\n", {F: WORK})
    repo.commit("T-3: other\n", {F: main})
    return rev


# ── merges (S1) ──────────────────────────────────────────────────────────────


def test_a_clean_merge_of_two_edits_is_not_stale(repo, walk):
    rev = reviewed_on_a_branch(repo)
    merge(repo, rev, "T-3: merge", {F: BOTH})
    assert stale(repo, rev) is None
    repo.commit("T-3: rewrite\n", {F: "nothing left\n"})
    assert stale(repo, rev) is None


@pytest.mark.parametrize("result", [OTHER, BOTH.replace("task line\n", ""), BOTH.replace("task line", "task lin")])
@pytest.mark.parametrize("message", ["T-3: merge", "Merge branch 'side'", f"{TID}: merge"])
def test_a_resolution_that_drops_the_tasks_line_is_stale(repo, walk, result, message):
    rev = reviewed_on_a_branch(repo)
    merge(repo, rev, message, {F: result})
    assert F in stale(repo, rev)[1]


def test_a_parent_that_has_the_change_among_other_edits_counts(repo, walk):
    """The parent's file is not the reviewed one any more, but holds the task's change."""
    repo.commit("T-1: a\n", {F: BASE})
    old = side(repo, "T-3: old branch\n", {"src/b.py": "1\n"})
    rev = repo.commit(f"{TID}: work\n", {F: WORK})
    on_top = repo.commit("T-3: on top\n", {F: BOTH})
    assert stale(repo, rev) is None
    repo.git("checkout", "-q", "--detach", old)
    sha = merge(repo, on_top, "T-3: merge main, keep ours")
    assert sha[:9] in stale(repo, rev)[1]


def test_merging_a_branch_that_was_behind_is_not_stale(repo, walk):
    """One parent still has the reviewed file, because it forked before other work edited it."""
    rev = repo.commit(f"{TID}: work\n", {F: WORK})
    behind = side(repo, "T-3: behind\n", {"src/b.py": "1\n"})
    repo.commit("T-3: rewrite\n", {F: "rewritten\n"})
    merge(repo, behind, "T-3: merge", {"src/b.py": "1\n"})
    assert stale(repo, rev) is None


def test_a_merge_that_loses_what_both_parents_have_is_stale(repo, walk):
    rev = repo.commit(f"{TID}: work\n", {F: WORK})
    other = side(repo, "T-3: side\n", {"src/b.py": "1\n"})
    repo.commit("T-3: main\n", {"src/c.py": "1\n"})
    merge(repo, other, "T-3: merge", {F: BASE})
    assert F in stale(repo, rev)[1]


def test_the_same_change_on_both_sides_is_kept_once(repo, walk):
    rev = reviewed_on_a_branch(repo, main=BOTH)
    merge(repo, rev, "T-3: merge")
    assert stale(repo, rev) is None


def test_a_drop_that_was_put_back_is_not_stale(repo, walk):
    repo.commit("T-1: a\n", {F: BASE})
    rev = side(repo, f"{TID}: work\n", {F: WORK})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    merge(repo, rev, "T-3: merge")
    assert F in stale(repo, rev)[1]
    repo.commit("T-3: put back\n", {F: WORK})
    assert stale(repo, rev) is None


def test_every_parent_of_a_merge_is_asked(repo, walk):
    repo.commit("T-1: a\n", {F: BASE})
    rev = side(repo, f"{TID}: work\n", {F: WORK})
    repo.git("checkout", "-q", "-b", "third")
    third = repo.commit("T-3: third\n", {"src/c.py": "1\n"})
    repo.git("checkout", "-q", "main")
    first = repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    tree = repo.git("rev-parse", "HEAD^{tree}").strip()
    sha = repo.git("commit-tree", tree, "-p", first, "-p", third, "-p", rev, "-m", "T-3: three").strip()
    repo.git("update-ref", "HEAD", sha)
    assert sha[:9] in stale(repo, rev)[1]


@pytest.mark.parametrize("before, after", [
    ("a\0b", "a\0c"), ("one\ntwo\n", "two\none\n"), ("one\ntwo", "one\ntwo\n"), ("one\ntwo\ntwo\n", "one\ntwo\n")],
    ids=["binary", "moved-lines", "last-newline", "removed-line"])
def test_changes_that_add_no_line_are_seen(repo, walk, before, after):
    repo.commit("T-1: a\n", {F: before})
    rev = side(repo, f"{TID}: work\n", {F: after})
    first = repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    kept = merge(repo, rev, "T-3: merge", {F: after})
    assert stale(repo, rev) is None
    repo.git("reset", "-q", "--hard", first)
    assert kept != merge(repo, rev, "T-3: merge")
    assert F in stale(repo, rev)[1]


@pytest.mark.parametrize("change", ["delete", "mode", "submodule"])
def test_changes_that_are_not_content_are_seen(repo, walk, change):
    repo.commit("T-1: a\n", {F: "1\n"})
    repo.git("checkout", "-q", "-b", "side")
    do = {"delete": ["rm", "-q", "--cached", F], "mode": ["update-index", "--chmod=+x", F],
          "submodule": ["update-index", "--add", "--cacheinfo", f"160000,{'a' * 40},sub"]}[change]
    repo.git(*do)
    rev = repo.git("commit-tree", repo.git("write-tree").strip(), "-p", "HEAD", "-m", f"{TID}: work").strip()
    repo.git("checkout", "-q", "-f", "main")
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    merge(repo, rev, "T-3: merge")
    assert ("sub" if change == "submodule" else F) in stale(repo, rev)[1]


@pytest.mark.parametrize("name", [":(top)a.py", "src/*.py", "src/new\nline.py", "src/caf\udce9.py"])
def test_any_path_is_compared_as_it_is(repo, walk, name):
    repo.commit("T-1: a\n", {name: BASE})
    rev = side(repo, f"{TID}: work\n", {name: WORK})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    merge(repo, rev, "T-3: merge")
    assert stale(repo, rev)[0] == "stale-review" and "dropped" in stale(repo, rev)[1]


def test_a_merge_that_cannot_be_judged_refuses(repo, walk, monkeypatch):
    rev = reviewed_on_a_branch(repo)
    merge(repo, rev, "T-3: merge", {F: BOTH})

    def fail(*a):
        raise vl.HistoryUnreadable("no answer")
    monkeypatch.setattr(vl, "_merge_bases", fail)
    assert "cannot say" in stale(repo, rev)[1]


# ── messages that are not text (S2) ──────────────────────────────────────────

NOT_TEXT = {"message": {"message": "T-7: caf\udce9\n"},
            "name": {"message": "T-7: x\n", "who": "Caf\udce9 <c@x>"},
            "declared-encoding": {"message": "T-7: \udc81\n", "headers": "encoding cp1252\n"}}


@pytest.mark.parametrize("kind", NOT_TEXT)
def test_one_commit_that_is_not_text_blocks_no_other_task(repo, walk, kind):
    repo.commit("T-1: cards\n", CARDS)
    repo.commit(files={"src/x.py": "1\n"}, **NOT_TEXT[kind])
    rev = repo.commit(f"{TID}: work\n", {F: "1\n"})
    repo.commit(files={"src/y.py": "1\n"}, **NOT_TEXT[kind])
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and "mallory@x" in found and "c@x" not in found
    assert stale(repo, rev) is None and vl._git_components(repo.path, TID) == ["comp-a"]
    assert vl._producer_commits_between(repo.path, TID, rev, head(repo)) == ([], "")
    assert task_commits.owned_files(repo.path, TID) == [F]
    late = repo.commit(f"{TID}: more\n", {F: "2\n"})
    assert late[:9] in stale(repo, rev)[1]


@pytest.mark.parametrize("raw", [{"message": f"{TID}: caf\udce9\n\nCo-Authored-By: Pat <pat@x>\n"},
                                 {"message": f"{TID}: \udc81\n\nCo-Authored-By: Pat <pat@x>\n",
                                  "headers": "encoding cp1252\n"}], ids=["utf-8", "declared"])
def test_a_tasks_own_commit_that_is_not_text_is_still_its_own(repo, walk, raw, capsysbinary):
    repo.commit("T-1: cards\n", CARDS)
    rev = head(repo)
    sha = repo.commit(files={F: "1\n"}, **raw)
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and {"mallory@x", "pat@x"} <= found
    assert vl._git_components(repo.path, TID) == ["comp-a"] and sha[:9] in stale(repo, rev)[1]
    assert vl._producer_commits_between(repo.path, TID, rev, sha) == ([sha], "")
    assert [s for s, _, _ in task_commits.owned_commits(repo.path, TID)] == [sha]
    assert task_commits.main(["files", TID, "--root", str(repo.path)]) == 0
    assert capsysbinary.readouterr().out == f"{F}\n".encode()


@pytest.mark.parametrize("kind", NOT_TEXT)
def test_a_reader_that_does_not_say_otherwise_gets_text_or_nothing(repo, kind):
    sha = repo.commit(files={"src/x.py": "1\n"}, **NOT_TEXT[kind])
    for ask in (lambda: commit_records.read(repo.path, [sha]), lambda: commit_records.commits(repo.path, "HEAD")):
        with pytest.raises(commit_records.HistoryRecordError):
            ask()


@pytest.mark.parametrize("enc", ["shift_jis", "gbk", "big5", "utf-8"])
def test_an_id_right_after_any_character_is_a_mention(enc):
    for ch in "\u8868\u4e00\u6b63\u30a2\u4e2d\u7684\u529f":
        try:
            raw = f"{ch}{TID} {ch}".encode(enc)
        except UnicodeEncodeError:
            continue
        assert task_commits.mentions(raw, TID) and TID in task_commits.ids_in(raw)
    assert not task_commits.mentions(f"X{TID}".encode(enc), TID)
    assert not task_commits.mentions(f"\u4e2d{TID}1".encode(enc), TID)
