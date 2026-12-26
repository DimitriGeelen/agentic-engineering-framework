"""T-5854 round 3: every seat that runs the recording verbs is held to the same launcher checks (G1);
warn mode lets through the relative-launcher finding and nothing else (G2), and what it let through is
in the signed row (G3); the signed project root holds at start and complete for every kind (G4); a check
that cannot run is a refusal with a reason (G5).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parents[2]
for p in (_HERE, _HERE / "tests" / "unit"):
    sys.path.insert(0, str(p))

import _review_runtime as rt  # noqa: E402
import t3580_round3_test as r3  # noqa: E402
import test_t5854_round2_seat_identity as r2  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from t3580_judge_cli_test import FakeWorker, TID, _judge  # noqa: E402
from t3580_round7_test import hi  # noqa: E402,F401
from test_t5854_round2_seat_identity import (  # noqa: E402
    DENY_ONLY, VENDORED, _commit, _registered, _start, _user)

repo, rtrepo, seat = r3.repo, r3.rtrepo, r2.seat   # fixtures
VERB_KINDS = ["claude", "ollama-loop"]


def _deny_only(root):
    p = root / vl.WORKER_SETTINGS
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(DENY_ONLY))
    _commit(root, vl.WORKER_SETTINGS)


def _launch(root, kind="claude"):
    return vl.seat_launch(root, vl._head_sha(root), kind)


def _not_executable(root):
    (root / VENDORED).chmod(0o644)


# ── G1: every kind that runs the verbs, whatever the committed allow list ───

@pytest.mark.parametrize("deny_only", [False, True], ids=["allow-list", "deny-only"])
@pytest.mark.parametrize("kind", VERB_KINDS)
@pytest.mark.parametrize("break_it, why", [
    (r2._no_launcher, "could not record its verdict"),
    (_not_executable, "could not record its verdict"),
    (r2._change_content, "differs from the one committed"),
    (r2._retarget, "not one of this project's fw launchers"),
], ids=["missing", "not-executable", "changed", "retargeted"])
def test_a_seat_that_runs_the_verbs_needs_the_committed_launcher(hi, kind, deny_only, break_it, why):  # noqa: F811
    if deny_only:
        _deny_only(hi)
    want = {VENDORED: {"path": VENDORED, "sha256": vl._file_sha(hi / VENDORED)}}
    assert _launch(hi, kind).launchers == want                      # control
    break_it(hi)
    with pytest.raises(vl.VerdictRefused, match=why):
        _launch(hi, kind)


@pytest.mark.parametrize("when", ["start", "complete"])
@pytest.mark.parametrize("change", [r2._no_launcher, r2._change_content, _not_executable],
                         ids=["missing", "changed", "not-executable"])
def test_a_deny_only_seat_whose_launcher_changed_is_refused(hi, change, when):  # noqa: F811
    _deny_only(hi)
    rt.dispatch(hi, "rv-1", TID)
    if when == "complete":
        assert rt.take_secret(hi, "rv-1")
    change(hi)
    with pytest.raises(vl.VerdictRefused, match="is not the one registered with the dispatch"):
        _start(hi) if when == "start" else rt.finish(hi, "rv-1")


def test_the_judge_dispatches_no_deny_only_seat_without_a_launcher(hi):  # noqa: F811
    _deny_only(hi)
    (hi / VENDORED).unlink()
    w = FakeWorker()
    res = _judge(hi, dispatcher=w)
    assert res["code"] == 1 and "could not record its verdict" in res["error"] and not w.calls


def test_the_home_directory_check_covers_every_kind_that_runs_the_verbs(hi, monkeypatch):  # noqa: F811
    monkeypatch.setenv("HOME", str(hi))
    for kind in VERB_KINDS:
        with pytest.raises(vl.VerdictRefused, match="is a home directory"):
            _launch(hi, kind)
    for kind in vl.HARNESS_KINDS:
        assert _launch(hi, kind).launchers == {}


# ── G2 + G3: the user settings ──────────────────────────────────────────────

@pytest.fixture()
def home(tmp_path_factory, monkeypatch):
    """The operator's settings, in warn mode (the shipped default)."""
    h = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(h))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    assert vl.USER_SETTINGS_REFUSE is False
    return h


def _find(home, **settings):
    """The findings on these user settings, by code (what seat_launch records)."""
    _user(home, json.dumps(settings))
    return {f["code"]: f for f in vl._warn_user_settings(vl._user_settings_findings())}


@pytest.mark.parametrize("text", [
    "{not json", "[]", "null", '{"permissions": []}', '{"permissions": {"allow": "Bash(*)"}}',
    '{"permissions": {"allow": ["Bash(*)", 7]}}', '{"permissions": {"allow": null}}',
    '{"permissions": {"defaultMode": 1}}', '{"env": ["PATH"]}', '{"hooks": "x"}', "[" * 200000],
    ids=[f"shape{i}" for i in range(11)])
def test_warn_mode_still_refuses_settings_it_cannot_check(hi, home, text):  # noqa: F811
    _user(home, text)
    with pytest.raises(vl.VerdictRefused, match="cannot be checked"):
        rt.dispatch(hi, "rv-1", TID)
    assert _registered(hi) is None


def test_warn_mode_still_refuses_an_unreadable_file(hi, home):  # noqa: F811
    (home / ".claude" / "settings.json").mkdir(parents=True)
    with pytest.raises(vl.VerdictRefused, match="cannot be checked"):
        _launch(hi)


@pytest.mark.parametrize("break_it, why", [(r2._no_launcher, "could not record its verdict"),
                                           (r2._change_content, "differs from the one committed")])
def test_warn_mode_does_not_carry_another_fault_through(hi, home, break_it, why):  # noqa: F811
    _user(home, r2._allow("Bash(*)"))
    rt.dispatch(hi, "rv-0", TID)                                   # control: warned, registered
    break_it(hi)
    with pytest.raises(vl.VerdictRefused, match=why):
        rt.dispatch(hi, "rv-1", TID)
    assert _registered(hi) is None
    with pytest.raises(vl.VerdictRefused, match="is not (what|the one registered)"):
        _start(hi, "rv-0")


WRAPPERS = ["Bash(bash:*)", "Bash(env:*)", "Bash(python3:*)", "Bash(sh:*)", "Bash(bash *)", "Bash(/bin/bash:*)",
            "Bash(bash)", "Bash(bash*)", "Bash(env X=1 *)", "Bash(env -i bash:*)", "Bash(timeout 60 *)",
            "Bash(bash -c:*)", "Bash(bash bin/fw audit)", "Bash(bash tests/*)"]
GLOBS = ["Bash(tests/*)", "Bash(tests/*:*)", "Bash(tests/unit*)"]
NO_ROUTE = ["Bash(bash tests/run.sh:*)", "Bash(python3 -m pytest:*)", "Bash(python3 --version)", "Bash(git:*)",
            "Bash(ls *)", "Bash(/opt/p/tests/*)", "Read(tests/*)", "Bash(tests/run.sh:*)"]


@pytest.mark.parametrize("rule, code", [(r, "wrapper-rule") for r in WRAPPERS]
                         + [(r, "launcher-glob") for r in GLOBS]
                         + [(r, "relative-launcher") for r in r2.RELATIVE])
def test_a_rule_that_reaches_a_launcher_is_named(home, capsys, rule, code):
    found = _find(home, permissions={"allow": [*NO_ROUTE, *r2.HARMLESS, rule]})
    assert set(found) == {code} and found[code]["count"] == 1
    at = len(NO_ROUTE) + len(r2.HARMLESS) + 1
    assert re.findall(r"#(\d+)", capsys.readouterr().err) == [str(at)]      # round 4: by position


def test_rules_without_a_route_are_not_reported(home, capsys):
    assert _find(home, permissions={"allow": [*NO_ROUTE, *r2.HARMLESS]}) == {}
    assert "WARN" not in capsys.readouterr().err


def test_env_hooks_and_the_default_mode_are_named(home, capsys):
    found = _find(home, env={"FW_REVIEW_WORKER": "s3cret", "PROJECT_ROOT": "/x", "PATH": "/y",
                             "BASH_ENV": "/z", "EDITOR": "vi", "MY_PATH": "/q"},
                  hooks={"PreToolUse": []}, permissions={"defaultMode": "bypassPermissions"})
    assert {c: f["names"] for c, f in found.items()} == {
        "env": ["env:BASH_ENV (1)", "env:FW_* (1)", "env:PATH (1)", "env:PROJECT_ROOT (1)"],
        "hooks": ["hooks:PreToolUse (1)"],
        "default-mode": ["bypassPermissions"]}
    err = capsys.readouterr().err
    assert err.count("WARN (T-5854") == 3 and "s3cret" not in err
    for mode in vl._STRICT_MODES:
        assert _find(home, permissions={"defaultMode": mode}, hooks={}, env={"EDITOR": "vi"}) == {}


def test_the_findings_are_in_the_signed_row(hi, home):  # noqa: F811
    rt.dispatch(hi, "rv-0", TID)
    assert _registered(hi, "rv-0")["user_settings"] == []           # checked, nothing found
    _user(home, json.dumps({"permissions": {"allow": ["Bash(*)", "Bash(bash:*)"], "defaultMode": "auto"},
                            "env": {"PATH": "/y"}, "hooks": {"Stop": []}}))
    rt.dispatch(hi, "rv-1", TID)
    assert _registered(hi)["user_settings"] == [
        {"code": "relative-launcher", "count": 1, "names": ["Bash(*)"]},
        {"code": "wrapper-rule", "count": 1, "names": ["Bash(bash *)"]},
        {"code": "env", "count": 1, "names": ["env:PATH (1)"]},
        {"code": "hooks", "count": 1, "names": ["hooks:Stop (1)"]},
        {"code": "default-mode", "count": 1, "names": ["auto"]}]
    p = hi / vl.DISPATCHES
    lines = p.read_text().splitlines()
    row = json.loads(lines[-1])
    for forged in ({**row, "user_settings": []}, {k: v for k, v in row.items() if k != "user_settings"}):
        p.write_text("\n".join([*lines[:-1], json.dumps(forged)]) + "\n")
        assert "invalid signature" in vl.dispatch_record(hi, "rv-1")[1]


def test_the_row_carries_no_argument_and_a_bounded_list(hi, home):  # noqa: F811
    """The registry is committed; the operator's settings are private."""
    rules = [*(f"Bash(bin/fw config set TOKEN s3cret{i})" for i in range(30)), "Bash(X=s3cret bin/fw audit)",
             "Bash(K=s3cret*)", *(f"Bash(e{i}/*)" for i in range(40))]
    _user(home, r2._allow(*rules))
    rt.dispatch(hi, "rv-1", TID)
    got = {f["code"]: f for f in _registered(hi)["user_settings"]}
    assert "s3cret" not in (hi / vl.DISPATCHES).read_text()
    assert got["relative-launcher"] == {"code": "relative-launcher", "count": 31,
                                        "names": ["Bash(bin/fw …)", "Bash(…) #31"]}
    assert got["launcher-glob"]["count"] == 41 and len(got["launcher-glob"]["names"]) == vl._RECORDED_NAMES


def test_a_setting_added_after_registration_is_in_the_signed_start_row(hi, home):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    rt.dispatch(hi, "rv-2", TID)
    assert _start(hi)[0]["user_settings"] == []                      # round 4: always recorded
    _user(home, r2._allow("Bash(env:*)"))
    row, _secret = _start(hi, "rv-2")
    assert [f["code"] for f in row["user_settings"]] == ["wrapper-rule"] and vl._signed_ok(hi, row)


def test_ollama_loop_does_not_depend_on_the_user_settings(hi, home):  # noqa: F811
    _user(home, "{not json")
    assert _launch(hi, "ollama-loop").user_settings == []


# ── G4: the signed root, for every kind ─────────────────────────────────────

@pytest.mark.parametrize("kind", [*VERB_KINDS, *vl.HARNESS_KINDS])
def test_the_registered_root_is_compared_for_every_kind(hi, kind, tmp_path):  # noqa: F811
    """A copy of the project, registry and key included, is not the registered project."""
    rt.dispatch(hi, "rv-1", TID)
    w = rt.wdir_for(hi, "rv-1")
    launch = _launch(hi, kind)
    (w / "settings.json").write_text(launch.settings)
    # As a registration of this kind signs it (the fixture registry commits no harness binary).
    drec = {**_registered(hi), "worker_kind": kind, "launchers": launch.launchers,
            "settings_sha256": vl._file_sha(w / "settings.json")}
    copy = tmp_path / "copy"
    shutil.copytree(hi, copy, symlinks=True)
    for fault in (lambda *a: vl._launch_fault(*a)[0], vl._inputs_fault):   # what start and complete run
        assert fault(drec, w, hi) == ""                              # control
        assert "was registered for" in fault(drec, w, copy)


@pytest.mark.parametrize("when", ["start", "complete"])
def test_start_and_complete_refuse_another_root(hi, tmp_path, when):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    w = rt.wdir_for(hi, "rv-1")
    secret = rt.take_secret(hi, "rv-1") if when == "complete" else ""
    copy = tmp_path / "copy"
    shutil.copytree(hi, copy, symlinks=True)
    (w / "exit_code").write_text("0\n")
    with rt.as_runtime(), pytest.raises(vl.VerdictRefused, match="was registered for"):
        if when == "start":
            vl.start("rv-1", wdir=str(w), root=copy)
        else:
            vl.complete("rv-1", wdir=str(w), exit_code=0, session="rv-1", secret=secret, root=copy)
    assert not vl._completions_for(copy, "rv-1")


# ── G5: a check that cannot run ─────────────────────────────────────────────

def _break_git(monkeypatch, exc):
    real = subprocess.run

    def run(cmd, *a, **k):
        if cmd[0] == "git":
            raise exc
        return real(cmd, *a, **k)
    monkeypatch.setattr(vl.subprocess, "run", run)
    monkeypatch.setattr(vl.commit_records, "_run", run)
    monkeypatch.setattr(vl, "_catfile_show", lambda *a, **k: None)
    vl._GIT_MEMO.clear()


ERRORS = [subprocess.TimeoutExpired("git", 60), FileNotFoundError(2, "No such file", "git")]


@pytest.mark.parametrize("exc", ERRORS, ids=["timeout", "no-git"])
def test_git_failing_is_a_refusal_at_every_entry_point(hi, monkeypatch, exc):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    rt.dispatch(hi, "rv-2", TID)
    head = vl._head_sha(hi)
    secret = rt.take_secret(hi, "rv-2")
    w = rt.wdir_for(hi, "rv-2")
    (w / "exit_code").write_text("0\n")
    _break_git(monkeypatch, exc)
    why = "could not run a check it depends on|cannot be checked against"
    with pytest.raises(vl.VerdictRefused, match=why):
        vl.seat_launch(hi, head)
    with pytest.raises(vl.VerdictRefused, match=why):
        rt.dispatch(hi, "rv-3", TID, revision=head)
    with pytest.raises(vl.VerdictRefused, match=why):
        _start(hi)
    with rt.as_runtime(), pytest.raises(vl.VerdictRefused, match=why):
        vl.complete("rv-2", wdir=str(w), exit_code=0, session="rv-2", secret=secret, root=hi)
    fake = FakeWorker()
    res = _judge(hi, dispatcher=fake)
    assert res["code"] == 1 and type(exc).__name__ in res["error"] and not fake.calls


def test_the_judge_reports_a_git_error_in_the_preflight(hi, monkeypatch):  # noqa: F811
    real = vl._launcher_pins

    def pins(*a):
        _break_git(monkeypatch, ERRORS[0])
        return real(*a)
    monkeypatch.setattr(vl, "_launcher_pins", pins)
    w = FakeWorker()
    res = _judge(hi, dispatcher=w)
    assert res["code"] == 1 and "nothing dispatched: claude" in res["error"] and not w.calls


@pytest.mark.parametrize("entry", ["register", "start", "complete", "review-env"])
def test_a_worker_directory_that_cannot_be_resolved_is_refused(hi, entry, monkeypatch):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    secret = rt.take_secret(hi, "rv-1") if entry == "complete" else ""
    real = Path.resolve

    def resolve(self, strict=False):
        if self.name == "loop":
            raise RuntimeError("Symlink loop")
        return real(self, strict=strict)
    monkeypatch.setattr(Path, "resolve", resolve)
    loop = str(hi / "loop")
    with rt.as_runtime(), pytest.raises(vl.VerdictRefused, match="cannot be resolved"):
        {"register": lambda: vl.register_dispatch("rv-9", TID, "review", wdir=loop, root=hi),
         "start": lambda: vl.start("rv-1", wdir=loop, root=hi),
         "complete": lambda: vl.complete("rv-1", wdir=loop, exit_code=0, secret=secret, root=hi),
         "review-env": lambda: vl.review_env("rv-1", wdir=loop, root=hi)}[entry]()


def test_the_registration_command_prints_a_refusal_not_a_traceback(hi):  # noqa: F811
    r2._no_launcher(hi)
    w = rt.wdir_for(hi, "rv-1")
    rt.write_launch(w)
    r = r2._ledger_cli(hi, "register-dispatch", "--dispatch-id", "rv-1", "--task", TID, "--task-type",
                       "review", "--wdir", str(w), "--worker-bin", rt.WORKER_BIN, did="")
    assert r.returncode == 1 and r.stderr.startswith("REFUSED: ") and "Traceback" not in r.stderr
    assert "could not record its verdict" in r.stderr


def test_a_command_running_seat_without_a_revision_is_refused_early(hi, monkeypatch):  # noqa: F811
    for kind in VERB_KINDS:
        with pytest.raises(vl.VerdictRefused, match="has no commit"):
            vl.seat_launch(hi, "", kind)
    monkeypatch.setattr(vl, "_head_sha", lambda root: "")
    w = FakeWorker()
    for dry in (True, False):
        res = _judge(hi, dispatcher=w, dry_run=dry)
        assert res["code"] == 1 and "nothing dispatched: claude" in res["error"], dry
        assert "has no commit" in res["error"] and not w.calls


def _brief_raising(monkeypatch, exc):
    kinds = []

    def brief(*a, kind="", **k):
        kinds.append(kind)
        raise exc
    monkeypatch.setattr(judge_cli, "_build_brief", brief)
    return kinds


def test_only_a_launcher_path_error_selects_the_brief_without_commands(hi, monkeypatch):  # noqa: F811
    kinds = _brief_raising(monkeypatch, ValueError("a bug"))
    with pytest.raises(ValueError, match="a bug"):
        _judge(hi, dispatcher=FakeWorker())
    assert not set(kinds) & set(vl.HARNESS_KINDS)


def test_a_dispatched_seat_never_gets_the_brief_without_commands(hi, monkeypatch):  # noqa: F811
    """Matched by seat name: a plan entry that is a changed copy is still the dispatched seat."""
    real_plan = judge_cli._plan_seats

    def plan(*a, **k):
        out = real_plan(*a, **k)
        out["dispatch"] = [{**s, "note": "copy"} for s in out["dispatch"]]
        return out
    monkeypatch.setattr(judge_cli, "_plan_seats", plan)
    kinds = _brief_raising(monkeypatch, vl.LauncherPathError("no path"))
    w = FakeWorker()
    res = _judge(hi, dispatcher=w)
    assert res["code"] == 1 and res["error"] == "nothing dispatched: no path" and not w.calls
    assert not set(kinds) & set(vl.HARNESS_KINDS)


# ── G6: the remaining verbs from the decoy, and the runtime's verb mid-run ──

@pytest.mark.parametrize("seat", ["norecord"], indirect=True)
def test_record_and_store_evidence_from_a_decoy_directory_act_on_the_registered_project(seat):  # noqa: F811
    from PIL import Image
    root, decoy, run = seat
    did = r2._registered_id(root)
    assert not vl._read(vl.VERDICTS, root)
    report = vl.seat_report_path(TID, 1, did)
    shot = Path(_registered(root, did)["wdir"]) / "tmp" / "shot.png"
    shot.parent.mkdir(exist_ok=True)
    Image.new("RGB", (8, 8), "red").save(shot)
    out = run("store-evidence", str(shot))
    assert out.returncode == 0, out.stderr
    assert (root / out.stdout.strip()).is_file()
    out = run("record", TID, "--ac", "1", "--outcome", "green", "--rung",
              "rung-1-same-vendor-independent", "--digest", vl.criterion_digest(r3._crit(root)),
              "--evidence", report)
    rows = vl._read(vl.VERDICTS, root)
    assert out.returncode == 0 and rows and rows[-1]["dispatch_id"] == did, out.stderr
    assert not (decoy / ".context").exists() and not (decoy / "ran").exists()


@pytest.mark.parametrize("inside", [True, False])
def test_record_for_worker_is_refused_on_a_started_uncompleted_dispatch(hi, inside, monkeypatch):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    assert rt.take_secret(hi, "rv-1") and not vl._completions_for(hi, "rv-1")
    if inside:
        monkeypatch.setenv(vl._WORKER_ENV, "rv-1")
    with pytest.raises(vl.VerdictRefused, match="is not a review dispatch of a harness kind"):
        vl.record_for_worker("rv-1", wdir=str(rt.wdir_for(hi, "rv-1")), root=hi)
    assert not vl._read(vl.VERDICTS, hi)


def test_record_for_worker_on_a_started_harness_dispatch_is_the_runtimes_alone(hi, monkeypatch):  # noqa: F811
    """The same call for the kind it exists for: refused outside run.sh, and from inside the seat."""
    rt.dispatch(hi, "rv-1", TID)
    secret = rt.take_secret(hi, "rv-1")
    real = vl.dispatch_record
    monkeypatch.setattr(vl, "dispatch_record", lambda r, d: ({**real(r, d)[0], "worker_kind": "codex"}, ""))
    w = str(rt.wdir_for(hi, "rv-1"))
    with pytest.raises(vl.VerdictRefused, match="the parent process"):
        vl.record_for_worker("rv-1", wdir=w, secret=secret, root=hi)
    monkeypatch.setenv(vl._WORKER_ENV, "rv-1")
    with pytest.raises(vl.VerdictRefused, match="never from inside the worker's own environment"):
        vl.record_for_worker("rv-1", wdir=w, secret=secret, root=hi)
    assert not vl._read(vl.VERDICTS, hi)
