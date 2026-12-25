"""T-5892 round 5 — a commit whose declared encoding can hide a task id: every question that selects commits
by task refuses, and the audit names the commit."""
from __future__ import annotations

import codecs
import subprocess

import pytest

from test_t5892_commit_record_framing import TID, Repo, _task, fresh_memos, repo, walk  # noqa: F401
from test_t5892_round3_history import CARDS, LEDGER, rows

from lib import commit_records, task_commits
from lib import verdict_ledger as vl

F = "src/a.py"
#: declared name -> the codec that writes it
HIDING = {"UTF-16": "utf-16", "UTF-16LE": "utf-16-le", "utf-32": "utf-32", "IBM500": "cp500"}


def encoded(repo: Repo, declared: str, codec: str, message: str = f"{TID}: work\n", files=None) -> str:
    """A commit whose message is stored in `codec`, as `git commit` would with i18n.commitEncoding."""
    repo.write(files if files is not None else {F: "1\n"})
    repo.git("add", "-A")
    who = "Mallory <mallory@x> 1700000900 +0000"
    raw = (f"tree {repo.git('write-tree').strip()}\nparent {repo.git('rev-parse', 'HEAD').strip()}\n"
           f"author {who}\ncommitter {who}\nencoding {declared}\n\n").encode() + message.encode(codec)
    sha = repo.git("hash-object", "-t", "commit", "-w", "--literally", "--stdin", data=raw).strip()
    repo.git("update-ref", "HEAD", sha)
    return sha


@pytest.mark.parametrize("declared", HIDING)
def test_every_question_about_a_task_refuses(repo, walk, declared, capsys):
    repo.commit(f"{TID}: cards\n", CARDS)
    sha = encoded(repo, declared, HIDING[declared])
    c, = commit_records.read(repo.path, [sha], decode=False)
    assert TID.encode() not in c.body and not task_commits.names(c, TID)    # the bytes do not show it
    for _ in range(2):                                                      # the second answer is a kept one
        found, err = vl.producers_checked(repo.path, TID)
        assert not found and isinstance(err, vl.Unreadable) and sha[:9] in err and declared in err
        with pytest.raises(vl.HistoryUnreadable, match=sha[:9]):
            vl._git_components(repo.path, TID)
    for all_refs in (True, False):
        with pytest.raises(commit_records.HistoryRecordError, match=sha[:9]):
            task_commits.owned_files(repo.path, TID, all_refs=all_refs)
    assert task_commits.main(["files", TID, "--root", str(repo.path)]) == 3
    out = capsys.readouterr()
    assert out.out == "" and sha[:9] in out.err


def test_a_verdict_does_not_count_beside_one(repo, walk, monkeypatch):
    """The row is good in every other respect: it counts before the commit, and not after it."""
    repo.commit(f"{TID}: work\n", {f".tasks/active/{TID}-x.md": _task(" "), F: "1\n"})
    for check in ("_structural_fault", "_provenance_fault"):
        monkeypatch.setattr(vl, check, lambda *a: "")
    for check in ("_worker_fault", "_completion_fault"):
        monkeypatch.setattr(vl, check, lambda *a: None)
    row = {"id": "V-1", "task": TID, "ac": 1, "outcome": "green", "evidence": [F], "reviewer": "someone",
           "evidence_sha256": {F: vl._evidence_hash(repo.path, F)}, "dispatch_id": "d-1"}

    def ask():
        return vl._row_fault(vl._Base(repo.path, TID, ""), row, None, need_commit=False)
    assert ask() is None
    sha = encoded(repo, "UTF-16", "utf-16", files={F: "1\n", "src/b.py": "1\n"})
    cls, why = ask()
    assert cls == "no-producer-provenance" and isinstance(why, vl.Unreadable) and sha[:9] in why


def test_a_vote_is_not_reused_across_one(repo):
    old = repo.commit("T-2: a\n", {F: "1\n"})
    new = repo.commit("T-2: b\n", {F: "2\n"})
    assert vl._producer_commits_between(repo.path, TID, old, new) == ([], "")
    new = encoded(repo, "UTF-16", "utf-16", files={F: "3\n"})
    assert vl._producer_commits_between(repo.path, TID, old, new)[1]


@pytest.mark.parametrize("declared, codec", [("utf-7", "utf-7"), ("ISO-2022-JP", "iso2022_jp"), ("no-such", "ascii")])
def test_an_encoding_not_known_to_keep_an_id_refuses(repo, declared, codec):
    """These bytes do show the id; that another commit's would cannot be relied on."""
    encoded(repo, declared, codec, "T-7: x\n")
    assert vl.producers_checked(repo.path, TID)[1]


@pytest.mark.parametrize("declared, codec", [("ISO-8859-1", "latin-1"), ("windows-1252", "cp1252"),
                                             ("GBK", "gbk"), ("Shift_JIS", "shift_jis"), ("cp737", "cp737")])
def test_an_encoding_that_keeps_ascii_is_matched_on_its_bytes(repo, walk, declared, codec):
    encoded(repo, declared, codec)
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and "mallory@x" in found and task_commits.owned_files(repo.path, TID) == [F]


def test_no_accepted_encoding_can_hide_an_id():
    """In each accepted codec a character of an id is its ASCII byte, and no other byte or pair is one."""
    wanted = set("T-0123456789")
    names = {codecs.lookup(n).name for n in
             """ascii big5 big5hkscs cp1006 cp1125 cp1250 cp1251 cp1252 cp1253 cp1254 cp1255 cp1256 cp1257 cp1258
             cp437 cp720 cp737 cp775 cp850 cp852 cp855 cp856 cp857 cp858 cp860 cp861 cp862 cp863 cp865 cp866 cp869
             cp874 cp932 cp949 cp950 euc_jis_2004 euc_jisx0213 euc_jp euc_kr gb18030 gb2312 gbk hp_roman8 johab
             koi8_r koi8_t koi8_u kz1048 mac_croatian mac_cyrillic mac_greek mac_iceland mac_latin2 mac_roman
             mac_romanian mac_turkish ptcp154 shift_jis shift_jis_2004 shift_jisx0213 tis_620 utf_8 utf_8_sig
             mac_arabic mac_farsi cp037 cp500 cp864 cp875 cp1026 utf_7 utf_16 utf_16_le utf_32 hz iso2022_jp
             iso2022_kr""".split()}
    accepted = {n for n in names if commit_records._ENCODINGS.fullmatch(n)}
    assert len(names - accepted) == 14 and "utf-8" in accepted and "utf-16-le" not in accepted

    def text(raw: bytes, codec: str) -> str:
        try:
            return raw.decode(codec)
        except UnicodeDecodeError:
            return ""
    for codec in accepted:
        assert f"{TID}: x".encode() == f"{TID}: x".encode(codec).removeprefix(codecs.BOM_UTF8)
        single = {b for b in range(256) if set(text(bytes([b]), codec)) & wanted}
        assert single == {ord(c) for c in wanted}, codec
        assert not any(len(t := text(bytes([a, b]), codec)) == 1 and t in wanted
                       for a in range(128, 256) for b in range(256)), codec


# ── the audit ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("ledger", [False, True], ids=["no-ledger", "ledger"])
def test_the_audit_names_every_such_commit(repo, ledger):
    if ledger:
        repo.commit("T-2: rows\n", {LEDGER: rows("V-1")})
    before = vl.audit(repo.path)
    shas = [encoded(repo, d, HIDING[d], files={F: d}) for d in ("UTF-16", "utf-32")]
    code, lines = vl.audit(repo.path)
    for sha in shas:
        assert any(ln.startswith(f"WARN commit {sha[:9]}") for ln in lines) and sha[:9] in lines[-1]
    assert not any("text encoding" in ln for ln in before[1])
    assert (before[0], code) == ((2, 2) if ledger else (0, vl.AUDIT_WARN))


def test_a_failure_to_read_is_not_kept(repo, monkeypatch):
    repo.commit(f"{TID}: work\n", {F: "1\n"})
    real = commit_records.whole_history

    def fail(*a, **kw):
        raise subprocess.TimeoutExpired("git", 1)
    monkeypatch.setattr(commit_records, "whole_history", fail)
    assert vl.producers_checked(repo.path, TID)[1]
    monkeypatch.setattr(commit_records, "whole_history", real)
    assert not vl.producers_checked(repo.path, TID)[1]
