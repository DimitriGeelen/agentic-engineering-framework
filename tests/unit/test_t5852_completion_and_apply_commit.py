"""T-5852 — the framework commits the completion row and what `verdict apply` writes.

832 (be.115): after T-5683 the judge committed its verdict rows, but review-completions.jsonl stayed
dirty (the runtime signs the completion AFTER the worker's last commit) and `verdict apply` left
applied.jsonl and the ticked task file for the consumer to commit by hand.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import verdict_ledger as vl  # noqa: E402
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401
from t3580_judge_cli_test import TID, _cli, repo  # noqa: E402,F401
from t3580_round2_test import _commit_as, _dispatch, _task_file  # noqa: E402
from t3580_round3_test import _record, _run_worker, prod, rtrepo  # noqa: E402,F401


def _git(root, *a):
    return subprocess.run(["git", *a], cwd=root, capture_output=True, text=True, check=True).stdout


def _dirty(root, *paths):
    """Uncommitted paths. The host-local lock and signing key, which a real project gitignores
    (the fixture has no .gitignore), are not evidence of a missed commit."""
    return _git(root, "status", "--porcelain", "-uall", "--", *(paths or (".",)),
                ":(exclude).context/locks", ":(exclude).context/secrets")


def _files(root, rev="HEAD"):
    return set(_git(root, "show", "--name-only", "--format=", rev).split())


def _refusing_hook(root):
    h = root / ".git" / "hooks" / "pre-commit"
    h.parent.mkdir(exist_ok=True)
    h.write_text("#!/bin/sh\necho 'refused by test hook' >&2\nexit 1\n")
    h.chmod(0o755)
    return h


def _green(root, did="rv-1"):
    """A completed review dispatch whose rows are all committed; the task file is clean."""
    _dispatch(root, did)
    _record(root, did)
    _commit_as(root, f"reviewer-{did}")
    rt.finish(root, did)
    assert vl.commit_completion(did, TID, root)[1] == ""


# ── the completion row ───────────────────────────────────────────────────────

def test_real_run_sh_leaves_the_review_ledgers_committed(rtrepo):
    did, wdir, out = _run_worker(rtrepo)
    assert len(vl._completions_for(rtrepo, did)) == 1, out + (wdir / "stderr.log").read_text()
    assert _dirty(rtrepo, ".context/reviews/") == ""
    assert _git(rtrepo, "log", "-1", "--format=%an|%s").strip() == \
        f"reviewer-{did}|{TID}: review completion ({did})"
    assert vl.audit(rtrepo)[0] == 0
    r = _cli(rtrepo, "apply", TID)                       # the verdict still counts
    assert r.returncode == 0 and [t["ac"] for t in json.loads(r.stdout)["ticked"]] == [1]


def test_seat_that_left_no_verdict_still_has_its_registers_committed(prod):
    _dispatch(prod, "rv-1")
    rt.finish(prod, "rv-1")
    assert vl.commit_completion("rv-1", TID, prod)[1] == ""
    assert _dirty(prod, ".context/reviews/") == ""


def test_completion_commit_takes_no_verdict_row_and_no_other_file(prod):
    """A verdict row counts by its introducing commit: another seat's must not be swept in."""
    _dispatch(prod, "rv-1")
    rt.finish(prod, "rv-1")
    _dispatch(prod, "rv-2")
    _record(prod, "rv-2")                                # appended, not committed yet
    (prod / "notes.md").write_text("someone else's edit\n")
    assert vl.commit_completion("rv-1", TID, prod)[1] == ""
    assert _files(prod) <= {str(p) for p in vl._COMPLETION_PATHS}
    for p in (str(vl.VERDICTS), str(vl.RECORDED), "notes.md"):
        assert _dirty(prod, p), p
    assert _git(prod, "diff", "--cached", "--name-only") == ""


def test_completion_already_carried_by_a_parallel_commit_is_no_error(prod):
    _dispatch(prod, "rv-1")
    rt.finish(prod, "rv-1")
    assert vl.commit_completion("rv-1", TID, prod)[0]
    head = _git(prod, "rev-parse", "HEAD")
    assert vl.commit_completion("rv-1", TID, prod) == ("", "")
    assert _git(prod, "rev-parse", "HEAD") == head
    assert not (prod / vl.COMMIT_ERRORS).exists()


def test_completion_is_committed_when_context_is_gitignored(prod):
    (prod / ".git" / "info" / "exclude").write_text(".context/\n")
    _dispatch(prod, "rv-1")
    rt.finish(prod, "rv-1")
    assert vl.commit_completion("rv-1", TID, prod)[1] == ""
    assert str(vl.COMPLETIONS) in _files(prod)


def test_refused_completion_commit_is_journalled(prod):
    _dispatch(prod, "rv-1")
    rt.finish(prod, "rv-1")
    _refusing_hook(prod)
    sha, err = vl.commit_completion("rv-1", TID, prod)
    assert sha == "" and "refused by test hook" in err and "verdict discard" not in err
    row = vl._read(vl.COMMIT_ERRORS, prod)[-1]
    assert (row["what"], row["dispatch_id"], row["verdict_ids"]) == ("completion", "rv-1", [])


def test_real_run_sh_still_signs_when_the_commit_is_refused(rtrepo):
    """The commit is refused by a hook that lets the worker's own verdict commit through."""
    h = _refusing_hook(rtrepo)
    h.write_text("#!/bin/sh\ngit diff --cached --name-only | grep -q verdicts.jsonl && exit 0\n"
                 "echo 'refused by test hook' >&2\nexit 1\n")
    did, wdir, _out = _run_worker(rtrepo)
    assert (wdir / "finalised").read_text().startswith("signed:")
    log = (wdir / "stderr.log").read_text()
    assert f"NOT COMMITTED: completion of {did}" in log and "refused by test hook" in log


# ── apply ────────────────────────────────────────────────────────────────────

def test_apply_commits_the_applied_log_and_the_task_file_only(prod):
    _green(prod)
    rel = str(_task_file(prod).relative_to(prod))
    (prod / "notes.md").write_text("someone else's edit\n")
    r = _cli(prod, "apply", TID)
    res = json.loads(r.stdout)
    assert r.returncode == 0 and res["ticked"] and "NOT COMMITTED" not in r.stderr
    assert res["commit"] == _git(prod, "rev-parse", "HEAD").strip()
    assert _files(prod) == {str(vl.APPLIED), rel}
    assert _dirty(prod).split() == ["M", "notes.md"]
    assert _git(prod, "diff", "--cached", "--name-only") == ""


def test_the_verdict_survives_its_own_apply_commit(prod):
    """The commit touches the task file, so its author is a producer: never the reviewer."""
    _green(prod)
    vl.apply_and_commit(TID, prod)
    assert "verdict-apply" in vl.producers(prod, TID)
    head = _git(prod, "rev-parse", "HEAD")
    again = vl.apply_and_commit(TID, prod)
    assert not (again["withdrawn"] or again["refused"] or again["recited"] or again["ticked"])
    assert _git(prod, "rev-parse", "HEAD") == head       # nothing changed, nothing committed
    assert vl.audit(prod)[0] == 0


def test_task_file_with_someone_elses_edit_is_left_and_named(prod):
    _green(prod)
    f = _task_file(prod)
    f.write_text(f.read_text() + "\nunfinished note\n")
    r = _cli(prod, "apply", TID)
    rel = str(f.relative_to(prod))
    assert r.returncode == 0 and f"NOT COMMITTED: {rel}" in r.stderr
    assert _files(prod) == {str(vl.APPLIED)}
    assert _dirty(prod).split() == ["M", rel]
    assert "unfinished note" in f.read_text() and "**Reviewer verdict:** green" in f.read_text()


def test_refused_apply_commit_is_loud_and_keeps_the_tick(prod):
    _green(prod)
    _refusing_hook(prod)
    r = _cli(prod, "apply", TID)
    assert r.returncode == 0 and json.loads(r.stdout)["ticked"]
    assert "NOT COMMITTED" in r.stderr and "refused by test hook" in r.stderr
    row = vl._read(vl.COMMIT_ERRORS, prod)[-1]
    assert row["what"] == "apply" and "refused by test hook" in row["error"]
    assert _git(prod, "diff", "--cached", "--name-only") == ""   # nothing left staged


def test_a_withdrawal_is_committed_too(prod):
    _green(prod)
    assert vl.apply_and_commit(TID, prod)["ticked"]
    (prod / "notes.md").write_text("notes v2\n")
    _git(prod, "add", "notes.md")
    subprocess.run(["git", "-c", "user.name=Builder Bot", "-c", "user.email=b@x", "commit", "-qm",
                    f"{TID}: more work"], cwd=prod, check=True)
    res = vl.apply_and_commit(TID, prod)
    assert res["withdrawn"] and res["commit"] and _dirty(prod) == ""
