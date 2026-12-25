"""T-5930: an approval admits exactly one run, and every admitted run is recorded.

Drives the real Watchtower endpoint (test client, CSRF included), the real
terminal verb and the real hook against a throwaway project in tmp_path. The
hook only decides; no guarded command is ever executed.
"""
import fcntl
import json
import os
import subprocess
import threading
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "agents" / "context" / "check-tier0.sh"
ALLOWED, BLOCKED = 0, 2
EXACT = 'git reset --hard "HEAD~1"'     # quoted: exact-text approval only
MAPPED = "git reset --hard HEAD"         # plain words only: maps to an action
APPROVE = ("approve",)


def _env(proj, **extra):
    env = {k: v for k, v in os.environ.items()
           if k not in ("CLAUDE_PROJECT_DIR", "TIER0_WATCHTOWER_TTL", "CDPATH",
                        "FW_TIER0_APPROVAL_TTL", "TIER0_LOCK_TIMEOUT", "CLAUDECODE")}
    return {**env, "PROJECT_ROOT": str(proj), "NTFY_ENABLED": "false", **extra}


@pytest.fixture()
def proj(tmp_path):
    p = tmp_path / "proj"
    for d in (".tasks/active", ".context/working", ".context/approvals"):
        (p / d).mkdir(parents=True)
    (p / ".framework.yaml").write_text(f"framework_root: {ROOT}\n")
    git = ["git", "-C", str(p), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
           "-c", "core.hooksPath=/dev/null"]
    subprocess.run(["git", "init", "-q", str(p)], check=True)
    for msg in ("one", "two"):
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", msg], check=True)
    return p


@pytest.fixture()
def hook(proj):
    calls = iter(range(1000))

    def run(command, call_id=None, **env):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command},
                              "cwd": str(proj), "tool_use_id": call_id or f"call-{next(calls)}"})
        return subprocess.run(["bash", str(HOOK)], input=payload, text=True, timeout=60,
                              env=_env(proj, **env), capture_output=True, cwd=proj)
    return run


@pytest.fixture()
def ap(proj, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    from web.blueprints import approvals
    monkeypatch.setattr(approvals, "APPROVALS_DIR", proj / ".context/approvals")
    monkeypatch.setattr(approvals, "APPROVAL_FILE", proj / ".context/working/.tier0-approval")
    return approvals


@pytest.fixture()
def decide(ap, proj):
    from web.app import app

    def post(command_hash=None, decision="approved"):
        with app.test_client() as c:
            with c.session_transaction() as s:
                s["_csrf_token"] = "t5930"
            return c.post("/api/approvals/decide", headers={"X-CSRF-Token": "t5930"},
                          data={"command_hash": command_hash or _card_hash(proj), "decision": decision})
    return post


def _card_hash(proj):
    (card,) = (proj / ".context/approvals").glob("pending-*.yaml")
    return yaml.safe_load(card.read_text())["command_hash"]


def _terminal_approve(proj):
    r = subprocess.run([str(ROOT / "bin/fw"), "tier0", *APPROVE], env=_env(proj), cwd=proj,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def _bypasses(proj):
    f = proj / ".context/bypass-log.yaml"
    return (yaml.safe_load(f.read_text()) or {}).get("bypasses", []) if f.is_file() else []


# ── One approval, one run ────────────────────────────────────────────────────

@pytest.mark.parametrize("command", [EXACT, MAPPED], ids=["exact-text", "action-mapped"])
def test_watchtower_approval_admits_exactly_one_run(proj, hook, decide, command):
    assert hook(command).returncode == BLOCKED
    r = decide()
    assert r.status_code == 200, r.data
    assert [hook(command).returncode for _ in range(3)] == [ALLOWED, BLOCKED, BLOCKED]
    (entry,) = _bypasses(proj)
    assert entry["mechanism"] == "watchtower" and entry["command_preview"] == command


@pytest.mark.parametrize("command,match_path", [(EXACT, "command-hash"), (MAPPED, "action")],
                         ids=["exact-text", "action-mapped"])
def test_terminal_approval_admits_exactly_one_run(proj, hook, command, match_path):
    assert hook(command).returncode == BLOCKED
    _terminal_approve(proj)
    assert [hook(command).returncode for _ in range(3)] == [ALLOWED, BLOCKED, BLOCKED]
    (entry,) = _bypasses(proj)
    assert entry["match_path"] == match_path


def test_each_new_approval_admits_one_more_run(proj, hook, decide):
    assert hook(EXACT).returncode == BLOCKED
    for _ in range(2):
        assert decide().status_code == 200
        assert hook(EXACT).returncode == ALLOWED
        assert hook(EXACT).returncode == BLOCKED   # files the next request
    assert len(_bypasses(proj)) == 2


def test_second_fire_of_the_same_call_is_still_let_through(hook, decide):
    hook(EXACT)
    decide()
    assert [hook(EXACT, call_id=c).returncode for c in ("a", "a", "b")] == [ALLOWED, ALLOWED, BLOCKED]


def test_rejection_admits_nothing(hook, decide):
    hook(EXACT)
    assert decide(decision="rejected").status_code == 200
    assert hook(EXACT).returncode == BLOCKED


def test_repeated_submit_does_not_renew_a_used_approval(proj, hook, decide):
    hook(EXACT)
    h = _card_hash(proj)
    assert decide(h).status_code == 200
    assert hook(EXACT).returncode == ALLOWED
    assert decide(h).status_code == 404
    assert hook(EXACT).returncode == BLOCKED


def test_endpoint_decides_under_the_hooks_lock(proj, hook, decide, ap):
    hook(EXACT)
    h, out = _card_hash(proj), []
    with open(proj / ".context/working/.tier0-approval.lock", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        t = threading.Thread(target=lambda: out.append(decide(h).status_code))
        t.start()
        t.join(1)
        assert t.is_alive() and list((proj / ".context/approvals").glob("pending-*"))
    t.join(20)
    assert out == [200]


def test_endpoint_records_nothing_when_the_lock_stays_busy(proj, hook, decide, ap, monkeypatch):
    hook(EXACT)
    real = ap._tier0_lock
    monkeypatch.setattr(ap, "_tier0_lock", lambda: real(timeout=0.1))
    with open(proj / ".context/working/.tier0-approval.lock", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        assert decide().status_code == 503
    assert hook(EXACT).returncode == BLOCKED


@pytest.mark.parametrize("ok,after", [(True, BLOCKED), (False, ALLOWED)],
                         ids=["endpoint-ran-it", "endpoint-run-failed"])
def test_a_run_done_by_the_endpoint_uses_the_approval(proj, hook, decide, ap, monkeypatch, ok, after):
    cmd = 'bin/fw inception decide T-1 go --rationale "x"'
    monkeypatch.setattr(ap, "_execute_inception_decide",
                        lambda _p: {"ok": ok, "summary": "", "error": "e", "stdout_tail": ""})
    assert hook(cmd).returncode == BLOCKED
    assert decide().status_code == 200
    assert [hook(cmd).returncode for _ in range(2)] == [after, BLOCKED]


def test_approval_that_cannot_be_marked_used_admits_nothing(proj, hook, decide):
    hook(EXACT)
    h = _card_hash(proj)
    decide()
    # A directory where the hook writes its temp file: fails for root too.
    (proj / f".context/approvals/resolved-{h[:12]}.yaml.tmp").mkdir()
    r = hook(EXACT)
    assert r.returncode == BLOCKED
    assert "could not be marked as used" in r.stderr


# ── Every admitted run is recorded, or its absence is reported ───────────────

@pytest.mark.parametrize("how", ["watchtower", "terminal-exact", "terminal-action"])
def test_unwritable_bypass_log_is_reported(proj, hook, decide, how):
    command = MAPPED if how == "terminal-action" else EXACT
    hook(command)
    decide() if how == "watchtower" else _terminal_approve(proj)
    (proj / ".context/bypass-log.yaml").mkdir()   # unwritable for root too
    r = hook(command)
    assert r.returncode == ALLOWED
    assert "bypass-log entry could not be written" in r.stderr
    assert "bypass-log entry could not be written" in json.loads(r.stdout)["systemMessage"]
    events = [json.loads(line) for line in
              (proj / ".context/working/tier0-action-events.jsonl").read_text().splitlines()]
    (failed,) = [e for e in events if e["event"] == "bypass-log-failed"]
    assert failed["entry"]["command_preview"] == command
    assert hook(command).returncode == BLOCKED    # the approval is used either way


def test_unreadable_bypass_log_is_reported_and_kept(proj, hook, decide):
    hook(EXACT)
    decide()
    log = proj / ".context/bypass-log.yaml"
    log.write_text("bypasses: [unclosed\n")
    r = hook(EXACT)
    assert r.returncode == ALLOWED and "could not be written" in r.stderr
    assert log.read_text() == "bypasses: [unclosed\n"


def test_writer_that_cannot_start_is_reported(proj, hook, decide):
    hook(EXACT)
    decide()
    (proj / ".context/working/tier0-action-approvals.json.lock").mkdir()
    r = hook(EXACT)
    assert r.returncode == ALLOWED
    message = json.loads(r.stdout)["systemMessage"]
    assert "bypass-log entry could not be written" in message and "\n" not in message
    assert hook(EXACT).returncode == BLOCKED


def test_recorded_run_is_quiet(hook, decide):
    hook(EXACT)
    decide()
    r = hook(EXACT)
    assert (r.returncode, r.stdout, r.stderr) == (ALLOWED, "", "")
