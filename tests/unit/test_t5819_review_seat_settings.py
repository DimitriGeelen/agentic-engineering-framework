"""T-5819: the `verdict record` line a review seat is told to run names an fw that exists.

`record_command` hard-coded `bin/fw`. A vendored project has only `.agentic-framework/bin/fw`, so
its seats were given a line that cannot run. (The allow rules for the seat's settings are not
tested here: they wait on lib/verdict_ledger.py, which pins that file's exact content.)"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE / "lib"))

from lib.reviewer import judge_cli  # noqa: E402

TID = "T-9200"


def _project(tmp_path: Path, vendored: bool) -> Path:
    fw = tmp_path / (".agentic-framework/bin/fw" if vendored else "bin/fw")
    fw.parent.mkdir(parents=True)
    fw.write_text("#!/bin/sh\n")
    if not vendored:
        (tmp_path / "FRAMEWORK.md").write_text("x\n")
    return tmp_path


@pytest.mark.parametrize("vendored", [True, False])
def test_the_brief_names_an_fw_this_project_has(tmp_path, monkeypatch, vendored):
    root = _project(tmp_path, vendored)
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    brief = judge_cli._build_brief(TID, [{"index": 1, "ac_index": 1, "body": "x"}], rung=1,
                                   run_id="run-x")
    line = next(ln.strip() for ln in brief.splitlines() if " reviewer verdict record " in ln)
    fw = line.split()[0]
    assert fw == (".agentic-framework/bin/fw" if vendored else "bin/fw")
    assert (root / fw).is_file()
    # the digest step names the same fw
    assert f"&& {fw} reviewer verdict digest {TID} --ac <N>" in brief
