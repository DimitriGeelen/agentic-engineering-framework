"""T-5892 round 3 — which history the readers accept, and what a merge can hide from them: nothing.

Every ref counts, no environment or cache file stands in for the repository asked about, each side of
a merge is read, and what the task's work was when it was reviewed is compared with what ships.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess

import pytest

from test_t5892_commit_record_framing import TID, Repo, _task, fresh_memos, repo, walk  # noqa: F401

from lib import commit_records, human_ac_ticks, outside_commits, task_commits
from lib import verdict_ledger as vl

LEDGER = str(vl.VERDICTS)
CARDS = {".fabric/components/a.yaml": "id: comp-a\nlocation: src/a.py\n"}


def rows(*ids: str) -> str:
    return "".join(json.dumps({"id": i, "task": TID}) + "\n" for i in ids)


def head(repo: Repo) -> str:
    return repo.git("rev-parse", "HEAD").strip()


def stale(repo: Repo, rev: str):
    return vl._stale_fault(vl._Base(repo.path, TID, ""), {"revision": rev})


def merge(repo: Repo, other: str, message: str, files: dict[str, str] | None = None) -> str:
    """A merge of `other` into HEAD whose tree is HEAD's plus `files`."""
    first = head(repo)
    repo.write(files or {})
    repo.git("add", "-A")
    sha = repo.git("commit-tree", repo.git("write-tree").strip(), "-p", first, "-p", other, "-m", message).strip()
    repo.git("update-ref", "HEAD", sha)
    return sha


def lose(repo: Repo, sha: str) -> None:
    (repo.path / ".git" / "objects" / sha[:2] / sha[2:]).unlink()


def side(repo: Repo, message: str, files: dict[str, str]) -> str:
    """A commit on a branch of its own that starts at HEAD; HEAD is where it was afterwards."""
    start = head(repo)
    repo.git("checkout", "-q", "-b", "side")
    sha = repo.commit(message, files)
    repo.git("checkout", "-q", "main")
    assert head(repo) == start
    return sha


# ── every ref (N1, N2) ───────────────────────────────────────────────────────


@pytest.mark.parametrize("kind", ["branch", "tag", "detached"])
def test_a_ref_whose_commit_is_missing_refuses(repo, walk, monkeypatch, kind):
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    gone = side(repo, f"{TID}: work\n", {"src/a.py": "1\n"})
    if kind == "tag":
        repo.git("tag", "-a", "-m", "x", "v1", gone)
    if kind == "detached":
        (repo.path / ".git" / "HEAD").write_text(f"{gone}\n")
    if kind != "branch":
        repo.git("update-ref", "-d", "refs/heads/side")
    lose(repo, gone)
    monkeypatch.setenv("GIT_REF_PARANOIA", "0")
    found, err = vl.producers_checked(repo.path, TID)
    assert err and not found
    with pytest.raises(subprocess.SubprocessError):
        commit_records.whole_history(repo.path)
    assert task_commits.main(["files", TID, "--root", str(repo.path)]) == 3


@pytest.mark.parametrize("kind", ["branch", "tag", "worktree"])
def test_a_tip_the_walk_left_out_refuses(repo, monkeypatch, tmp_path, kind):
    alone = repo.git("commit-tree", f"{head(repo)}^{{tree}}", "-m", f"{TID}: alone").strip()
    if kind == "branch":
        repo.git("branch", "alone", alone)
    elif kind == "tag":
        repo.git("tag", "-a", "-m", "x", "v1", alone)
        repo.git("tag", "-a", "-m", "x", "v2", "v1")
        repo.git("tag", "-d", "v1")
    else:
        repo.git("worktree", "add", "-q", "--detach", str(tmp_path / "wt"), alone)
    listed = commit_records.whole_history(repo.path)
    assert alone in {c.sha for c in listed}
    short = [c for c in listed if c.sha != alone]
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.require_complete_history(repo.path, short)
    monkeypatch.setattr(commit_records, "commits", lambda *a, **k: short)
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.whole_history(repo.path)


def test_refs_that_name_no_commit_are_no_gap(repo):
    blob = repo.git("hash-object", "-w", "README").strip()
    repo.git("tag", "blob", blob)
    repo.git("tag", "-a", "-m", "x", "blob2", blob)
    repo.git("symbolic-ref", "refs/remotes/o/HEAD", "refs/remotes/o/gone")
    assert len(commit_records.whole_history(repo.path)) == 1


def test_a_damaged_ref_refuses(repo):
    (repo.path / ".git" / "refs" / "heads" / "bad").write_text("garbage\n")
    with pytest.raises(subprocess.SubprocessError):
        commit_records.whole_history(repo.path)


def test_a_damaged_head_is_not_an_empty_history(repo, walk):
    repo.commit(f"{TID}: work\n", {"src/a.py": "1\n", LEDGER: rows("V-1")})
    (repo.path / ".git" / "refs" / "heads" / "main").write_text("garbage\n")
    with pytest.raises(vl.HistoryUnreadable):
        vl._head_checked(repo.path)
    with pytest.raises(vl.HistoryUnreadable):
        vl._git_components(repo.path, TID)
    assert vl.load_ledger(repo.path).faults and vl.history_fault(repo.path, vl.VERDICTS)
    assert human_ac_ticks.audit(repo.path)[0] == 3


def test_an_unborn_branch_is_an_empty_history(tmp_path):
    new = Repo(tmp_path / "new")
    assert vl._head_checked(new.path) == "" and not vl.load_ledger(new.path).faults


def test_a_warning_on_a_walk_refuses(repo, monkeypatch):
    real = subprocess.run

    def warns(cmd, **kw):
        cp = real(cmd, **kw)
        if cmd[1] == "rev-list":
            cp.stderr = b"error: refs/heads/x does not point to a valid object!\n"
        return cp
    monkeypatch.setattr(commit_records.subprocess, "run", warns)
    monkeypatch.setattr(commit_records, "_run", warns)
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.ids(repo.path, "--all")


def test_every_reader_of_owned_commits_refuses_a_shallow_clone(repo, tmp_path, monkeypatch):
    repo.commit(f"{TID}: work\n", {"src/a.py": "1\n"})
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    path = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{repo.path}", str(path)], check=True,
                   capture_output=True)
    for what in ("files", "shas"):
        assert task_commits.main([what, TID, "--root", str(path)]) == 3
    for kw in ({}, {"all_refs": False}, {"rev_range": "HEAD"}):
        with pytest.raises(commit_records.HistoryRecordError):
            task_commits.owned_commits(path, TID, **kw)
    monkeypatch.setattr(outside_commits, "PROJECT", path)
    with pytest.raises(outside_commits.CheckError):
        outside_commits._read_commits(["HEAD"])


# ── nothing inherited, nothing cached (N3) ───────────────────────────────────


def test_an_inherited_repository_is_not_read(repo, walk, tmp_path, monkeypatch, capsys):
    repo.commit(f"{TID}: work\n", {"src/a.py": "1\n", LEDGER: rows("V-1")})
    other = Repo(tmp_path / "other")
    other.commit("T-1: other\n", {"x": "1\n"})
    gd = other.path / ".git"
    for name, value in {"GIT_DIR": gd, "GIT_COMMON_DIR": gd, "GIT_WORK_TREE": other.path,
                        "GIT_OBJECT_DIRECTORY": gd / "objects", "GIT_INDEX_FILE": gd / "index",
                        "GIT_ALTERNATE_OBJECT_DIRECTORIES": gd / "objects", "GIT_NAMESPACE": "x",
                        "GIT_LITERAL_PATHSPECS": "1"}.items():
        monkeypatch.setenv(name, str(value))
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and "mallory@x" in found
    assert [r["id"] for r, _ in vl.load_ledger(repo.path).committed] == ["V-1"]
    assert task_commits.main(["files", TID, "--root", str(repo.path)]) == 0
    assert "src/a.py" in capsys.readouterr().out
    assert not commit_records.no_repository(tmp_path)       # it was named, not read: no answer (round 5)


def test_the_settings_reach_every_reader_and_keep_the_callers_own(repo, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "x.mine")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "kept")
    monkeypatch.setenv("GIT_CONFIG_PARAMETERS", "'core.commitGraph=true'")

    def ask(key: str) -> str:
        return subprocess.run(["git", "config", "--get", key], cwd=repo.path, env=commit_records.env(),
                              capture_output=True, text=True).stdout.strip()
    assert (ask("core.commitGraph"), ask("x.mine")) == ("false", "kept")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "many")
    with pytest.raises(subprocess.SubprocessError):
        commit_records.ids(repo.path, "--all")


def forge_graph(repo: Repo, sha: str) -> None:
    """A commit-graph file that says commit `sha` has no parent."""
    repo.git("commit-graph", "write", "--reachable")
    path = repo.path / ".git" / "objects" / "info" / "commit-graph"
    raw = bytearray(path.read_bytes())
    at = {bytes(raw[i:i + 4]): struct.unpack(">Q", raw[i + 4:i + 12])[0] for i in range(8, 8 + 12 * raw[6], 12)}
    ids = [bytes(raw[i:i + 20]) for i in range(at[b"OIDL"], at[b"CDAT"], 20)]
    entry = at[b"CDAT"] + 36 * ids.index(bytes.fromhex(sha))
    raw[entry + 20:entry + 24] = struct.pack(">I", 0x70000000)
    path.chmod(0o644)
    path.write_bytes(raw)


def test_a_commit_graph_file_is_not_consulted(repo, walk):
    repo.commit(f"{TID}: rows\n", {LEDGER: rows("V-1", "V-2"), "src/a.py": "1\n"})
    first = head(repo)
    repo.commit("T-2: rewrite\n", {LEDGER: rows("V-1")}, who="Eve <eve@x>")
    last = repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    forge_graph(repo, last)
    plain = subprocess.run(["git", "rev-list", "HEAD"], cwd=repo.path, capture_output=True, text=True,
                           env={**os.environ, "GIT_CONFIG_COUNT": "0"}).stdout.split()
    assert plain == [last]                          # the file does mislead a git that reads it
    assert "mallory@x" in vl.producers_checked(repo.path, TID)[0]
    assert vl.load_ledger(repo.path).faults and vl.history_fault(repo.path, vl.VERDICTS)
    assert vl._git_out(repo.path, "merge-base", "--is-ancestor", first, last)[0] == 0


# ── append-only holds along every parent (N4) ────────────────────────────────


def test_a_merge_that_keeps_the_older_ledger_is_a_fault(repo):
    repo.commit("T-2: rows\n", {LEDGER: rows("V-1")})
    newer = side(repo, "T-2: more\n", {LEDGER: rows("V-1", "V-2")})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    sha = merge(repo, newer, "T-3: merge")
    repo.commit("T-2: after\n", {LEDGER: rows("V-1", "V-3")})
    assert any(sha[:9] in f for f in vl.load_ledger(repo.path).faults)
    assert sha[:9] in vl.history_fault(repo.path, vl.VERDICTS)


def test_a_rewrite_on_a_merged_branch_is_a_fault(repo):
    repo.commit("T-2: rows\n", {LEDGER: rows("V-1", "V-2")})
    bad = side(repo, "T-2: rewrite\n", {LEDGER: rows("V-1")})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    merge(repo, bad, "T-3: merge")
    assert any(bad[:9] in f for f in vl.load_ledger(repo.path).faults)


@pytest.mark.parametrize("order", [("V-1", "V-2", "V-3"), ("V-1", "V-3", "V-2")])
def test_a_merge_that_keeps_both_sides_is_none(repo, order):
    repo.commit("T-2: rows\n", {LEDGER: rows("V-1")})
    theirs = side(repo, "T-2: theirs\n", {LEDGER: rows("V-1", "V-3")})
    ours = repo.commit("T-2: ours\n", {LEDGER: rows("V-1", "V-2")}, who="Ours <ours@x>")
    merge(repo, theirs, "T-3: merge", {LEDGER: rows(*order)})
    led = vl.load_ledger(repo.path)
    assert not led.faults and not vl.history_fault(repo.path, vl.VERDICTS)
    assert [r["id"] for r, _ in led.committed] == list(order)
    came = {r["id"]: i["sha"] for r, i in led.committed}
    assert (came["V-2"], came["V-3"]) == (ours, theirs)


def test_a_merge_that_reorders_rows_is_a_fault(repo):
    repo.commit("T-2: rows\n", {LEDGER: rows("V-1", "V-2")})
    theirs = side(repo, "T-2: theirs\n", {LEDGER: rows("V-1", "V-2", "V-3")})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    merge(repo, theirs, "T-3: merge", {LEDGER: rows("V-2", "V-1", "V-3")})
    assert vl.load_ledger(repo.path).faults


def test_a_row_a_merge_itself_adds_is_the_merges(repo):
    repo.commit("T-2: rows\n", {LEDGER: rows("V-1")})
    theirs = side(repo, "T-2: theirs\n", {LEDGER: rows("V-1", "V-2")})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    sha = merge(repo, theirs, "T-3: merge", {LEDGER: rows("V-1", "V-2", "V-3")})
    assert {r["id"]: i["sha"] for r, i in vl.load_ledger(repo.path).committed}["V-3"] == sha


def test_a_ledger_below_the_top_of_its_repository_is_read(repo):
    sha = repo.commit("T-2: rows\n", {f"proj/{LEDGER}": rows("V-1")})
    led = vl.load_ledger(repo.path / "proj")
    assert not led.faults and [i["sha"] for _, i in led.committed] == [sha]


def test_a_version_that_cannot_be_read_is_a_fault(repo):
    repo.commit("T-2: rows\n", {LEDGER: rows("V-1")})
    blob = repo.git("rev-parse", f"HEAD:{LEDGER}").strip()
    repo.commit("T-2: rows\n", {LEDGER: rows("V-1", "V-2")})
    lose(repo, blob)
    assert vl.load_ledger(repo.path).faults and vl.history_fault(repo.path, vl.VERDICTS)


# ── what was reviewed against what ships (N5) ────────────────────────────────


@pytest.mark.parametrize("message", ["T-3: merge", f"{TID}: merge", "Merge branch 'side'"])
@pytest.mark.parametrize("files", [{}, {"src/a.py": "half\n"}], ids=["dropped", "resolved-otherwise"])
def test_a_merge_that_discards_reviewed_work_is_stale(repo, walk, message, files):
    repo.commit("T-1: a\n", {"src/a.py": "old\n"})
    rev = side(repo, f"{TID}: work\n", {"src/a.py": "new\n"})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    merge(repo, rev, message, files)
    assert "src/a.py" in stale(repo, rev)[1]


def test_a_merge_that_keeps_reviewed_work_is_not_stale(repo, walk):
    repo.commit("T-1: a\n", {"src/a.py": "old\n"})
    rev = side(repo, f"{TID}: work\n", {"src/a.py": "new\n"})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    merge(repo, rev, "T-3: merge", {"src/a.py": "new\n"})
    assert stale(repo, rev) is None


def test_other_work_on_a_reviewed_file_is_not_stale(repo, walk):
    """Operator rulings 2026-12-25 and 2026-12-26: while the reviewed lines are still there (T-5904)."""
    repo.commit("T-1: a\n", {"src/a.py": "a\nb\nc\n"})
    rev = repo.commit(f"{TID}: work\n", {"src/a.py": "new\na\nb\nc\n"})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    assert stale(repo, rev) is None
    repo.commit("T-3: same file\n", {"src/a.py": "new\na\nb\nC\n"})
    assert stale(repo, rev) is None
    repo.commit(f"{TID}: same file\n", {"src/a.py": "newest\n"})
    assert "src/a.py" in stale(repo, rev)[1]
    repo.commit("T-3: back\n", {"src/a.py": "new\na\nb\nc\n"})
    assert "work changed after" in stale(repo, rev)[1]          # where it went is not asked (T-5904 round 6)


def test_unmerged_work_of_the_task_is_not_what_was_reviewed(repo, walk):
    rev = repo.commit(f"{TID}: work\n", {"src/a.py": "new\n"})
    side(repo, f"{TID}: elsewhere\n", {"src/b.py": "side\n"})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    assert stale(repo, rev) is None


def test_what_an_owned_merge_left_out_counts_for_the_components(repo, walk):
    repo.commit("T-1: cards\n", {**CARDS, "src/a.py": "old\n"})
    other = side(repo, "T-3: work\n", {"src/a.py": "new\n"})
    repo.commit("T-3: other\n", {"src/b.py": "1\n"})
    assert vl._git_components(repo.path, TID) == []
    merge(repo, other, f"{TID}: merge")
    assert vl._git_components(repo.path, TID) == ["comp-a"]


# ── who is a producer (N7) ───────────────────────────────────────────────────


@pytest.mark.parametrize("subject", [f"T-1and{TID}: work", f"Merge branch 'wip-{TID}'", f"Merge x/{TID}-y",
                                     f"wip_{TID}"])
def test_whoever_names_or_owns_the_task_is_a_producer(repo, walk, subject):
    rev = head(repo)
    sha = repo.commit(f"{subject}\n", {"src/a.py": "1\n"})
    assert "mallory@x" in vl.producers_checked(repo.path, TID)[0]
    assert vl._producer_commits_between(repo.path, TID, rev, sha) == ([sha], "")


@pytest.mark.parametrize("subject", [f"{TID}1: work", f"Merge branch 'wip-{TID}1'", f"X{TID}: work"])
def test_a_longer_id_is_another_task(repo, walk, subject):
    repo.commit(f"{subject}\n", {"src/a.py": "1\n"})
    assert vl.producers_checked(repo.path, TID) == (set(), "")


# ── could not read is not absent (N8) ────────────────────────────────────────


@pytest.mark.parametrize("raw", [{"message": f"{TID}: x\n", "who": "Caf\udce9 <c@x>"},
                                 {"message": f"{TID}: x\n\nCo-Authored-By: Caf\udce9 <c@x>\n"}],
                         ids=["name", "trailer"])
def test_a_producer_whose_name_does_not_decode_refuses(repo, walk, raw):
    """Round 3b: a message that does not decode refuses only where a name is read from it."""
    repo.commit(files={"src/a.py": "1\n"}, **raw)
    found, err = vl.producers_checked(repo.path, TID)
    assert err and not found


def test_tick_ledger_digests_absent_unreadable_and_undecodable(repo):
    assert not human_ac_ticks.committed_ledger_digests(repo.path)
    repo.commit("T-2: row\n", {human_ac_ticks.LEDGER: '{"digest": "d"}\n'})
    assert human_ac_ticks.committed_ledger_digests(repo.path) == {"d": 1}
    with pytest.raises(subprocess.SubprocessError):
        human_ac_ticks.committed_ledger_digests(repo.path, "nowhere")
    lose(repo, repo.git("rev-parse", f"HEAD:{human_ac_ticks.LEDGER}").strip())
    with pytest.raises(subprocess.SubprocessError):
        human_ac_ticks.committed_ledger_digests(repo.path)
    (repo.path / human_ac_ticks.LEDGER).write_bytes(b'{"digest": "\xe9"}\n')
    repo.commit("T-2: row\n", {})
    with pytest.raises(subprocess.SubprocessError, match="not UTF-8"):
        human_ac_ticks.committed_ledger_digests(repo.path)


# ── date ranges (N9) ─────────────────────────────────────────────────────────


def test_a_backdated_commit_after_one_in_range_is_in_range(repo):
    path = f".tasks/active/{TID}-x.md"
    repo.commit("T-1: file\n", {path: _task(" ")}, ident="Base <base@x> 1700000000 +0000")
    sha = repo.commit(f"{TID}: tick\n", {path: _task("x")}, ident="Mallory <mallory@x> 1000 +0000")
    found, _ = human_ac_ticks.scan_commits(repo.path, since="2023-01-01")
    assert [f["commit"] for f in found] == [sha]
    assert human_ac_ticks.scan_commits(repo.path, since="2024-01-01")[0] == []


@pytest.mark.parametrize("since", ["yesterday", "garbage", "2023-13-01", "01-01-2023", "2023-01-01 noon", "20230101"])
def test_a_date_that_cannot_be_read_refuses(repo, since):
    with pytest.raises(subprocess.SubprocessError, match="not a date"):
        human_ac_ticks.scan_commits(repo.path, since=since)
    assert human_ac_ticks.audit(repo.path, since)[0] == 3


@pytest.mark.parametrize("since", ["2023-01-01", "2023-01-01T00:00:00Z", "2023-01-01 00:00:00+02:00"])
def test_the_usual_dates_are_read(repo, since):
    assert human_ac_ticks.audit(repo.path, since)[0] == 0
