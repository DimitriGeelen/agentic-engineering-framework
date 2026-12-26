"""T-5904 round 5 — work whose place is unknown, and answers of git that are not whole: G4, G6, G7, G9 (task file)."""
from __future__ import annotations

import os
import subprocess

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import H, KIT, LONG, Z, answering
from test_t5904_staleness import (BASE, F, FAR, G, MINE, THEIRS, WORK, commit, git, no_kept_merges,  # noqa: F401
                                  reviewed, stale, why)

from lib import commit_records
from lib import verdict_ledger as vl


# ── G4: files gone by the review ─────────────────────────────────────────────


@pytest.mark.parametrize("files", [{G: LONG + WORK}, {"src/new.py": LONG + WORK}, {}, {G: LONG + WORK, H: BASE}],
                         ids=["into a file that was there", "into an unlike new one", "nowhere", "the rest moved on"])
def test_work_that_cannot_be_placed_is_stale_after_any_change(repo, files):
    commit(repo, "T-1: b", {G: LONG})
    reviewed(repo)
    rev = commit(repo, "T-3: move", {F: None, **files})
    assert stale(repo, rev) is None
    commit(repo, "T-3: a record", {".context/working/x": "1\n"})
    assert stale(repo, rev) is None
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert f"{F} did not keep all that {TID}" in why(repo, rev)


def test_no_answer_about_moves_before_the_review_places_anything(repo, monkeypatch):
    """Found or not, the file is not in its place (round 6)."""
    reviewed(repo)
    rev = commit(repo, "T-3: move", {F: None, G: WORK})
    commit(repo, "T-3: far", {G: FAR})
    assert f"{F} did not keep" in why(repo, rev)
    vl._REVIEWED.clear(), vl._MOVES.clear()
    answering(monkeypatch, lambda out: b"", "--diff-filter=RC")
    assert f"{F} did not keep" in why(repo, rev)


def test_what_the_task_took_away_itself_is_placed(repo):
    commit(repo, "T-1: a", {F: BASE, G: LONG})
    commit(repo, f"{TID}: work", {F: WORK}, who=MINE)
    rev = commit(repo, f"{TID}: merge the files", {F: None, G: LONG + WORK}, who=MINE)
    commit(repo, "T-3: elsewhere", {Z: "1\n"})
    assert stale(repo, rev) is None


# ── G6: how git reads a path ─────────────────────────────────────────────────


@pytest.mark.parametrize("value", ["1", "0"])
@pytest.mark.parametrize("name", ["LITERAL", "GLOB", "NOGLOB", "ICASE"])
def test_no_inherited_way_to_read_paths_changes_the_answer(repo, monkeypatch, name, value):
    monkeypatch.setenv(f"GIT_{name}_PATHSPECS", value)
    assert f"GIT_{name}_PATHSPECS" not in commit_records.env()
    reviewed(repo)
    commit(repo, f"{TID}: swept in", {Z: "1\n"}, who=MINE)
    commit(repo, f"{TID}: and out", {Z: None}, who=MINE)
    rev = commit(repo, "T-3: copy, and go on", {F: FAR, "src/[b].py": WORK})
    commit(repo, "T-3: far", {"src/[b].py": FAR})
    assert stale(repo, rev) is None
    commit(repo, "T-3: drop", {"src/[b].py": THEIRS})
    assert "src/[b].py no longer has" in why(repo, rev)


# ── G7: answers that are not whole ───────────────────────────────────────────


ROW = b"100644 blob " + b"a" * 40 + b"\tsrc/a.py\0"


@pytest.mark.parametrize("out", [
    ROW[:-1], ROW + ROW[:-1], ROW + ROW[:20], ROW + b"\0", b"\0", ROW + ROW, ROW.replace(b"\t", b" "),
    ROW.replace(b"blob ", b""), ROW.replace(b"100644", b"1006x4"), ROW.replace(b"a" * 40, b"a" * 39),
    ROW.replace(b"src/a.py", b""), b"\xff" + ROW])
def test_a_listing_that_is_not_whole_rows_is_refused(out):
    with pytest.raises(vl.HistoryUnreadable):
        vl._tree_rows(out)


def test_a_whole_listing_is_read(repo):
    odd = "src/new\nline\t\udce9.py"
    commit(repo, "T-1: a", {F: BASE, odd: BASE})
    entry = ("100644", git(repo, "rev-parse", f"HEAD:{F}"))
    got = vl._listing(repo.path, "HEAD")
    assert got.pop("README") and got == {F: entry, odd: entry} and vl._tree_rows(b"") == {}
    assert vl._entries(repo.path, "HEAD", [F, odd, "src", "no"]) == {F: entry, odd: entry}


def unreadable(repo, rev) -> bool:
    got = stale(repo, rev)
    return bool(got) and got[0] == "stale-review" and isinstance(got[1], vl.Unreadable)


def without(name: str):
    return lambda out: b"".join(r + b"\0" for r in out.split(b"\0")[:-1] if not r.endswith(b"\t" + name.encode()))


@pytest.mark.parametrize("which", ["there", "now"])
@pytest.mark.parametrize("how", ["a row missing", "cut short", "empty", "not text"])
def test_a_listing_with_something_missing_is_unreadable(repo, monkeypatch, which, how):
    rev = reviewed(repo)
    head = commit(repo, "T-3: far", {F: FAR, G: LONG})
    assert stale(repo, rev) is None
    change = {"a row missing": without(F), "cut short": lambda out: out[:-4], "empty": lambda out: b"",
              "not text": lambda out: b"\xff\xfe" + out}[how]
    vl._REVIEWED.clear()
    answering(monkeypatch, change, "ls-tree", "-r", rev if which == "there" else head)
    assert unreadable(repo, rev)


@pytest.mark.parametrize("change", [without(F), lambda out: b"", lambda out: out[:-1], lambda out: out + ROW],
                         ids=["a row missing", "empty", "cut short", "one too many"])
def test_entries_with_something_wrong_never_let_the_green_stand(repo, monkeypatch, change):
    rev = reviewed(repo)
    commit(repo, "T-3: drop", {F: THEIRS})
    vl._REVIEWED.clear()
    answering(monkeypatch, change, "--literal-pathspecs", "ls-tree")
    got = stale(repo, rev)
    assert got and got[0] == "stale-review"


@pytest.mark.parametrize("out", [b"", b"\xff\n", b"a\nb\n", b"a" * 40, b"a" * 40 + b"\n" + b"b" * 40 + b"\n"])
def test_an_id_that_cannot_be_read_is_unreadable(repo, monkeypatch, out):
    rev = reviewed(repo)
    commit(repo, "T-3: far", {F: FAR})
    answering(monkeypatch, lambda _: out, "rev-parse", "HEAD^{commit}")
    assert unreadable(repo, rev)


@pytest.mark.parametrize("change", [lambda out: out[:-1], lambda out: b"", lambda out: out.split(b"\n", 1)[1],
                                    lambda out: out.replace(b" blob ", b" ")])
def test_sizes_that_are_not_whole_are_refused(repo, monkeypatch, change):
    commit(repo, "T-1: a", {F: BASE, G: LONG})
    ids = {git(repo, "rev-parse", f"HEAD:{f}"): len(t) for f, t in ((F, BASE), (G, LONG))}
    files = [("100644", oid) for oid in ids]
    assert commit_records.sizes(repo.path, [*files, ("160000", "e" * 40)]) == {**ids, "e" * 40: 0}
    answering(monkeypatch, change, "--batch-check")
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records.sizes(repo.path, files)


# ── G9: whole commands ───────────────────────────────────────────────────────


def commands(monkeypatch) -> list[int]:
    """The size of every git command from here on, as the system counts it."""
    sizes, real = [], subprocess.run

    def run(cmd, *a, **kw):
        sizes.append(sum(len(os.fsencode(w)) + 9 for w in cmd))
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    return sizes


def test_commands_about_many_paths(repo, monkeypatch):
    deep = "/".join(["d" * 200] * 4)
    many = {f"{deep}/{i}.py": f"{i} a\n{i} b\n{i} c\n{i} d\n" for i in range(300)}
    commit(repo, "T-1: a", many)
    commit(repo, f"{TID}: work", {f: "work\n" + t for f, t in many.items()}, who=MINE)
    rev = commit(repo, "T-3: copy, and go on", {f"m/{f}": "work\n" + t for f, t in many.items()}
                 | {f: "work\n" + t + "#\n" for f, t in many.items()})
    commit(repo, "T-3: far", {f"m/{deep}/7.py": "work\n" + many[f"{deep}/7.py"] + "#\n"})
    sizes = commands(monkeypatch)
    assert stale(repo, rev) is None
    assert sum(sizes) > 500_000 and max(sizes) < 230_000


def test_commands_about_many_commits_and_parents(repo, monkeypatch):
    base = commit(repo, "T-1: a", {F: BASE})
    tree = git(repo, "rev-parse", "HEAD^{tree}")
    new = "".join(f"commit refs/heads/s{i}\ncommitter O <o@x> {1700000000 + i} +0000\ndata 5\nT-3: \nfrom {base}\n\n"
                  for i in range(2500))
    subprocess.run(["git", "fast-import", "--quiet"], cwd=repo.path, input=new.encode(), check=True)
    tips = git(repo, "for-each-ref", "--format=%(objectname)", "refs/heads/s*").split()
    assert len(set(tips)) == 2500 and tree
    sizes = commands(monkeypatch)
    assert commit_records.common_ancestor(repo.path, tips) == base
    assert commit_records.common_ancestor(repo.path, tips, most=700) == base
    assert max(sizes) < 60_000


def test_groups_without_a_common_ancestor_have_none(repo):
    a = commit(repo, "T-1: a", {F: BASE})
    git(repo, "checkout", "-q", "--orphan", "other")
    b = commit(repo, "T-1: b", {G: BASE})
    assert commit_records.common_ancestor(repo.path, [a, a, b], most=2) is None
    assert commit_records.common_ancestor(repo.path, []) is None


@pytest.mark.parametrize("args", [["x" * 140_000], ["y" * 1000] * 600])
def test_a_command_that_is_too_long_is_not_run(repo, monkeypatch, args):
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("run"))
    monkeypatch.setattr(commit_records, "_run", lambda *a, **kw: pytest.fail("run"))
    with pytest.raises(commit_records.HistoryRecordError):
        commit_records._git(repo.path, ["log", *args])
    with pytest.raises(vl.HistoryUnreadable):
        vl._git_raw(repo.path, "log", *args)


def test_exclusions_that_are_too_long_are_unreadable(repo):
    """The list of what is left out is on the command line about moves too."""
    many = " ".join(f"{KIT}{'x' * 200}{i}/" for i in range(3000))
    commit(repo, "T-0: declare", {".framework.yaml": f"RELEASE_ARTIFACT_PATHS: {many}\n"})
    commit(repo, "T-1: a", {F: BASE})
    rev = commit(repo, f"{TID}: move", {F: None, G: WORK}, who=MINE)
    commit(repo, "T-3: far", {Z: "1\n"})
    assert unreadable(repo, rev)
