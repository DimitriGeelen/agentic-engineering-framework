"""T-5892 round 4 — what cannot be read is refused where it is needed, and only there: evidence at the
reviewed revision, the text of one commit, what is left of a repository, an inherited setting."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from test_t5892_commit_record_framing import ROOT, TID, _task, fresh_memos, repo, walk  # noqa: F401
from test_t5892_round2_callers import cli
from test_t5892_round3_history import CARDS, LEDGER, lose, rows, stale

from lib import access_grants, commit_records, human_ac_ticks, outside_commits, task_commits
from lib import verdict_ledger as vl

F = "src/a.py"
SHOT = "docs/shot.txt"


# ── evidence at the reviewed revision (P2) ───────────────────────────────────


@pytest.fixture()
def fault(repo, monkeypatch):
    """The worker check of a row that cites SHOT, reviewed at a revision that holds SHOT as "1"."""
    rel = f".tasks/active/{TID}-x.md"
    rev = repo.commit(f"{TID}: work\n", {SHOT: "1\n", rel: _task(" ")})
    worker = vl.worker_identity("d-1")
    monkeypatch.setattr(vl, "dispatch_record", lambda *a: ({"revision": rev}, ""))
    row = {"task": TID, "ac": 1, "ac_digest": vl._criterion_at(repo.path, rev, TID, 1), "dispatch_id": "d-1",
           "worker": worker, "reviewer": worker, "revision": rev}
    assert row["ac_digest"]

    def ask(path: str = SHOT, content: bytes = b"1\n"):
        got = vl._worker_fault(SimpleNamespace(root=repo.path, prod=(set(), "")),
                               {**row, "evidence_sha256": {path: hashlib.sha256(content).hexdigest()}}, None)
        return got and got[1]
    return ask


def test_evidence_is_compared_with_the_reviewed_revision(fault):
    assert fault() is None
    assert "not what the worker hashed" in fault(content=b"2\n")


def test_evidence_that_was_not_there_yet_is_no_fault(fault):
    assert fault("docs/later.md") is None


@pytest.mark.parametrize("what", ["HEAD:docs/shot.txt", "HEAD:docs"], ids=["blob", "tree"])
def test_evidence_that_cannot_be_read_is_a_fault(repo, fault, what):
    lose(repo, repo.git("rev-parse", what).strip())
    assert "could not be read" in fault()


def test_git_failing_is_not_absence(fault, monkeypatch):
    def fail(*a):
        raise subprocess.TimeoutExpired("git", 1)
    monkeypatch.setattr(vl, "_git_raw", fail)
    assert "could not be read" in fault("docs/later.md")


# ── the text of one commit (P3) ──────────────────────────────────────────────

#: Encodings that can hide a task id refuse instead: test_t5892_round5_encodings.py.
ODD = {"utf-8": {"message": "T-7: caf\udce9\n"},
       "declared": {"message": "T-7: \udc81\n", "headers": "encoding cp1252\n"}}


@pytest.mark.parametrize("kind", ODD)
def test_a_commit_whose_text_cannot_be_read_blocks_no_other_task(repo, walk, kind, capsys):
    repo.commit("T-1: cards\n", CARDS)
    repo.commit(files={"src/x.py": "1\n"}, **ODD[kind])
    rev = repo.commit(f"{TID}: work\n", {F: "1\n"})
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and "mallory@x" in found
    assert vl._git_components(repo.path, TID) == ["comp-a"] and stale(repo, rev) is None
    assert task_commits.main(["files", TID, "--root", str(repo.path)]) == 0
    assert capsys.readouterr().out == f"{F}\n"


@pytest.mark.parametrize("raw", [{}, {"headers": "encoding cp1252\n"}], ids=["utf-8", "declared"])
def test_a_ledger_commit_with_prose_that_is_not_text_is_read(repo, raw):
    sha = repo.commit("T-7: \udc81\n\nCo-Authored-By: Pat <pat@x>\n", {LEDGER: rows("V-1")}, **raw)
    led = vl.load_ledger(repo.path)
    assert not led.faults and led.committed[0][1]["sha"] == sha
    assert {"mallory@x", "pat@x"} <= led.committed[0][1]["ids"]


@pytest.mark.parametrize("raw", [{"message": "T-7: x\n", "who": "Caf\udce9 <c@x>"},
                                 {"message": "T-7: x\n\nCo-Authored-By: P\udce9t <pat@x>\n"},
                                 {"message": "T-7: x\n", "headers": "encoding utf-7\n"}],
                         ids=["author", "trailer", "encoding"])
def test_a_ledger_commit_whose_maker_cannot_be_read_refuses(repo, raw):
    repo.commit(files={LEDGER: rows("V-1")}, **raw)
    assert vl.load_ledger(repo.path).faults


def test_the_resolution_log_reads_only_who_made_its_commits(repo):
    sha = repo.commit("T-7: caf\udce9\n", {str(vl.APPLIED): '{"kind": "x"}\n'})
    assert [c.sha for c in vl._applied_origins(repo.path).values()] == [sha]


def test_the_text_of_an_unsupported_encoding_refuses(repo):
    sha = repo.commit(f"{TID}: x\n", {F: "1\n"}, headers="encoding utf-7\n")
    c, = commit_records.read(repo.path, [sha], decode=False)
    for text in ("author", "author_email", "committer", "committer_email", "message", "marked_message", "subject"):
        with pytest.raises(commit_records.HistoryRecordError):
            getattr(c, text)
    assert c.shown_subject == f"{TID}: x"
    assert vl.producers_checked(repo.path, TID)[1]          # the task's own: who made it is needed


# ── what is left of a repository (P4) ────────────────────────────────────────

ALL = ("HEAD", "config", "objects", "refs", "packed-refs")


@pytest.mark.parametrize("left", [*ALL, "objects-loose"])
@pytest.mark.parametrize("where", ["top", "below"])
def test_one_piece_of_a_repository_is_enough(repo, tmp_path, left, where):
    bare = tmp_path / "bare"
    subprocess.run(["git", "clone", "-q", "--bare", str(repo.path), str(bare)], check=True, capture_output=True)
    subprocess.run(["git", "pack-refs", "--all"], cwd=bare, check=True, capture_output=True)
    if left == "objects-loose":
        shutil.rmtree(bare / "objects")
        shutil.copytree(repo.path / ".git" / "objects", bare / "objects")
        for d in ("pack", "info"):
            shutil.rmtree(bare / "objects" / d, ignore_errors=True)
    for name in ALL:
        if name != left.removesuffix("-loose"):
            p = bare / name
            shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
    root = bare if where == "top" else bare / "sub"
    root.mkdir(exist_ok=True)
    assert not commit_records.no_repository(root)
    r = cli(root, "files", TID)
    assert (r.returncode, r.stdout) == (3, b"") and r.stderr
    assert human_ac_ticks.audit(root)[0] == 3
    assert vl.load_ledger(root).faults and vl.history_fault(root, vl.VERDICTS)


def test_a_worktree_file_that_points_nowhere_is_no_plain_directory(tmp_path):
    (tmp_path / ".git").write_text("gitdir: /nowhere/at/all\n")
    assert not commit_records.no_repository(tmp_path) and cli(tmp_path, "files", TID).returncode == 3


def test_ordinary_names_are_no_repository(tmp_path):
    for d in ("refs", "objects/models", "hooks", "info"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "config").write_text("[server]\ncore = 1\n")
    assert commit_records.no_repository(tmp_path)
    assert not vl.load_ledger(tmp_path).faults and cli(tmp_path, "files", TID).returncode == 0


# ── an inherited setting (P5) ────────────────────────────────────────────────

COUNTS = ["-1", "many", "1x", " 1", "\u0661", "9" * 5000, "2147483647", "2147483646", "0" * 5000]


@pytest.mark.parametrize("count", COUNTS, ids=lambda c: ascii(c[:12]))
def test_a_bad_configuration_count_refuses(repo, monkeypatch, count):
    repo.commit(f"{TID}: work\n", {F: "1\n", LEDGER: rows("V-1")})
    monkeypatch.setenv("GIT_CONFIG_COUNT", count)
    monkeypatch.setattr(outside_commits, "PROJECT", repo.path)
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.env()
    assert vl.producers_checked(repo.path, TID)[1]
    assert vl.load_ledger(repo.path).faults and vl.history_fault(repo.path, vl.VERDICTS)
    assert human_ac_ticks.audit(repo.path)[0] == 3
    assert not access_grants.provenance(str(repo.path))["ok"]
    with pytest.raises(outside_commits.CheckError):
        outside_commits._read_commits(["HEAD"])


@pytest.mark.parametrize("args", [["lib/task_commits.py", "files", TID, "--root", "."],
                                  ["lib/verdict_ledger.py", "audit"], ["lib/verdict_ledger.py", "apply", TID],
                                  ["lib/human_ac_ticks.py", "audit"]], ids=lambda a: f"{a[0][4:-3]}-{a[1]}")
def test_no_command_crashes_on_it(repo, args):
    repo.commit(f"{TID}: work\n", {f".tasks/active/{TID}-x.md": _task(" "), LEDGER: rows("V-1")})
    r = subprocess.run([sys.executable, str(ROOT / args[0]), *args[1:]], cwd=repo.path, capture_output=True, text=True,
                       env={**os.environ, "PROJECT_ROOT": str(repo.path), "GIT_CONFIG_COUNT": "9" * 5000})
    assert r.returncode and "Traceback" not in r.stderr, r.stderr


def test_a_good_count_is_kept(monkeypatch):
    for count, at in (("", 0), ("0", 0), ("01", 1)):
        monkeypatch.setenv("GIT_CONFIG_COUNT", count)
        e = commit_records.env()
        assert e["GIT_CONFIG_COUNT"] == str(at + 2)
        assert [e[f"GIT_CONFIG_KEY_{at + i}"] for i in (0, 1)] == ["core.commitGraph", "core.precomposeUnicode"]
