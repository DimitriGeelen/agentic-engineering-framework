"""T-5885: an MCP call the tool itself refuses gives the operator's approval back.

Hermetic: temp PROJECT_ROOT, synthetic payloads through the real hook scripts.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import mcp_egress  # noqa: E402

UPLOAD = "mcp__playwright__browser_file_upload"
EVAL = "mcp__playwright__browser_evaluate"
REFUSED = ("### Error\nError: File access denied: /tmp/x.pdf is outside allowed roots. "
           "Allowed roots: /p/.playwright-mcp, /p")


@pytest.fixture
def proj(tmp_path, monkeypatch):
    (tmp_path / ".context" / "working").mkdir(parents=True)
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("FRAMEWORK_ROOT", str(ROOT))
    monkeypatch.setattr(mcp_egress, "_is_agent", lambda: False)
    return tmp_path


def _hook(proj, script, payload):
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    env = dict(os.environ, PROJECT_ROOT=str(proj), FRAMEWORK_ROOT=str(ROOT))
    return subprocess.run(["bash", str(ROOT / "agents/context" / script)], input=raw,
                          capture_output=True, text=True, env=env, timeout=60)


def pre(proj, tuid="tu-1", tool=UPLOAD, paths=("/tmp/x.pdf",)):
    return _hook(proj, "check-mcp-egress.sh",
                 {"tool_name": tool, "tool_use_id": tuid, "tool_input": {"paths": list(paths)}})


def post(proj, **kw):
    p = {"hook_event_name": "PostToolUseFailure", "tool_name": UPLOAD, "tool_use_id": "tu-1",
         "tool_input": {}, "error": REFUSED, "is_interrupt": False}
    p.update(kw)
    return _hook(proj, "mcp-egress-post.sh", {k: v for k, v in p.items() if v is not None})


def status():
    approvals, uses = mcp_egress._state()
    return [mcp_egress._status_of(a, uses, mcp_egress._now()) for a in approvals]


def uses_rows(proj):
    f = proj / ".context/working" / mcp_egress.USES
    return [json.loads(x) for x in f.read_text().splitlines()]


@pytest.fixture
def consumed(proj):
    mcp_egress.approve(UPLOAD, "r", None, 30)
    assert pre(proj).returncode == 0
    assert status() == ["used"]
    return proj


def test_pre_consumes_and_records_the_tool_use_id(consumed):
    assert uses_rows(consumed)[0]["tool_use_id"] == "tu-1"
    assert pre(consumed, "tu-2").returncode == 2


def test_refused_call_releases_and_logs(consumed):
    r = post(consumed)
    assert r.returncode == 0 and "released" in r.stderr
    assert status() == ["open"]
    row = uses_rows(consumed)[-1]
    assert row["event"] == "release" and row["reason"] and row["tool_use_id"] == "tu-1"
    # the retry uses the same approval, once
    assert pre(consumed, "tu-2").returncode == 0
    assert pre(consumed, "tu-3").returncode == 2


def test_late_or_duplicate_post_does_not_release_the_retry(consumed):
    post(consumed)
    assert pre(consumed, "tu-2").returncode == 0
    assert post(consumed).stderr == ""
    assert status() == ["used"]


def test_released_approval_still_expires(consumed):
    post(consumed)
    f = consumed / ".context/working" / mcp_egress.APPROVALS
    f.write_text(json.dumps({**json.loads(f.read_text()), "expires": "2000-01-01T00:00:00Z"}) + "\n")
    assert pre(consumed, "tu-2").returncode == 2


def test_post_tool_use_with_explicit_is_error_releases(consumed):
    post(consumed, hook_event_name="PostToolUse", error=None,
         tool_response={"isError": True, "content": [{"type": "text", "text": REFUSED}]})
    assert status() == ["open"]


@pytest.mark.parametrize("change", [
    {"hook_event_name": "PostToolUse", "error": None,
     "tool_response": [{"type": "text", "text": "uploaded"}]},
    {"hook_event_name": "PostToolUse", "error": None, "tool_response": REFUSED},
    {"hook_event_name": "PostToolUse", "error": None,
     "tool_response": {"isError": False, "content": [{"type": "text", "text": REFUSED}]}},
    {"tool_use_id": "tu-other"},
    {"tool_use_id": None},
    {"tool_name": "mcp__playwright__browser_click"},
    {"is_interrupt": True},
    {"error": ""},
    {"error": None},
    {"error": {"text": REFUSED}},
    {"error": "Error: Timeout 5000ms exceeded"},
    {"error": "MCP error -32001: Request timed out"},
    {"error": "Uploaded 1 file, then: " + REFUSED},
    {"hook_event_name": None},
], ids=["success", "bare-string", "isError-false", "other-id", "no-id", "other-tool", "interrupt",
        "empty-error", "no-error", "error-not-text", "timeout", "rpc-timeout", "refusal-not-first",
        "no-event"])
def test_anything_else_keeps_the_approval_spent(consumed, change):
    assert post(consumed, **change).returncode == 0
    assert status() == ["used"]


@pytest.mark.parametrize("raw", ["", "not json", "[]", "null", '{"tool_name": 3}'])
def test_unreadable_payload_keeps_the_approval_spent(consumed, raw):
    assert _hook(consumed, "mcp-egress-post.sh", raw).returncode == 0
    assert status() == ["used"]


def test_a_tool_that_runs_caller_code_is_never_released(proj):
    """Its error text is written by the caller: send the data, then throw a fake refusal."""
    mcp_egress.approve(EVAL, "r", None, 30)
    assert pre(proj, tool=EVAL).returncode == 0
    post(proj, tool_name=EVAL)
    assert status() == ["used"]


def test_rejected_request_is_a_refusal():
    assert mcp_egress.refusal_reason("mcp__mail__send_message", "MCP error -32602: Invalid params")
    assert not mcp_egress.refusal_reason("mcp__termlink__termlink_remote_exec",
                                         "MCP error -32602: Invalid params")


def test_post_without_any_ledger_writes_nothing(proj):
    assert post(proj).returncode == 0
    assert not list((proj / ".context/working").iterdir())


def test_upload_block_message_names_the_place_and_binds_the_path(proj):
    r = pre(proj, paths=("/p/my file.pdf",))
    assert r.returncode == 2
    assert "must be inside the project (e.g. .playwright-mcp/)" in r.stderr
    assert "binds the approval to that path" in r.stderr
    assert "--target '/p/my file.pdf' --reason" in r.stderr
    assert ".playwright-mcp/" not in pre(proj, tool="mcp__termlink__termlink_send").stderr


def test_target_from_the_message_opens_only_that_path(proj):
    mcp_egress.approve(UPLOAD, "r", "/p/a.pdf", 30)
    assert pre(proj, "tu-1", paths=("/p/b.pdf",)).returncode == 2
    assert pre(proj, "tu-2", paths=("/p/a.pdf",)).returncode == 0


def test_consumer_template_wires_the_failure_event():
    text = (ROOT / "lib/init.sh").read_text()
    m = re.search(r'"PostToolUseFailure": \[(.*?)\n    \],', text, re.S)
    assert m and '"matcher": "mcp__.*"' in m.group(1) and "hook mcp-egress-post" in m.group(1)
