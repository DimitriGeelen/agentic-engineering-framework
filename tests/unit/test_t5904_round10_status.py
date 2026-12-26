"""T-5904 round 10 — `verdict status` names the later commits of the task that did not make its green stale: M5 (task
file). What it lists is tested in test_t5904_round10_answers.py."""
from __future__ import annotations

import subprocess

from _review_runtime import hermetic_review_env  # noqa: F401  (autouse)
from t3580_judge_cli_test import TID, repo  # noqa: F401
from t3580_round3_test import prod  # noqa: F401
from t4779_stale_review_release_test import _reviewed, _task_commit

from lib import verdict_ledger as vl


def test_status_lists_the_commits_that_were_not_counted(prod):
    _reviewed(prod)
    many = {f".context/working/{i}": "1\n" for i in range(7)}
    _task_commit(prod, many, f"{TID}: records")
    _task_commit(prod, {"src/other.py": "1\n"}, "T-3: unrelated")
    head = subprocess.run(["git", "rev-parse", "HEAD~1"], cwd=prod, capture_output=True, text=True).stdout[:9]
    got = vl.status(TID, 1, prod)["criteria"][0]
    assert got["outcome"] == vl.VALID_GREEN
    said = got["reason"]
    assert f"commit(s) of {TID} since the reviewed revision not counted: {head} (.context/working/0, " in said
    assert "and 2 more)" in said and "src/other.py" not in said


def test_status_lists_a_release_of_the_task(prod):
    _reviewed(prod)
    _task_commit(prod, {"dist/notes.md": "notes v1\n"}, f"{TID}: release 1")
    _task_commit(prod, {"src/other.py": "1\n"}, "T-3: unrelated")
    got = vl.status(TID, 1, prod)["criteria"][0]
    assert got["outcome"] == vl.VALID_GREEN
    head = subprocess.run(["git", "rev-parse", "HEAD~1"], cwd=prod, capture_output=True, text=True).stdout[:9]
    assert f"since the reviewed revision not counted: {head} (dist/notes.md), " in got["reason"]


def test_status_lists_them_also_when_all_that_ships_is_as_reviewed(prod):
    _reviewed(prod)
    _task_commit(prod, {"notes.md": "other\n"}, f"{TID}: there")
    _task_commit(prod, {"notes.md": "notes v1\n"}, f"{TID}: and back")
    got = vl.status(TID, 1, prod)["criteria"][0]
    assert got["outcome"] == vl.VALID_GREEN and got["reason"].count("(notes.md)") == 2
