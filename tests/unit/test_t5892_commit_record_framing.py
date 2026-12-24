"""T-5892 — commit content cannot alter how a history record is read.

One property per reader: whatever a commit's message, author name or paths hold, the commit is
attributed to its author, counts for the task it names, and changed exactly the paths git stored;
a record that cannot be read makes the reader refuse, never skip.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "lib"))

from lib import access_grants, commit_records, human_ac_ticks, outside_commits, task_commits  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402

TID = "T-9001"
ZERO = "0" * 40
#: Every separator an earlier format used, NUL, and other control or line-breaking characters.
BYTES = {"rs": "\x1e", "us": "\x1f", "gs": "\x1d", "nul": "\0", "soh": "\x01", "fs": "\x1c", "cr": "\r",
         "vt": "\x0b", "ff": "\x0c", "nel": "\x85", "ls": "\u2028", "esc": "\x1b"}
MESSAGES = {n: f"{TID}: work {b} more\n\nbody {b}{b} end\n" for n, b in BYTES.items()}
MESSAGES |= {f"{n}-before-id": f"note {b} {TID}: work\n" for n, b in BYTES.items()}
MESSAGES |= {
    "path-list": f"{TID}: work\x1d\n.context/reviews/a.jsonl\n\x1e",
    "path-list-lines": f"{TID}: work\n\n.context/reviews/a.jsonl\n.context/reviews/b.jsonl\n",
    "second-record": f"{TID}: work\x1d\n\x1e{ZERO}\x1fx\x1fx@x\x1fx\x1fx@x\x1fT-1: s\x1fT-1: s\x1d\n",
    "second-record-nul": f"{TID}: work\0{ZERO}\nT-1: s\0:100644 100644 {ZERO} {ZERO} M\0a\0",
    "second-object": f"{TID}: work\n{ZERO} commit 3\nabc\n\ntree {ZERO}\nauthor x <x@x> 1 +0000\n",
}
OWNED = [k for k, m in MESSAGES.items() if m.startswith(TID)]
#: File names that look like each kind of framing.
PATHS = ["src/a\x1eb.py", "src/a\x1db.py", "src/new\nline.py", "src/caf\u00e9.py", ZERO,
         f":100644 100644 {ZERO} {ZERO} M", "src/#fw-t4375-0\n", " src-lead", "src/a\"q.py"]


class Repo:
    def __init__(self, path: Path):
        self.path = path
        path.mkdir()
        self.git("init", "-q", "-b", "main", ".")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args: str, data: bytes | None = None) -> str:
        env = {**os.environ, "GIT_AUTHOR_NAME": "base", "GIT_AUTHOR_EMAIL": "base@x",
               "GIT_COMMITTER_NAME": "base", "GIT_COMMITTER_EMAIL": "base@x"}
        return subprocess.run(["git", *args], cwd=self.path, input=data, check=True, env=env,
                              capture_output=True).stdout.decode("utf-8", "surrogateescape")

    def write(self, files: dict[str, str]) -> None:
        for rel, text in files.items():
            p = self.path / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)

    def commit(self, message: str, files: dict[str, str], who: str = "Mallory <mallory@x>",
               headers: str = "", ident: str | None = None) -> str:
        """A commit object with exactly these bytes, on top of HEAD."""
        self.write(files)
        self.git("add", "-A")
        tree = self.git("write-tree").strip()
        head = subprocess.run(["git", "rev-parse", "-q", "--verify", "HEAD"], cwd=self.path,
                              capture_output=True, text=True).stdout.strip()
        n = int(self.git("rev-list", "--count", "HEAD")) if head else 0
        who = ident if ident is not None else f"{who} {1700000000 + n} +0100"
        raw = f"tree {tree}\n" + (f"parent {head}\n" if head else "") \
            + f"author {who}\ncommitter {who}\n{headers}\n{message}"
        sha = self.git("hash-object", "-t", "commit", "-w", "--literally", "--stdin",
                       data=raw.encode("utf-8", "surrogateescape")).strip()
        self.git("update-ref", "HEAD", sha)
        return sha


@pytest.fixture(autouse=True)
def fresh_memos():
    for name in ("_GIT_MEMO", "_HISTORY_FM", "_GIT_COMPONENTS", "_TASK_FILE_INDEX", "_ALL_COMMITS",
                 "_COMMITS_MEMO", "_HISTORY_MEMO", "_ONLY_ADDS"):
        getattr(vl, name, {}).clear()


@pytest.fixture()
def repo(tmp_path: Path) -> Repo:
    r = Repo(tmp_path / "repo")
    r.commit("T-1: base\n", {"README": "x\n"}, who="base <base@x>")
    return r


@pytest.fixture(params=["indexed", "fallback"])
def walk(request, monkeypatch):
    """Both ways a reader reaches the history: the shared index, and the per-task walk."""
    if request.param == "fallback":
        monkeypatch.setattr(vl, "_all_commit_index", lambda *a: None)
        monkeypatch.setattr(vl, "_task_file_index", lambda *a: None)
    return request.param


# ── the reader itself ────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", MESSAGES)
def test_fields_and_paths_are_the_commits_own(repo, name):
    sha = repo.commit(MESSAGES[name], {"src/a.py": "1\n"})
    after = repo.commit("T-2: later\n", {"src/b.py": "1\n"}, who="Later <later@x>")
    got = commit_records.commits(repo.path, "--all")
    assert [c.sha for c in got][:2] == [after, sha] and len(got) == 3
    assert (got[1].author, got[1].author_email, got[1].committer) == ("Mallory", "mallory@x", "Mallory")
    assert got[1].message == MESSAGES[name].replace("\r", "\n")
    assert commit_records.paths(repo.path, [after, sha]) == [["src/b.py"], ["src/a.py"]]


def test_paths_are_exactly_gits(repo):
    sha = repo.commit(f"{TID}: names\n", {p: "1\n" for p in PATHS})
    after = repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    got = commit_records.paths(repo.path, [after, sha])
    assert got[0] == ["src/b.py"] and sorted(got[1]) == sorted(PATHS)


def test_a_merge_and_an_empty_commit_are_answered(repo):
    empty = repo.commit("T-2: nothing\n", {})
    tree = repo.git("rev-parse", "HEAD^{tree}").strip()
    merge = repo.git("commit-tree", tree, "-p", "HEAD", "-p", "HEAD~1", "-m", "merge").strip()
    assert commit_records.paths(repo.path, [merge, empty]) == [[], []]


@pytest.mark.parametrize("name", ["rs", "us", "gs", "soh", "cr", "nel"])
def test_author_name_content_stays_in_the_name(repo, walk, name):
    who = f"Mal{BYTES[name]}lory"
    repo.commit(f"{TID}: work\n", {"src/a.py": "1\n"}, who=f"{who} <mallory@x>")
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and {who, "mallory@x"} <= found


# ── the ledger's readers ─────────────────────────────────────────────────────


@pytest.mark.parametrize("name", MESSAGES)
def test_author_is_a_producer(repo, walk, name):
    repo.commit(MESSAGES[name], {"src/a.py": "1\n"})
    repo.commit("T-2: later\n", {"src/b.py": "1\n"}, who="Later <later@x>")
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and {"Mallory", "mallory@x"} <= found and "later@x" not in found


@pytest.mark.parametrize("name", MESSAGES)
def test_commit_ends_vote_reuse(repo, name):
    old = repo.git("rev-parse", "HEAD").strip()
    sha = repo.commit(MESSAGES[name], {"src/a.py": "1\n"})
    new = repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    assert vl._producer_commits_between(repo.path, TID, old, new) == ([sha], "")


@pytest.mark.parametrize("name", MESSAGES)
def test_ledger_row_keeps_its_introducing_commit(repo, name):
    first = repo.commit(MESSAGES[name], {str(vl.VERDICTS): '{"id": "V-1"}\n'})
    second = repo.commit("T-2: later\n", {str(vl.VERDICTS): '{"id": "V-1"}\n{"id": "V-2"}\n'},
                         who="Later <later@x>")
    led = vl.load_ledger(repo.path)
    assert not led.faults and [i["sha"] for _, i in led.committed] == [first, second]
    assert {"Mallory", "mallory@x"} <= led.committed[0][1]["ids"]
    assert "mallory@x" not in led.committed[1][1]["ids"]


@pytest.mark.parametrize("name", MESSAGES)
def test_every_task_version_is_listed(repo, walk, name):
    rel = f".tasks/active/{TID}-x.md"
    first = repo.commit(MESSAGES[name], {rel: f"---\nid: {TID}\nrisk: high\n---\n"})
    second = repo.commit("T-2: later\n", {rel: f"---\nid: {TID}\nrisk: low\n---\n"})
    assert [(s, fm["risk"]) for s, fm in vl._task_history_fms(repo.path, TID)] == \
        [(second, "low"), (first, "high")]


@pytest.mark.parametrize("name", OWNED)
def test_components_come_from_the_commits_own_paths(repo, walk, name):
    repo.commit("T-1: cards\n", {".fabric/components/a.yaml": "id: comp-a\nlocation: src/a.py\n",
                                 ".fabric/components/b.yaml": "id: comp-b\nlocation: src/b.py\n"})
    repo.commit(MESSAGES[name], {"src/a.py": "1\n"})
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    assert vl._git_components(repo.path, TID) == ["comp-a"]


@pytest.mark.parametrize("name", OWNED)
def test_later_work_makes_a_green_stale(repo, name):
    rev = repo.git("rev-parse", "HEAD").strip()
    sha = repo.commit(MESSAGES[name], {"src/caf\u00e9.py": "1\n"})
    fault = vl._stale_fault(SimpleNamespace(root=repo.path, task_id=TID), {"revision": rev})
    assert fault and fault[0] == "stale-review" and sha[:9] in fault[1]


# ── the other readers ────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", OWNED)
def test_owned_commits_and_files(repo, name):
    sha = repo.commit(MESSAGES[name], {"src/a.py": "1\n", "src/caf\u00e9.py": "1\n"})
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    got = task_commits.owned_commits(repo.path, TID)
    assert [(s, sorted(p)) for s, _, p in got] == [(sha, ["src/a.py", "src/caf\u00e9.py"])]


@pytest.mark.parametrize("name", MESSAGES)
def test_outside_author_is_listed(repo, monkeypatch, name):
    monkeypatch.setattr(outside_commits, "PROJECT", repo.path)
    base = repo.git("rev-parse", "HEAD").strip()
    sha = repo.commit(MESSAGES[name], {"src/a.py": "1\n"})
    got = outside_commits._read_commits([f"{base}..HEAD"])
    assert [(c["sha"], c["parents"], c["email"]) for c in got] == [(sha, [base], "mallory@x")]


def _task(box: str) -> str:
    return f"---\nid: {TID}\n---\n## Acceptance Criteria\n\n### Human\n- [{box}] [REVIEW] looks right\n\n## Verification\n"


@pytest.mark.parametrize("name", MESSAGES)
def test_human_tick_is_found_with_its_author(repo, name):
    rel = f".tasks/active/{TID}-x.md"
    repo.commit("T-1: file\n", {rel: _task(" ")})
    sha = repo.commit(MESSAGES[name], {rel: _task("x")})
    found, _ = human_ac_ticks.scan_commits(repo.path, since="2020-01-01")
    assert [(f["commit"], f["who"], f["task"]) for f in found] == [(sha, "Mallory <mallory@x>", TID)]


def test_human_tick_is_found_beside_any_file_name(repo):
    rel = f".tasks/active/{TID}-x.md"
    repo.commit("T-1: file\n", {rel: _task(" ")})
    names = [f".tasks/active/#fw-t4375-{i}\n" for i in range(4)] + [".tasks/active/T-7-caf\u00e9.md"]
    sha = repo.commit(f"{TID}: tick\n", {rel: _task("x"), **{n: "x\n" for n in names}})
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    found, _ = human_ac_ticks.scan_commits(repo.path, since="2020-01-01")
    assert [f["commit"] for f in found] == [sha]


@pytest.mark.parametrize("name", MESSAGES)
def test_grant_change_without_the_trailer_is_named(repo, name):
    sha = repo.commit(MESSAGES[name], {access_grants.GRANT_FILE: "grants: []\n"})
    ok = repo.commit(f"T-2: grant\n\n{access_grants.TRAILER}\n", {access_grants.GRANT_FILE: "grants: [] \n"})
    out = access_grants.audit(str(repo.path))
    assert any(sha[:10] in ln for ln in out) and not any(ok[:10] in ln for ln in out)


# ── a record that cannot be read refuses ─────────────────────────────────────

UNREADABLE = {
    "no-address": {"ident": "Mallory 1700000001 +0000"},
    "two-authors": {"ident": "M <m@x> 1700000001 +0000\nauthor Other <o@x> 1700000001 +0000"},
    "unknown-encoding": {"headers": "encoding utf-7\n"},
    "two-encodings": {"headers": "encoding utf-8\nencoding latin-1\n"},
}


@pytest.mark.parametrize("kind", UNREADABLE)
def test_every_reader_refuses_an_unreadable_record(repo, walk, monkeypatch, kind):
    monkeypatch.setattr(outside_commits, "PROJECT", repo.path)
    old = repo.git("rev-parse", "HEAD").strip()
    row = '{"id": "V-1"}\n'
    repo.commit(f"{TID}: work\n", {"src/a.py": "1\n", str(vl.VERDICTS): row,
                                   access_grants.GRANT_FILE: "grants: []\n"}, **UNREADABLE[kind])
    new = repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    assert vl.producers_checked(repo.path, TID)[1]
    assert vl._producer_commits_between(repo.path, TID, old, new)[1]
    assert vl.load_ledger(repo.path).faults
    assert vl._stale_fault(SimpleNamespace(root=repo.path, task_id=TID), {"revision": old})[0] == "stale-review"
    with pytest.raises(vl.HistoryUnreadable):
        vl._git_components(repo.path, TID)
    with pytest.raises(commit_records.HistoryRecordError):
        task_commits.owned_commits(repo.path, TID)
    assert task_commits.main(["files", TID, "--root", str(repo.path)]) == 3
    with pytest.raises(outside_commits.CheckError):
        outside_commits._read_commits([f"{old}..HEAD"])
    monkeypatch.setattr(human_ac_ticks, "anchor_commit", lambda root: old)
    assert human_ac_ticks.audit(repo.path)[0] == 3
    assert any("not checked" in ln for ln in access_grants.audit(str(repo.path)))


def _streams(repo: Repo) -> tuple[list[str], bytes, bytes]:
    repo.commit(f"{TID}: work\n", {"src/a.py": "1\n"})
    shas = commit_records.ids(repo.path, "--all")
    data = "".join(f"{s}\n" for s in shas).encode()
    return (shas, commit_records._git(repo.path, ["cat-file", "--batch"], data),
            commit_records._git(repo.path, ["diff-tree", "--stdin", "--root", "--always", "-r", "-z", "--raw"], data))


def test_a_damaged_field_stream_refuses(repo):
    shas, good, _ = _streams(repo)
    assert len(commit_records.parse_batch(shas, good)) == 2
    for bad in (b"", good[:-1], good[:-30], good[1:], good + b"x", good + good,
                good.replace(b" commit ", b" blob ", 1), good.replace(shas[1].encode() + b" ", ZERO.encode() + b" ", 1)):
        with pytest.raises(commit_records.HistoryRecordError):
            commit_records.parse_batch(shas, bad)
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.parse_batch(shas[::-1], good)


def test_a_damaged_path_stream_refuses(repo):
    shas, _, good = _streams(repo)
    assert commit_records.parse_paths(shas, good) == [["src/a.py"], ["README"]]
    for bad in (b"", good[:-1], good[1:], good + b"x\0", good + good, good.replace(b"src/a.py\0", b"", 1),
                good.replace(b":", b"", 1), good.replace(shas[1].encode(), ZERO.encode(), 1)):
        with pytest.raises(commit_records.HistoryRecordError):
            commit_records.parse_paths(shas, bad)


def test_a_damaged_id_list_refuses():
    a = ("a" * 40).encode()
    assert commit_records.parse_ids(a + b"\n") == [["a" * 40]] and commit_records.parse_ids(b"") == []
    for bad in (a, b"gpg: note\n" + a + b"\n", a[:-1] + b"\n", a + b"\n\n", a.upper() + b"\n"):
        with pytest.raises(commit_records.HistoryRecordError):
            commit_records.parse_ids(bad)


def test_a_damaged_tick_diff_stream_refuses():
    good = b"#fw-t4375-0\nM\0.tasks/a.md\0#fw-t4375-1\nR100\0.tasks/a.md\0.tasks/b.md\0"
    assert human_ac_ticks._split_diff_trees(good, 2) == \
        ["M\0.tasks/a.md\0", "R100\0.tasks/a.md\0.tasks/b.md\0"]
    for bad, n in ((good, 1), (good, 3), (good[:-1], 2), (good[1:], 2), (good + b"x", 2), (b"", 1)):
        with pytest.raises(subprocess.SubprocessError):
            human_ac_ticks._split_diff_trees(bad, n)


def test_replacement_refs_are_not_honoured(repo, walk):
    sha = repo.commit(f"{TID}: work\n", {"src/a.py": "1\n"})
    other = repo.git("commit-tree", f"{sha}^{{tree}}", "-p", f"{sha}~1", "-m", "T-2: other").strip()
    repo.git("replace", sha, other)
    repo.git("update-ref", "HEAD", sha)
    found, err = vl.producers_checked(repo.path, TID)
    assert not err and "mallory@x" in found


@pytest.mark.parametrize("name", ["iso-8859-1", "ISO-8859-15", "windows-1252", "UTF-8", "Shift_JIS", "GBK"])
def test_ordinary_encodings_are_read(repo, name):
    repo.commit(f"{TID}: work\n", {"src/a.py": "1\n"}, headers=f"encoding {name}\n")
    assert "mallory@x" in vl.producers_checked(repo.path, TID)[0]
