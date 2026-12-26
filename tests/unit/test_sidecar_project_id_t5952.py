"""T-5952: the sidecar publishes the project id, in its host registry entry and as a
`pid=` tag on this project's TermLink sessions. TermLink is a fake runner throughout."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib.sidecar import inject, lifecycle  # noqa: E402

PID = "pid-0123456789abcdef"


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / ".context").mkdir()
    (tmp_path / ".framework.yaml").write_text(f"project_id: {PID}\n", encoding="utf-8")
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    return tmp_path


class Runner:
    def __init__(self, sessions, tag_rc=0):
        self.sessions, self.tag_rc, self.tagged = sessions, tag_rc, []

    def __call__(self, argv, **kw):
        if argv[1] == "discover":
            return subprocess.CompletedProcess(argv, 0, json.dumps({"sessions": self.sessions}), "")
        assert argv[1] == "tag", argv
        self.tagged.append(argv[2:])
        return subprocess.CompletedProcess(argv, self.tag_rc, "", "boom" if self.tag_rc else "")


def test_registry_entry_carries_the_project_id(project):
    entry = json.loads(lifecycle.register("a1", "http://127.0.0.1:1", 1).read_text())
    assert entry["project_id"] == PID
    (project / ".framework.yaml").write_text("project_name: x\n")
    assert json.loads(lifecycle.register("a1", "http://127.0.0.1:1", 1).read_text())["project_id"] is None


def test_only_this_projects_untagged_sessions_are_tagged(project):
    mine = inject.project_tag()
    r = Runner([{"id": "tl-old", "tags": ["claude", mine]},
                {"id": "tl-new", "tags": ["claude", mine, f"pid={PID}"]},
                {"id": "tl-foreign", "tags": ["claude", "fw-project=0000"]}])
    row = inject.publish_project_id(r)
    assert r.tagged == [["tl-old", "--add", f"pid={PID}"]]
    assert row == {"project_id": PID, "tagged": ["tl-old"], "conflicts": [], "reason": None}


def test_a_different_pid_is_reported_and_left_alone(project):
    r = Runner([{"id": "tl-1", "tags": [inject.project_tag(), "pid=pid-ffffffffffffffff"]}])
    row = inject.publish_project_id(r)
    assert r.tagged == [] and row["conflicts"] == ["tl-1"] and "tl-1" in row["reason"]


def test_failures_are_reported_not_raised(project):
    row = inject.publish_project_id(Runner([{"id": "tl-1", "tags": [inject.project_tag()]}], tag_rc=1))
    assert row["tagged"] == [] and "boom" in row["reason"]

    def down(argv, **kw):
        raise OSError("no termlink")
    assert "termlink unavailable" in inject.publish_project_id(down)["reason"]


def test_a_project_without_an_id_publishes_nothing(project):
    (project / ".framework.yaml").write_text("project_name: x\n")
    r = Runner([{"id": "tl-1", "tags": [inject.project_tag()]}])
    assert inject.publish_project_id(r)["reason"] == "project has no project_id"
    assert r.tagged == []
