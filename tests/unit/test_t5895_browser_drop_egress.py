"""T-5895: Playwright browser_drop is egress (it drops local files or arbitrary MIME data onto a
web page, like an upload), and a targeted approval covers exactly the approved file.

Hermetic: temp PROJECT_ROOT, synthetic payloads through the real hook script.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))

import mcp_egress  # noqa: E402

DROP = "mcp__playwright__browser_drop"


@pytest.fixture
def proj(tmp_path, monkeypatch):
    (tmp_path / ".context" / "working").mkdir(parents=True)
    (tmp_path / ".context" / "project").mkdir()
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("FRAMEWORK_ROOT", str(ROOT))
    monkeypatch.setattr(mcp_egress, "_is_agent", lambda: False)
    return tmp_path


def call(proj, tool_input):
    env = dict(os.environ, PROJECT_ROOT=str(proj), FRAMEWORK_ROOT=str(ROOT))
    return subprocess.run(["bash", str(ROOT / "agents/context/check-mcp-egress.sh")],
                          input=json.dumps({"tool_name": DROP, "tool_input": tool_input}),
                          capture_output=True, text=True, env=env, timeout=60)


def test_browser_drop_is_egress_with_target_fields(proj):
    policy = mcp_egress.load_policy()
    assert mcp_egress.classify(DROP, policy)[0] == "egress"
    assert mcp_egress.target_fields(DROP, policy) == ["paths", "data"]


def test_the_other_playwright_tools_stay_local(proj):
    policy = mcp_egress.load_policy()
    for tool in ("browser_click", "browser_drag", "browser_navigate", "browser_snapshot",
                 "browser_take_screenshot", "browser_type", "browser_fill_form"):
        assert mcp_egress.classify("mcp__playwright__" + tool, policy)[0] == "local", tool


def test_drop_without_an_approval_is_blocked(proj):
    assert call(proj, {"target": "e1", "paths": ["/p/a.pdf"]}).returncode == 2


def test_targeted_approval_covers_exactly_that_file(proj):
    mcp_egress.approve(DROP, "r", "/p/a.pdf", 30)
    assert call(proj, {"target": "e1", "paths": ["/p/a.pdf"]}).returncode == 0


def test_a_second_path_is_refused(proj):
    mcp_egress.approve(DROP, "r", "/p/a.pdf", 30)
    assert call(proj, {"target": "e1", "paths": ["/p/a.pdf", "/p/b.pdf"]}).returncode == 2


@pytest.mark.parametrize("data", [{"text/plain": "hello"}, {"text/uri-list": "/p/a.pdf"}])
def test_any_data_is_refused_under_a_file_target(proj, data):
    mcp_egress.approve(DROP, "r", "/p/a.pdf", 30)
    assert call(proj, {"target": "e1", "paths": ["/p/a.pdf"], "data": data}).returncode == 2
