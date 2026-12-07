"""T-5586: the pull-request process comment counts a review only when a verdict exists for that
pull request at its current head commit.

A verdict row keyed only by the task the pull request's issue maps to is not evidence that this
pull request was reviewed. Hermetic: reuses the T-5396 gh stub (no network, no skips).
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import issues  # noqa: E402
from t5396_pr_process_comment_test import env, pr, set_prs, get_prs, sync  # noqa: E402,F401

HEAD = "a" * 40
OLD = "b" * 40


def write_verdicts(project: Path, rows):
    d = project / ".context" / "reviews"
    d.mkdir(parents=True, exist_ok=True)
    (d / "verdicts.jsonl").write_text(
        "".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows))


def row(**kw):
    base = {"task": "T-5301", "ac": 1, "outcome": "green"}
    base.update(kw)
    return base


def comment_step(stub, n=7):
    body = next(c["body"] for p in get_prs(stub) if p["number"] == n for c in p["comments"])
    return "Review in progress" in body


def run(env_tuple, verdicts, head=HEAD):
    e, stub, _ = env_tuple
    project = Path(e["PROJECT_ROOT"])
    if verdicts is not None:
        write_verdicts(project, verdicts)
    p = pr(7, checks=[{"__typename": "CheckRun", "name": "PR checks", "status": "COMPLETED",
                       "conclusion": "SUCCESS"}])
    if head is not None:
        p["headRefOid"] = head
    set_prs(stub, [p])
    r = sync(e)
    assert r.returncode == 0, r.stderr
    return comment_step(stub)


# ── reproduction: a task-only verdict must not mark the pull request reviewed ──

def test_task_only_verdict_does_not_count(env):
    assert run(env, [row()]) is False


def test_verdict_for_another_pr_does_not_count(env):
    assert run(env, [row(pr=8, pr_head=HEAD)]) is False


def test_verdict_for_an_older_head_does_not_count(env):
    assert run(env, [row(pr=7, pr_head=OLD)]) is False


def test_verdict_for_another_task_does_not_count(env):
    assert run(env, [row(task="T-9999", pr=7, pr_head=HEAD)]) is False


# ── fail closed ──

def test_missing_head_is_not_reviewed(env):
    assert run(env, [row(pr=7, pr_head=HEAD)], head=None) is False


@pytest.mark.parametrize("bad", ["", "zz" * 20, "abc", None, 7])
def test_unreadable_head_is_not_reviewed(env, bad):
    assert run(env, [row(pr=7, pr_head=bad)], head=bad if isinstance(bad, str) else None) is False


def test_short_prefix_head_does_not_count(env):
    assert run(env, [row(pr=7, pr_head=HEAD[:12])]) is False


def test_torn_and_non_object_rows_are_ignored(env):
    assert run(env, ['{"task": "T-53', "[1, 2]", '"str"']) is False


def test_unreadable_ledger_is_not_reviewed(env, monkeypatch):
    e, _, _ = env
    d = Path(e["PROJECT_ROOT"]) / ".context" / "reviews"
    d.mkdir(parents=True)
    (d / "verdicts.jsonl").mkdir()  # a directory: the read fails
    monkeypatch.setenv("PROJECT_ROOT", e["PROJECT_ROOT"])
    assert issues._review_row("T-5301", 7, HEAD) is False


# ── negative controls: a correctly bound verdict still counts ──

def test_bound_verdict_counts(env):
    assert run(env, [row(pr=7, pr_head=HEAD)]) is True


def test_bound_verdict_head_case_insensitive(env):
    assert run(env, [row(pr=7, pr_head=HEAD.upper())]) is True


def test_bound_verdict_pr_as_string_counts(env):
    assert run(env, [row(pr="7", pr_head=HEAD)]) is True


def test_gh_list_requests_head_field():
    assert "headRefOid" in issues._PR_LIST_FIELDS
