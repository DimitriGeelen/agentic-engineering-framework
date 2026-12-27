"""T-5892 round 4 — completeness is asked first: before anything is filtered out, whether or not the file
is there now, for the refs of every worktree, and at a close that needs a reviewer's verdict."""
from __future__ import annotations

import ast
import json
import subprocess

import pytest

from test_t5892_commit_record_framing import ROOT, TID, Repo, fresh_memos, repo, walk  # noqa: F401
from test_t5892_round3_callers import TASK, close, shallow, unreadable
from test_t5892_round3_history import LEDGER, head, lose, rows

from lib import commit_records, human_ac_ticks, outside_commits, task_commits
from lib import verdict_ledger as vl

APPLIED = str(vl.APPLIED)


@pytest.fixture(autouse=True)
def identity(monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "base")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "base@x")


def gone_then_cut(repo: Repo, damage: str) -> None:
    """Both logs were committed and deleted again; then the history before the deletion is cut off."""
    first = repo.commit("T-2: logs\n", {LEDGER: rows("V-1"), APPLIED: rows("V-1")})
    for f in (LEDGER, APPLIED):
        (repo.path / f).unlink()
    last = repo.commit("T-2: logs gone\n", {})
    if damage == "shallow":
        (repo.path / ".git" / "shallow").write_text(f"{last}\n")
    else:
        lose(repo, first)


# ── completeness before filtering (P1) ───────────────────────────────────────


@pytest.mark.parametrize("damage", ["shallow", "object-gone"])
def test_a_log_that_is_not_there_now_is_still_a_fault(repo, damage):
    gone_then_cut(repo, damage)
    for rel in (vl.VERDICTS, vl.APPLIED, vl.COMPLETIONS):
        assert vl.history_fault(repo.path, rel).endswith(vl._UNVERIFIABLE)
    assert vl.load_ledger(repo.path).faults[0].endswith(vl._UNVERIFIABLE)
    if damage == "shallow":
        with pytest.raises(subprocess.SubprocessError):
            vl._applied_origins(repo.path)


def test_a_deleted_log_is_a_rewrite_when_the_history_is_whole(repo):
    repo.commit("T-2: logs\n", {LEDGER: rows("V-1")})
    (repo.path / LEDGER).unlink()
    repo.commit("T-2: gone\n", {})
    assert "append-only" in vl.history_fault(repo.path, vl.VERDICTS)
    assert "append-only" in vl.load_ledger(repo.path).faults[0]


def test_a_whole_history_without_the_log_is_no_fault(repo):
    assert not vl.load_ledger(repo.path).faults and not vl.history_fault(repo.path, vl.VERDICTS)
    assert vl._applied_origins(repo.path) == {}


def test_a_repository_git_cannot_open_is_a_fault_without_rows(repo):
    (repo.path / ".git" / "HEAD").unlink()
    assert vl.load_ledger(repo.path).faults and vl.history_fault(repo.path, vl.VERDICTS)


# ── who may walk history without asking: nobody ──────────────────────────────

#: Every function in lib/ that calls a reader which does not ask for completeness itself, and why it may.
CALLERS = {
    "lib/task_commits.py": {"owned_commits"},
    "lib/verdict_ledger.py": {
        "_commits", "_versions",
        "_links_ever",                          # asks first itself (T-5982)
        "_was_committed",                       # _history_fault_walk asks first
        "load_ledger", "_applied_origins",      # read what _versions listed
        "_naming",                              # asks first itself (T-5904)
        "_in_line"},                            # ids and parents, after _naming asked
    "lib/human_ac_ticks.py": {"scan_commits"},
    "lib/outside_commits.py": {"_read_commits"},
}
GRANTS = "lib/access_grants.py"                 # its own rules and its own task: T-5901


WALKS = {"ids", "ids_with_parents", "read", "commits"}
WHOLE = "the module itself"                     # handed on, starred, or asked for by a computed name


def callers(path) -> set[str]:
    """The top-level functions of `path` ('' outside one) that can reach a walk, however the module or the
    walk was imported and whatever it is called there."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules, walks, found = set(), set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {a.asname or a.name for a in node.names if a.name.split(".")[-1] == "commit_records"}
        elif isinstance(node, ast.ImportFrom):
            from_it = (node.module or "").split(".")[-1] == "commit_records"
            modules |= {a.asname or a.name for a in node.names if a.name == "commit_records"}
            walks |= {a.asname or a.name for a in node.names if from_it and a.name in WALKS}
            if from_it and any(a.name == "*" for a in node.names):
                found.add(WHOLE)

    def of_module(node) -> bool:
        return isinstance(node, (ast.Name, ast.Attribute)) and ast.unparse(node) in modules

    def visit(node, inside):
        for child in ast.iter_child_nodes(node):
            name = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and not inside else inside
            if isinstance(child, ast.Attribute) and of_module(child.value):
                if child.attr in WALKS:
                    found.add(name)
                continue                                    # any other use of the module by name is seen here
            if of_module(child) and isinstance(getattr(child, "ctx", None), ast.Load):
                found.add(WHOLE)
            if isinstance(child, ast.Name) and child.id in walks and isinstance(child.ctx, ast.Load):
                found.add(name)
            if isinstance(child, ast.Call) and any(isinstance(a, ast.Constant) and isinstance(a.value, str)
                                                   and a.value.split(".")[-1] == "commit_records" for a in child.args):
                found.add(WHOLE)                            # import_module("lib.commit_records") and the like
            visit(child, name)
    visit(tree, "")
    return found


@pytest.mark.parametrize("source, seen", [
    ("from lib import commit_records\ndef f(): return commit_records.ids('.')", {"f"}),
    ("from lib import commit_records as cr\ndef f(): return cr.read('.', [])", {"f"}),
    ("import lib.commit_records\ndef f(): return lib.commit_records.commits('.')", {"f"}),
    ("import commit_records as cr\ndef f():\n  def g(): return cr.ids\n  return g", {"f"}),
    ("from lib.commit_records import read\ndef f(): return read('.', [])", {"f"}),
    ("from .commit_records import commits as walk\nX = walk('.')", {""}),
    ("def f():\n  from commit_records import ids as i\n  return i('.')", {"f"}),
    ("from lib.commit_records import *\n", {WHOLE}),
    ("from lib import commit_records as cr\ndef f(): return getattr(cr, 'ids')('.')", {WHOLE}),
    ("from lib import commit_records\nx = commit_records\n", {WHOLE}),
    ("import importlib\nm = importlib.import_module('lib.commit_records')\n", {WHOLE}),
    ("from lib import commit_records\ndef f(): return commit_records.whole_history('.')", set()),
    ("def f(read): return read('.')", set()),
])
def test_a_caller_is_seen_however_it_imports(tmp_path, source, seen):
    (tmp_path / "m.py").write_text(source)
    assert callers(tmp_path / "m.py") == seen


def test_the_callers_are_the_known_ones():
    got = {str(p.relative_to(ROOT)): c for d in ("lib", "agents", "web") for p in (ROOT / d).rglob("*.py")
           if p.name != "commit_records.py" and (c := callers(p))}
    assert got.pop(GRANTS) and got == CALLERS


@pytest.mark.parametrize("read", [
    lambda p: task_commits.owned_commits(p, TID),
    lambda p: task_commits.owned_commits(p, TID, all_refs=False),
    lambda p: task_commits.owned_commits(p, TID, rev_range="HEAD"),
    lambda p: vl._commits(p, "--all"),
    lambda p: vl._commits(p, "HEAD", "--", "nowhere"),
    lambda p: list(vl._versions(p, vl.VERDICTS, vl._head_sha(p))),
    lambda p: vl._links_ever(p, vl._head_sha(p)),
    lambda p: vl._applied_origins(p),
    lambda p: human_ac_ticks.scan_commits(p),
    lambda p: outside_commits._read_commits(["HEAD", "--", "nowhere"]),
], ids=["owned", "owned-head", "owned-range", "all", "path", "versions", "links", "applied", "ticks",
        "outside"])
def test_each_caller_refuses_when_nothing_would_be_listed(repo, monkeypatch, read):
    """No commit here concerns what is asked for, so filtering first would answer "nothing"."""
    last = repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    monkeypatch.setattr(outside_commits, "PROJECT", repo.path)
    monkeypatch.setattr(human_ac_ticks, "anchor_commit", lambda root: last)
    read(repo.path)                                         # the whole history answers
    (repo.path / ".git" / "shallow").write_text(f"{last}\n")
    vl._COMMITS_MEMO.clear()
    with pytest.raises((subprocess.SubprocessError, vl.HistoryUnreadable, outside_commits.CheckError)):
        read(repo.path)


# ── refs private to a worktree (P6) ──────────────────────────────────────────


@pytest.fixture()
def private(repo, tmp_path):
    """A commit that only a private ref of the linked worktree holds: (its id, the worktree)."""
    wt = tmp_path / "wt"
    repo.git("worktree", "add", "-q", "--detach", str(wt), "HEAD")
    tree = repo.git("rev-parse", "HEAD^{tree}").strip()

    def make(name: str, at=wt) -> str:
        env_who = "Mallory <mallory@x> 1700000050 +0000"
        raw = f"tree {tree}\nparent {head(repo)}\nauthor {env_who}\ncommitter {env_who}\n\n{TID}: alone {name}\n"
        sha = repo.git("hash-object", "-t", "commit", "-w", "--stdin", data=raw.encode()).strip()
        subprocess.run(["git", "update-ref", name, sha], cwd=at, check=True, capture_output=True)
        return sha
    make.wt = wt
    return make


@pytest.mark.parametrize("name", ["refs/worktree/x", "refs/bisect/bad"])
@pytest.mark.parametrize("files", ["there", "removed"])
def test_another_worktrees_private_ref_is_read(repo, walk, private, name, files):
    before = vl.producers_checked(repo.path, TID)           # memoised: the new ref must be seen all the same
    assert before == (set(), "")
    sha = private(name)
    if files == "removed":
        private.wt.rename(private.wt.with_name("moved"))
    assert name not in repo.git("for-each-ref")             # git does not list it from here
    assert sha in {c.sha for c in commit_records.whole_history(repo.path)}
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and "mallory@x" in found


def test_the_main_worktrees_private_ref_is_read_from_a_linked_one(repo, private):
    sha = private("refs/worktree/x", at=repo.path)
    assert sha in {c.sha for c in commit_records.whole_history(private.wt)}


def test_a_private_ref_whose_commit_is_gone_refuses(repo, walk, private):
    lose(repo, private("refs/worktree/x"))
    assert vl.producers_checked(repo.path, TID)[1]
    with pytest.raises(subprocess.SubprocessError):
        commit_records.whole_history(repo.path)


def test_a_leftover_worktree_directory_is_no_gap(repo):
    (repo.path / ".git" / "worktrees" / "old" / "logs").mkdir(parents=True)
    assert len(commit_records.whole_history(repo.path)) == 1


# ── a close that needs a verdict (P7) ────────────────────────────────────────

CRITERION = """### Human
- [{box}] [REVIEW] The text reads well
  **Steps:** read it
  **Expected:** it reads well
  **If not:** say where

"""


def with_criterion(box: str = " ") -> str:
    return TASK.replace("## Verification", CRITERION.format(box=box) + "## Verification") \
        + "## Recommendation\n\n**Recommendation:** GO\n**Rationale:** the fixture is done\n**Evidence:**\n- one\n"


def refuse_close(repo: Repo, monkeypatch, damage, text: str) -> tuple[subprocess.CompletedProcess, str]:
    monkeypatch.setattr("test_t5892_round3_callers.TASK", text)
    ledger = repo.path / ".context/audits/verification-servicing.jsonl"
    ledger.parent.mkdir(parents=True)
    ledger.write_text("{}\n")                               # the helper reads a row; a refused close writes none
    r, _fm, _row = close(repo, damage, "--skip-render-review", "fixture", "--reason", "fixture")
    return r, (repo.path / f".tasks/active/{TID}-fixture.md").read_text()


def other_ref(repo: Repo, last: str) -> None:
    """HEAD's history is whole; the commit another branch names is gone."""
    gone = repo.git("commit-tree", f"{last}^{{tree}}", "-p", last, "-m", "T-2: aside").strip()
    repo.git("branch", "aside", gone)
    lose(repo, gone)


@pytest.mark.parametrize("damage", [unreadable, shallow, other_ref])
def test_a_close_that_needs_a_verdict_refuses(repo, monkeypatch, damage):
    text = with_criterion()
    r, after = refuse_close(repo, monkeypatch, damage, text)
    assert r.returncode and "cannot be read" in r.stdout + r.stderr, r.stdout + r.stderr
    assert "status: started-work" in after and "- [ ] [REVIEW]" in after


def test_the_same_close_on_a_whole_history_is_not_refused_for_it(repo, monkeypatch):
    r, after = refuse_close(repo, monkeypatch, lambda *a: None, with_criterion())
    assert "cannot be read" not in r.stdout + r.stderr and "status: work-completed" in after, r.stdout + r.stderr


@pytest.mark.parametrize("ledger", ["", rows("V-1")], ids=["no-rows", "rows"])
def test_a_project_in_no_repository_is_not_damaged(tmp_path, ledger):
    """Without a row it never had a history; a row says it did (round 5)."""
    for rel, text in {f".tasks/active/{TID}-fixture.md": with_criterion(), LEDGER: ledger}.items():
        (tmp_path / rel).parent.mkdir(parents=True)
        (tmp_path / rel).write_text(text)
    res = vl.apply(TID, tmp_path)
    assert bool(res.get("unreadable")) == bool(ledger) and not res["ticked"]


@pytest.mark.parametrize("damage", [unreadable, shallow])
def test_a_tick_is_neither_kept_as_valid_nor_withdrawn(repo, damage):
    text = with_criterion()
    crit = vl.human_criteria(text)[0]
    row = {"id": "V-1", "reviewer": "r", "rung": 1, "ac_digest": vl.criterion_digest(crit), "dispatch_id": "d",
           "evidence": [], "ts": "2026-01-01T00:00:00Z"}
    lines = text.split("\n")
    lines[crit.start] = lines[crit.start].replace("[ ]", "[x]")
    lines.insert(crit.end, vl._cite(row, repo.path, "", None))
    rel = f".tasks/active/{TID}-fixture.md"
    note = {"task": TID, "kind": "verdict-apply", "ticked": [{"ac": 1, "verdict_id": "V-1"}]}
    repo.commit(f"{TID}: work\n", {rel: "\n".join(lines), APPLIED: json.dumps(note) + "\n"})
    repo.commit("T-2: more\n", {"src/b.py": "1\n"})
    last = repo.commit("T-2: later\n", {"src/b.py": "2\n"})
    before = (repo.path / rel).read_text()
    damage(repo, last)
    res = vl.apply(TID, repo.path)
    assert res["unreadable"] and not res["withdrawn"] and (repo.path / rel).read_text() == before
