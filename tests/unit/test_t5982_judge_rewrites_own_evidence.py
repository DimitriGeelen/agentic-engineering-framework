"""T-5982 — a judge that rewrites its OWN evidence reports in the commit that records the first verdicts
citing them made a review record, not work. Any other rewrite of evidence is still work.

The case is ring20's commit 14734e388 on T-764: whole rows added to applied (1), recorded (3),
refusals-interim (3) and verdicts (3), and four reports named for that judge's dispatch, of which one was
emptied, two rewritten and one added. The judge became a producer, so its three rows failed the audit.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import verdict_ledger as vl  # noqa: E402
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401
import t3580_judge_cli_test as cli  # noqa: E402
from t3580_judge_cli_test import TASTE, TID, _git, _mk_task, _produce, repo  # noqa: E402,F401
from t3580_round2_test import _dispatch  # noqa: E402
from t3580_round3_test import _crit, _head  # noqa: E402

DID = "judge-t-9-r1-284cf7ee0756"
JUDGE = f"reviewer-{DID}"
LOGS = {str(p): n for p, n in ((vl.APPLIED, 1), (vl.RECORDED, 3), (vl.REFUSALS, 3), (vl.VERDICTS, 3))}


def _ident(name):
    """The identity `name` commits under; a review worker's has the address its launcher gives it (round 5)."""
    got = cli._ident(name)
    if name.startswith("reviewer-"):
        got |= {f"GIT_{r}_EMAIL": f"reviewer+{name.removeprefix('reviewer-')}@aef.local" for r in ("AUTHOR", "COMMITTER")}
    return got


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


def _start(repo):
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


@pytest.fixture
def drafts(repo):
    return _start(repo)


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


# ── round 3: what the two reviews of round 2 found ───────────────────────────

def _is_record(root, sha):
    c = next(x for x in vl._every_commit(root) if x.sha == sha)
    return vl._records_only(root, c, vl._commit_paths_of(root, c))


@pytest.mark.parametrize("email", [vl._JUDGE_IDENTITY, f"{vl._JUDGE_IDENTITY}@aef.local"])
@pytest.mark.parametrize("role", ["AUTHOR", "COMMITTER"])
def test_the_stricter_rule_of_the_run_end_identity_comes_first(drafts, role, email):
    """Both names are the worker's; only one email is that identity's."""
    sha = _ring20(drafts, who={**_ident(JUDGE), f"GIT_{role}_EMAIL": email})
    assert not _is_record(drafts, sha) and _is_work(drafts)


GOOD = {"evidence": ["notes.md"], "evidence_sha256": {"notes.md": "0" * 64}}
BAD_SHAPES = {
    **{f"evidence-{json.dumps(v)}": {**GOOD, "evidence": v}
       for v in (False, True, 0, 1, "", "notes.md", {}, {"notes.md": 1}, None, [0], [None], [["notes.md"]])},
    **{f"hashes-{json.dumps(v)}": {**GOOD, "evidence_sha256": v}
       for v in (False, True, 0, 1, "", "notes.md", [], ["notes.md"], None)},
    "no-evidence": {"evidence_sha256": {}},
}


def _older_row(root, fields):
    """A line of the ledger from before the judge's commit, committed by a sweep."""
    row = {"id": "V-20260101-00000001", "task": TID, "ac": 1, **fields}
    _put(root, str(vl.VERDICTS), json.dumps(row) + "\n")
    _commit(root, "sweep", "Operator")


def _rewrite_or_drop(root, what):
    """The judge's commit: AC1 rewritten and cited, or emptied and cited by no row of the commit."""
    if what == "rewrite":
        _verdict(root, 1, "final\n")
    else:
        _put(root, _rep(1), "")
        _verdict(root, 2, "final\n")
    return _commit(root, f"{TID}: verdict", JUDGE)


WHAT = pytest.mark.parametrize("what", ["rewrite", "drop"])


@WHAT
@pytest.mark.parametrize("fields", BAD_SHAPES.values(), ids=BAD_SHAPES)
def test_an_older_row_of_a_shape_the_recorder_never_writes_may_cite_it(drafts, fields, what):
    _older_row(drafts, fields)
    assert not _is_record(drafts, _rewrite_or_drop(drafts, what)) and _is_work(drafts)


@WHAT
@pytest.mark.parametrize("fields", [GOOD, {"evidence": ["notes.md"]}, {"evidence": [], "evidence_sha256": {}}],
                         ids=["whole", "older-than-the-hashes", "cites-nothing"])
def test_an_older_row_that_cites_something_else_does_not_matter(drafts, fields, what):
    _older_row(drafts, fields)
    assert _is_record(drafts, _rewrite_or_drop(drafts, what)) and not _is_work(drafts)


SPELLINGS = {
    "absolute": "/srv/project/.context/reviews",
    "home": "~/project",
    "leads-out": "../project/.context/reviews",
    "leads-out-later": "docs/../../project",
    "letter-case": _rep(1).upper(),
    "directory-letter-case": f"{vl.REPORT_DIR}/{TID}".upper(),
    "padded": f" {_rep(1)} ",
    "through-another-folder": f"linked/AC1-{DID}.md",
}
#: Round 4: a place in the report, a pattern, and the report or its folder inside other text.
SPELLINGS_4 = {
    "line": f"{_rep(1)}:12",
    "line-and-column-letter-case": f"{_rep(1).upper()}:12:3",
    "anchor": f"{_rep(1)}#finding-2",
    "section": f"{_rep(1)} (section 3)",
    "in-a-sentence": f"see AC1-{DID}, second paragraph",
    "star": f"{vl.REPORT_DIR}/{TID}/*.md",
    "star-folder": "linked/*",
    "question-mark": _rep(1).replace("AC1", "AC?"),
    "set": _rep(1).replace("AC1", "AC[12]"),
    "braces": _rep(1).replace("AC1", "AC{1,2}"),
    "variable": "$REPORTS/first",
    "percent-escape": _rep(1).replace("AC1-", "AC1%2D"),
    "backslashes": "reports\\first.md",
    "up-and-down-inside": "docs/linked/../first.md",
    "folder-and-text": f"{vl.REPORT_DIR}/{TID}/ (all reports)",
    "folder-and-line": f"{vl.REPORT_DIR}/{TID}:3",
    "folder-by-its-last-names": f"evidence/{TID}",
}
SPELLINGS |= SPELLINGS_4


@WHAT
@pytest.mark.parametrize("path", SPELLINGS.values(), ids=SPELLINGS)
def test_another_spelling_in_an_older_row_may_cite_it(drafts, path, what):
    _older_row(drafts, {"evidence": [path], "evidence_sha256": {}})
    assert not _is_record(drafts, _rewrite_or_drop(drafts, what)) and _is_work(drafts)


def test_the_recorder_keeps_the_spelling_it_was_given(drafts):
    """Why the spellings above are possible: a row that is not green may cite any text."""
    cites = [f"/elsewhere/{_rep(1)}", f"./{_rep(1)}", _rep(1).upper(), f" {_rep(1)} "]
    row = vl.record(TID, 1, "amber", reviewer=f"{JUDGE}:claude", dispatch_id=DID, guidance="look again",
                    digest=vl.criterion_digest(_crit(drafts, 1)), evidence=cites,
                    rung="rung-1-same-vendor-independent", root=drafts)
    assert row["evidence"] == cites


@WHAT
def test_a_report_cited_only_by_its_hash_is_cited(drafts, what):
    _older_row(drafts, {"evidence": ["notes.md"], "evidence_sha256": {_rep(1): "0" * 64}})
    assert not _is_record(drafts, _rewrite_or_drop(drafts, what)) and _is_work(drafts)


@DROPS
def test_a_dropped_report_that_a_row_of_the_commit_cites_only_by_its_hash_is_work(drafts, how):
    _verdict(drafts, 2, "final\n")
    _rewrite_rows(drafts, evidence_sha256={_rep(2): "0" * 64, _rep(1): "0" * 64})
    _drop(drafts, 1, how)
    assert not _is_record(drafts, _commit(drafts, f"{TID}: verdict", JUDGE)) and _is_work(drafts)


def _blob(root, rev, rel):
    return subprocess.run(["git", "rev-parse", f"{rev}:{rel}"], cwd=root, capture_output=True, text=True,
                          check=True).stdout.strip()


def test_new_content_that_git_no_longer_has_is_not_an_emptied_report(drafts):
    _put(drafts, _rep(1), "new content no row cites\n")
    _verdict(drafts, 2, "final\n")
    sha = _commit(drafts, f"{TID}: verdict", JUDGE)
    oid = _blob(drafts, sha, _rep(1))
    (drafts / ".git" / "objects" / oid[:2] / oid[2:]).unlink()
    with pytest.raises(vl.HistoryUnreadable):       # never absent from the answer, never None
        vl._blobs(drafts, [_blob(drafts, sha, _rep(2)), oid])
    assert not _is_record(drafts, sha)


@pytest.mark.parametrize("which, answer", [
    ("the-dropped-report", "absent"), ("the-dropped-report", "none"), ("everything", "absent")])
def test_an_answer_without_a_blob_is_work(drafts, monkeypatch, which, answer):
    _older_row(drafts, GOOD)
    sha = _rewrite_or_drop(drafts, "drop")
    assert _is_record(drafts, sha)
    lost = {"the-dropped-report": _blob(drafts, sha, _rep(1))}.get(which)
    real = vl._blobs

    def partial(root, oids):
        got = real(root, oids)
        gone = [o for o in got if lost in (None, o)]
        return {o: None if o in gone else b for o, b in got.items() if answer == "none" or o not in gone}
    monkeypatch.setattr(vl, "_blobs", partial)
    assert not _is_record(drafts, sha)


@pytest.mark.parametrize("side", ["dropped-by-the-merge", "withdrawn-before-the-merge"])
@WHAT
def test_a_citing_row_on_a_side_branch_whose_register_did_not_survive_is_seen(drafts, what, side):
    """`merge -s ours` leaves the register as it is on main. A walk that follows only the parent with the
    same register never sees the side branch."""
    main = subprocess.run(["git", "branch", "--show-current"], cwd=drafts, capture_output=True, text=True,
                          check=True).stdout.strip()
    _git(drafts, "checkout", "-q", "-b", "side")
    _verdict(drafts, 1, None)
    cites = _commit(drafts, f"{TID}: verdict", JUDGE)
    if side.startswith("withdrawn"):
        (drafts / vl.VERDICTS).unlink()
        _commit(drafts, "withdraw", "Operator")
    _git(drafts, "checkout", "-q", main)
    sha = _rewrite_or_drop(drafts, what)
    assert _is_record(drafts, sha)
    ours = (drafts / vl.VERDICTS).read_text()
    _git(drafts, "merge", "-q", "-m", "merge side", "-s", "ours", "side", env=_ident("Operator"))
    assert (drafts / vl.VERDICTS).read_text() == ours
    simplified = subprocess.run(["git", "rev-list", "HEAD", "--", str(vl.VERDICTS)], cwd=drafts, text=True,
                                capture_output=True, check=True).stdout.split()
    assert cites not in simplified                  # the shape the review asked about
    assert not _is_record(drafts, sha) and _is_work(drafts)


def test_every_added_row_must_have_its_dispatch(drafts, monkeypatch):
    _verdict(drafts, 1, "final\n")
    last = _verdict(drafts, 2, "final\n")
    sha = _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_record(drafts, sha)
    real = vl._provenance_fault
    monkeypatch.setattr(vl, "_provenance_fault", lambda root, task, row:
                        "no" if row["id"] == last["id"] else real(root, task, row))
    assert not _is_record(drafts, sha)


BAD_LINES = pytest.mark.parametrize("line", ["not a row", "[]", '{"cut": ', ""],
                                    ids=["no-json", "no-object", "cut-short", "blank"])


@BAD_LINES
def test_a_line_of_the_commit_that_is_no_row_is_work(drafts, line):
    _verdict(drafts, 1, "final\n")
    with (drafts / vl.VERDICTS).open("a") as fh:
        fh.write(line + "\n")
    assert not _is_record(drafts, _commit(drafts, f"{TID}: verdict", JUDGE)) and _is_work(drafts)


@BAD_LINES
def test_the_rule_itself_reads_every_added_line(drafts, monkeypatch, line):
    """`_added_rows` refuses such a line before the rule is asked; the rule does not lean on that."""
    _verdict(drafts, 1, "final\n")
    sha = _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_record(drafts, sha)
    real = vl._added_rows
    monkeypatch.setattr(vl, "_added_rows", lambda root, changes: [
        b + line.encode() + b"\n" if x.path == str(vl.VERDICTS) else b
        for x, b in zip(changes, real(root, changes))])
    assert not _is_record(drafts, sha)


def test_rows_of_one_dispatch_on_two_tasks_name_no_judge(drafts):
    _verdict(drafts, 1, "final\n")
    _verdict(drafts, 2, "final\n")
    f = drafts / vl.VERDICTS
    rows = [json.loads(ln) for ln in f.read_text().splitlines()]
    rows[1]["task"], rows[1]["judgement"]["judged"] = "T-10", "T-10#AC2"
    assert not any(map(vl._structural_fault, rows))
    f.write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert not _is_record(drafts, _commit(drafts, f"{TID}: verdict", JUDGE)) and _is_work(drafts)


def _hand_row(root, ac, body):
    """A report and its row, written without the recorder: it cannot read the task of a project below the
    top of its repository (`_task_text_at`), and the rule reads committed rows whoever wrote them."""
    if body is not None:
        _put(root, _rep(ac), body)
    who = f"{JUDGE}:claude"
    row = {"id": f"V-20260101-0000000{ac}", "task": TID, "ac": ac, "ac_digest": "d", "outcome": "green",
           "verdict": vl._STATE["green"], "reviewer": who, "rung": "rung-1-same-vendor-independent",
           "dispatch_id": DID, "worker": JUDGE, "evidence": [_rep(ac)], "evidence_sha256": {_rep(ac): "0" * 64},
           "judgement": {"contract": "judge_verdict/1", "judge": who, "state": vl._STATE["green"],
                         "judged": f"{TID}#AC{ac}"}}
    assert vl._is_verdict(row)
    with (root / vl.VERDICTS).open("a") as fh:
        fh.write(json.dumps(row) + "\n")


@pytest.fixture
def below(tmp_path, monkeypatch):
    """A project below the top of its repository."""
    sub = tmp_path / "a" / "project"
    sub.mkdir(parents=True)
    monkeypatch.setenv("PROJECT_ROOT", str(sub))
    monkeypatch.setenv("FRAMEWORK_ROOT", str(Path(vl.__file__).resolve().parent.parent))
    _git(tmp_path, "init", "-q")
    rt.seed_launcher(sub)
    return _start(sub)


def _below_commit(root, *extra):
    """AC1 emptied, AC2 rewritten and cited."""
    _put(root, _rep(1), "")
    _hand_row(root, 2, "final\n")
    return _commit(root, f"{TID}: verdict", JUDGE, ".context/reviews", *extra)


def test_the_rule_in_a_project_below_the_top_of_its_repository(below):
    assert _is_record(below, _below_commit(below)) and not _is_work(below)


@pytest.mark.parametrize("rel", ["x.txt", str(vl.VERDICTS), _rep(1)],
                         ids=["a-file", "the-register-there", "a-report-there"])
def test_a_file_outside_the_project_beside_it_is_work(below, rel):
    top = below.parent.parent
    _put(top, rel, "{}\n")
    assert not _is_record(below, _below_commit(below, f"../../{rel}")) and _is_work(below)


def test_an_earlier_row_of_a_project_below_the_top_cites_it(below):
    _hand_row(below, 1, None)
    assert _is_record(below, _commit(below, f"{TID}: verdict", JUDGE))
    assert not _is_record(below, _below_commit(below)) and _is_work(below)


# ── round 4: what the confirmation review found ──────────────────────────────

def _amber(root, ac, *cites):
    """A verdict that keeps the criterion open: the recorder takes any text as its evidence."""
    return vl.record(TID, ac, "amber", reviewer=f"{JUDGE}:claude", dispatch_id=DID, guidance="look again",
                     digest=vl.criterion_digest(_crit(root, ac)), evidence=list(cites),
                     rung="rung-1-same-vendor-independent", root=root)


@DROPS
@pytest.mark.parametrize("path", SPELLINGS_4.values(), ids=SPELLINGS_4)
def test_dropping_a_report_that_a_row_of_the_commit_cites_in_another_spelling_is_work(drafts, path, how):
    """On a branch HEAD does not reach, so only the commit's own rows can say it."""
    _git(drafts, "checkout", "-q", "-b", "side")
    _drop(drafts, 1, how)
    _amber(drafts, 1, path)
    sha = _commit(drafts, f"{TID}: verdict", JUDGE)
    _git(drafts, "checkout", "-q", "-")
    assert not _is_record(drafts, sha) and _is_work(drafts)


@WHAT
@pytest.mark.parametrize("path, there", [
    (_rep(3), None), (_rep(1).replace("AC1", "AC11"), ""), (f"{vl.REPORT_DIR}/{TID}0/x.md", ""),
    (f"{vl.REPORT_DIR}/{TID}-old/x.md", ""), (".context/reviews/runs.jsonl", ""), (".contexts/x.md", ""),
    ("docs/a name with blanks, and more.md", ""), ("docs/re\u0301sume\u0301.md", "")])
def test_a_plain_citation_of_something_else_does_not_matter(drafts, path, there, what):
    """The match is broad, not empty of meaning: the field case itself has rows on other reports. Since round 5
    the file has to be there (`there`: its content; None when it is there already)."""
    if there is not None:
        _put(drafts, path, there)
        _commit(drafts, "another file", "Operator", path)
    _older_row(drafts, {"evidence": [path], "evidence_sha256": {}})
    assert _is_record(drafts, _rewrite_or_drop(drafts, what)) and not _is_work(drafts)


def _link(root, rel, to):
    f = root / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.symlink_to(Path(*[".."] * (len(Path(rel).parts) - 1), to))
    _git(root, "add", "--", rel)


#: how a link leads to the report -> (the link, its target, what the row cites)
FOLDER = f"{vl.REPORT_DIR}/{TID}"
ALIASES = {
    "file": ("reports/current.md", _rep(1), "reports/current.md"),
    "file-and-line": ("reports/current.md", _rep(1), "./Reports/current.md:12"),
    "file-in-a-sentence": ("reports/current.md", _rep(1), "see reports/current.md"),
    "folder-of-the-link": ("reports/current.md", _rep(1), "reports"),
    "folder": ("reports", FOLDER, "reports"),
    "below-a-folder": ("reports", vl.REPORT_DIR, f"reports/{TID}"),
    "accented": ("reports/re\u0301sume\u0301.md", _rep(1), "reports/r\u00e9sum\u00e9.md"),
    "blank-after-at-the-top": ("current.md ", _rep(1), "current.md "),         # round 5, these four
    "blank-before-at-the-top": (" current.md", _rep(1), " current.md"),
    "blank-after-cited-without": ("current.md ", _rep(1), "current.md"),
    "blank-after-a-folder": ("reports ", FOLDER, "reports /"),
    "name-that-is-no-text": ("reports/\udcff.md", _rep(1), "reports/?.md".replace("?", "\ufffd")),
}
ALIASED = pytest.mark.parametrize("link, to, cites", ALIASES.values(), ids=ALIASES)


def _change(root, how):
    """The judge's commit: AC1 rewritten and cited by its exact path, or emptied or deleted and not cited."""
    if how == "rewritten":
        _verdict(root, 1, "final\n")
    else:
        _drop(root, 1, how)
        _verdict(root, 2, "final\n")
    return _commit(root, f"{TID}: verdict", JUDGE)


CHANGES = pytest.mark.parametrize("how", ["rewritten", "emptied", "deleted"])


@CHANGES
@ALIASED
def test_an_earlier_row_that_cites_a_link_may_cite_the_report(drafts, link, to, cites, how):
    _link(drafts, link, to)
    _commit(drafts, "a link", "Operator", link)
    _amber(drafts, 1, cites)
    assert _is_record(drafts, _commit(drafts, f"{TID}: verdict", JUDGE))
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


@DROPS
@ALIASED
def test_a_later_row_that_cites_a_link_may_cite_the_dropped_report(drafts, link, to, cites, how):
    """The link itself is made after the drop too."""
    sha = _change(drafts, how)
    assert _is_record(drafts, sha)
    _amber(drafts, 1, cites)
    _link(drafts, link, to)
    _commit(drafts, "a link", "Operator", link)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_record(drafts, sha) and _is_work(drafts)


@CHANGES
def test_a_link_that_was_there_only_when_it_was_cited_counts(drafts, how):
    """Neither the commit's parent nor HEAD has it."""
    _link(drafts, "current.md", _rep(1))
    _commit(drafts, "a link", "Operator", "current.md")
    _amber(drafts, 1, "current.md")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    (drafts / "current.md").unlink()
    _put(drafts, "current.md", "a plain file now\n")
    _commit(drafts, "no link", "Operator", "current.md")
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


@CHANGES
def test_a_link_on_a_branch_that_head_does_not_reach_counts(drafts, how):
    _git(drafts, "checkout", "-q", "-b", "side")
    _link(drafts, "current.md", _rep(1))
    _commit(drafts, "a link", "Operator", "current.md")
    _amber(drafts, 1, "current.md")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    sha = _change(drafts, how)
    _git(drafts, "checkout", "-q", "-")
    assert not _is_record(drafts, sha) and _is_work(drafts)


@CHANGES
def test_a_link_made_by_a_merge_counts(drafts, how):
    """No parent of the merge has it."""
    _git(drafts, "checkout", "-q", "-b", "side")
    _put(drafts, "side.md", "side\n")
    _commit(drafts, "side", "Operator", "side.md")
    _git(drafts, "checkout", "-q", "-")
    _git(drafts, "merge", "-q", "--no-ff", "--no-commit", "side", env=_ident("Operator"))
    _link(drafts, "current.md", _rep(1))
    _commit(drafts, "merge side", "Operator", "current.md")
    _amber(drafts, 1, "current.md")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


@CHANGES
def test_a_link_that_no_row_cites_does_not_matter(drafts, how):
    """Every project of this framework has one: .context/handovers/LATEST.md."""
    _link(drafts, ".context/handovers/LATEST.md", "notes.md")
    _put(drafts, ".context/handovers/S-2026.md", "a handover\n")
    _git(drafts, "add", "--", ".context/handovers/S-2026.md")
    _commit(drafts, "a link", "Operator", ".context/handovers")
    _amber(drafts, 3, "notes.md", ".context/handovers/S-2026.md")
    _commit(drafts, f"{TID}: verdict", JUDGE)
    assert _is_record(drafts, _change(drafts, how)) and not _is_work(drafts)


def test_the_links_of_a_project_below_the_top_are_its_own(below):
    _link(below, "reports/current.md", _rep(1))
    _link(below.parent, "notes.md", "elsewhere")
    _commit(below, "links", "Operator", "reports/current.md", "../notes.md")
    assert vl._links_ever(below, _head(below)) == {"reports/current.md"}


# what no reader expected

DEEP = "[" * 200_000 + "]" * 200_000


def _structured(criterion, **more):
    return {"format": vl.verdict_format.FORMAT,
            "structured": {"format": vl.verdict_format.FORMAT, "ac": 1, "criterion": criterion}, **more}


@pytest.mark.parametrize("change", [
    *[_structured(v) for v in ("invalid", ["vote"], 1, True, None, {}, {"vote": ["green"]})],
    {"format": vl.verdict_format.FORMAT, "structured": "invalid"}, {"format": ["x"]},
    {"outcome": ["green"]}, {"outcome": {"a": 1}}, {"outcome": None}, {"judgement": ["x"]}, {"ac": [1]},
    {"task": {"a": 1}}, {"dispatch_id": [DID]}, {"verdict": {}}, {"evidence": {"a": 1}}, {"escalate_class": ["x"]},
    {"downgraded_from": {"a": 1}}, {"id": ["V-1"]}], ids=lambda v: json.dumps(v)[:90])
def test_a_row_with_a_value_of_another_type_is_work_and_no_crash(drafts, change):
    row = {**_verdict(drafts, 1, "final\n"), **change}
    assert not vl._is_verdict(row)
    _put(drafts, str(vl.VERDICTS), json.dumps(row) + "\n")
    assert not _is_record(drafts, _commit(drafts, f"{TID}: verdict", JUDGE)) and _is_work(drafts)


@pytest.mark.parametrize("where", ["in-the-commit", "before-it"])
def test_a_row_nested_too_deep_to_read_is_work_and_no_crash(drafts, where):
    with pytest.raises(RecursionError):
        json.loads(DEEP)
    line = f'{{"evidence": {DEEP}}}\n'
    if where == "before-it":
        _put(drafts, str(vl.VERDICTS), line)
        _commit(drafts, "sweep", "Operator")
    _verdict(drafts, 1, "final\n")
    if where == "in-the-commit":
        with (drafts / vl.VERDICTS).open("a") as fh:
            fh.write(line)
    assert not _is_record(drafts, _commit(drafts, f"{TID}: verdict", JUDGE)) and _is_work(drafts)


@pytest.mark.parametrize("fn", ["_versions", "_links_ever", "_is_verdict", "_provenance_fault"])
@pytest.mark.parametrize("error", [
    vl.commit_records.HistoryRecordError("x"), vl.UndecodableOutput("x"), vl.Rewritten("0" * 40), AttributeError("x"),
    TypeError("x"), ValueError("x"), RecursionError("x"), KeyError("x"), OSError("x"),
    subprocess.TimeoutExpired("git", 1)], ids=lambda e: type(e).__name__)
def test_any_failure_inside_the_rule_is_work(drafts, monkeypatch, fn, error):
    sha = _rewrite_or_drop(drafts, "drop")
    assert _is_record(drafts, sha)

    def fail(*a, **k):
        raise error
    monkeypatch.setattr(vl, fn, fail)
    assert not _is_record(drafts, sha)


# who else a commit names

@pytest.mark.parametrize("trailer", [
    "Co-Authored-By: Builder Two <two@example.invalid>", "co-authored-by: Some Tool",
    f"Co-Authored-By: {JUDGE} <two@example.invalid>",
    f"Co-Authored-By: {JUDGE}\nCo-Authored-By: Builder Two"], ids=["person", "tool", "other-address", "second-one"])
def test_a_co_author_of_the_judges_commit_makes_it_work(drafts, trailer):
    _verdict(drafts, 1, "final\n")
    sha = _commit(drafts, f"{TID}: verdict\n\n{trailer}", JUDGE)
    assert not _is_record(drafts, sha) and _is_work(drafts)


def test_a_trailer_that_names_the_judge_itself_changes_nothing(drafts):
    _verdict(drafts, 1, "final\n")
    email = _ident(JUDGE)["GIT_AUTHOR_EMAIL"]
    sha = _commit(drafts, f"{TID}: verdict\n\nCo-Authored-By: {JUDGE} <{email}>\nCo-Authored-By: {JUDGE}", JUDGE)
    assert _is_record(drafts, sha) and not _is_work(drafts)


# a known limit

def test_known_limit_a_deleted_report_may_be_added_again_by_anyone(drafts):
    """The commit that cites the report deletes it; a later one adds it as a new file, which the older rule
    (T-5879 round 3) admits. This pins what happens now. To change it needs a ruling by the operator."""
    _amber(drafts, 1, _rep(1))
    _drop(drafts, 1, "deleted")
    first = _commit(drafts, f"{TID}: verdict", JUDGE)
    _put(drafts, _rep(1), "other content than the row was about\n")
    again = _commit(drafts, f"{TID}: reports", "Builder Two")
    assert _is_record(drafts, first) and _is_record(drafts, again)
    assert not _is_work(drafts) and not _is_work(drafts, "Builder Two")


# ── round 5: what the third review found ─────────────────────────────────────

NOT_THERE = {
    "shortened-id": "AC1-judge-t-9-r1-284cf7ee", "part-of-the-folder": "reviews/evidence", "words": "AC1 report of this judge",
    "missing-file": "docs/gone.md", "below-a-file": "notes.md/x", "other-letter-case": "Notes.md", "here": "./notes.md",
    "empty": "", "the-top": ".", "slash-after": "docs/", "directory": "docs", "line": "notes.md:1", "anchor": "notes.md#x",
    "blank-after": "notes.md ", "line-end-after": "notes.md\n", "bracket": "notes.md]", "tab-inside": "a\tb",
}


@WHAT
@pytest.mark.parametrize("path", NOT_THERE.values(), ids=NOT_THERE)
def test_a_text_that_is_not_the_plain_path_of_something_there_may_cite_it(drafts, path, what):
    """The inversion: only the plain path of a file in the row's own commit cites something else."""
    _put(drafts, "docs/x.md", "")
    _commit(drafts, "a folder", "Operator", "docs")
    _older_row(drafts, {"evidence": ["notes.md", path], "evidence_sha256": {}})
    assert not _is_record(drafts, _rewrite_or_drop(drafts, what)) and _is_work(drafts)


@WHAT
@pytest.mark.parametrize("there, record", [("when-cited", True), ("only-later", False)])
def test_what_a_row_cites_is_looked_up_in_the_commit_that_added_it(drafts, there, record, what):
    if there == "when-cited":
        _put(drafts, "docs/x.md", "x\n")
        _commit(drafts, "a file", "Operator", "docs")
    _older_row(drafts, {"evidence": ["docs/x.md"], "evidence_sha256": {}})
    if there == "when-cited":
        _git(drafts, "rm", "-q", "docs/x.md")
        _git(drafts, "commit", "-q", "-m", "gone", env=_ident("Operator"))
    else:
        _put(drafts, "docs/x.md", "x\n")
        _commit(drafts, "a file", "Operator", "docs")
    assert _is_record(drafts, _rewrite_or_drop(drafts, what)) is record


def test_a_directory_is_not_held_beside_a_file_in_it_or_alone(drafts):
    """Round 6. Asked for both at once, git lists what the directory has and not the directory."""
    _put(drafts, "docs/x.md", "x\n")
    _put(drafts, "docs/y.md", "y\n")
    sha = _commit(drafts, "files", "Operator", "docs")
    assert vl._held_at(drafts, sha, ["docs/y.md", "docs/x.md"])
    assert not any(vl._held_at(drafts, sha, p) for p in (["docs"], ["docs", "docs/x.md"], ["docs/x.md", "docs/z.md"]))


ELSEWHERE = {
    "nested": {"structured": {"votes": [{"finding": f"see {_rep(1)}:3"}]}},
    "field-name": {"structured": {"files": {f"ac1-{DID}".upper(): "read"}}},
    "guidance": {"guidance": f"AC1-{DID} is not enough"},
}


@WHAT
@pytest.mark.parametrize("more", ELSEWHERE.values(), ids=ELSEWHERE)
def test_a_row_that_names_the_report_outside_its_evidence_may_cite_it(drafts, more, what):
    _older_row(drafts, {**GOOD, **more})
    assert not _is_record(drafts, _rewrite_or_drop(drafts, what)) and _is_work(drafts)


@CHANGES
def test_a_row_withdrawn_before_the_judges_commit_on_an_unreached_branch_cites_it(drafts, how):
    """A cites the report, B removes the register, C is the judge's commit. HEAD reaches none of them, and
    neither its history nor the register C started from has the row of A."""
    _git(drafts, "checkout", "-q", "-b", "side")
    _verdict(drafts, 1, None)
    _commit(drafts, f"{TID}: verdict", JUDGE)
    (drafts / vl.VERDICTS).unlink()
    _commit(drafts, "withdraw", "Operator")
    if how == "rewritten":                      # by hand: the recorder refuses such a ledger
        _hand_row(drafts, 1, "final\n")
    else:
        _drop(drafts, 1, how)
        _hand_row(drafts, 2, "final\n")
    sha = _commit(drafts, f"{TID}: verdict", JUDGE)
    _git(drafts, "checkout", "-q", "-")
    assert not _is_record(drafts, sha) and _is_work(drafts)


@CHANGES
def test_the_judges_commit_on_an_unreached_branch_is_still_a_record(drafts, how):
    _git(drafts, "checkout", "-q", "-b", "side")
    sha = _change(drafts, how)
    _git(drafts, "checkout", "-q", "-")
    assert _is_record(drafts, sha) and not _is_work(drafts)


# the address of the judge's commit

ADDRESSES = [f"reviewer+{DID}@aef.local", f"reviewer+{JUDGE}@aef.local", "reviewer@aef.local"]


@pytest.mark.parametrize("email", ADDRESSES)
def test_each_address_the_framework_gives_a_worker_is_the_judges(drafts, email):
    """The last is that of ring20's commit, from before T-3655."""
    sha = _ring20(drafts, who={**_ident(JUDGE), "GIT_AUTHOR_EMAIL": email, "GIT_COMMITTER_EMAIL": email})
    assert _is_record(drafts, sha) and not _is_work(drafts)


@pytest.mark.parametrize("email", ["builder@example.invalid", "reviewer+judge-t-9-r1-0000aaaa1111@aef.local",
                                   ADDRESSES[2], ADDRESSES[0].upper()])
@pytest.mark.parametrize("roles", [("AUTHOR",), ("COMMITTER",), ("AUTHOR", "COMMITTER")], ids="-".join)
def test_another_address_in_either_role_is_work(drafts, roles, email):
    sha = _ring20(drafts, who={**_ident(JUDGE), **{f"GIT_{r}_EMAIL": email for r in roles}})
    allowed = email in ADDRESSES and len(roles) == 2
    assert _is_record(drafts, sha) is allowed and _is_work(drafts) is not allowed


def test_the_addresses_are_those_the_recorder_commits_with(drafts):
    """Both ways the framework commits a worker's row, asked of the commits they make."""
    seen = set()
    for ac, email in ((1, ""), (2, f"reviewer+{DID}@aef.local")):       # the second as `record --commit` calls it
        _verdict(drafts, ac, "final\n")
        sha, err = vl._commit_rows_once(drafts, [str(vl.VERDICTS), _rep(ac)], JUDGE, f"{TID}: verdict", email)
        assert sha and not err, err
        c = next(x for x in vl._every_commit(drafts) if x.sha == vl._head_checked(drafts))
        assert c.author_email == c.committer_email
        seen.add(c.author_email)
    assert seen == set(ADDRESSES[:2]) <= vl._worker_emails(DID)


# an answer about the links that is not whole

@pytest.fixture
def linked(drafts):
    _link(drafts, "current.md", _rep(1))
    return drafts, _commit(drafts, "a link", "Operator", "current.md")


def _record_of(out, sha):
    """The record of `sha` in what `diff-tree -z` said."""
    i = out.index(sha.encode() + b"\0")
    ends = [j for x in out.split(b"\0") if len(x) == 40 and x != sha.encode()
            for j in [out.find(x + b"\0", i)] if j > i]
    return out[i:min(ends, default=len(out))]


@pytest.mark.parametrize("how", ["one-left-out", "one-left-out-twice-another", "cut", "one-too-many", "nothing"])
def test_an_answer_about_links_that_is_not_one_record_for_each_commit_is_none(linked, monkeypatch, how):
    root, sha = linked
    head = _head(root)
    assert vl._links_ever(root, head) == {"current.md"}
    vl._LINKS_EVER.clear()
    real = vl.commit_records._git

    def partial(at, args, *a, **k):
        out = real(at, args, *a, **k)
        if args[0] != "diff-tree":
            return out
        rec = _record_of(out, sha)
        assert b":000000 120000" in rec
        rest = out.replace(rec, b"")
        return {"one-left-out": rest, "one-left-out-twice-another": rest + rest[:rest.index(b"\0") + 1],
                "cut": out[:-1], "one-too-many": out + rec, "nothing": b""}[how]
    monkeypatch.setattr(vl.commit_records, "_git", partial)
    with pytest.raises(vl.HistoryUnreadable):
        vl._links_ever(root, head)


def test_a_commit_that_git_no_longer_has_is_not_passed_over(linked):
    """`diff-tree --stdin` passes over an id it does not have: no word, exit 0. `rev-list` of git 2.43 refuses
    to list one that only the commit graph still has, so with that git this held before round 5 too."""
    cp = subprocess.run(["git", "diff-tree", "--stdin", "--root", "-r", "--raw"], cwd=linked[0], text=True,
                        input="1" * 40 + "\n", capture_output=True)
    assert (cp.returncode, cp.stdout, cp.stderr) == (0, "", "")
    root, sha = linked
    _verdict(root, 2, "final\n")
    _commit(root, f"{TID}: verdict", JUDGE)
    _git(root, "commit-graph", "write", "--reachable")
    (root / ".git" / "objects" / sha[:2] / sha[2:]).unlink()
    with pytest.raises((vl.HistoryUnreadable, *vl.RUN_ERRORS)):
        vl._links_ever(root, _head(root))


def test_a_merge_that_took_all_of_one_side_has_a_record_for_each_parent(linked):
    root, _ = linked
    _git(root, "checkout", "-q", "-b", "side")
    _put(root, "side.md", "side\n")
    _commit(root, "side", "Operator", "side.md")
    _git(root, "checkout", "-q", "-")
    _put(root, "main.md", "main\n")
    _commit(root, "main", "Operator", "main.md")
    _git(root, "merge", "-q", "-m", "merge side", "-s", "ours", "side", env=_ident("Operator"))
    assert vl._links_ever(root, _head(root)) == {"current.md"}


def test_no_commits_to_ask_about_asks_git_for_no_changes(linked, monkeypatch):
    root, _ = linked
    head, real = _head(root), vl.commit_records._git

    def only_ids(at, args, *a, **k):
        assert args[0] != "diff-tree"
        return real(at, args, *a, **k)
    monkeypatch.setattr(vl.commit_records, "_git", only_ids)
    assert vl._links_ever(root, head, f"^{head}") == frozenset()


# ── round 6: what the fourth review found ────────────────────────────────────

def _later_line(root, line):
    """A line added to the ledger after the judge's commit, by a sweep."""
    with (root / vl.VERDICTS).open("a") as fh:
        fh.write(line + "\n")
    return _commit(root, "sweep", "Operator")


#: What the one rule of round 8 (`_mentions`) finds in text outside the evidence. The link is reports/current.md.
NAMED = {
    # the report's name or its task
    "report-in-italics": f"_AC1-{DID}_ was re-read", "report-in-a-sentence": f"AC1-{DID} was re-read",
    "the-task": f"re-checked {TID} against the spec", "task-in-other-letters": f"\u898b{TID}\u3092",
    "task-in-italics": f"_{TID.lower()}_",
    "the-folder": FOLDER, "the-folder-and-slash": f"{FOLDER}/", "in-a-sentence": f"I read all of {FOLDER}, twice.",
    "folder-in-italics": f"_{FOLDER}_", "folder-then-dash": f"{FOLDER}\u2014fine", "folder-then-letter": f"{FOLDER}\u3092",
    "letter-case": f"see {FOLDER.upper()}", "absolute": f"/srv/project/{FOLDER}/", "another-report": f"{_rep(7)}:3",
    "two-slashes": f".context/reviews//evidence//{TID}", "dot-part": f".context/./reviews/evidence/./{TID}",
    "backslash": f".context\\reviews\\evidence\\{TID}", "percent-escape": f".context/reviews/evidence%2F{TID}",
    "last-names": f"the folder evidence/{TID}", "old-folder": f"{FOLDER}-old",
    "another-file-of-the-folder": f"image: {FOLDER}/shot.png region 0,0,10,10",
    # the folder of all reports
    "all-reports": vl.REPORT_DIR, "all-reports-then-dash": f"I read all of {vl.REPORT_DIR}\u2014nothing contradicts it",
    "all-reports-then-ellipsis": f"{vl.REPORT_DIR}\u2026", "all-reports-in-italics": f"_{vl.REPORT_DIR}_",
    "all-reports-then-and": f"{vl.REPORT_DIR}&more", "all-reports-after-a-dash": f"\u2014{vl.REPORT_DIR}",
    "all-reports-quoted": f"`{vl.REPORT_DIR}`", "all-reports-in-brackets": f"(all of {vl.REPORT_DIR}/)",
    "all-reports-ends-a-sentence": f"I read {vl.REPORT_DIR}.", "all-reports-and-line": f"{vl.REPORT_DIR}:3",
    "all-reports-absolute": f"ls /srv/project/{vl.REPORT_DIR}", "all-reports-two-slashes": ".context//reviews/./evidence",
    "all-reports-backslash": ".context\\reviews\\evidence", "image-store": f"{vl.REPORT_DIR}/blobs/x.webp",
    "all-reports-beside-another-task": f"{vl.REPORT_DIR}/T-10/x.md and {vl.REPORT_DIR}",
    # a link
    "link": "reports/current.md", "link-and-line": "see reports/current.md:12", "link-by-its-name": "read Current.md",
    "link-in-a-sentence": "see current.md", "link-in-italics": "_current.md_",
    # a word with a `/` and a pattern, a variable or a way up
    "pattern-in-the-folder": ".context/reviews/evid*/first", "pattern-for-the-task": f"{vl.REPORT_DIR}/T-?",
    "pattern-in-another-task": f"{vl.REPORT_DIR}/T-10/cur*.md", "pattern-first": "*/evidence/first",
    "braces": "see .context/reviews/{evidence,x}/first", "brackets": ".context/review[s]/first",
    "variable": ".context/$REVIEWS/first", "variable-first": "$REVIEWS/first", "home": "~/project/first",
    "escape": ".context/reviews%2Ffirst", "up-and-down": ".context/visual/../reviews/first",
    "another-task-and-back": f"{vl.REPORT_DIR}/T-10/../first",
}
#: What it does not find. The last seven are limits: they may well mean the report.
NOT_NAMED = {
    "another-task": f"see {TID}0", "another-task-that-ends-so": f"x{TID} and T-1{TID[2:]}", "words": "[REVIEW] pages render as before",
    "price": "costs $0", "percent": "100% clear; see docs/plan.md:3 and [2]. Why not AC2?",
    "image-of-another-task": f"{vl.REPORT_DIR}/T-5303/home-header.png region 0,0,1024,166",
    "folder-of-another-task": f"I read {vl.REPORT_DIR}/{TID}0, twice",
    "report-of-another-task": f"{vl.REPORT_DIR}/{TID}0/gone.md:3",
    "file-elsewhere": ".context/reviews/runs.jsonl:3",
    "limit-reviews-folder": ".context/reviews", "limit-top-folder": ".context", "limit-folder-of-the-link": "see reports/",
    "limit-two-in-the-middle": "under reviews/evidence somewhere", "limit-pattern-without-folder": "AC*.md",
    "limit-variable-without-folder": "see $REPORTS", "limit-words": "the folder of this task",
}
#: Where in the row it is named: no evidence field.
PLACES = {
    "guidance": lambda t: {"guidance": t},
    "nested": lambda t: {"structured": {"criterion": {"notes": [{"finding": t}]}}},
    "nested-field-name": lambda t: {"structured": {"files": {t: "read"}}},
    "a-field-of-the-row": lambda t: {t: 1},
    "a-field-that-is-not-searched": lambda t: {"ts": t},
}
#: The examples the round was asked for, taken through a whole history; `test_what_names_it_...` asks about all.
ASKED = ("report-in-a-sentence", "the-task", "the-folder", "all-reports-then-dash", "all-reports-then-ellipsis",
         "all-reports-in-italics", "link-in-a-sentence", "pattern-in-another-task")
NAMING = pytest.mark.parametrize("text", [NAMED[k] for k in ASKED], ids=ASKED)
PLACED = pytest.mark.parametrize("place", PLACES.values(), ids=PLACES)
TWO_PLACES = pytest.mark.parametrize("place", [PLACES["guidance"], PLACES["nested"]], ids=["guidance", "nested"])


def _with_link(root):
    _link(root, "reports/current.md", _rep(1))
    _put(root, f"{FOLDER}/shot.png", "a picture\n")
    _commit(root, "a link", "Operator", "reports/current.md", f"{FOLDER}/shot.png")
    return root


@CHANGES
@NAMING
@TWO_PLACES
def test_an_earlier_row_that_names_it_outside_its_evidence_may_cite_the_report(drafts, text, place, how):
    _older_row(_with_link(drafts), {**GOOD, **place(text)})
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


@PLACED
def test_what_names_it_counts_wherever_it_is_in_the_row(drafts, place):
    sha = _head(_with_link(drafts))
    links = vl._links_ever(drafts, sha)
    assert not vl._may_cite(drafts, sha, {**GOOD, "guidance": "look again"}, _rep(1), links)
    assert [k for k, t in NAMED.items() if not vl._may_cite(drafts, sha, {**GOOD, **place(t)}, _rep(1), links)] == []
    assert [k for k, t in NOT_NAMED.items() if vl._may_cite(drafts, sha, {**GOOD, "guidance": t}, _rep(1), links)] == []


@DROPS
@NAMING
@TWO_PLACES
def test_a_later_row_that_names_it_outside_its_evidence_may_cite_the_dropped_report(drafts, text, place, how):
    sha = _change(_with_link(drafts), how)
    assert _is_record(drafts, sha)
    _later_line(drafts, json.dumps({**GOOD, **place(text)}))
    assert not _is_record(drafts, sha) and _is_work(drafts)


@CHANGES
@pytest.mark.parametrize("more", [
    {"guidance": "The summary (first part) is 100% clear; see docs/plan.md:3 and [2]. Why not AC2?"},
    {"structured": {"location": [".context/reviews/runs.jsonl", _rep(3, task="T-10")]}},
    {"id": "V-20260101-00000001", "ts": "2026-01-01T00:00:00Z", "task": TID, "dispatch_id": DID, "worker": JUDGE,
     "judgement": {"judge": JUDGE, "judged": f"{TID}#AC1"}},
], ids=["prose", "plain-paths", "ids"])
def test_other_text_in_an_earlier_row_does_not_matter(drafts, more, how):
    """The bound: what names nothing of the report, and the row's own ids."""
    _put(drafts, ".context/reviews/runs.jsonl", "")
    _commit(_with_link(drafts), "a file", "Operator")
    _older_row(drafts, {**GOOD, **more})
    assert _is_record(drafts, _change(drafts, how)) and not _is_work(drafts)


OWN = f"judge-{TID.lower()}-r1-claude-code-284cf7ee0756"
OWN_IDS = {("dispatch_id",): OWN, ("worker",): f"reviewer-{OWN}", ("reviewer",): f"reviewer-{OWN}:claude-code",
           ("run_id",): f"run-{TID.lower()}-0123456789ab",
           ("judgement", "judge"): f"reviewer-{OWN}:claude-code", ("judgement", "judged"): f"{TID}#AC1"}


def _at(at, value):
    """A row's fields with `value` at the place `at`."""
    for k in reversed(at):
        value = {k: value}
    return value


def test_these_are_all_the_places_of_own_ids():
    assert set(vl._OWN_IDS) == set(OWN_IDS)


@pytest.mark.parametrize("at", OWN_IDS, ids=".".join)
def test_the_rows_own_ids_name_its_task_and_cite_nothing(drafts, at):
    """Each row has them. Only in its own place and form, and only the id of the row's own task is let pass."""
    sha, one = _head(drafts), OWN_IDS[at]

    def cites(more, links=(), task=TID):
        return vl._may_cite(drafts, sha, {"evidence": ["notes.md"], "task": task, **more}, _rep(1), frozenset(links))
    assert not cites(_at(at, one))
    assert cites(_at(at, one), [f"x/{one}"]) and not cites(_at(at, one), [f"x/{one[1:]}", f"x/{one[:-1]}"])
    for bad in (f"{one} ", f"see {one}", f"{one}/x", f"AC1-{one}", [one], {"x": one}, {one: 1}):
        assert cites(_at(at, bad)), bad
    assert cites({"guidance": one}) and cites({"structured": _at(at, one)}) and cites({".".join(("x", *at)): one})
    for task in ("T-10", "T-90", None, 9, [TID], f"{TID} ", TID.lower(), ""):
        assert cites(_at(at, one), task=task), task
    assert vl._may_cite(drafts, sha, {"evidence": ["notes.md"], **_at(at, one)}, _rep(1), frozenset())


@pytest.mark.parametrize("field", sorted(k for k, in vl._NO_CITATION))
def test_a_field_that_is_not_searched_is_let_pass_only_in_its_own_form(drafts, field):
    """A link may have any name, that of an id included."""
    form = {"id": "V-20260101-00000001", "ts": "2026-01-01T00:00:00Z", "task": TID, "ac_digest": "0" * 12,
            "revision": "0" * 40, "outcome": "green", "verdict": "green",
            "evidence_sha256": {"notes.md": "0" * 64}}[field]
    name = "0" * 64 if isinstance(form, dict) else form.lower()
    links, sha = frozenset({"0", name, f"x{name}"}), _head(drafts)
    assert not vl._may_cite(drafts, sha, {"evidence": ["notes.md"], field: form}, _rep(1), links)
    for bad in (f"{form} ", f"x{form}") if isinstance(form, str) else ({"notes.md": "0"},):
        assert vl._may_cite(drafts, sha, {"evidence": ["notes.md"], field: bad}, _rep(1), links)
    for bad in [form], {"x": form}, {str(form): 1}:                 # round 9: not the field's own value
        assert vl._may_cite(drafts, sha, {"evidence": ["notes.md"], field: bad}, _rep(1), links), bad


TWICE = {
    "evidence": f'{{"evidence": ["{_rep(1)}"], "evidence": ["notes.md"]}}',
    "nested": f'{{"evidence": ["notes.md"], "structured": {{"x": "{_rep(1)}", "x": "y"}}}}',
    "in-a-list": f'{{"evidence": ["notes.md"], "x": [[{{"y": "{FOLDER}", "\\u0079": 1}}]]}}',
    "same-value": '{"evidence": ["notes.md"], "ac": 1, "ac": 1}',
}


@CHANGES
@pytest.mark.parametrize("line", TWICE.values(), ids=TWICE)
def test_an_earlier_line_that_names_a_field_twice_may_cite_it(drafts, line, how):
    assert vl._parse(line) is not None and vl._parse_exact(line) is None
    _put(drafts, str(vl.VERDICTS), line + "\n")
    _commit(drafts, "sweep", "Operator")
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


@DROPS
def test_a_later_line_that_names_a_field_twice_may_cite_the_dropped_report(drafts, how):
    sha = _change(drafts, how)
    assert _is_record(drafts, sha)
    _later_line(drafts, TWICE["evidence"])
    assert not _is_record(drafts, sha) and _is_work(drafts)


def test_a_line_of_the_commit_itself_that_names_a_field_twice_is_work(drafts):
    _verdict(drafts, 1, "final\n")
    f = drafts / vl.VERDICTS
    f.write_text(f.read_text().replace("{", '{"evidence":["x"],', 1))
    assert vl._is_verdict(json.loads(f.read_text()))
    assert not _is_record(drafts, _commit(drafts, f"{TID}: verdict", JUDGE)) and _is_work(drafts)


@CHANGES
def test_an_ignored_link_in_a_directory_that_a_row_cites_may_be_the_report(drafts, how):
    """Git holds the directory for one file in it, and says nothing of the link the reviewer read there."""
    _put(drafts, "docs/x.md", "x\n")
    _put(drafts, ".gitignore", "docs/current.md\n")
    _commit(drafts, "docs", "Operator", "docs", ".gitignore")
    (drafts / "docs/current.md").symlink_to(Path("..", _rep(1)))
    _older_row(drafts, {"evidence": ["docs"], "evidence_sha256": {}})
    assert not vl._links_ever(drafts, _head(drafts))
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


@WHAT
@pytest.mark.parametrize("path", [*NOT_THERE.values(), *SPELLINGS.values()], ids=[*NOT_THERE, *SPELLINGS])
def test_a_text_that_is_only_a_name_in_the_hashes_is_asked_the_same(drafts, path, what):
    _put(drafts, "docs/x.md", "")
    _commit(drafts, "a folder", "Operator", "docs")
    _older_row(drafts, {"evidence": ["notes.md"], "evidence_sha256": {"notes.md": "0" * 64, path: "0" * 64}})
    assert not _is_record(drafts, _rewrite_or_drop(drafts, what)) and _is_work(drafts)


@CHANGES
def test_a_withdrawn_register_on_an_unreached_branch_is_work_by_its_citation_too(drafts, monkeypatch, how):
    """The case of `test_a_row_withdrawn_before_the_judges_commit_...` with the register's own check (Rewritten)
    taken out of the way, so that only the citation in the row of A can say it."""
    _git(drafts, "checkout", "-q", "-b", "side")
    _verdict(drafts, 1, None)
    cites = _commit(drafts, f"{TID}: verdict", JUDGE)
    row = vl._parse_exact((drafts / vl.VERDICTS).read_text())
    assert vl._may_cite(drafts, cites, row, _rep(1), frozenset())
    assert not vl._may_cite(drafts, cites, row, _rep(2), frozenset())
    (drafts / vl.VERDICTS).unlink()
    _commit(drafts, "withdraw", "Operator")
    _hand_row(drafts, 1, "final\n") if how == "rewritten" else (_drop(drafts, 1, how), _hand_row(drafts, 2, "final\n"))
    sha = _commit(drafts, f"{TID}: verdict", JUDGE)
    _git(drafts, "checkout", "-q", "-")
    c = next(x for x in vl._every_commit(drafts) if x.sha == sha)
    with pytest.raises(vl.Rewritten):
        list(vl._versions(drafts, vl.VERDICTS, sha))
    real = vl._versions

    def one_row(root, rel, tip):            # what the walk says of A, and nothing of B
        return iter([v for v in _until(real(root, rel, tip)) if v.sha == cites])
    monkeypatch.setattr(vl, "_versions", one_row)
    changes = vl._changes(drafts, sha)
    mine = [x for x in changes if x.path == _rep(1)]
    assert mine and vl._judge_rewrites_its_own_evidence(drafts, c, changes, mine) is False
    monkeypatch.setattr(vl, "_may_cite", lambda *a: False)
    assert vl._judge_rewrites_its_own_evidence(drafts, c, changes, mine) is True


def _until(versions):
    try:
        yield from versions
    except vl.Rewritten:
        return


@pytest.mark.parametrize("path, record", [("notes.md", True), ("docs/x.md", True), ("a/project/notes.md", False)])
def test_a_plain_citation_of_something_else_in_a_project_below_the_top(below, path, record):
    """Paths are the project's, not the repository's: the other way round, every citation would refuse."""
    _put(below, "docs/x.md", "x\n")
    _commit(below, "a file", "Operator", "docs")
    _older_row(below, {"evidence": [path], "evidence_sha256": {}, "structured": {"location": [path]}})
    assert _is_record(below, _below_commit(below)) is record and _is_work(below) is not record


# ── round 7: a vote writes the paths it looked at into many fields ───────────

def _vote_row(task, folder=None, n=3, crops=True):
    """A row as the verdict/1 recorder writes it (T-5303 on our ledger): each image's path in five fields, two with
    its region, and the path of a crop that is never committed."""
    folder = folder or f"{vl.REPORT_DIR}/{task}"
    did = f"judge-{task.lower()}-r5-claude-code-937e488ccdf2"
    items, said = [], []
    for i in range(n):
        image, region = f"{folder}/home-header@{i}-{did}.png", " region 0,0,1024,166"
        items.append({"kind": "image", "evidence": f"image: {image}{region}", "image": image,
                      "location": f"{image}{region}", "region": [0, 0, 1024, 166], "result": "ok",
                      **({"crop": image.replace(".png", "-0_0_1024_166-crop.png")} if crops else {})})
        said.append(f"image: {image}{region}")
    report = f"{vl.REPORT_DIR}/{task}/AC1-{did}.md"
    return {"id": "V-20261121-00000001", "task": task, "ac": 1, "format": "verdict/1", "dispatch_id": did,
            "evidence": [report], "evidence_sha256": {report: "0" * 64},
            "check": {"criteria": {"1": {"items": items}}, "seat_record": f"/srv/project/.context/dispatch/{did}"},
            "structured": {"criterion": {"evidence": said, "guidance": ".context/reviews/runs.jsonl:3 has the run"}},
            "judgement": {"evidence": [report]}}


def _vote_files(root, row):
    """What the row names, but for its crops, as the seat's commit holds it."""
    for rel in [*row["evidence"], *(i["image"] for i in row["check"]["criteria"]["1"]["items"])]:
        _put(root, rel, "x\n")


def _add_vote(root, row):
    _vote_files(root, row)
    return _later_line(root, json.dumps(row))


@CHANGES
@pytest.mark.parametrize("task", ["T-10", "T-90"])
def test_an_earlier_vote_on_another_task_does_not_matter(drafts, task, how):
    _add_vote(drafts, _vote_row(task))
    assert _is_record(drafts, _change(drafts, how)) and not _is_work(drafts)


@CHANGES
@pytest.mark.parametrize("crops", [True, False])
def test_an_earlier_vote_on_the_same_task_may_cite_it(drafts, crops, how):
    """Round 8: it names its task in many fields, whatever files it looked at."""
    _add_vote(drafts, _vote_row(TID, crops=crops))
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


def test_the_field_case_with_a_later_vote_on_another_task_stays_a_record(drafts):
    """ring20's 14734e388 empties an AC1 no row cites; any vote recorded since ended the exception in round 6."""
    sha = _ring20(drafts)
    _add_vote(drafts, _vote_row("T-10"))
    assert _is_record(drafts, sha) and not _is_work(drafts)


@CHANGES
@pytest.mark.parametrize("task", ["T-10", TID])
@pytest.mark.parametrize("text", [vl.REPORT_DIR, f"see {vl.REPORT_DIR}/", FOLDER, "reports/current.md"])
def test_an_earlier_vote_that_also_names_a_folder_or_link_may_cite_it(drafts, task, text, how):
    row = _vote_row(task, crops=False)
    row["structured"]["criterion"]["evidence"].append(text)
    _add_vote(_with_link(drafts), row)
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


@DROPS
@pytest.mark.parametrize("text", [vl.REPORT_DIR, FOLDER, "reports/current.md"])
def test_a_later_vote_that_names_a_folder_or_link_may_cite_the_dropped_report(drafts, text, how):
    sha = _change(_with_link(drafts), how)
    row = _vote_row("T-10")
    row["structured"]["criterion"]["evidence"].append(text)
    _add_vote(drafts, row)
    assert not _is_record(drafts, sha) and _is_work(drafts)


# ── round 8: one blunt rule for text outside the evidence ────────────────────

def _rows_that_name_nothing():
    """Every text of NOT_NAMED, in guidance and in nested text, a row for each: one that cites would refuse."""
    return "".join(json.dumps({**GOOD, **PLACES[p](t)}) + "\n" for t in NOT_NAMED.values() for p in ("guidance", "nested"))


@CHANGES
def test_earlier_rows_that_name_nothing_of_the_report_do_not_matter(drafts, how):
    _with_link(drafts)
    _put(drafts, str(vl.VERDICTS), _rows_that_name_nothing())
    _commit(drafts, "sweep", "Operator")
    assert _is_record(drafts, _change(drafts, how)) and not _is_work(drafts)


@DROPS
def test_later_rows_that_name_nothing_of_the_report_do_not_matter(drafts, how):
    sha = _change(_with_link(drafts), how)
    _later_line(drafts, _rows_that_name_nothing().rstrip("\n"))
    assert _is_record(drafts, sha) and not _is_work(drafts)


@pytest.mark.parametrize("text", [v for k, v in NOT_NAMED.items() if k.startswith("limit-")])
def test_known_limit_what_is_not_seen_outside_the_evidence(drafts, text):
    """In the evidence fields each of these still counts."""
    sha = _head(_with_link(drafts))
    assert vl._may_cite(drafts, sha, {"evidence": [text]}, _rep(1), vl._links_ever(drafts, sha))


def _review5(root, link, file=None):
    """A link to the report that only its name shows, beside a file whose name begins like it."""
    _link(root, link, _rep(1))
    if file:
        _put(root, file, "x\n")
    _commit(root, "a link", "Operator", "reports" if file else ".context/reviews")


REVIEW5 = {
    "pattern-to-a-link-in-another-task": ((f"{vl.REPORT_DIR}/T-10/current.md",), f"{vl.REPORT_DIR}/T-10/cur*.md"),
    "link-named-like-a-part": (("reports/current (1)", "reports/current"), "reports/current (1)"),
    "link-named-like-an-anchor": (("reports/current#2", "reports/current"), "reports/current#2"),
    "link-named-like-a-line": (("reports/current:2", "reports/current"), "reports/current:2"),
}
FOUND5 = pytest.mark.parametrize("made, text", REVIEW5.values(), ids=REVIEW5)


@CHANGES
@FOUND5
@TWO_PLACES
def test_what_the_fifth_review_found_may_cite_it_in_an_earlier_row(drafts, made, text, place, how):
    _review5(drafts, *made)
    _older_row(drafts, {**GOOD, **place(text)})
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


@DROPS
@FOUND5
@TWO_PLACES
def test_what_the_fifth_review_found_may_cite_it_in_a_later_row(drafts, made, text, place, how):
    _review5(drafts, *made)
    sha = _change(drafts, how)
    assert _is_record(drafts, sha)
    _later_line(drafts, json.dumps({**GOOD, **place(text)}))
    assert not _is_record(drafts, sha) and _is_work(drafts)


def test_a_long_text_does_not_hold_up_the_rule(drafts):
    sha, began = _head(drafts), time.monotonic()
    for part in ("#", ":1", "(", " ", ".context/", ".context/*", "image: "):
        vl._may_cite(drafts, sha, {**GOOD, "guidance": f"{FOLDER} " + part * 5000 + "x"}, _rep(1), frozenset())
    assert time.monotonic() - began < 20


# ── round 9: what the sixth review found ─────────────────────────────────────

#: An id in the form of an own id that is not one: elsewhere under `judgement`, or of another task than the row's.
NOT_OWN = {
    "judgement-note": {"task": "T-10", "judgement": {"notes": {"references": [f"{TID}#AC1"]}}},
    "judgement-evidence": {"task": TID, "judgement": {"evidence": [f"{TID}#AC1"]}},
    "judgement-guidance": {"task": TID, "judgement": {"guidance": f"{TID}#AC1"}},
    "judgement-field-name": {"task": TID, "judgement": {f"{TID}#AC1": 1}},
    "judgement-judge-in-a-list": {"task": TID, "judgement": {"judge": [f"reviewer-{OWN}"]}},
    "field-name-below-an-id": {"task": TID, "dispatch_id": {OWN: 1}},
    "judged-another-task": {"task": "T-10", "judgement": {"judged": f"{TID}#AC1"}},
    "judged-without-a-task": {"task": None, "judgement": {"judged": f"{TID}#AC1"}},
    "judged-with-a-malformed-task": {"task": f"{TID} x", "judgement": {"judged": f"{TID}#AC1"}},
    "dispatch-with-another-task": {"task": "T-10", "dispatch_id": f"judge-t-10-r1-{TID.lower()}-284cf7ee0756"},
    "reviewer-with-another-task": {"task": "T-10", "reviewer": f"reviewer-judge-t-10-r1-284cf7ee0756:{TID.lower()}"},
}
#: Text that names the report's task or name in characters that look the same, or right after an escape.
B, LS = "\\", "\u200b"
LOOKS = {
    **{f"dash-{ord(d):04x}": f"relied on AC1-{DID}".replace("-", d)
       for d in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d"},
    "task-with-a-dash": f"see {TID}".replace("-", "\u2011"),
    "folder-of-the-task-with-a-dash": f"evidence/{TID}".replace("-", "\u2013"),
    **{f"no-width-{ord(z):04x}": f"see T-{z}{TID[2:]}" for z in "\u200b\u200c\u200d\u2060\ufeff"},
    "no-width-in-the-folder": f".context/re{LS}views/evidence",
    "no-width-before": f"x{LS}{TID}", "no-width-after": f"{TID}{LS}0",
    "link-with-a-dash": "see the\u2011link.md", "link-with-no-width": f"see the-{LS}link.md",
    **{f"escape-{c}": f"done.{B}{c}{TID} next" for c in "nrt"}, "two-backslashes": f"done.{B}{B}n{TID}",
    "escape-and-no-width": f"done.{B}n{LS}{TID}", "escape-and-dash": f"{B}nT\u2011{TID[2:]}",
}
BOTH = {**NOT_OWN, **{k: {"guidance": t} for k, t in LOOKS.items()}}
FOUND6 = pytest.mark.parametrize("more", BOTH.values(), ids=BOTH)


def _with_dash_link(root):
    _link(root, "reports/the-link.md", _rep(1))
    _commit(root, "a link", "Operator", "reports")
    return root


@CHANGES
@FOUND6
def test_what_the_sixth_review_found_may_cite_it_in_an_earlier_row(drafts, more, how):
    """`rewritten` is cited by the row beside it; the other two by none."""
    _older_row(_with_dash_link(drafts), {**GOOD, **more})
    assert not _is_record(drafts, _change(drafts, how)) and _is_work(drafts)


@DROPS
@FOUND6
def test_what_the_sixth_review_found_may_cite_it_in_a_later_row(drafts, more, how):
    sha = _change(_with_dash_link(drafts), how)
    assert _is_record(drafts, sha)
    _later_line(drafts, json.dumps({**GOOD, **more}))
    assert not _is_record(drafts, sha) and _is_work(drafts)


def test_a_link_whose_own_name_has_such_characters_is_found_in_either_spelling(drafts):
    links = frozenset({"reports/the\u2011li\u200bnk.md"})
    for text in ("the-link.md", "the\u2011li\u200bnk.md", "the\u2013link.md"):
        assert vl._may_cite(drafts, _head(drafts), {**GOOD, "guidance": text}, _rep(1), links), text


@CHANGES
def test_such_characters_alone_do_not_cite_it(drafts, how):
    """The bound: another task in these spellings, and a dash or an escape in plain text."""
    said = f"T\u201190 and T-10{B}nfine \u2014 no{LS}thing{B}there"
    _older_row(_with_dash_link(drafts), {**GOOD, "guidance": said})
    assert _is_record(drafts, _change(drafts, how)) and not _is_work(drafts)


@CHANGES
@pytest.mark.parametrize("said, record", [("see the notes", True), ("see the-link.md", False)], ids=["no-link", "link"])
def test_an_earlier_row_that_names_only_a_link_beside_its_own_ids_cites_the_report(drafts, said, record, how):
    """The ids are let pass, the name of the link beside them is not."""
    row = {**GOOD, "id": "V-20260101-00000001", "task": TID, "guidance": said}
    for at, value in OWN_IDS.items():
        row[at[0]] = {**row.get(at[0], {}), at[1]: value} if at[1:] else value
    _older_row(_with_dash_link(drafts), row)
    assert _is_record(drafts, _change(drafts, how)) is record and _is_work(drafts) is not record


# ── T-6019: a link's name counts only as a whole part of a path ──────────────

#: The names of the links in the history of the project that ran the field check on its commit 14734e388.
FIELD_LINKS = ("repo", "tsc", "esbuild", "js-yaml", "LATEST.md", "LATEST.yaml", "LATEST-CRON.yaml", "ccwww",
               "claude-collective-design", "framework-mcp-manifest.json")
#: The first three are texts of its rows, which have nothing to do with a report.
NO_LINK = ("repoint them at a public https endpoint", "a public dns repoint", "docs/reports/T-3188-risk-matrix.md:36",
           "repository", "the repos", "x-repo", "repo-x", "repo.git", "my.repo", "repo2", "2repo", "r\u00e9po \u00e9repo",
           "LATEST.md.bak", "OLD-LATEST.md", "tsconfig", "js-yaml-types", "x\u2011repository")
LINK = ("repo", "see repo/x", "see x/repo", "`repo`", "(repo)", "repo:3", "repo#3", "_repo_", "repo\u2014", "\u2014repo",
        "\u201crepo\u201d", "the repo, twice", "Repo", "x\\repo", "repository of the repo", "done.\\nrepo", "x\u200brepo",
        "re\u200bpo", "read LATEST.md", "latest.md:3", "js\u2011yaml", "js\u2014yaml\u2014", "LATEST\u2013CRON.yaml")


@pytest.mark.parametrize("text, cites", [(t, False) for t in NO_LINK] + [(t, True) for t in LINK])
def test_the_name_of_a_link_counts_only_as_a_whole_part_of_a_path(text, cites):
    may = vl._mentions(_rep(1), frozenset(f"x/{vl._folded(n)}" for n in FIELD_LINKS))
    assert may(text, False) is cites
    assert not vl._mentions(_rep(1), frozenset())(text, False), "another rule finds it"


def test_a_link_whose_name_is_not_text_may_be_in_every_text():
    assert vl._mentions(_rep(1), frozenset({"", "repo"}))("x", False)


@pytest.mark.parametrize("text", ["see repo.", "read LATEST.md."])
def test_known_limit_a_full_stop_right_after_the_name_of_a_link(text):
    """As asked for: a `.` is no boundary, else `LATEST.md.bak` would name `LATEST.md`."""
    assert not vl._mentions(_rep(1), frozenset({"repo", "latest.md"}))(text, False)


def _with_field_links(root):
    for n in FIELD_LINKS:
        _link(root, f"links/{n}", "elsewhere")
    _commit(root, "links", "Operator", "links")
    return root


@CHANGES
@pytest.mark.parametrize("said, record", [(NO_LINK[:4], True), (("see repo/x",), False)], ids=["words", "link"])
def test_an_earlier_row_with_the_words_of_the_field_does_not_matter(drafts, said, record, how):
    row = {**GOOD, "guidance": said[0], "ac_text": said[-1],
           "structured": {"counter_search": {"searched": list(said), "found": said[0]}},
           "check": {"criteria": {"1": {"items": [{"location": t} for t in said]}}}}
    _older_row(_with_field_links(drafts), row)
    assert _is_record(drafts, _change(drafts, how)) is record and _is_work(drafts) is not record


@DROPS
@pytest.mark.parametrize("said, record", [("a public dns repoint", True), ("see `repo`", False)], ids=["words", "link"])
def test_a_later_row_with_the_words_of_the_field_does_not_matter(drafts, said, record, how):
    sha = _change(_with_field_links(drafts), how)
    _later_line(drafts, json.dumps({**GOOD, "guidance": said}))
    assert _is_record(drafts, sha) is record and _is_work(drafts) is not record
