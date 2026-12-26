"""T-5930: an approval admits exactly one run, and every admitted run is recorded.

Drives the real Watchtower endpoint (test client, CSRF included), the real
terminal verb and the real hook against a throwaway project in tmp_path. The
hook only decides; no guarded command is ever executed.
"""
import fcntl
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "agents" / "context" / "check-tier0.sh"
sys.path.insert(0, str(ROOT / "lib"))
import tier0_request as tr  # noqa: E402

ALLOWED, BLOCKED = 0, 2
EXACT = 'git reset --hard "HEAD~1"'     # quoted: exact-text approval only
MAPPED = "git reset --hard HEAD"         # plain words only: maps to an action
AUTO = 'bin/fw inception decide T-1 go --rationale "x"'   # Watchtower runs it itself
APPROVE = ("approve",)


def _ran(outcome):
    return {"ok": outcome == "ok", "outcome": outcome, "summary": "", "error": "e", "stdout_tail": ""}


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

    def post(command_hash=None, decision="approved", request_id=None):
        if request_id is None:
            request_id = _card(proj)["request_id"]
        with app.test_client() as c:
            with c.session_transaction() as s:
                s["_csrf_token"] = "t5930"
            return c.post("/api/approvals/decide", headers={"X-CSRF-Token": "t5930"},
                          data={"command_hash": command_hash or _card_hash(proj), "decision": decision,
                                "request_id": request_id})
    return post


def _card(proj, state="pending"):
    (card,) = (proj / ".context/approvals").glob(f"{state}-*.yaml")
    return yaml.safe_load(card.read_text())


def _card_hash(proj):
    return _card(proj)["command_hash"]


def _records(proj):
    return sorted(p.name.split("-")[0] for p in (proj / ".context/approvals").glob("*.yaml"))


def _events(proj, event):
    f = proj / ".context/working/tier0-action-events.jsonl"
    rows = [json.loads(line) for line in f.read_text().splitlines()] if f.is_file() else []
    return [r for r in rows if r["event"] == event]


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
    h, rid = _card_hash(proj), _card(proj)["request_id"]
    assert decide(h, request_id=rid).status_code == 200
    assert hook(EXACT).returncode == ALLOWED
    assert decide(h, request_id=rid).status_code == 409
    assert hook(EXACT).returncode == BLOCKED


def test_endpoint_decides_under_the_hooks_lock(proj, hook, decide, ap):
    hook(EXACT)
    h, rid, out = _card_hash(proj), _card(proj)["request_id"], []
    with open(proj / ".context/working/.tier0-approval.lock", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        t = threading.Thread(target=lambda: out.append(decide(h, request_id=rid).status_code))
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


@pytest.mark.parametrize("outcome,after", [("ok", BLOCKED), ("failed", BLOCKED), ("unknown", BLOCKED),
                                           ("not-started", ALLOWED)])
def test_a_run_done_by_the_endpoint_uses_the_approval(proj, hook, decide, ap, monkeypatch, outcome, after):
    monkeypatch.setattr(ap, "_execute_inception_decide", lambda _p: _ran(outcome))
    assert hook(AUTO).returncode == BLOCKED
    assert decide().status_code == 200
    assert [hook(AUTO).returncode for _ in range(2)] == [after, BLOCKED]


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
    assert len(_events(proj, "bypass-log-failed")) == 1
    assert hook(EXACT).returncode == BLOCKED


def test_recorded_run_is_quiet(hook, decide):
    hook(EXACT)
    decide()
    r = hook(EXACT)
    assert (r.returncode, r.stdout, r.stderr) == (ALLOWED, "", "")


# ── S1: a decision names one request, and each request is decided once ───────

def test_an_old_form_cannot_decide_a_newer_request(proj, hook, decide):
    hook(EXACT)
    h, old = _card_hash(proj), _card(proj)["request_id"]
    assert decide(h, request_id=old).status_code == 200       # first tab
    assert hook(EXACT).returncode == ALLOWED
    assert hook(EXACT).returncode == BLOCKED                  # files a new request
    new = _card(proj)["request_id"]
    assert new != old
    for decision in ("approved", "rejected"):                 # second tab, old form
        assert decide(h, decision, request_id=old).status_code == 409
    assert _card(proj)["request_id"] == new and _card(proj)["status"] == "pending"
    assert hook(EXACT).returncode == BLOCKED
    assert decide(h, request_id=_card(proj)["request_id"]).status_code == 200
    assert hook(EXACT).returncode == ALLOWED


def test_a_form_two_requests_old_is_refused(proj, hook, decide):
    hook(EXACT)
    h, first = _card_hash(proj), _card(proj)["request_id"]
    for _ in range(2):
        decide()
        hook(EXACT), hook(EXACT)
    assert decide(h, request_id=first).status_code == 409


@pytest.mark.parametrize("request_id", ["", "T0R-other"])
def test_a_decision_without_the_current_id_is_refused(proj, hook, decide, request_id):
    hook(EXACT)
    assert decide(request_id=request_id).status_code == 409
    assert _records(proj) == ["pending"] and hook(EXACT).returncode == BLOCKED


def test_a_request_without_an_id_cannot_be_decided(proj, hook, decide):
    hook(EXACT)
    (f,) = (proj / ".context/approvals").glob("pending-*")
    card = {k: v for k, v in _card(proj).items() if k != "request_id"}
    f.write_text(yaml.safe_dump(card))
    assert decide(request_id="").status_code == 409
    hook(EXACT)                                               # the retry gives it one
    assert decide().status_code == 200


def test_an_open_request_keeps_its_id_when_the_command_is_retried(proj, hook, decide):
    hook(EXACT)
    rid = _card(proj)["request_id"]
    hook(EXACT)
    assert _card(proj)["request_id"] == rid


@pytest.mark.parametrize("page", ["_approvals_content.html", "review.html"])
def test_both_forms_post_the_request_id(page):
    from jinja2 import Environment
    form = (ROOT / "web/templates" / page).read_text().split('hx-post="/api/approvals/decide"')[1].split("</form>")[0]
    field = next(line for line in form.splitlines() if 'name="request_id"' in line)
    render = Environment(autoescape=True).from_string(field).render
    assert 'value="T0R-1"' in render(item={"request_id": "T0R-1"}) and 'value=""' in render(item={})


@pytest.mark.parametrize("command", [EXACT, MAPPED], ids=["exact-text", "action-mapped"])
def test_a_request_answered_in_the_terminal_is_closed_on_the_page(proj, hook, decide, command):
    hook(command)
    h, rid = _card_hash(proj), _card(proj)["request_id"]
    _terminal_approve(proj)
    assert hook(command).returncode == ALLOWED
    assert _records(proj) == ["resolved"] and _card(proj, "resolved")["status"] == "consumed"
    assert decide(h, request_id=rid).status_code == 409
    assert hook(command).returncode == BLOCKED


def test_one_request_answered_twice_admits_one_run(proj, hook, decide):
    hook(EXACT)
    decide()
    _terminal_approve(proj)
    assert [hook(EXACT).returncode for _ in range(3)] == [ALLOWED, BLOCKED, BLOCKED]


def test_two_calls_at_once_share_one_approval(proj, hook, decide):
    hook(EXACT)
    decide()
    out = []
    calls = [threading.Thread(target=lambda c=c: out.append(hook(EXACT, call_id=c).returncode)) for c in "ab"]
    [t.start() for t in calls], [t.join() for t in calls]
    assert sorted(out) == [ALLOWED, BLOCKED]


# ── S2: pending, approved, used: one record ──────────────────────────────────

@pytest.mark.parametrize("fail_at", [1, 2], ids=["rewriting", "renaming"])
def test_a_decision_that_stops_halfway_leaves_one_record_and_no_approval(
        proj, hook, decide, ap, monkeypatch, fail_at):
    hook(EXACT)
    h, rid = _card_hash(proj), _card(proj)["request_id"]
    calls, real = [], os.replace

    def flaky(src, dst):
        calls.append(dst)
        if len(calls) == fail_at:
            raise OSError("injected")
        return real(src, dst)
    with monkeypatch.context() as m:
        m.setattr(ap.os, "replace", flaky)
        assert decide().status_code == 500
    assert len(calls) == fail_at and _records(proj) == ["pending"]
    assert hook(EXACT).returncode == BLOCKED
    if fail_at == 2:                       # it was decided: that id is spent
        assert _card(proj)["request_id"] != rid
        assert decide(h, request_id=rid).status_code == 409
    assert decide().status_code == 200     # the request filed by the retry works
    assert _records(proj) == ["resolved"]
    assert [hook(EXACT).returncode for _ in range(2)] == [ALLOWED, BLOCKED]


def test_a_used_approval_closes_a_request_filed_since(proj, hook, decide):
    hook(EXACT)
    decide()
    (resolved,) = (proj / ".context/approvals").glob("resolved-*")
    newer = {**_card(proj, "resolved"), "status": "pending", "request_id": "T0R-newer"}
    (proj / ".context/approvals" / resolved.name.replace("resolved", "pending")).write_text(yaml.safe_dump(newer))
    assert hook(EXACT).returncode == ALLOWED
    assert _records(proj) == ["resolved"]


def test_no_request_is_filed_while_a_decision_holds_the_lock(proj, hook):
    with open(proj / ".context/working/.tier0-approval.lock", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        r = hook(EXACT, TIER0_LOCK_TIMEOUT="0.2")
    assert r.returncode == BLOCKED and "could not be filed" in r.stderr
    assert _records(proj) == []


# ── S3: a run done by the endpoint updates only its own record ───────────────

@pytest.mark.parametrize("late", ["ok", "failed", "unknown", "not-started"])
@pytest.mark.parametrize("newer", ["approved-and-run", "rejected"])
def test_a_late_result_never_touches_a_newer_decision(proj, hook, decide, ap, monkeypatch, late, newer):
    runs = []

    def execute(_preview):
        runs.append(1)
        if len(runs) == 1:                 # A is running: B is filed and decided
            assert hook(AUTO).returncode == BLOCKED
            assert decide(decision="rejected" if newer == "rejected" else "approved").status_code == 200
            return _ran(late)
        return _ran("ok")
    monkeypatch.setattr(ap, "_execute_inception_decide", execute)
    hook(AUTO)
    rid = _card(proj)["request_id"]
    r = decide()
    assert b"was not recorded" in r.data and b"can retry" not in r.data
    card = _card(proj, "resolved")
    assert card["request_id"] != rid
    assert card["status"] == ("rejected" if newer == "rejected" else "consumed")
    assert hook(AUTO).returncode == BLOCKED


def test_a_run_with_unknown_outcome_stays_used(proj, hook, decide, ap, monkeypatch):
    def timeout(*a, **k):
        raise subprocess.TimeoutExpired(a, 30)
    hook(AUTO)
    with monkeypatch.context() as m:
        m.setattr(subprocess, "run", timeout)
        r = decide()
    assert r.status_code == 200 and b"outcome unknown" in r.data
    card = _card(proj, "resolved")
    assert card["status"] == "consumed" and card["response"]["auto_executed"]["outcome"] == "unknown"
    assert hook(AUTO).returncode == BLOCKED


@pytest.mark.parametrize("code,outcome", [(0, "ok"), (1, "failed"), (137, "failed"), (-9, "unknown")])
def test_exit_status_decides_the_outcome(ap, monkeypatch, code, outcome):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, code, "", "x"))
    assert ap._execute_inception_decide(AUTO)["outcome"] == outcome


def test_outcome_that_cannot_be_recorded_keeps_the_approval_used(proj, hook, decide, ap, monkeypatch):
    real, taken = ap._tier0_lock, []

    def lock():
        taken.append(1)
        if len(taken) == 2:
            raise TimeoutError
        return real()
    monkeypatch.setattr(ap, "_tier0_lock", lock)
    monkeypatch.setattr(ap, "_execute_inception_decide", lambda _p: _ran("not-started"))
    hook(AUTO)
    r = decide()
    assert r.status_code == 200 and b"was not recorded" in r.data and b"can retry" not in r.data
    assert hook(AUTO).returncode == BLOCKED


# ── S4: a run done by the endpoint is logged like any other ──────────────────

@pytest.mark.parametrize("outcome", ["ok", "failed", "unknown"])
def test_endpoint_run_leaves_an_entry_before_it_starts(proj, hook, decide, ap, monkeypatch, outcome):
    seen = []
    monkeypatch.setattr(ap, "_execute_inception_decide",
                        lambda _p: seen.append(len(_bypasses(proj))) or _ran(outcome))
    hook(AUTO)
    h = _card_hash(proj)
    assert decide().status_code == 200
    (entry,) = _bypasses(proj)
    assert seen == [1]
    assert entry["command_hash"] == h and entry["mechanism"].startswith("watchtower")


@pytest.mark.parametrize("how", ["log-unwritable", "writer-unlockable", "writer-missing"])
def test_endpoint_run_without_an_entry_is_reported(proj, hook, decide, ap, monkeypatch, capsys, caplog, how):
    monkeypatch.setattr(ap, "_execute_inception_decide", lambda _p: _ran("ok"))
    hook(AUTO)
    if how == "log-unwritable":
        (proj / ".context/bypass-log.yaml").mkdir()
    elif how == "writer-unlockable":
        (proj / ".context/working/tier0-action-approvals.json.lock").mkdir()
    else:
        monkeypatch.setattr(ap, "tier0_action", None)
    r = decide()
    assert r.status_code == 200 and b"bypass-log entry could not be written" in r.data
    # reported server-side: by the Tier 0 writer on stderr, or by the blueprint's fallback through its
    # logger when the writer itself is missing (the operator-facing stderr rule, T-3605)
    assert ("bypass-log entry could not be written" in capsys.readouterr().err
            or "bypass-log entry could not be written" in caplog.text)
    (event,) = _events(proj, "bypass-log-failed")
    assert event["entry"]["command_preview"] == AUTO


# ── S5: the reporting cannot fail silently, and a crash blocks ───────────────

def _framework_copy(tmp_path, *, edit=lambda s: s, without=()):
    """The hook in a tree of links, so one file can be changed or left out."""
    fw = tmp_path / "fw"
    (fw / "agents/context").mkdir(parents=True)
    (fw / "lib").mkdir()
    for f in (ROOT / "lib").iterdir():
        if f.name not in (*without, "__pycache__"):
            (fw / "lib" / f.name).symlink_to(f)
    text = HOOK.read_text()
    changed = edit(text)
    assert changed != text or without
    (fw / "agents/context/check-tier0.sh").write_text(changed)
    return fw / "agents/context/check-tier0.sh"


def test_a_missing_writer_is_reported(proj, hook, decide, tmp_path, monkeypatch):
    hook(EXACT)
    decide()
    monkeypatch.setitem(globals(), "HOOK", _framework_copy(tmp_path, without=("tier0_action.py",)))
    r = hook(EXACT)
    assert r.returncode == ALLOWED
    assert "bypass-log entry could not be written" in json.loads(r.stdout)["systemMessage"]
    assert len(_events(proj, "bypass-log-failed")) == 1


def test_a_writer_that_never_gets_its_lock_is_reported(proj, hook, decide):
    hook(EXACT)
    decide()
    with open(proj / ".context/working/tier0-action-approvals.json.lock", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        r = hook(EXACT, TIER0_STORE_LOCK_TIMEOUT="0.2")
    assert r.returncode == ALLOWED and "held by another process" in json.loads(r.stdout)["systemMessage"]
    assert len(_events(proj, "bypass-log-failed")) == 1


def test_a_log_and_event_failure_together_are_both_reported(proj, hook, decide):
    hook(EXACT)
    decide()
    (proj / ".context/bypass-log.yaml").mkdir()
    (proj / ".context/working/tier0-action-events.jsonl").mkdir()
    message = json.loads(hook(EXACT).stdout)["systemMessage"]
    assert "bypass-log entry could not be written" in message and "could not be recorded" in message


def test_an_action_event_that_cannot_be_written_is_reported(proj, hook):
    hook(MAPPED)
    _terminal_approve(proj)
    events = proj / ".context/working/tier0-action-events.jsonl"
    events.unlink()
    events.mkdir()
    r = hook(MAPPED)
    assert r.returncode == ALLOWED and "could not be recorded" in json.loads(r.stdout)["systemMessage"]


@pytest.mark.parametrize("anchor", ['INPUT=$(cat)\n', '# ── Destructive pattern detected ──\n',
                                    'if _t0_same_call; then\n', '_t0_unlock\n\n# ── Check for prior',
                                    'SCRIPT_DIR="$(cd'],
                         ids=["at-start", "after-match", "under-the-lock", "before-the-message", "before-the-trap"])
def test_an_unexpected_error_blocks(proj, hook, tmp_path, monkeypatch, anchor):
    def inject(text):
        assert text.count(anchor) == 1
        return text.replace(anchor, ': "$T0_INJECTED_UNSET"\n' + anchor)
    monkeypatch.setitem(globals(), "HOOK", _framework_copy(tmp_path, edit=inject))
    r = hook(EXACT)
    assert "T0_INJECTED_UNSET" in r.stderr
    assert r.returncode == BLOCKED


def test_other_hooks_keep_their_crash_status(tmp_path):
    script = f'source "{ROOT}/lib/config.sh"; fw_hook_crash_trap x "$1"; set -u; : "$NOPE"'
    codes = [subprocess.run(["bash", "-c", script, "_", mode], env=_env(tmp_path), cwd=tmp_path,
                            capture_output=True).returncode for mode in ("", "block")]
    assert codes[0] not in (0, 2) and codes[1] == 2


# ── U1: every grant answers one request, and dies with it ────────────────────

VARIANT = "git  reset   --hard HEAD"              # the same action as MAPPED, another text
PUSH = "git push --force origin HEAD:refs/heads/x"


def _terminal(proj):
    return subprocess.run([str(ROOT / "bin/fw"), "tier0", *APPROVE], env=_env(proj), cwd=proj,
                          capture_output=True, text=True, timeout=60)


def _prepush(proj):
    return subprocess.run([sys.executable, str(ROOT / "lib" / "tier0_action.py"), "prepush", "origin",
                           "force-push", "refs/heads/x"], env=_env(proj), cwd=proj,
                          capture_output=True, text=True, timeout=60)


def _grants(proj):
    """What the terminal granted and is not used up: exact-text grants and action grants."""
    store = proj / ".context/working/tier0-action-approvals.json"
    recs = json.loads(store.read_text())["approvals"] if store.is_file() else []
    exact = proj / ".context/working/.tier0-approval"
    return ([exact.read_text()] if exact.is_file() else []) + [r for r in recs if r["state"] == "approved"]


def test_a_grant_carries_the_id_of_its_request(proj, hook):
    for command in (EXACT, MAPPED):
        hook(command)
        rid = [yaml.safe_load(f.read_text()) for f in (proj / ".context/approvals").glob("pending-*")]
        rid = next(c["request_id"] for c in rid if c["command_preview"] == command)
        _terminal_approve(proj)
        assert rid in json.dumps(_grants(proj))


def test_terminal_grant_and_page_run_of_one_request_are_one_run(proj, hook, decide, ap, monkeypatch):
    runs = []
    monkeypatch.setattr(ap, "_execute_inception_decide", lambda _p: runs.append(1) or _ran("ok"))
    hook(AUTO)
    _terminal_approve(proj)
    assert decide().status_code == 200
    assert runs == [1] and _grants(proj) == []
    assert hook(AUTO).returncode == BLOCKED


@pytest.mark.parametrize("command", [EXACT, MAPPED], ids=["exact-text", "action-mapped"])
def test_a_rejection_on_the_page_revokes_the_terminal_grant(proj, hook, decide, command):
    hook(command)
    _terminal_approve(proj)
    assert len(_grants(proj)) == 1
    assert decide(decision="rejected").status_code == 200
    assert _grants(proj) == []
    assert hook(command).returncode == BLOCKED


@pytest.mark.parametrize("command", [EXACT, MAPPED], ids=["exact-text", "action-mapped"])
def test_a_grant_that_could_not_be_revoked_is_refused_and_removed(proj, hook, decide, ap, monkeypatch, command):
    monkeypatch.setattr(ap, "_revoke_grants", lambda _rid: None)
    hook(command)
    _terminal_approve(proj)
    decide(decision="rejected")
    assert len(_grants(proj)) == 1
    r = hook(command)
    assert r.returncode == BLOCKED and "already used" in r.stderr
    assert _grants(proj) == []


@pytest.mark.parametrize("command", [EXACT, MAPPED], ids=["exact-text", "action-mapped"])
@pytest.mark.parametrize("answer", ["used", "rejected"])
def test_the_terminal_cannot_answer_a_closed_request(proj, hook, decide, ap, monkeypatch, command, answer):
    monkeypatch.setattr(ap, "_revoke_grants", lambda _rid: None)   # the question is still there
    hook(command)
    decide(decision="approved" if answer == "used" else "rejected")
    if answer == "used":
        assert hook(command).returncode == ALLOWED
    r = _terminal(proj)
    assert r.returncode != 0 and "nothing was approved" in r.stderr
    assert _grants(proj) == [] and hook(command).returncode == BLOCKED


@pytest.mark.parametrize("command", [EXACT, MAPPED], ids=["exact-text", "action-mapped"])
def test_the_terminal_rechecks_the_request_after_waiting(proj, hook, command):
    """It starts while the request is open and gets the lock after that was used."""
    hook(command)
    card, out = _card(proj), []
    t = threading.Thread(target=lambda: out.append(_terminal(proj)))
    with tr.approval_lock(str(proj)):
        t.start()
        time.sleep(2)
        assert t.is_alive() and _grants(proj) == []
        tr.close(str(proj), card["command_hash"], card["request_id"], "test")
    t.join(30)
    assert out[0].returncode != 0 and _grants(proj) == []
    assert hook(command).returncode == BLOCKED


def test_an_action_grant_used_by_another_text_closes_its_own_request(proj, hook, decide):
    hook(MAPPED)
    h, rid = _card_hash(proj), _card(proj)["request_id"]
    _terminal_approve(proj)
    assert hook(VARIANT).returncode == ALLOWED
    assert _card(proj, "resolved")["request_id"] == rid and _card(proj, "resolved")["status"] == "consumed"
    assert decide(h, request_id=rid).status_code == 409
    assert [hook(c).returncode for c in (MAPPED, VARIANT)] == [BLOCKED, BLOCKED]


def test_a_push_grant_dies_with_its_request_at_pre_push_too(proj, hook, decide):
    hook(PUSH)
    _terminal_approve(proj)
    assert decide(decision="rejected").status_code == 200
    assert _prepush(proj).returncode != 0


def test_a_push_grant_used_at_pre_push_closes_the_page_request(proj, hook, decide):
    hook(PUSH)
    h, rid = _card_hash(proj), _card(proj)["request_id"]
    _terminal_approve(proj)
    assert _prepush(proj).returncode == 0                  # started from a script: no text gate
    assert decide(h, request_id=rid).status_code == 409
    assert hook(PUSH).returncode == BLOCKED


def test_a_push_admitted_at_the_text_gate_is_still_consumed_at_pre_push(proj, hook):
    hook(PUSH)
    _terminal_approve(proj)
    assert hook(PUSH).returncode == ALLOWED
    assert [_prepush(proj).returncode == 0 for _ in range(2)] == [True, False]


def test_grants_without_a_request_id_admit_nothing(proj, hook):
    hook(EXACT)
    grant = proj / ".context/working/.tier0-approval"
    grant.write_text(f"{_card_hash(proj)} {int(time.time())}\n")
    assert hook(EXACT).returncode == BLOCKED and not grant.exists()
    hook(MAPPED)
    _terminal_approve(proj)
    store = proj / ".context/working/tier0-action-approvals.json"
    data = json.loads(store.read_text())
    for rec in data["approvals"]:
        del rec["request_id"]
    store.write_text(json.dumps(data))
    assert hook(MAPPED).returncode == BLOCKED and _grants(proj) == []


# ── U2: only a run that never started gives the approval back ────────────────

def _fake_fw(proj, ap, monkeypatch, body, mode=0o755):
    fw = proj / ".agentic-framework/bin/fw"
    fw.parent.mkdir(parents=True)
    fw.write_text(body)
    fw.chmod(mode)
    monkeypatch.setattr(ap, "PROJECT_ROOT", proj)


@pytest.mark.parametrize("code", [1, 124, 137, 143])
def test_a_started_run_that_fails_leaves_the_approval_used(proj, hook, decide, ap, monkeypatch, code):
    _fake_fw(proj, ap, monkeypatch, f"#!/bin/sh\necho ran >> '{proj}/ran'\nexit {code}\n")
    hook(AUTO)
    r = decide()
    assert b"can retry" not in r.data and b"This approval is used" in r.data
    assert (proj / "ran").read_text() == "ran\n"
    assert _card(proj, "resolved")["status"] == "consumed"
    assert hook(AUTO).returncode == BLOCKED


def test_a_run_that_never_started_gives_one_retry(proj, hook, decide, ap, monkeypatch):
    _fake_fw(proj, ap, monkeypatch, "#!/nonexistent/interpreter\n")
    hook(AUTO)
    assert b"did not start" in decide().data
    assert [hook(AUTO).returncode for _ in range(2)] == [ALLOWED, BLOCKED]


# ── U3: the action path closes the request first, or blocks ──────────────────

def test_action_path_blocks_while_the_approval_lock_is_busy(proj, hook):
    hook(MAPPED)
    _terminal_approve(proj)
    with tr.approval_lock(str(proj)):
        r = hook(MAPPED, TIER0_LOCK_TIMEOUT="0.2")
    assert r.returncode == BLOCKED and "approval lock could not be taken" in r.stderr
    assert len(_grants(proj)) == 1                          # not used, not lost
    assert [hook(MAPPED).returncode for _ in range(2)] == [ALLOWED, BLOCKED]


def test_action_path_blocks_when_the_request_cannot_be_closed(proj, hook):
    hook(MAPPED)
    _terminal_approve(proj)
    obstacle = proj / f".context/approvals/pending-{_card_hash(proj)[:12]}.yaml.tmp"
    obstacle.mkdir()
    r = hook(MAPPED)
    assert r.returncode == BLOCKED and "could not be changed" in r.stderr
    assert _bypasses(proj) == []
    obstacle.rmdir()
    assert [hook(MAPPED).returncode for _ in range(2)] == [ALLOWED, BLOCKED]


def test_action_path_stopped_after_closing_the_request_admits_nothing(proj, hook, decide):
    hook(MAPPED)
    h, rid = _card_hash(proj), _card(proj)["request_id"]
    _terminal_approve(proj)
    obstacle = proj / ".context/working/tier0-action-approvals.json.tmp"
    obstacle.mkdir()
    r = hook(MAPPED)
    assert r.returncode == BLOCKED and "could not be changed" in r.stderr
    assert _bypasses(proj) == []
    obstacle.rmdir()
    assert hook(MAPPED).returncode == BLOCKED and _grants(proj) == []
    assert decide(h, request_id=rid).status_code == 409


# ── U4: one deadline for every wait of the hook ──────────────────────────────

@pytest.mark.parametrize("held", ["approval", "store", "both"])
def test_contention_ends_in_a_block_at_the_shared_deadline(proj, hook, held):
    hook(MAPPED)
    _terminal_approve(proj)
    work = proj / ".context/working"
    start = time.monotonic()
    hook(EXACT)                                             # the hook's own time, nothing held
    base = time.monotonic() - start
    names = {"approval": [".tier0-approval.lock"], "store": ["tier0-action-approvals.json.lock"]}
    files = [open(work / n, "a") for n in names.get(held, sum(names.values(), []))]
    try:
        for fh in files:
            fcntl.flock(fh, fcntl.LOCK_EX)
        start = time.monotonic()
        r = hook(MAPPED, TIER0_LOCK_TIMEOUT="2", TIER0_STORE_LOCK_TIMEOUT="30")
        took = time.monotonic() - start
    finally:
        for fh in files:
            fh.close()
    assert r.returncode == BLOCKED
    assert ("is busy" if held == "store" else "lock could not be taken") in r.stderr
    assert 2 <= took < 2 + 3 * base + 5                     # far below 2 + 30


def test_the_shared_deadline_has_an_upper_bound(monkeypatch):
    waits = {}
    for value in ("", "3", "0", "9999", "inf", "nan", "-1", "x"):
        monkeypatch.setenv("TIER0_LOCK_TIMEOUT", value)
        waits[value] = tr.hook_wait()
    assert waits == {"": 10, "3": 3, "0": 0, "9999": 20, "inf": 20, "nan": 20, "-1": 20, "x": 10}
    assert max(waits.values()) <= 60 / 2


def test_a_later_wait_gets_only_what_is_left(monkeypatch):
    monkeypatch.setenv("TIER0_DEADLINE", str(time.monotonic() + 1))
    assert tr.deadline(30) - time.monotonic() <= 1
    monkeypatch.setenv("TIER0_DEADLINE", "0")               # passed: a free lock is still taken
    assert tr.deadline(30) == 0


# ── U5: withdraw, expiry and clean-up hold the lock ──────────────────────────

def _maintain(proj, op):
    if op == "cleanup":
        argv = [sys.executable, str(ROOT / "lib/tier0_request.py"), "cleanup", "7200", "604800"]
    elif op == "expire":
        argv = [str(ROOT / "bin/fw"), "approvals", "expire"]
    else:
        argv = [str(ROOT / "bin/fw"), "approvals", "withdraw", _card_hash(proj), "--reason", "test"]
    return subprocess.Popen(argv, env=_env(proj), cwd=proj, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)


def _age(proj, **fields):
    (f,) = (proj / ".context/approvals").glob("pending-*.yaml")
    f.write_text(yaml.safe_dump({**yaml.safe_load(f.read_text()), "timestamp": "2026-01-01T00:00:00Z", **fields}))
    os.utime(f, (time.time() - 9000,) * 2)


@pytest.mark.parametrize("op", ["withdraw", "expire", "cleanup"])
@pytest.mark.parametrize("meanwhile", ["used", "rejected", "approved"])
def test_maintenance_racing_a_decision_restores_nothing(proj, hook, op, meanwhile):
    hook(EXACT)
    _age(proj)
    card, root = _card(proj), str(proj)
    paths = [Path(tr.card_path(root, s, card["command_hash"])) for s in ("pending", "resolved")]
    with tr.approval_lock(root):
        p = _maintain(proj, op)
        time.sleep(2)                                       # it has started, and waits
        assert op == "cleanup" or p.poll() is None
        assert paths[0].exists()
        if meanwhile == "used":
            tr.close(root, card["command_hash"], card["request_id"], "test")
        else:
            card.update(status=meanwhile, response={"decision": meanwhile, "responded_at": tr.now_iso()})
            tr.write_card(str(paths[0]), card)
            os.replace(*paths)
    p.communicate(timeout=30)
    assert not paths[0].exists()
    assert _card(proj, "resolved")["status"] == ("consumed" if meanwhile == "used" else meanwhile)
    expected = [ALLOWED, BLOCKED] if meanwhile == "approved" else [BLOCKED, BLOCKED]
    assert [hook(EXACT).returncode for _ in range(2)] == expected


@pytest.mark.parametrize("op", ["withdraw", "expire", "cleanup"])
@pytest.mark.parametrize("command", [EXACT, MAPPED], ids=["exact-text", "action-mapped"])
def test_a_grant_does_not_outlive_a_request_that_was_taken_away(proj, hook, op, command):
    hook(command)
    grant = proj / ".context/working/.tier0-approval"
    _terminal_approve(proj)
    _age(proj, granted_at="2026-01-01T00:00:00Z", granted_until="2026-01-01T00:05:00Z")
    saved = grant.read_bytes() if grant.exists() else None
    if op == "withdraw" and saved:
        grant.unlink()                                      # withdraw refuses a granted request
    p = _maintain(proj, op)
    assert p.wait(30) == 0, p.communicate()
    if op == "withdraw" and saved:
        grant.write_bytes(saved)
    assert not list((proj / ".context/approvals").glob("pending-*"))
    r = hook(command)
    assert r.returncode == BLOCKED and _grants(proj) == []
    assert "expired or was removed" in r.stderr


def test_the_checkpoint_hook_removes_old_cards(proj, hook):
    hook(EXACT)
    _age(proj)
    for _ in range(3):
        subprocess.run(["bash", str(ROOT / "agents/context/checkpoint.sh"), "post-tool"], input="{}",
                       env=_env(proj), cwd=proj, capture_output=True, text=True, timeout=60)
    assert _records(proj) == []


# ── V1: the terminal grants exactly the request it showed ────────────────────

EXACT2 = 'git reset --hard "HEAD~2"'
QUESTIONS = (".tier0-approval.pending", ".tier0-action.pending.json")


def _take_questions(proj):
    """The terminal's questions, removed from where the verb looks."""
    files = [proj / ".context/working" / n for n in QUESTIONS]
    saved = {f: f.read_text() for f in files if f.is_file()}
    [f.unlink() for f in saved]
    return saved


def _put_questions(proj, saved):
    _take_questions(proj)
    [f.write_text(text) for f, text in saved.items()]


def _terminal_while_waiting(proj, change):
    """Run the verb; once it has shown its request and waits for the lock, call `change`."""
    with tr.approval_lock(str(proj)):
        p = subprocess.Popen([str(ROOT / "bin/fw"), "tier0", *APPROVE], env=_env(proj), cwd=proj,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        shown = ""
        for line in p.stdout:                               # the last line before it grants
            shown += line
            if "logged for audit" in line or "or path does not" in line:
                break
        else:
            pytest.fail(shown + p.stderr.read())
        change()
        assert p.poll() is None
    out, err = p.communicate(timeout=30)
    return p.returncode, shown + out, err


@pytest.mark.parametrize("shown,other", [(EXACT, EXACT2), (EXACT, MAPPED), (MAPPED, EXACT), (MAPPED, PUSH)])
def test_the_terminal_never_grants_a_request_it_did_not_show(proj, hook, shown, other):
    hook(shown)
    first = _take_questions(proj)
    hook(other)
    second = _take_questions(proj)
    assert first and second
    _put_questions(proj, first)
    code, out, err = _terminal_while_waiting(proj, lambda: _put_questions(proj, second))
    assert code != 0 and "Approved." not in out
    assert "the request changed while you were approving; run it again" in err
    assert _grants(proj) == [] and _take_questions(proj) == second
    _put_questions(proj, second)
    assert hook(shown).returncode == BLOCKED                # files `shown` again
    _put_questions(proj, second)
    _terminal_approve(proj)                                 # the other one can still be approved
    assert hook(other).returncode == ALLOWED


def test_the_same_request_with_other_content_is_refused(proj, hook):
    hook(MAPPED)

    def swap():
        f = proj / ".context/working" / QUESTIONS[1]
        asked = json.loads(f.read_text())
        asked["actions"][0]["targets"]["target"] = "0" * 40
        f.write_text(json.dumps(asked))
    code, _out, err = _terminal_while_waiting(proj, swap)
    assert code != 0 and "changed while you were approving" in err and _grants(proj) == []


def test_a_request_withdrawn_meanwhile_is_refused(proj, hook):
    hook(EXACT)
    code, _out, err = _terminal_while_waiting(proj, lambda: _take_questions(proj))
    assert code != 0 and "changed while you were approving" in err and _grants(proj) == []


def test_the_terminal_shows_the_exact_command(proj, hook):
    hook(EXACT)
    assert EXACT in _terminal(proj).stdout
    hook("git reset --hard \"a\x1b[2Kb\"")
    out = _terminal(proj).stdout
    assert "\x1b[2K" not in out and "\\x1b[2K" in out


@pytest.mark.parametrize("command,verb", [(EXACT, "exact"), (MAPPED, "pending")])
def test_a_grant_must_name_the_request(proj, hook, command, verb):
    hook(command)
    r = subprocess.run([sys.executable, str(ROOT / "lib" / "tier0_action.py"), "approve-" + verb, "300"],
                       env=_env(proj), cwd=proj, capture_output=True, text=True, timeout=60)
    assert r.returncode == 2 and _grants(proj) == []


# ── V2: clean-up and expiry leave valid approvals alone ──────────────────────

@pytest.mark.parametrize("op", ["expire", "cleanup"])
@pytest.mark.parametrize("command", [EXACT, MAPPED], ids=["exact-text", "action-mapped"])
def test_an_old_request_granted_just_now_is_kept(proj, hook, op, command):
    hook(command)
    _age(proj)
    _terminal_approve(proj)
    (f,) = (proj / ".context/approvals").glob("pending-*.yaml")
    os.utime(f, (time.time() - 9000,) * 2)                  # the card, not the file's age, decides
    assert _maintain(proj, op).wait(30) == 0
    assert _records(proj) == ["pending"]
    assert [hook(command).returncode for _ in range(2)] == [ALLOWED, BLOCKED]


@pytest.mark.parametrize("op", ["expire", "cleanup"])
def test_a_grant_longer_than_the_age_limit_is_kept_until_it_ends(proj, hook, op):
    hook(EXACT)
    _age(proj, granted_at="2026-01-01T00:00:00Z", granted_until=tr.now_iso(600))
    assert _maintain(proj, op).wait(30) == 0
    assert _records(proj) == ["pending"]


@pytest.mark.parametrize("op", ["expire", "cleanup"])
def test_an_unused_approval_survives_a_newer_request(proj, hook, decide, op):
    hook(EXACT)
    decide()
    with tr.approval_lock(str(proj)):                       # blocked: nothing could be checked
        assert hook(EXACT, TIER0_LOCK_TIMEOUT="0.2").returncode == BLOCKED
    card = {**_card(proj, "resolved"), "status": "pending", "request_id": "T0R-newer"}
    tr.write_card(tr.card_path(str(proj), "pending", card["command_hash"]), card)
    _age(proj)
    assert _maintain(proj, op).wait(30) == 0
    assert _records(proj) == ["resolved"] and _card(proj, "resolved")["status"] == "approved"
    assert [hook(EXACT).returncode for _ in range(2)] == [ALLOWED, BLOCKED]


def test_a_retry_keeps_the_grant_time_on_the_card(proj, hook):
    hook(EXACT)
    _terminal_approve(proj)
    until = _card(proj)["granted_until"]
    (proj / ".context/working/.tier0-approval").unlink()    # so the retry is blocked and filed again
    assert hook(EXACT).returncode == BLOCKED
    assert _card(proj)["granted_until"] == until


# ── V3: stopped at any point, an admitted run is logged or its gap recorded ──

@pytest.mark.parametrize("log_works", [True, False])
@pytest.mark.parametrize("how", ["watchtower", "terminal-exact", "terminal-action"])
def test_a_hook_killed_once_the_approval_is_used_has_logged_the_run(
        proj, hook, decide, tmp_path, monkeypatch, how, log_works):
    command = MAPPED if how == "terminal-action" else EXACT
    hook(command)
    decide() if how == "watchtower" else _terminal_approve(proj)
    if not log_works:
        (proj / ".context/bypass-log.yaml").mkdir()
    with monkeypatch.context() as m:
        m.setitem(globals(), "HOOK", _framework_copy(tmp_path, edit=lambda s: s.replace(
            "_t0_mark_consumed() { ", "_t0_mark_consumed() { kill -9 $$; ")))
        assert hook(command).returncode == -9
    if log_works:
        (entry,) = _bypasses(proj)
        assert entry["command_preview"] == command
    else:
        (event,) = _events(proj, "bypass-log-failed")
        assert event["entry"]["command_preview"] == command
    assert hook(command).returncode == BLOCKED


def test_the_action_path_logs_before_it_uses_the_grant(proj, hook, monkeypatch):
    import tier0_action as ta
    hook(MAPPED)
    _terminal_approve(proj)
    acts = json.loads((proj / ".context/working/tier0-action-approvals.json").read_text())["approvals"]
    seen, real = [], tr.close
    monkeypatch.setattr(tr, "close", lambda *a: seen.append(len(_bypasses(proj))) or real(*a))
    assert ta.use(str(proj), acts, "text-gate", MAPPED)
    assert seen == [1] and len(_bypasses(proj)) == 1


# ── V4: after a partial failure the message does not promise too much ────────

@pytest.mark.parametrize("how", ["watchtower", "terminal-exact", "terminal-action", "action-store"])
def test_a_partly_used_approval_is_said_to_be_possibly_used(proj, hook, decide, how):
    command = EXACT if how in ("watchtower", "terminal-exact") else MAPPED
    hook(command)
    h = _card_hash(proj)
    decide() if how == "watchtower" else _terminal_approve(proj)
    if how == "action-store":
        obstacle = proj / ".context/working/tier0-action-approvals.json.tmp"
    elif how == "watchtower":
        obstacle = Path(tr.card_path(str(proj), "resolved", h) + ".tmp")
    else:                                                   # rewritten, then not renamed
        obstacle = Path(tr.card_path(str(proj), "resolved", h))
    obstacle.mkdir()
    r = hook(command)
    assert r.returncode == BLOCKED
    assert "may be used up all the same" in r.stderr and "a new approval is needed" in r.stderr
    assert "nothing was changed" not in r.stderr
    assert _bypasses(proj) == [] and len(_events(proj, "run-not-admitted")) == 1


def test_a_busy_store_still_says_nothing_was_changed(proj, hook):
    hook(MAPPED)
    _terminal_approve(proj)
    with open(proj / ".context/working/tier0-action-approvals.json.lock", "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        r = hook(MAPPED, TIER0_LOCK_TIMEOUT="1")
    assert "nothing was changed" in r.stderr and "used up" not in r.stderr
    assert hook(MAPPED).returncode == ALLOWED


def test_a_blocked_run_that_stays_in_the_log_is_said(proj, monkeypatch):
    import tier0_action as ta
    entry = {"tier": 0, "command_preview": "x"}
    assert ta.record_admitted(str(proj), entry) == ""
    with monkeypatch.context() as m:
        m.setattr(ta, "_edit_bypasses", lambda *_a: (_ for _ in ()).throw(OSError("injected")))
        assert "may still list it" in ta.record_not_admitted(str(proj), entry)
    assert ta.record_not_admitted(str(proj), entry) == "" and _bypasses(proj) == []


# ── What the operator sees after a decision (found by rendering each state) ──

@pytest.mark.parametrize("outcome,colour", [("ok", "ins"), ("failed", "del"), ("unknown", "del"),
                                            ("not-started", "del")])
def test_auto_run_reply_colour_follows_the_outcome(hook, decide, ap, monkeypatch, outcome, colour):
    monkeypatch.setattr(ap, "_execute_inception_decide", lambda _p: _ran(outcome))
    hook(AUTO)
    r = decide()
    assert r.status_code == 200
    assert f"var(--pico-{colour}-color)" in r.data.decode()


def test_stale_tab_is_told_a_newer_request_waits(proj, hook, decide):
    hook(EXACT)
    h, rid = _card_hash(proj), _card(proj)["request_id"]
    assert decide(h, request_id=rid).status_code == 200
    assert hook(EXACT).returncode == ALLOWED
    assert hook(EXACT).returncode == BLOCKED          # files a newer request
    r = decide(h, request_id=rid)
    assert r.status_code == 409
    assert "A newer request is waiting: reload the page." in r.data.decode()


def test_replay_without_a_newer_request_says_nothing_more(proj, hook, decide):
    hook(EXACT)
    h, rid = _card_hash(proj), _card(proj)["request_id"]
    decide(h, request_id=rid)
    r = decide(h, request_id=rid)
    assert r.status_code == 409 and "newer request" not in r.data.decode()
