"""T-5892 round 6 — a git call that fails is no answer. Each test makes one named call fail and asserts that no
tick is written or withdrawn; beside it, the exit status that does mean "no" still counts as one."""
from __future__ import annotations

import subprocess

import pytest

from test_t5892_commit_record_framing import TID, Repo, fresh_memos, repo  # noqa: F401
from test_t5892_round3_history import head
from test_t5892_round4_completeness import with_criterion
from test_t5892_round5_repository import F, REL, counted, identity, project, state  # noqa: F401

from lib import commit_records
from lib import verdict_ledger as vl

ABSENT = "f" * 40


def fresh() -> None:
    """Forget every answer, so the next question reaches git."""
    for memo in (vl._GIT_MEMO, vl._COMMITS_MEMO, vl._HISTORY_FM, vl._HISTORY_MEMO, vl._ALL_COMMITS,
                 vl._GIT_COMPONENTS, vl._TASK_FILE_INDEX, vl._PATHS_OF):
        memo.clear()


def git_fails(monkeypatch, *words: str, rc: int = 128, said: bytes = b"fatal: broken\n", asked: str = "") -> list:
    """From now on `git <words> …` exits `rc`; with `asked`, only when that is in its arguments or its input.
    Returns the calls that failed."""
    fresh()
    real, hit = subprocess.run, []

    def run(cmd, *a, **kw):
        argv = [str(c) for c in cmd] if isinstance(cmd, (list, tuple)) else [str(cmd)]
        given = kw.get("input") or b""
        given = given if isinstance(given, str) else given.decode("utf-8", "replace")
        if argv[0] == "git" and argv[1:1 + len(words)] == list(words) and asked in " ".join(argv) + given:
            hit.append(argv)
            return subprocess.CompletedProcess(argv, rc, b"", said)
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    return hit


def no_lookup(monkeypatch, rev):
    hit = git_fails(monkeypatch, "cat-file", "-e", asked=rev)
    git_fails(monkeypatch, "cat-file", "--batch-check", asked=rev)
    return hit


def no_comparison(monkeypatch, rev):
    return git_fails(monkeypatch, "merge-base", "--is-ancestor")


def no_whole_comparison(monkeypatch, rev):
    """Exit 1, which alone means "not an ancestor", with an error beside it."""
    return git_fails(monkeypatch, "merge-base", "--is-ancestor", rc=1, said=b"error: Could not read\n")


FAILURES = [no_lookup, no_comparison, no_whole_comparison]


def box(repo, monkeypatch, which: str) -> None:  # noqa: F811
    if which == "open":
        repo.commit("T-2: open\n", {REL: with_criterion(), str(vl.APPLIED): ""})
        monkeypatch.setattr(vl, "history_fault", lambda *a: "")     # the applied log was emptied for this case


def untouched(repo, before, res) -> bool:  # noqa: F811
    return bool(isinstance(res["unreadable"], vl.Unreadable) and state(repo) == before
                and not any(res[k] for k in ("ticked", "withdrawn", "recited", "not_applied")))


@pytest.mark.parametrize("which", ["ticked", "open"])
@pytest.mark.parametrize("fails", FAILURES)
def test_a_failed_call_writes_nothing(counted, monkeypatch, fails, which):  # noqa: F811
    repo, rev = counted  # noqa: F811
    box(repo, monkeypatch, which)
    before, hit = state(repo), fails(monkeypatch, rev)
    assert untouched(repo, before, vl.apply(TID, repo.path)) and hit


@pytest.mark.parametrize("which", ["ticked", "open"])
@pytest.mark.parametrize("fails", FAILURES)
def test_nor_when_it_fails_only_at_the_second_look(counted, monkeypatch, fails, which):  # noqa: F811
    repo, rev = counted  # noqa: F811
    box(repo, monkeypatch, which)
    before, real, hit = state(repo), vl._unreadable_history, []

    def first(ctx):
        why = real(ctx)
        assert not why
        hit.append(fails(monkeypatch, rev))
        return why
    monkeypatch.setattr(vl, "_unreadable_history", first)
    res = vl.apply(TID, repo.path)
    assert untouched(repo, before, res) and hit[0]


@pytest.mark.parametrize("fails", FAILURES)
def test_the_same_criterion_is_decided_once_git_answers(counted, monkeypatch, fails):  # noqa: F811
    repo, rev = counted  # noqa: F811
    with monkeypatch.context() as m:
        fails(m, rev)
        assert vl.apply(TID, repo.path)["unreadable"]
    fresh()
    res = vl.apply(TID, repo.path)
    assert "unreadable" not in res and not res["withdrawn"]


def test_an_established_no_is_still_an_invalid_row(counted, monkeypatch):  # noqa: F811
    repo, rev = counted  # noqa: F811
    ctx = vl._task_ctx(repo.path, TID)
    row, intro = next(iter(ctx.ledger.entries()))
    aside = repo.git("commit-tree", f"{rev}^{{tree}}", "-m", "T-2: aside").strip()
    repo.git("branch", "aside", aside)
    tree = repo.git("rev-parse", f"{rev}^{{tree}}").strip()
    for other, said in ((ABSENT, "is not a commit"), (tree, "is not a commit"), (aside, "is not an ancestor")):
        monkeypatch.setattr(vl, "dispatch_record", lambda *a, r=other: ({"revision": r}, ""))
        cls, why = vl._worker_fault(ctx, {**row, "revision": other}, intro)
        assert cls == "revision" and said in why and not isinstance(why, vl.Unreadable)


# ── the range a vote is reused over ──────────────────────────────────────────


@pytest.mark.parametrize("words, asked", [
    (("cat-file",), "{old}"), (("merge-base", "--is-ancestor"), ""), (("rev-list",), "{old}..{new}"),
    (("cat-file", "--batch"), "{new}"), (("diff-tree",), "{new}")])
def test_a_range_that_cannot_be_read_says_so(repo, monkeypatch, words, asked):  # noqa: F811
    old, new = head(repo), repo.commit(f"{TID}: work\n", {F: "1\n"})
    assert vl._producer_commits_between(repo.path, TID, old, new) == ([new], "")
    hit = git_fails(monkeypatch, *words, asked=asked.format(old=old, new=new))
    got, why = vl._producer_commits_between(repo.path, TID, old, new)
    assert hit and got == [] and isinstance(why, vl.Unreadable)


def test_no_such_range_is_an_answer(repo):  # noqa: F811
    old, new = head(repo), repo.commit(f"{TID}: work\n", {F: "1\n"})
    for a, b in ((ABSENT, new), (old, ABSENT), (ABSENT, ABSENT), (new, old), ("", new)):
        got, why = vl._producer_commits_between(repo.path, TID, a, b)
        assert got == [] and why and not isinstance(why, vl.Unreadable)


def test_in_a_shallow_history_no_such_range_is_no_answer(repo):  # noqa: F811
    old, new = head(repo), repo.commit(f"{TID}: work\n", {F: "1\n"})
    (repo.path / ".git/shallow").write_text(f"{new}\n")
    fresh()
    for a in (old, ABSENT):
        assert isinstance(vl._producer_commits_between(repo.path, TID, a, new)[1], vl.Unreadable)


def test_what_an_id_names(repo):  # noqa: F811
    sha = head(repo)
    repo.git("tag", "-a", "v1", "-m", "v1")
    tag, tree = repo.git("rev-parse", "v1").strip(), repo.git("rev-parse", "HEAD^{tree}").strip()
    assert commit_records.is_commit(repo.path, sha) and commit_records.is_commit(repo.path, tag)
    assert not any(commit_records.is_commit(repo.path, r) for r in ("", ABSENT, tree, "a\nb", "no-such-name"))
    loose = repo.path / ".git/objects" / sha[:2] / sha[2:]
    loose.chmod(0o644)
    loose.write_bytes(b"junk")
    with pytest.raises(subprocess.SubprocessError):
        commit_records.is_commit(repo.path, sha)


# ── HEAD's log (W3) ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("rc, said, whole", [
    (1, b"", True), (0, b"", False), (1, b"error: broken\n", False), (128, b"fatal: broken\n", False),
    (129, b"", False)])
def test_only_the_status_for_no_log_means_there_is_none(tmp_path, monkeypatch, rc, said, whole):
    new = Repo(tmp_path / "new")
    root = project(new.path, with_criterion())
    before = (root / REL).read_text()
    hit = git_fails(monkeypatch, "reflog", "exists", rc=rc, said=said)
    if whole:
        commit_records.require_complete_history(root)
    else:
        with pytest.raises(subprocess.SubprocessError):
            commit_records.require_complete_history(root)
    res = vl.apply(TID, root)
    assert hit and bool(res.get("unreadable")) == (not whole)
    assert not res["ticked"] and not res["withdrawn"] and (root / REL).read_text() == before
