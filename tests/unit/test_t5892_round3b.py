"""T-5892 round 3b — a commit message that is not text still says which task it names, and blocks nobody
else. (What makes a green stale: test_t5904_staleness.py.)
"""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, Repo, fresh_memos, repo, walk  # noqa: F401
from test_t5892_round3_history import CARDS, head, stale

from lib import commit_records, task_commits
from lib import verdict_ledger as vl

F = "src/a.py"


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
