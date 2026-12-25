"""T-5892 round 5 — which repository was read, whether the project ever had one, whether "no commit yet" is
true, and "could not be read" reaching the close before any tick is withdrawn."""
from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

from test_t5892_commit_record_framing import TID, Repo, _task, fresh_memos, repo, walk  # noqa: F401
from test_t5892_round2_callers import cli
from test_t5892_round3_history import CARDS, LEDGER, head, lose, rows
from test_t5892_round4_completeness import refuse_close, with_criterion

from lib import commit_records, human_ac_ticks, outside_commits, task_commits
from lib import verdict_ledger as vl

F = "src/a.py"
REL = f".tasks/active/{TID}-fixture.md"
NOTE = "  **Reviewer verdict:** green V-1 — r (rung 1), digest x; dispatch d; evidence: e; ledger l"


@pytest.fixture(autouse=True)
def identity(monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "base")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "base@x")


def ticked(text: str) -> str:
    """`text` with its criterion ticked by verdict V-1."""
    crit = vl.human_criteria(text)[0]
    lines = text.split("\n")
    lines[crit.start] = lines[crit.start].replace("[ ]", "[x]")
    lines.insert(crit.end, NOTE)
    return "\n".join(lines)


# ── a project that never had a repository (U1) ───────────────────────────────


def project(path, text: str, files: dict[str, str] | None = None):
    for rel, body in {REL: text, **(files or {})}.items():
        (path / rel).parent.mkdir(parents=True, exist_ok=True)
        (path / rel).write_text(body)
    return path


def test_a_project_that_never_had_one_closes_as_before(tmp_path):
    root = project(tmp_path, with_criterion(), {LEDGER: "\n"})
    assert commit_records.no_repository(root) and "unreadable" not in vl.apply(TID, root)
    assert cli(root, "files", TID).returncode == 0 and human_ac_ticks.audit(root)[0] == 4


@pytest.mark.parametrize("log", commit_records._REVIEW_LOGS)
def test_a_row_in_any_review_log_says_there_was_one(tmp_path, log):
    root = project(tmp_path, with_criterion(), {log: rows("V-1")})
    before = (root / REL).read_text()
    assert vl.apply(TID, root)["unreadable"] and (root / REL).read_text() == before
    assert (root / log).read_text() == rows("V-1")
    assert cli(root, "files", TID).returncode == 3 and human_ac_ticks.audit(root)[0] == 3


def test_the_names_of_the_review_logs_are_the_ledgers():
    assert set(commit_records._REVIEW_LOGS) == {
        str(p) for p in (vl.VERDICTS, vl.RECORDED, vl.APPLIED, vl.DISPATCHES, vl.RUNS, vl.COMPLETIONS)}


def test_a_criterion_with_a_verdict_says_there_was_one(tmp_path):
    root = project(tmp_path, ticked(with_criterion()))
    res = vl._unreadable_history(vl._task_ctx(root, TID))
    assert res and "cannot be read" in res


@pytest.mark.parametrize("name", ["GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_OBJECT_DIRECTORY"])
def test_an_inherited_repository_says_there_is_one(repo, tmp_path, monkeypatch, name):
    root = project(tmp_path / "plain", with_criterion())
    monkeypatch.setenv(name, str(repo.path / ".git"))
    assert vl.apply(TID, root)["unreadable"]
    assert task_commits.main(["files", TID, "--root", str(root)]) == 3


def test_a_close_with_the_repository_moved_away_refuses(repo, monkeypatch, tmp_path):
    def away(repo, last):
        (repo.path / LEDGER).parent.mkdir(parents=True, exist_ok=True)
        (repo.path / LEDGER).write_text(rows("V-1"))
        (repo.path / ".git").rename(tmp_path / "elsewhere")
    r, after = refuse_close(repo, monkeypatch, away, with_criterion())
    assert r.returncode and "cannot be read" in r.stdout + r.stderr, r.stdout + r.stderr
    assert "status: started-work" in after and (repo.path / LEDGER).read_text() == rows("V-1")


# ── the nearest repository (U3) ──────────────────────────────────────────────


@pytest.fixture()
def nested(repo):
    """A project with a repository of its own below the top of a healthy one."""
    inner = Repo(repo.path / "proj")
    inner.commit("T-1: base\n", {"README": "x\n"})
    inner.commit(f"{TID}: work\n", {F: "1\n", LEDGER: rows("V-1"), **CARDS})
    return inner


def refused(root, monkeypatch) -> bool:
    """Every reader refuses."""
    monkeypatch.setattr(outside_commits, "PROJECT", root)
    with pytest.raises(outside_commits.CheckError):
        outside_commits._read_commits(["HEAD"])
    with pytest.raises(vl.HistoryUnreadable):
        vl._git_components(root, TID)
    for rel in (vl.VERDICTS, vl.APPLIED):
        assert isinstance(vl.history_fault(root, rel), vl.Unreadable)
    return bool(vl.producers_checked(root, TID)[1] and isinstance(vl.load_ledger(root).faults[0], vl.Unreadable)
                and cli(root, "files", TID).returncode == 3 and human_ac_ticks.audit(root)[0] == 3)


def test_a_healthy_inner_repository_is_the_one_read(nested, walk):
    assert "mallory@x" in vl.producers_checked(nested.path, TID)[0]
    assert vl._git_components(nested.path, TID) == ["comp-a"] and not vl.load_ledger(nested.path).faults
    commit_records.require_complete_history(nested.path / "src")


@pytest.mark.parametrize("lost", ["HEAD", "objects", "refs", "all-but-config"])
@pytest.mark.parametrize("below", ["", "src"])
def test_a_damaged_one_is_not_replaced_by_the_one_above(nested, walk, monkeypatch, lost, below):
    gd = nested.path / ".git"
    for p in ([gd / lost] if lost != "all-but-config" else [p for p in gd.iterdir() if p.name != "config"]):
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    root = nested.path / below
    # git itself answers, for the repository above
    assert subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True).returncode == 0
    assert refused(root, monkeypatch)


def test_nor_by_an_empty_one(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path / "outer")], check=True)
    inner = Repo(tmp_path / "outer" / "proj")
    inner.commit(f"{TID}: work\n", {F: "1\n", LEDGER: rows("V-1")})
    (inner.path / ".git" / "HEAD").unlink()
    assert refused(inner.path, monkeypatch)


def test_a_damaged_bare_one_below_a_healthy_one(repo, monkeypatch):
    bare = repo.path / "bare"
    subprocess.run(["git", "clone", "-q", "--bare", str(repo.path), str(bare)], check=True, capture_output=True)
    commit_records.require_complete_history(bare)
    (bare / "HEAD").unlink()
    assert refused(bare, monkeypatch)


def test_ordinary_places_in_a_repository_are_read(repo, tmp_path):
    """A subdirectory, a linked worktree, a submodule, the git directory itself, a symbolic link to it."""
    repo.write({"sub/config": "[server]\ncore = 1\n", "sub/objects/models/x": "", "sub/hooks/x": ""})
    repo.git("worktree", "add", "-q", "--detach", str(repo.path / "wt"))
    other = Repo(tmp_path / "other")
    other.commit("T-1: x\n", {"x": "1\n"})
    repo.git("-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(other.path), "mod")
    (tmp_path / "link").symlink_to(repo.path / "sub")
    for at in (repo.path / "sub", repo.path / "wt", repo.path / "mod", repo.path / ".git", tmp_path / "link"):
        commit_records.require_complete_history(at)


# ── looking for what is left (U3) ────────────────────────────────────────────


@pytest.mark.parametrize("name, body", [
    ("config", "[remote \"origin\"]\n"), ("config", "\ufeff[core]\n"), ("config", "[a][core]\n"),
    ("shallow", "a" * 40 + "\n"), ("description", "Unnamed repository; edit this file\n"), ("logs/HEAD", ""),
    ("info/exclude", ""), ("hooks/pre-commit.sample", ""), ("reftable/tables.list", ""), ("commondir", "../..\n")])
def test_more_pieces_are_known(tmp_path, name, body):
    (tmp_path / name).parent.mkdir(exist_ok=True)
    (tmp_path / name).write_text(body, encoding="utf-8")
    assert not commit_records.no_repository(tmp_path) and cli(tmp_path, "files", TID).returncode == 3


@pytest.mark.parametrize("make", [
    lambda p: p.write_text("# x\n" * (1 << 19) + "[core]\n"), lambda p: p.symlink_to("/nowhere/at/all"),
    lambda p: os.mkfifo(p)], ids=["too-long", "points-nowhere", "no-file"])
def test_what_cannot_be_looked_at_is_not_nothing(tmp_path, make):
    make(tmp_path / "config")
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.no_repository(tmp_path)
    root = project(tmp_path / "p", with_criterion())
    assert cli(root, "files", TID).returncode == 3 and vl.apply(TID, root)["unreadable"]


def test_ordinary_files_of_those_names_are_no_repository(tmp_path):
    for name, body in {"config": "[server]\nx = [core]\n", "shallow": "water\n", "description": "A project\n"}.items():
        (tmp_path / name).write_text(body)
    assert commit_records.no_repository(tmp_path)


# ── a HEAD that names no commit (U4) ─────────────────────────────────────────


def orphan(repo: Repo, tmp_path) -> None:
    repo.git("checkout", "-q", "--orphan", "new")


def branch_gone(repo: Repo, tmp_path) -> None:
    """The only ref is lost. HEAD's log is what is left to tell."""
    log = repo.path / ".git/logs/HEAD"
    log.parent.mkdir(exist_ok=True)
    log.write_text(f"{'0' * 40} {head(repo)} base <base@x> 1700000000 +0000\tcommit\n")
    (repo.path / ".git/refs/heads/main").unlink()


def worktree_only(repo: Repo, tmp_path) -> None:
    repo.git("worktree", "add", "-q", "--detach", str(tmp_path / "wt"))
    shutil.rmtree(repo.path / ".git/logs", ignore_errors=True)
    (repo.path / ".git/refs/heads/main").unlink()


@pytest.mark.parametrize("damage", [orphan, branch_gone, worktree_only])
def test_a_head_without_a_commit_is_not_an_empty_history(repo, walk, monkeypatch, tmp_path, damage):
    repo.commit(f"{TID}: work\n", {F: "1\n", LEDGER: rows("V-1")})
    damage(repo, tmp_path)
    assert repo.git("symbolic-ref", "HEAD")
    assert subprocess.run(["git", "rev-parse", "-q", "--verify", "HEAD"], cwd=repo.path,
                          capture_output=True).returncode == 1
    assert refused(repo.path, monkeypatch)
    with pytest.raises(vl.HistoryUnreadable):
        vl._task_history_fms(repo.path, TID)


def test_a_new_repository_has_an_empty_history(tmp_path):
    fresh = Repo(tmp_path / "fresh")
    commit_records.require_complete_history(fresh.path)
    assert vl._head_checked(fresh.path) == "" and not vl.load_ledger(fresh.path).faults
    assert not vl.history_fault(fresh.path, vl.VERDICTS) and vl.producers_checked(fresh.path, TID) == (set(), "")
    assert human_ac_ticks.audit(fresh.path)[0] == 4 and vl.audit(fresh.path)[0] == 0


# ── "could not be read" at the close (U5) ────────────────────────────────────

SHOT = "docs/shot.txt"


@pytest.fixture()
def counted(repo, monkeypatch):
    """A task whose criterion verdict V-1 ticked, and that verdict still counting. What signs a row is stubbed;
    who recorded it, what it saw and the producers are read from git."""
    rev = repo.commit(f"{TID}: work\n", {REL: with_criterion(), SHOT: "1\n", F: "1\n"})
    crit = vl.human_criteria(with_criterion())[0]
    worker = vl.worker_identity("d-1")
    row = {"id": "V-1", "task": TID, "ac": 1, "ac_digest": vl.criterion_digest(crit), "outcome": "green",
           "verdict": vl._STATE["green"], "reviewer": worker, "worker": worker, "rung": "rung-1", "dispatch_id": "d-1",
           "revision": rev, "evidence": [SHOT], "evidence_sha256": {SHOT: vl._hash_path(repo.path / SHOT)},
           "judgement": {"contract": "judge_verdict/1", "judge": worker, "state": vl._STATE["green"],
                         "judged": f"{TID}#AC1"}}
    repo.commit("T-2: verdict\n", {LEDGER: json.dumps(row) + "\n"}, who=f"{worker} <{worker}@x>")
    note = {"task": TID, "kind": "verdict-apply", "ticked": [{"ac": 1, "verdict_id": "V-1"}]}
    repo.commit("T-2: applied\n", {REL: ticked(with_criterion()), str(vl.APPLIED): json.dumps(note) + "\n"})
    monkeypatch.setattr(vl, "dispatch_record", lambda *a: ({"revision": rev, "task": TID,
                                                            "task_type": vl.REVIEW_TASK_TYPE}, ""))
    for check in ("_completion_fault", "_strength_fault", "_run_fault"):
        monkeypatch.setattr(vl, check, lambda *a, **kw: None)
    monkeypatch.setattr(vl, "_step_down_of", lambda *a: "")
    res = vl.apply(TID, repo.path)
    assert not res["withdrawn"] and "unreadable" not in res, res
    return repo, rev


def state(repo: Repo) -> tuple[str, str]:
    return (repo.path / REL).read_text(), (repo.path / vl.APPLIED).read_text()


def evidence_lost(repo, rev, monkeypatch):
    repo.write({SHOT: "2\n"})                               # HEAD holds another version, so only `rev` needs the lost one
    repo.commit("T-2: later\n", {})
    lose(repo, repo.git("rev-parse", f"{rev}:{SHOT}").strip())
    repo.write({SHOT: "1\n"})


def task_file_lost(repo, rev, monkeypatch):
    lose(repo, repo.git("rev-parse", f"{rev}:{REL}").strip())


def merge_base_fails(repo, rev, monkeypatch):
    real = vl._git_out
    monkeypatch.setattr(vl, "_git_out", lambda root, *a: (128, "") if a[0] == "merge-base" else real(root, *a))


def times_out(repo, rev, monkeypatch):
    def slow(*a):
        raise subprocess.TimeoutExpired("git", 1)
    monkeypatch.setattr(vl, "_tree_entry", slow)


@pytest.mark.parametrize("damage", [evidence_lost, task_file_lost, merge_base_fails, times_out])
@pytest.mark.parametrize("box", ["ticked", "open"])
def test_what_cannot_be_read_withdraws_nothing(counted, monkeypatch, damage, box):
    repo, rev = counted
    if box == "open":
        repo.commit("T-2: open\n", {REL: with_criterion(), str(vl.APPLIED): ""})
        monkeypatch.setattr(vl, "history_fault", lambda *a: "")     # the applied log was emptied for this case
    damage(repo, rev, monkeypatch)
    for memo in (vl._GIT_MEMO, vl._COMMITS_MEMO, vl._HISTORY_FM):
        memo.clear()
    before = state(repo)
    res = vl.apply(TID, repo.path)
    assert res["unreadable"] and not res["withdrawn"] and not res["ticked"] and state(repo) == before


def test_what_is_read_and_wrong_still_withdraws(counted):
    repo, _rev = counted
    repo.write({SHOT: "2\n"})
    res = vl.apply(TID, repo.path)
    assert "unreadable" not in res and res["withdrawn"][0]["verdict_id"] == "V-1"
    assert "- [ ] [REVIEW]" in state(repo)[0]


def test_an_unreadable_row_is_told_apart_in_the_decision(counted, monkeypatch):
    repo, rev = counted
    ctx = vl._task_ctx(repo.path, TID)
    crit = vl.human_criteria(ctx.text)[0]
    assert vl.criterion_decision(ctx, crit).outcome == vl.VALID_GREEN
    times_out(repo, rev, monkeypatch)
    d = vl.criterion_decision(ctx, crit)
    assert d.outcome == vl.INVALID and isinstance(d.unreadable, vl.Unreadable)
    monkeypatch.undo()
    assert not vl.criterion_decision(ctx, crit).unreadable


@pytest.mark.parametrize("rows_", ["", rows("V-1")], ids=["no-rows", "rows"])
def test_the_audit_of_a_shallow_clone_says_what_to_do(repo, rows_):
    last = repo.commit("T-2: later\n", {LEDGER: rows_} if rows_ else {"src/b.py": "1\n"})
    (repo.path / ".git/shallow").write_text(f"{last}\n")
    code, lines = vl.audit(repo.path)
    assert code == 2 and any("git fetch --unshallow" in ln and "full depth" in ln for ln in lines)
    code, lines = human_ac_ticks.audit(repo.path)
    assert code == 3 and "git fetch --unshallow" in lines[0]


# ── the state token (U6) ─────────────────────────────────────────────────────


@pytest.mark.parametrize("where", ["", "worktrees/wt/"])
def test_the_state_token_follows_a_reftable(repo, tmp_path, where):
    """The table list is what a ref update rewrites in that format; the refs directory does not change."""
    repo.git("worktree", "add", "-q", "--detach", str(tmp_path / "wt"))
    tables = repo.path / ".git" / where / "reftable/tables.list"
    tables.parent.mkdir()
    tables.write_text("0x01-0x01-aaaaaaaa.ref\n")
    first = vl._git_state_token(repo.path)
    assert first is not None and vl._git_state_token(repo.path) == first
    new = tables.with_name("tables.list.lock")
    new.write_text("0x01-0x02-bbbbbbbb.ref\n")
    new.replace(tables)
    assert vl._git_state_token(repo.path) != first
