"""T-5972 — a project declares its own append-only review files in REVIEW_RECORD_FILES.

The case is ring20's: review commits by a shared reviewer identity added an evidence report, whole rows to
the framework's ledgers, and five lines to `.context/reviews/parked-observations.yaml`, a file of their own
tooling. Undeclared, that commit is work and its author a producer, so every row it introduced fails.
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import verdict_ledger as vl  # noqa: E402
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401
from t3580_judge_cli_test import TID, _git, _ident, repo  # noqa: E402,F401
from t3580_round2_test import _dispatch  # noqa: E402
from t3580_round3_test import _head, _record, _why, prod  # noqa: E402,F401

WHO = "reviewer@aef.local"          # the address every reviewer of the project commits with
PARKED = ".context/reviews/parked-observations.yaml"
FIRST = "observations:\n- id: P-1\n  text: first\n"
FIVE = "- id: P-2\n  task: T-9\n  text: second\n  raised: 2026-10-20\n  state: parked\n"
LEDGERS = {str(p) for p in (vl.VERDICTS, vl.RECORDED, vl.COMPLETIONS, vl.DISPATCHES, vl.RUNS, vl.APPLIED)}


def _put(root, rel, text):
    f = root / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)


def _commit(root, message, *paths, who="Operator", email=""):
    env = _ident(who)
    if email:
        env.update(GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_EMAIL=email)
    _git(root, "add", "-A", "--", *paths)
    _git(root, "commit", "-q", "-m", message, env=env)
    return _head(root)


def _declare(root, value=PARKED):
    line = f"REVIEW_RECORD_FILES: {value}\n" if value else ""
    _put(root, ".framework.yaml", f"project_name: fixture\n{line}")
    return _commit(root, "config: review files", ".framework.yaml")


def _changed(root, sha):
    out = subprocess.run(["git", "show", "--format=", "--name-status", sha], cwd=root, capture_output=True,
                         text=True, check=True).stdout
    return dict(reversed(ln.split("\t")) for ln in out.splitlines())


@pytest.fixture
def parked(prod):
    """The project's own file is there already, and so is a first review by the shared identity."""
    _put(prod, PARKED, FIRST)
    _commit(prod, "config: parked observations", PARKED)
    return prod


def _review(root, did="rv-1", extra=None):
    """A review committed whole, as ring20's were; `extra` is {path: content} written beside it."""
    _dispatch(root, did)
    _record(root, did)
    rt.finish(root, did)
    for log in (vl.RUNS, vl.APPLIED):
        with (root / log).open("a") as fh:
            fh.write(f'{{"kind":"note","task":"{TID}"}}\n')
    for rel, text in (extra if extra is not None else {PARKED: FIRST + FIVE}).items():
        _put(root, rel, text)
    return _commit(root, f"{TID}: reviewer verdict", ".context/reviews", who=f"reviewer-{did}", email=WHO)


def _is_work(root, who=WHO):
    found, err = vl.producers_checked(root, TID)
    assert not err
    return bool(vl.is_producer(who, found))


def _by_reviewer(root, files, message=f"{TID}: review"):
    for rel, text in files.items():
        _put(root, rel, text)
    return _commit(root, message, *files, who="reviewer-rv-2", email=WHO)


# ── ring20's case ────────────────────────────────────────────────────────────

def test_the_commit_has_the_shape_of_ring20s(parked):
    got = _changed(parked, _review(parked))
    report = f".context/reviews/evidence/{TID}/AC1-rv-1.md"
    assert set(got) == LEDGERS | {report, PARKED} and got[report] == "A" and got[PARKED] == "M"


def test_undeclared_the_reviewer_is_a_producer_and_its_row_fails(parked):
    _review(parked)
    assert _is_work(parked)
    assert "reviewer-is-producer" in _why(parked)


def test_nor_does_an_honest_row_of_another_review_by_the_same_address(parked):
    """Both of ring20's refusals: the row of the odd commit, and the one an earlier clean review added."""
    _review(parked, "rv-1", extra={})
    assert _why(parked) == ""
    _review(parked, "rv-2")
    refused = [ln for ln in vl.audit(parked)[1] if ln.startswith("FAIL")]
    assert any("introduced by producer" in ln for ln in refused), refused
    assert any("reviewer is producer" in ln for ln in refused), refused
    _declare(parked)
    assert not [ln for ln in vl.audit(parked)[1] if "producer" in ln and "INFO" not in ln]
    assert _why(parked) == ""


def test_declared_afterwards_it_is_not_and_the_row_verifies(parked):
    """The history is as it was; only HEAD declares the file."""
    _review(parked)
    _declare(parked)
    assert not _is_work(parked)
    assert _why(parked) == ""


def test_declared_before_it_is_the_same(parked):
    _declare(parked)
    _review(parked)
    assert not _is_work(parked) and _why(parked) == ""


def test_the_commit_that_creates_the_declared_file(prod):
    _declare(prod)
    _review(prod, extra={PARKED: FIRST})
    assert not _is_work(prod) and _why(prod) == ""


# ── which revision declares ──────────────────────────────────────────────────

def test_a_declaration_withdrawn_at_head_counts_for_nothing(parked):
    _declare(parked)
    _review(parked)
    assert not _is_work(parked)
    _declare(parked, "")
    assert _is_work(parked) and "producer" in _why(parked)


def test_an_uncommitted_declaration_or_an_env_var_counts_for_nothing(parked, monkeypatch):
    _review(parked)
    _put(parked, ".framework.yaml", f"REVIEW_RECORD_FILES: {PARKED}\n")
    monkeypatch.setenv("FW_REVIEW_RECORD_FILES", PARKED)
    assert _is_work(parked)


def test_a_project_below_the_top_of_its_repository(tmp_path):
    top, root = tmp_path / "top", tmp_path / "top" / "app"
    root.mkdir(parents=True)
    _git(top, "init", "-q")
    _put(top, ".framework.yaml", "project_name: another\n")
    _commit(top, "top", ".framework.yaml")
    _declare(root)
    _by_reviewer(root, {PARKED: FIRST})
    assert not _is_work(root)
    _declare(root, "")
    assert _is_work(root)


# ── what is still work ───────────────────────────────────────────────────────

@pytest.mark.parametrize("now", [
    FIRST.replace("first", "changed"), FIRST.replace("first", "changed") + FIVE, FIVE + FIRST, "",
    FIRST + FIVE.rstrip("\n"), FIRST.rstrip("\n") + " more\n" + FIVE,
], ids=["edited", "edited-and-added", "prepended", "emptied", "unfinished-line", "last-line-extended"])
def test_anything_but_whole_added_lines_is_work(parked, now):
    _declare(parked)
    _by_reviewer(parked, {PARKED: now})
    assert _is_work(parked)


def test_an_append_that_finishes_an_unfinished_line_is_work(prod):
    _put(prod, PARKED, "observations:\n- id: P")
    _commit(prod, "config: parked", PARKED)
    _declare(prod)
    _by_reviewer(prod, {PARKED: "observations:\n- id: P-1\n"})
    assert _is_work(prod)


def test_deleting_the_declared_file_is_work(parked):
    _declare(parked)
    (parked / PARKED).unlink()
    _commit(parked, f"{TID}: review", PARKED, who="reviewer-rv-2", email=WHO)
    assert _is_work(parked)


@pytest.mark.parametrize("how", ["executable", "symlink"])
def test_a_declared_path_that_is_no_plain_file_is_work(parked, how):
    _declare(parked)
    f = parked / PARKED
    if how == "executable":
        f.write_text(FIRST + FIVE)
        f.chmod(0o755)
    else:
        f.unlink()
        f.symlink_to("elsewhere\n")
    _commit(parked, f"{TID}: review", PARKED, who="reviewer-rv-2", email=WHO)
    assert _is_work(parked)


@pytest.mark.parametrize("beside", ["notes.md", ".context/reviews/other.yaml"])
def test_another_file_in_the_same_commit_is_work(parked, beside):
    _declare(parked)
    _by_reviewer(parked, {PARKED: FIRST + FIVE, beside: "x\n"})
    assert _is_work(parked)


def test_an_evidence_rewrite_beside_a_declared_append_is_work(parked):
    """T-764's shape: evidence that was there already is written again."""
    _declare(parked)
    _review(parked)
    assert not _is_work(parked)
    _by_reviewer(parked, {f".context/reviews/evidence/{TID}/AC1-rv-1.md": "another answer\n",
                          PARKED: FIRST + FIVE * 2})
    assert _is_work(parked)


def test_a_ledger_rewrite_beside_a_declared_append_is_work(parked):
    _declare(parked)
    _review(parked)
    _by_reviewer(parked, {str(vl.RECORDED): "{}\n", PARKED: FIRST + FIVE * 2})
    assert _is_work(parked)


def test_the_judges_own_commit_holds_no_project_file(parked):
    """`commit_run_end` never writes one, so a commit under that name that does is not its commit."""
    _declare(parked)
    _put(parked, PARKED, FIRST + FIVE)
    _commit(parked, f"{TID}: review", PARKED, who=vl._JUDGE_IDENTITY)
    assert _is_work(parked, vl._JUDGE_IDENTITY)


# ── what may be declared ─────────────────────────────────────────────────────

REFUSED = {
    "lib/notes.yaml": "not under", ".context/project/learnings.yaml": "not under",
    ".context/reviews-other/x.yaml": "not under", ".context/reviews/../working/x.yaml": "plain relative",
    "/abs/.context/reviews/x.yaml": "plain relative", ".context/reviews/*.yaml": "plain relative",
    ".context/reviews//x.yaml": "plain relative", ".context/reviews/": "directory",
    ".context/reviews/mine/": "directory", str(vl.VERDICTS): "framework's own",
    ".context/reviews/restatements.jsonl": "framework's own", ".context/reviews/evidence": "framework's own",
    f".context/reviews/evidence/{TID}/AC1-rv-1.md": "framework's own",
}


def test_unsafe_entries_are_refused_with_a_reason_and_the_audit_says_so(prod):
    _declare(prod, "'" + ", ".join([*REFUSED, PARKED]) + "'")
    ok, bad = vl.declared_record_files(prod)
    assert ok == {PARKED} and [e for e, _ in bad] == list(REFUSED)
    assert all(REFUSED[e] in why for e, why in bad), bad
    text = "\n".join(vl.audit(prod)[1])
    assert "INFO review record files declared" in text and PARKED in text
    assert all(f"WARN REVIEW_RECORD_FILES entry {e!r} ignored" in text for e in REFUSED)


@pytest.mark.parametrize("path", ["docs/notes.yaml", ".context/reviews/restatements.jsonl"])
def test_a_refused_entry_exempts_nothing(prod, path):
    _declare(prod, path)
    _by_reviewer(prod, {path: "{}\n"})
    assert _is_work(prod)
