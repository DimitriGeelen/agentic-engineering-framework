"""T-5892 round 2 — what the history readers see, and when they refuse.

Incomplete history refuses; one definition says which commits belong to a task; submodule changes
and what a merge brings in are seen; a date that cannot be read never puts a commit out of range;
grant provenance reads the objects themselves.
"""
from __future__ import annotations

import subprocess

import pytest

from test_t5892_commit_record_framing import TID, Repo, _task, fresh_memos, repo, walk  # noqa: F401

from lib import access_grants, commit_records, human_ac_ticks, outside_commits, task_commits
from lib import verdict_ledger as vl

CARDS = {".fabric/components/a.yaml": "id: comp-a\nlocation: src/a.py\n",
         ".fabric/components/s.yaml": "id: comp-sub\nlocation: sub\n"}
TASK_FILE = f".tasks/active/{TID}-x.md"


def stale(repo: Repo, rev: str):
    return vl._stale_fault(vl._Base(repo.path, TID, ""), {"revision": rev})


def head(repo: Repo) -> str:
    return repo.git("rev-parse", "HEAD").strip()


def merge(repo: Repo, message: str, files: dict[str, str]) -> str:
    """A merge on top of HEAD whose tree is HEAD's plus `files`; its second parent is a side commit
    that changed nothing."""
    first = head(repo)
    side = repo.git("commit-tree", f"{first}^{{tree}}", "-p", f"{first}~1", "-m", "T-3: side").strip()
    repo.write(files)
    repo.git("add", "-A")
    tree = repo.git("write-tree").strip()
    sha = repo.git("commit-tree", tree, "-p", first, "-p", side, "-m", message).strip()
    repo.git("update-ref", "HEAD", sha)
    return sha


# ── complete history (M2) ────────────────────────────────────────────────────


@pytest.fixture()
def shallow(repo, tmp_path):
    repo.commit(f"{TID}: early work\n", {"src/a.py": "1\n", TASK_FILE: _task(" "),
                                         str(vl.VERDICTS): '{"id": "V-1"}\n'})
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    path = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{repo.path}", str(path)], check=True,
                   capture_output=True)
    return path


def test_a_shallow_repository_refuses(shallow, walk):
    now = subprocess.run(["git", "rev-parse", "HEAD"], cwd=shallow, capture_output=True, text=True).stdout.strip()
    assert "shallow" in vl.producers_checked(shallow, TID)[1]
    assert vl._producer_commits_between(shallow, TID, now, now)[1]
    assert vl.load_ledger(shallow).faults and vl.history_fault(shallow, vl.VERDICTS)
    for read in (vl._git_components, vl._task_history_fms):
        with pytest.raises(vl.HistoryUnreadable):
            read(shallow, TID)
    assert vl._stale_fault(vl._Base(shallow, TID, ""), {"revision": now})[0] == "stale-review"
    assert human_ac_ticks.audit(shallow)[0] == 3
    assert not access_grants.provenance(str(shallow))["ok"]


def test_a_shallow_repository_cannot_say_it_never_had_a_ledger(repo, tmp_path):
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    path = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{repo.path}", str(path)], check=True,
                   capture_output=True)
    assert vl.load_ledger(path).faults and vl.history_fault(path, vl.VERDICTS)     # round 4, P1


def test_grafts_hide_nothing(repo, walk):
    repo.commit(f"{TID}: work\n", {"src/a.py": "1\n"})
    last = repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    info = repo.path / ".git" / "info"
    info.mkdir(exist_ok=True)
    (info / "grafts").write_text(f"{last}\n")
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and "mallory@x" in found


def test_a_parent_that_was_not_listed_refuses(repo):
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    listed = commit_records.commits(repo.path, "--all")
    commit_records.require_complete_history(repo.path, listed)
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.require_complete_history(repo.path, listed[:1])


# ── one definition of ownership (M4) ─────────────────────────────────────────

WRAPPED = {"id-then-colon": f"{TID}\n: change code\n", "list": f"T-1,\n{TID}: work\n",
           "blank-first": f"\n\n{TID}: work\n"}


@pytest.mark.parametrize("name", WRAPPED)
def test_a_wrapped_subject_belongs_everywhere(repo, walk, name):
    repo.commit("T-1: cards\n", CARDS)
    rev = head(repo)
    sha = repo.commit(WRAPPED[name], {"src/a.py": "1\n"})
    assert [s for s, _, _ in task_commits.owned_commits(repo.path, TID)] == [sha]
    assert vl._git_components(repo.path, TID) == ["comp-a"]
    assert stale(repo, rev)[0] == "stale-review"
    assert vl._producer_commits_between(repo.path, TID, rev, sha) == ([sha], "")


def test_other_scripts_digits_end_the_id_everywhere(repo, walk):
    rev = head(repo)
    sha = repo.commit(f"{TID}\u0663: work\n", {"src/a.py": "1\n"})
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and "mallory@x" in found
    assert vl._producer_commits_between(repo.path, TID, rev, sha) == ([sha], "")
    assert not task_commits.owns(f"{TID}\u0663: work", TID)
    assert not task_commits.TASK_ID_RE.match(f"{TID}\u0663") and not task_commits.TASK_ID_RE.match(f"{TID}\n")


def test_a_mention_in_the_body_is_a_producer_and_not_an_owner(repo, walk):
    rev = repo.commit(f"{TID}: work\n", {"src/a.py": "1\n"}, who="Olga <olga@x>")
    repo.commit(f"T-2: later\n\nRef: {TID}\n", {"src/b.py": "unlike it\n"})
    assert "mallory@x" in vl.producers_checked(repo.path, TID)[0]
    assert stale(repo, rev) is None and [s for s, _, _ in task_commits.owned_commits(repo.path, TID)] == [rev]


# ── submodules and merges (M5) ───────────────────────────────────────────────


def test_a_submodule_change_is_seen_whatever_gitmodules_says(repo, walk):
    repo.commit("T-1: cards\n", {**CARDS, ".gitmodules": '[submodule "sub"]\n\tpath = sub\n\turl = ./x\n\tignore = all\n'})

    def bump(to: str, message: str) -> str:
        repo.git("update-index", "--add", "--cacheinfo", f"160000,{to * 40},sub")
        sha = repo.git("commit-tree", repo.git("write-tree").strip(), "-p", "HEAD", "-m", message).strip()
        repo.git("update-ref", "HEAD", sha)
        return sha

    rev = bump("a", "T-1: add the submodule")
    sha = bump("b", f"{TID}: bump")
    assert sha[:9] in stale(repo, rev)[1]
    assert vl._git_components(repo.path, TID) == ["comp-sub"]
    assert [c.path for c in vl._changes(repo.path, sha)] == ["sub"]


def test_what_a_merge_brings_in_is_seen(repo, walk):
    repo.commit("T-1: cards\n", CARDS)
    rev = head(repo)
    sha = merge(repo, f"{TID}: merge", {"src/a.py": "evil\n", TASK_FILE: f"---\nid: {TID}\nrisk: high\n---\n"})
    after = repo.commit("T-2: later\n", {TASK_FILE: f"---\nid: {TID}\nrisk: low\n---\n"})
    assert sha[:9] in stale(repo, rev)[1]
    assert vl._git_components(repo.path, TID) == ["comp-a"]
    assert [(s, fm["risk"]) for s, fm in vl._task_history_fms(repo.path, TID)] == [(after, "low"), (sha, "high")]
    assert sorted(task_commits.owned_files(repo.path, TID)) == [TASK_FILE, "src/a.py"]


@pytest.mark.parametrize("files", [{"src/a.py": "evil\n"}, {str(vl.APPLIED): "{}\n"}, {}],
                         ids=["code", "review-log-only", "nothing"])
def test_a_merge_is_producer_work(repo, walk, files):
    rev = head(repo)
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    sha = merge(repo, f"{TID}: merge", files)
    assert "base@x" in vl.producers_checked(repo.path, TID)[0]
    assert vl._producer_commits_between(repo.path, TID, rev, sha) == ([sha], "")


# ── dates, encodings, environment (M6) ───────────────────────────────────────

DATES = {"year-past-9999": "999999999999 +0000", "no-number": "soon +0000", "none": "", "huge": "9" * 5000 + " +0000"}


@pytest.mark.parametrize("name", DATES)
def test_a_tick_with_an_unreadable_date_is_in_range(repo, name):
    repo.commit("T-1: file\n", {TASK_FILE: _task(" ")})
    sha = repo.commit(f"{TID}: tick\n", {TASK_FILE: _task("x")}, ident=f"Mallory <mallory@x> {DATES[name]}")
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    assert commit_records.read(repo.path, [sha])[0].committer_date is None
    found, _ = human_ac_ticks.scan_commits(repo.path, since="2020-01-01")
    assert [f["commit"] for f in found] == [sha]


def test_a_commit_does_not_leave_the_range_behind_an_old_one(repo):
    repo.commit("T-1: file\n", {TASK_FILE: _task(" ")})
    sha = repo.commit(f"{TID}: tick\n", {TASK_FILE: _task("x")})
    for n in range(8):
        repo.commit("T-2: later\n", {"src/b.py": f"{n}\n"}, ident=f"Mallory <mallory@x> {1000 + n} +0000")
    found, _ = human_ac_ticks.scan_commits(repo.path, since="2020-01-01")
    assert [f["commit"] for f in found] == [sha]
    assert human_ac_ticks.scan_commits(repo.path, since="2099-01-01")[0] == []


@pytest.mark.parametrize("zone,want", [("+0230", "2023-11-15T00:43:20+02:30"), ("+9900", "2023-11-14T22:13:20+00:00"),
                                       ("+051800", "2023-11-14T22:13:20+00:00"), ("", "2023-11-14T22:13:20+00:00")])
def test_a_strange_zone_keeps_the_instant(repo, zone, want):
    sha = repo.commit("T-2: x\n", {"a": "1\n"}, ident=f"M <m@x> 1700000000 {zone}")
    assert commit_records.read(repo.path, [sha])[0].committer_date == want


def test_grant_provenance_reads_the_objects_themselves(repo):
    """A replacement of the commit that introduced the signers list must not hide the list."""
    sha = repo.commit("T-2: signers\n", {access_grants.SIGNERS_FILE: "op ssh-ed25519 AAAA\n",
                                         access_grants.GRANT_FILE: "grants: []\n"})
    last = repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    before = access_grants.provenance(str(repo.path))
    assert before["mode"] == "signed" and not before["ok"]
    bare = repo.git("commit-tree", f"{sha}~1^{{tree}}", "-m", "T-2: other").strip()
    repo.git("replace", last, bare)
    access_grants._PRESENT.clear()
    assert access_grants.provenance(str(repo.path)) == before
    assert access_grants.load(str(repo.path))["present"]


def test_grant_text_that_is_not_utf8_grants_nothing(repo):
    (repo.path / "policy").mkdir()
    (repo.path / access_grants.GRANT_FILE).write_bytes(b"grants: []  # caf\xe9\n")
    repo.commit("T-2: grant\n\nGrants-Change: op\udce9rator\n", {})
    got = access_grants.load(str(repo.path))
    assert got["present"] and got["errors"] and not got["grants"]
    assert any(ln.startswith("WARN access grants") for ln in access_grants.audit(str(repo.path)))


def test_a_committed_record_that_is_not_utf8_refuses(repo, walk):
    (repo.path / TASK_FILE).parent.mkdir(parents=True)
    (repo.path / TASK_FILE).write_bytes(f"---\nid: {TID}\n---\ncaf".encode() + b"\xe9\n")
    (repo.path / vl.VERDICTS).parent.mkdir(parents=True)
    (repo.path / vl.VERDICTS).write_bytes(b'{"id": "V-1\xe9"}\n')
    repo.commit("T-2: records\n", {})
    assert vl.load_ledger(repo.path).faults
    with pytest.raises(vl.HistoryUnreadable):
        vl._task_history_fms(repo.path, TID)


def test_outside_commits_reads_the_objects_and_any_ref_name(repo, monkeypatch):
    monkeypatch.setattr(outside_commits, "PROJECT", repo.path)
    sha = repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    other = repo.git("commit-tree", f"{sha}^{{tree}}", "-m", "T-2: other").strip()
    repo.git("replace", sha, other)
    assert "Mallory" in outside_commits._git("cat-file", "commit", sha)
    repo.git("pack-refs", "--all")
    with open(repo.path / ".git" / "packed-refs", "ab") as fh:
        fh.write(f"{sha} refs/tags/caf".encode() + b"\xe9\n")
    name = outside_commits._git("for-each-ref", "--format=%(refname)", "refs/tags/").strip()
    assert outside_commits._git("rev-parse", name).strip() == sha
