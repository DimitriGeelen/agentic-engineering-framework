"""T-5904 round 11 — the settings every git read has, and what `verdict status` says of the commits it passed over:
N2, N4 (task file)."""
from __future__ import annotations

import subprocess

import pytest

from _review_runtime import hermetic_review_env  # noqa: F401  (autouse)
from t3580_judge_cli_test import TID, repo  # noqa: F401
from t3580_round3_test import prod  # noqa: F401
from t4779_stale_review_release_test import _reviewed, _task_commit

from lib import commit_records
from lib import verdict_ledger as vl


@pytest.mark.parametrize("key", ["core.commitGraph", "core.precomposeUnicode"])
def test_the_setting_is_forced(prod, monkeypatch, key):
    """Over the repository's own, one given in the environment, and one of `git -c`."""
    def ask() -> str:
        return subprocess.run(["git", "config", "--get", key], cwd=prod, env=commit_records.env(), capture_output=True,
                              text=True).stdout.strip()
    subprocess.run(["git", "config", key, "true"], cwd=prod, check=True)
    assert ask() == "false"
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", key)
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "true")
    assert ask() == "false"
    monkeypatch.setenv("GIT_CONFIG_PARAMETERS", f"'{key}=true'")
    assert ask() == "false"


def test_status_lists_commits_that_only_name_the_task_apart(prod):
    _reviewed(prod)
    _task_commit(prod, {".context/working/x": "1\n"}, f"{TID}: records")
    _task_commit(prod, {"src/other.py": "1\n"}, f"T-3: beside {TID}")
    _task_commit(prod, {"src/third.py": "1\n"}, "T-3: unrelated")
    own, other = (subprocess.run(["git", "rev-parse", f"HEAD~{n}"], cwd=prod, capture_output=True,
                                 text=True).stdout[:9] for n in (2, 1))
    got = vl.status(TID, 1, prod)["criteria"][0]
    assert got["outcome"] == vl.VALID_GREEN
    of, names = got["reason"].split("; ")[-2:]
    assert f"commit(s) of {TID} since the reviewed revision not counted: {own} (.context/working/x)" in of
    assert names == f"1 commit(s) that only name {TID} since the reviewed revision not counted: {other} (src/other.py)"
    assert "src/third.py" not in got["reason"]


def test_status_lists_a_commit_on_a_register_alone(prod):
    """Round 11b: such a commit is passed over, and said."""
    path = ".context/project/learnings.yaml"
    _reviewed(prod)
    _task_commit(prod, {path: "learnings:\n- id: L-1\n"}, f"{TID}: learning")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=prod, capture_output=True, text=True).stdout[:9]
    got = vl.status(TID, 1, prod)["criteria"][0]
    assert got["outcome"] == vl.VALID_GREEN
    assert f"commit(s) of {TID} since the reviewed revision not counted: {sha} ({path})" in got["reason"]


def test_status_says_when_there_is_no_memory(prod, monkeypatch):
    _reviewed(prod)

    def none(*a):
        raise MemoryError
    monkeypatch.setattr(vl, "disregarded", none)
    got = vl.status(TID, 1, prod)["criteria"][0]
    assert got["outcome"] == vl.VALID_GREEN and "not enough memory to read the commits" in got["reason"]
