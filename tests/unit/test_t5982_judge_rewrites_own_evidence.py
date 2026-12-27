"""T-5982 — a judge that rewrites its OWN evidence reports in the commit that records the first verdicts
citing them made a review record, not work. Any other rewrite of evidence is still work.

The case is ring20's commit 14734e388 on T-764: whole rows added to applied (1), recorded (3),
refusals-interim (3) and verdicts (3), and four reports named for that judge's dispatch, of which one was
emptied, two rewritten and one added. The judge became a producer, so its three rows failed the audit.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import verdict_ledger as vl  # noqa: E402
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401
from t3580_judge_cli_test import TASTE, TID, _git, _ident, _mk_task, _produce, repo  # noqa: E402,F401
from t3580_round2_test import _dispatch  # noqa: E402
from t3580_round3_test import _crit, _head  # noqa: E402

DID = "judge-t-9-r1-284cf7ee0756"
JUDGE = f"reviewer-{DID}"
LOGS = {str(p): n for p, n in ((vl.APPLIED, 1), (vl.RECORDED, 3), (vl.REFUSALS, 3), (vl.VERDICTS, 3))}


def _rep(ac, did=DID, task=TID):
    return f"{vl.REPORT_DIR}/{task}/AC{ac}-{did}.md"


def _put(root, rel, text):
    f = root / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)


def _commit(root, message, who, *paths):
    _git(root, "add", "-A", "--", *(paths or (".context/reviews",)))
    _git(root, "commit", "-q", "-m", message, env=who if isinstance(who, dict) else _ident(who))
    return _head(root)


def _verdict(root, ac, body, did=DID, cites=None):
    """What the judge does for one criterion: its report, and the row that cites it."""
    if body is not None:
        _put(root, _rep(ac, did), body)
    return vl.record(TID, ac, "green", reviewer=f"reviewer-{did}:claude", dispatch_id=did,
                     digest=vl.criterion_digest(_crit(root, ac)), evidence=[cites or _rep(ac, did)],
                     rung="rung-1-same-vendor-independent", root=root)


def _is_work(root, who=JUDGE):
    found, err = vl.producers_checked(root, TID)
    assert not err
    return bool(vl.is_producer(who, found))


@pytest.fixture
def drafts(repo):
    """The judge is dispatched, and drafts of three of its reports are in the history already, uncited."""
    _mk_task(repo, "".join(TASTE.replace("summary", f"summary {n}") for n in range(1, 5)))
    _put(repo, "notes.md", "notes v1\n")
    _produce(repo)
    _dispatch(repo, DID)
    for ac in (1, 2, 3):
        _put(repo, _rep(ac), f"draft {ac}\n")
    _commit(repo, "sweep: reviews", "Operator")
    assert not _is_work(repo)
    return repo


def _ring20(root, who=JUDGE, extra=()):
    """AC1 emptied and cited by no row; AC2 and AC3 rewritten, AC4 added, each cited by its row."""
    _put(root, _rep(1), "")
    _verdict(root, 2, "second\n")
    _verdict(root, 3, "third\n")
    _verdict(root, 4, "fourth\n")
    for ac in (1, 2, 3):
        vl._refuse_row(root, TID, "note", f"criterion {ac}")
    with (root / vl.APPLIED).open("a") as fh:
        fh.write(f'{{"kind":"note","task":"{TID}"}}\n')
    return _commit(root, f"{TID}: reviewer verdict", who, ".context/reviews", *extra)


# ── a review record ──────────────────────────────────────────────────────────

def test_ring20s_commit_is_a_review_record_and_its_rows_verify(drafts):
    sha = _ring20(drafts)
    stat = subprocess.run(["git", "show", "--format=", "--numstat", sha], cwd=drafts, capture_output=True,
                          text=True, check=True).stdout
    got = {p: (int(a), int(d)) for a, d, p in (ln.split("\t") for ln in stat.splitlines())}
    assert got == {**{p: (n, 0) for p, n in LOGS.items()},
                   _rep(1): (0, 1), _rep(2): (1, 1), _rep(3): (1, 1), _rep(4): (1, 0)}
    rows = [json.loads(ln) for ln in (drafts / vl.VERDICTS).read_text().splitlines()]
    assert [r["evidence"] for r in rows] == [[_rep(2)], [_rep(3)], [_rep(4)]]
    rt.finish(drafts, DID)
    code, lines = vl.audit(drafts)
    assert not [ln for ln in lines if ln.startswith("FAIL")], lines
    assert code == 0 and not _is_work(drafts)


@pytest.mark.parametrize("how", ["rewritten", "emptied", "deleted"])
def test_one_own_report_changed_beside_its_row(drafts, how):
    _verdict(drafts, 1, "" if how == "emptied" else "final\n")
    if how == "deleted":
        (drafts / _rep(1)).unlink()
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_work(drafts)


def _drop(root, ac, how, did=DID):
    (root / _rep(ac, did)).unlink() if how == "deleted" else _put(root, _rep(ac, did), "")


DROPS = pytest.mark.parametrize("how", ["emptied", "deleted"])


@DROPS
def test_an_own_report_that_no_row_ever_cites_may_be_dropped(drafts, how):
    """Operator ruling "1". Verdicts on other reports, before and after, do not matter."""
    _verdict(drafts, 3, None)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    _drop(drafts, 1, how)
    _verdict(drafts, 2, "final\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    _verdict(drafts, 4, "fourth\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_work(drafts)


def test_a_later_verdict_on_the_same_report_changes_nothing(drafts):
    _verdict(drafts, 1, "final\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    _verdict(drafts, 2, None, cites=_rep(1))
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_work(drafts)


# ── still work ───────────────────────────────────────────────────────────────

def test_another_workers_report_is_work(drafts):
    other = "judge-t-9-r1-0000aaaa1111"
    _put(drafts, _rep(1, other), "theirs\n")
    _commit(drafts, "sweep", "Operator")
    _verdict(drafts, 2, "final\n")
    _verdict(drafts, 1, None, cites=_rep(1, other))
    _put(drafts, _rep(1, other), "changed\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


@pytest.mark.parametrize("name", [f"AC1-x-{DID}.md", f"AC1-{DID}x.md", f"AC1-{DID}.md.txt", f"notes-{DID}.md"])
def test_a_name_that_only_contains_the_dispatch_is_work(drafts, name):
    rel = f"{vl.REPORT_DIR}/{TID}/{name}"
    _put(drafts, rel, "draft\n")
    _commit(drafts, "sweep", "Operator")
    _put(drafts, rel, "final\n")
    _verdict(drafts, 1, None, cites=rel)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


def test_the_folder_of_another_task_is_work(drafts):
    rel = _rep(1, task="T-10")
    _put(drafts, rel, "draft\n")
    _commit(drafts, "sweep", "Operator")
    _put(drafts, rel, "final\n")
    _verdict(drafts, 1, None, cites=rel)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


def test_a_rewrite_without_a_verdict_row_is_work(drafts):
    _put(drafts, _rep(1), "final\n")
    vl._refuse_row(drafts, TID, "note", "no verdict here")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


def test_a_rewrite_that_no_row_of_the_commit_cites_is_work(drafts):
    _verdict(drafts, 1, "final\n")
    _put(drafts, _rep(2), "changed, uncited\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


@DROPS
def test_dropping_an_uncited_report_without_a_verdict_row_is_work(drafts, how):
    _drop(drafts, 1, how)
    vl._refuse_row(drafts, TID, "note", "no verdict here")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


@DROPS
def test_dropping_another_workers_uncited_report_is_work(drafts, how):
    other = "judge-t-9-r1-0000aaaa1111"
    _put(drafts, _rep(1, other), "theirs\n")
    _commit(drafts, "sweep", "Operator")
    _drop(drafts, 1, how, other)
    _verdict(drafts, 2, "final\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


@DROPS
def test_dropping_a_report_that_an_earlier_row_cites_is_work(drafts, how):
    _verdict(drafts, 1, None)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_work(drafts)
    _drop(drafts, 1, how)
    _verdict(drafts, 2, "final\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


@DROPS
def test_dropping_a_report_that_a_later_row_cites_is_work(drafts, how):
    _drop(drafts, 1, how)
    _verdict(drafts, 2, "final\n")
    sha = _commit(drafts, f"{TID}: verdict", JUDGE)
    c = next(x for x in vl._every_commit(drafts) if x.sha == sha)
    assert vl._records_only(drafts, c, vl._commit_paths_of(drafts, c))
    _put(drafts, _rep(1), "")
    _verdict(drafts, 1, None)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not vl._records_only(drafts, c, vl._commit_paths_of(drafts, c))
    assert _is_work(drafts)


@DROPS
def test_dropping_a_report_that_a_row_on_a_parallel_branch_cites_is_work(drafts, how):
    main = subprocess.run(["git", "branch", "--show-current"], cwd=drafts, capture_output=True, text=True,
                          check=True).stdout.strip()
    _git(drafts, "checkout", "-q", "-b", "side")
    _verdict(drafts, 1, None)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    theirs = (drafts / vl.VERDICTS).read_text()
    _git(drafts, "checkout", "-q", main)
    _drop(drafts, 1, how)
    _verdict(drafts, 2, "final\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_work(drafts)
    ours = (drafts / vl.VERDICTS).read_text()
    _git(drafts, "merge", "-q", "--no-commit", "-s", "ours", "side", env=_ident("Operator"))
    _put(drafts, str(vl.VERDICTS), ours + theirs)
    _commit(drafts, "merge side", "Operator")
    assert _is_work(drafts)


@DROPS
def test_dropping_a_report_whose_directory_a_row_of_the_commit_cites_is_work(drafts, how):
    """On a branch HEAD does not reach, so only the commit's own rows can say it."""
    _git(drafts, "checkout", "-q", "-b", "side")
    _drop(drafts, 1, how)
    _verdict(drafts, 2, "final\n", cites=f"{vl.REPORT_DIR}/{TID}")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    _git(drafts, "checkout", "-q", "-")
    assert _is_work(drafts)


@pytest.mark.parametrize("cites", [_rep(1), f"{vl.REPORT_DIR}/{TID}", f"./{_rep(1)}"],
                         ids=["the-file", "its-directory", "another-spelling"])
def test_a_rewrite_after_an_earlier_commits_verdict_cited_it_is_work(drafts, cites):
    _verdict(drafts, 1, None, cites=cites)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_work(drafts)
    _verdict(drafts, 2, None, cites=_rep(1))
    _put(drafts, _rep(1), "changed after the verdict\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


def test_an_unreadable_earlier_row_may_have_cited_it(drafts):
    _put(drafts, str(vl.VERDICTS), "not a row\n")
    _commit(drafts, "sweep", "Operator")
    _verdict(drafts, 1, "final\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


def test_a_verdict_on_a_parallel_branch_cited_it(drafts):
    """Neither commit comes after the other, so the rewrite cannot claim to be the first."""
    main = subprocess.run(["git", "branch", "--show-current"], cwd=drafts, capture_output=True, text=True,
                          check=True).stdout.strip()
    _git(drafts, "checkout", "-q", "-b", "side")
    _verdict(drafts, 1, None)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    theirs = (drafts / vl.VERDICTS).read_text()
    _git(drafts, "checkout", "-q", main)
    _verdict(drafts, 1, "final\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_work(drafts)
    ours = (drafts / vl.VERDICTS).read_text()
    _git(drafts, "merge", "-q", "--no-commit", "-s", "ours", "side", env=_ident("Operator"))
    _put(drafts, str(vl.VERDICTS), ours + theirs)
    _commit(drafts, "merge side", "Operator")
    assert _is_work(drafts)


def test_an_earlier_verdict_on_a_branch_that_head_does_not_reach_cited_it(drafts):
    """Commits on every ref are read, so the ledger the commit started from is asked, not only HEAD's."""
    _git(drafts, "checkout", "-q", "-b", "side")
    _verdict(drafts, 1, None)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    _verdict(drafts, 2, None, cites=_rep(1))
    _put(drafts, _rep(1), "changed after the verdict\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    _git(drafts, "checkout", "-q", "-")
    assert not (drafts / vl.VERDICTS).exists()
    assert _is_work(drafts)


@pytest.mark.parametrize("path", ["notes.md", ".context/reviews/other.yaml", f".tasks/active/{TID}-fixture.md"])
def test_any_other_file_beside_it_is_work(drafts, path):
    with (drafts / path).open("a") as fh:
        fh.write("\nmore\n")
    _ring20(drafts, extra=(path,))
    assert _is_work(drafts)


def test_a_ledger_edit_beside_it_is_work(drafts):
    _verdict(drafts, 4, "fourth\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_work(drafts)
    _verdict(drafts, 1, "final\n")
    f = drafts / vl.RECORDED
    f.write_text(f.read_text().replace("green", "red", 1))
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


def test_a_merge_that_rewrites_it_is_work(drafts):
    """A merge whose result is neither side's: git shows no single parent it was made from."""
    main = subprocess.run(["git", "branch", "--show-current"], cwd=drafts, capture_output=True, text=True,
                          check=True).stdout.strip()
    _git(drafts, "checkout", "-q", "-b", "side")
    _put(drafts, "side.md", "side\n")
    _commit(drafts, "side", "Operator", "side.md")
    _git(drafts, "checkout", "-q", main)
    _git(drafts, "merge", "-q", "--no-ff", "--no-commit", "side", env=_ident("Operator"))
    _verdict(drafts, 1, "final\n")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


@pytest.mark.parametrize("how", ["executable", "symlink"])
def test_a_report_that_is_no_plain_file_is_work(drafts, how):
    _verdict(drafts, 1, "final\n")
    f = drafts / _rep(1)
    if how == "executable":
        f.chmod(0o755)
    else:
        f.unlink()
        f.symlink_to("elsewhere")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


# ── who the judge is ─────────────────────────────────────────────────────────

def test_a_producer_who_commits_the_judges_files_is_a_producer(drafts):
    _ring20(drafts, who="Builder Two")
    assert _is_work(drafts, "Builder Two")


@pytest.mark.parametrize("role", ["AUTHOR", "COMMITTER"])
def test_author_and_committer_must_both_be_the_judge(drafts, role):
    _ring20(drafts, who={**_ident(JUDGE), f"GIT_{role}_NAME": "Builder Two"})
    assert _is_work(drafts, "Builder Two")


def _rewrite_rows(root, **change):
    f = root / vl.VERDICTS
    rows = [{**json.loads(ln), **change} for ln in f.read_text().splitlines()]
    for r in rows:
        r["judgement"]["judge"] = r["reviewer"]
        assert not vl._structural_fault(r)
    f.write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_a_dispatch_that_is_not_registered_names_no_judge(drafts):
    """The author, the row and the file name all agree, but they are text anyone can write."""
    fake = "judge-t-9-r1-ffffffffffff"
    _put(drafts, _rep(1, fake), "draft\n")
    _commit(drafts, "sweep", "Operator")
    _verdict(drafts, 1, "final\n")
    _put(drafts, _rep(1, fake), "final\n")
    _git(drafts, "checkout", "-q", "--", _rep(1))
    _rewrite_rows(drafts, dispatch_id=fake, worker=f"reviewer-{fake}", reviewer=f"reviewer-{fake}:claude",
                  evidence=[_rep(1, fake)])
    _commit(drafts, f"{TID}: verdict", f"reviewer-{fake}")
    assert _is_work(drafts, f"reviewer-{fake}")


def test_a_dispatch_with_a_bad_signature_names_no_judge(drafts):
    f = drafts / vl.DISPATCHES
    f.write_text(f.read_text().replace('"issuer_identity":"dispatcher"', '"issuer_identity":"someone"'))
    _commit(drafts, "tampered registry", "Operator")
    assert vl.dispatch_record(drafts, DID)[0] is None
    # the recorder refuses such a dispatch, so the row is written beside it
    f_ok = f.read_text()
    f.write_text(f_ok.replace('"issuer_identity":"someone"', '"issuer_identity":"dispatcher"'))
    _verdict(drafts, 1, "final\n")
    f.write_text(f_ok)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


def test_rows_of_two_judges_name_none(drafts):
    other = "judge-t-9-r1-0000aaaa1111"
    _dispatch(drafts, other)
    _commit(drafts, "dispatch", "Operator")
    _verdict(drafts, 1, "final\n")
    _verdict(drafts, 2, "theirs\n", did=other)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


def test_a_malformed_verdict_row_names_none(drafts):
    _verdict(drafts, 1, "final\n")
    with (drafts / vl.VERDICTS).open("a") as fh:
        fh.write(f'{{"task":"{TID}","dispatch_id":"{DID}","worker":"{JUDGE}","evidence":[]}}\n')
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_work(drafts)


# ── what git cannot answer ───────────────────────────────────────────────────

@pytest.mark.parametrize("fn", ["_added_rows", "_blobs", "_versions", "_is_ancestor", "_head_checked"])
def test_no_answer_is_work(drafts, monkeypatch, fn):
    _verdict(drafts, 1, "final\n")
    _put(drafts, _rep(3), "")                       # and one that no row cites
    sha = _commit(drafts, f"{TID}: verdict", JUDGE)
    _verdict(drafts, 2, None, cites=_rep(1))
    _commit(drafts, f"{TID}: verdict", JUDGE)       # a later citation, so the ancestry is asked for too
    c = next(x for x in vl._every_commit(drafts) if x.sha == sha)
    paths = vl._commit_paths_of(drafts, c)
    assert vl._records_only(drafts, c, paths)

    def fail(*a, **k):
        raise vl.HistoryUnreadable("no answer")
    monkeypatch.setattr(vl, fn, fail)
    assert not vl._records_only(drafts, c, paths)
