"""T-5893: a --target egress approval binds to the input fields that carry the data.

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

UPLOAD = "mcp__playwright__browser_file_upload"
LOOSE = "mcp__termlink__termlink_send"


@pytest.fixture
def proj(tmp_path, monkeypatch):
    (tmp_path / ".context" / "working").mkdir(parents=True)
    (tmp_path / ".context" / "project").mkdir()
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("FRAMEWORK_ROOT", str(ROOT))
    monkeypatch.setattr(mcp_egress, "_is_agent", lambda: False)
    return tmp_path


def call(proj, tool_input, tool=UPLOAD):
    env = dict(os.environ, PROJECT_ROOT=str(proj), FRAMEWORK_ROOT=str(ROOT))
    return subprocess.run(["bash", str(ROOT / "agents/context/check-mcp-egress.sh")],
                          input=json.dumps({"tool_name": tool, "tool_input": tool_input}),
                          capture_output=True, text=True, env=env, timeout=60)


def project_rule(proj, text):
    (proj / ".context/project/mcp-egress.yaml").write_text(
        f'rules:\n  - match: "{UPLOAD}"\n    class: egress\n    reason: r\n{text}')


def test_one_approved_path_is_allowed_once(proj):
    mcp_egress.approve(UPLOAD, "r", "/p/a.pdf", 30)
    assert call(proj, {"paths": ["/p/a.pdf"]}).returncode == 0
    assert call(proj, {"paths": ["/p/a.pdf"]}).returncode == 2


def test_second_path_is_refused_named_and_does_not_spend_the_approval(proj):
    mcp_egress.approve(UPLOAD, "r", "/p/a.pdf", 30)
    r = call(proj, {"paths": ["/p/a.pdf", "/p/secret.pdf"]})
    assert r.returncode == 2
    assert "not covered: '/p/secret.pdf' (field 'paths')" in r.stderr
    assert call(proj, {"paths": ["/p/a.pdf"]}).returncode == 0


@pytest.mark.parametrize("tool_input", [
    {"paths": ["/p/b.pdf"], "note": "/p/a.pdf"},
    {"note": "/p/a.pdf"},
    {"paths": [], "note": "/p/a.pdf"},
    {"paths": None, "note": "/p/a.pdf"},
    {"paths": ["/p/a.pdf.bak"]},
    {"paths": ["/p/a.pdf", ""]},
    {"paths": ["/p/a.pdf", 7]},
    {"paths": ["/p/a.pdf", {"path": "/p/b.pdf"}]},
    {"paths": '["/p/a.pdf", "/p/b.pdf"]'},
    {"paths": ["/p/a.pdf", "/p/b\0.pdf"]},
    ["/p/a.pdf"],
    None,
], ids=["other-field", "no-field", "empty-list", "null", "superstring", "empty-string", "number",
        "nested", "json-text", "nul", "not-a-mapping", "no-input"])
def test_anything_but_the_target_in_the_field_is_refused(proj, tool_input):
    mcp_egress.approve(UPLOAD, "r", "/p/a.pdf", 30)
    assert call(proj, tool_input).returncode == 2


def test_a_single_string_field_is_accepted(proj):
    mcp_egress.approve(UPLOAD, "r", "/p/a.pdf", 30)
    assert call(proj, {"paths": "/p/a.pdf"}).returncode == 0


def test_paths_are_normalised_against_the_project_root(proj):
    mcp_egress.approve(UPLOAD, "r", "a/f.txt", 30)
    assert call(proj, {"paths": ["./a/../a/f.txt", str(proj / "a/f.txt")]}).returncode == 0


def test_dotdot_through_a_symlink_is_not_the_approved_file(proj, tmp_path):
    (proj / "other" / "sub").mkdir(parents=True)
    (proj / "link").symlink_to(proj / "other" / "sub")
    mcp_egress.approve(UPLOAD, "r", "f.txt", 30)
    assert call(proj, {"paths": ["link/../f.txt"]}).returncode == 2   # opens other/f.txt


def test_untargeted_approval_is_unchanged(proj):
    mcp_egress.approve(UPLOAD, "r", None, 30)
    assert call(proj, {"paths": ["/p/a.pdf", "/p/b.pdf"]}).returncode == 0


def test_tool_without_target_fields_keeps_the_text_match(proj):
    mcp_egress.approve(LOOSE, "r", "sess-1", 30)
    assert call(proj, {"target": "other"}, LOOSE).returncode == 2
    assert call(proj, {"target": "other", "params": "to sess-1"}, LOOSE).returncode == 0


@pytest.mark.parametrize("tool,ok,bad", [
    ("mcp__termlink__termlink_file_send", {"target": "s", "path": "/p/a"}, {"target": "/p/a", "path": "/p/b"}),
    ("mcp__skills__nas_file_service_push", {"local_path": "/p/a", "remote_path": "/r"},
     {"local_path": "/p/a", "remote_path": "/r", "args": "/p/b"}),
])
def test_other_file_senders_bind_to_their_file_field(proj, tool, ok, bad):
    mcp_egress.approve(tool, "r", "/p/a", 30)
    assert call(proj, bad, tool).returncode == 2
    assert call(proj, ok, tool).returncode == 0


def test_a_project_rule_without_fields_cannot_loosen_the_framework_rule(proj):
    project_rule(proj, "")
    mcp_egress.approve(UPLOAD, "r", "/p/a.pdf", 30)
    assert call(proj, {"paths": ["/p/a.pdf", "/p/b.pdf"]}).returncode == 2


@pytest.mark.parametrize("value", ["paths", "[]", "null", "[3]", '[""]', '["a..b"]', '["a b"]', "{a: b}"])
def test_invalid_target_fields_are_refused_by_the_loader(proj, value):
    project_rule(proj, f"    target_fields: {value}\n")
    with pytest.raises(mcp_egress.EgressError, match="target_fields must be"):
        mcp_egress.load_policy()
    assert call(proj, {}, "mcp__fw__task_list").returncode == 2   # fail closed


def test_dotted_paths_fan_out_over_lists():
    data = {"files": [{"path": "a"}, {"path": ["b", "c"]}, {"other": "x"}]}
    assert mcp_egress._values_at(data, ["files", "path"]) == ["a", "b", "c"]


def test_approve_says_whether_the_target_is_loose(proj, capsys):
    assert mcp_egress.main(["approve", LOOSE, "--reason", "r", "--target", "sess-1"]) == 0
    assert "loose (text) match for this tool" in capsys.readouterr().out
    assert mcp_egress.main(["approve", UPLOAD, "--reason", "r", "--target", "/p/a"]) == 0
    out = capsys.readouterr().out
    assert "loose" not in out and "only value in: paths" in out
    assert mcp_egress.main(["approve", LOOSE, "--reason", "r"]) == 0
    assert "loose" not in capsys.readouterr().out
