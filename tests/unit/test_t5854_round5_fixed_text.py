"""T-5854 round 5: nothing the operator wrote in the user settings, and no raw exception text, reaches
a log, a refusal or a signed row (K1, K2); a commit that raises after the verdict row was appended says
what HEAD holds (K3); a project root that cannot be found is a refusal at the CLI (K4).
"""
from __future__ import annotations

import errno
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parents[2]
for p in (_HERE, _HERE / "tests" / "unit"):
    sys.path.insert(0, str(p))

import _review_runtime as rt  # noqa: E402
import t3580_round3_test as r3  # noqa: E402
import test_t5854_round3_seat_guards as g3  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from lib import verdict_ledger as vl  # noqa: E402
from t3580_judge_cli_test import FakeWorker, TID, _judge  # noqa: E402
from t3580_round2_test import _dispatch  # noqa: E402
from t3580_round7_test import hi  # noqa: E402,F401
from test_t5854_round2_seat_identity import _allow, _registered, _start, _user  # noqa: E402

repo, home, prod = r3.repo, g3.home, r3.prod   # fixtures
SECRET = "zq9token"
LABELS = {"home": "~/.claude/settings.json", "config-dir": "$CLAUDE_CONFIG_DIR/settings.json"}


@pytest.fixture(params=list(LABELS))
def settings(request, home, monkeypatch):  # noqa: F811
    """(write the user settings, the label they must be named by), in both places they can live."""
    sub = ".claude"
    if request.param == "config-dir":
        sub = f"{SECRET} clients/cfg"
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home / sub))
    return (lambda text: _user(home, text, sub=sub)), LABELS[request.param]


# ── K1: categories and counts ───────────────────────────────────────────────

def test_env_keys_and_hook_names_are_only_counted(hi, settings, home, capsys):  # noqa: F811
    write, label = settings
    write(json.dumps({
        "env": {f"FW_{SECRET}": "x", f"_FW_{SECRET}": "x", "PATH": SECRET, f"MY_{SECRET}": "x"},
        "hooks": {SECRET: [], f"/home/{SECRET}": [], f"Stop{SECRET}": [], "Stop": [{"command": SECRET}]}}))
    rt.dispatch(hi, "rv-1", TID)
    start, _s = _start(hi)
    err = capsys.readouterr().err
    want = [{"code": "env", "count": 3, "names": ["env:FW_* (2)", "env:PATH (1)"]},
            {"code": "hooks", "count": 4, "names": ["hooks:Stop (1)", "hooks:other (3)"]}]
    assert _registered(hi)["user_settings"] == want == start["user_settings"]
    for name in want[0]["names"] + want[1]["names"]:
        assert name in err
    assert label in err and str(home) not in err
    for text in (err, (hi / vl.DISPATCHES).read_text(), (hi / vl.COMPLETIONS).read_text()):
        assert SECRET not in text


def test_every_category_is_from_the_fixed_set():
    keys = ["FW_X", "_FW_X", "PROJECT_ROOT", "PATH", "BASH_ENV"]
    assert {vl._env_category(k) for k in keys} == {"env:FW_*", "env:PROJECT_ROOT", "env:PATH", "env:BASH_ENV"}
    assert vl._hook_category("PreToolUse") == "hooks:PreToolUse"
    for name in ("pretooluse", "PreToolUse ", SECRET, ""):
        assert vl._hook_category(name) == "hooks:other"


# ── K2: fixed labels, fixed reasons ─────────────────────────────────────────

@pytest.mark.parametrize("text, why", [
    ("{" + SECRET, "invalid JSON"), ("[" * 200000, "invalid JSON"), (f'["{SECRET}"]', "not a JSON object"),
    (json.dumps({"env": [SECRET]}), "env is not an object"),
    (json.dumps({"permissions": {"allow": SECRET}}), "permissions.allow is not a list of strings"),
    (_allow(f"Bash({'env ' * 21}{SECRET})"), "rule #1 cannot be checked: it chains more than 20 wrapper commands"),
    (None, "unreadable")], ids=["json", "deep", "list", "env", "allow", "wrappers", "unreadable"])
def test_a_refusal_gives_a_label_and_a_fixed_reason(hi, settings, home, monkeypatch, capsys, text, why):  # noqa: F811
    write, label = settings
    f = write(text or "{}")
    if text is None:
        f.unlink()
        f.mkdir()                       # reading it is an OSError whose text holds the path
    with pytest.raises(vl.VerdictRefused) as e:
        rt.dispatch(hi, "rv-1", TID)
    w = FakeWorker()
    res = _judge(hi, dispatcher=w)
    for said in (str(e.value), res["error"]):
        assert why in said and label in said
        assert SECRET not in said and str(home) not in said
    assert not w.calls and _registered(hi) is None and SECRET not in capsys.readouterr().err


PRIVATE = f"/home/{SECRET}/x"


@pytest.mark.parametrize("exc, text", [
    (FileNotFoundError(errno.ENOENT, "No such file", PRIVATE), "No such file or directory"),
    (FileNotFoundError(errno.ENOENT, "No such file", "git"), "git could not be run: No such file or directory"),
    (PermissionError(errno.EACCES, SECRET, PRIVATE), "Permission denied"),
    (OSError(f"cannot identify {PRIVATE}"), "a file could not be read"),
    (TimeoutError(f"lock {PRIVATE}"), "timed out waiting for a lock"),
    (subprocess.TimeoutExpired(["git", "commit", "-m", SECRET], 60), "git commit timed out after 60 s"),
    (subprocess.TimeoutExpired(["git", "-c", f"user.email={SECRET}"], 60), "git timed out after 60 s"),
    (subprocess.TimeoutExpired(["git", SECRET], 60), "git timed out after 60 s"),
    (subprocess.TimeoutExpired([PRIVATE, SECRET], 5), "a command timed out after 5 s"),
    (subprocess.CalledProcessError(128, ["/usr/bin/git", "show", PRIVATE]), "git show exited 128"),
    (subprocess.SubprocessError(PRIVATE), "a command could not be run")])
def test_a_failed_command_or_file_is_told_without_its_arguments(exc, text):
    assert vl.why_failed(exc) == text

    @vl._refuses
    def _some_verb():
        raise exc
    with pytest.raises(vl.VerdictRefused) as e:
        _some_verb()
    assert str(e.value) == f"some_verb could not run a check it depends on ({type(exc).__name__}: {text})"


def test_the_judge_preflight_gives_no_argument_of_a_failed_command(hi, monkeypatch):  # noqa: F811
    def fail(*a, **k):
        raise subprocess.TimeoutExpired(["git", "log", PRIVATE], 60)
    monkeypatch.setattr(vl, "task_required_strength", fail)
    res = _judge(hi, dispatcher=FakeWorker())
    assert res["code"] == 1 and "git log timed out after 60 s" in res["error"] and SECRET not in res["error"]


def test_an_unknown_launcher_is_not_repeated(hi):  # noqa: F811
    with pytest.raises(vl.LauncherPathError) as e:
        vl.launcher_path(hi, PRIVATE)
    assert SECRET not in str(e.value) and "bin/fw" in str(e.value)


# ── K3: a commit that raises after the row was appended ─────────────────────

SLOW = subprocess.TimeoutExpired(["git", "commit", "-m", SECRET], 60)


@pytest.fixture()
def appended(hi, monkeypatch):  # noqa: F811
    """`record` as one appended row, so that only the commit step is under test."""
    def record(*a, **k):
        rec = {"id": f"V-{len(vl._read(vl.VERDICTS, hi)) + 1}", "task": TID, "ac": 1, "outcome": "amber"}
        vl._append(vl.VERDICTS, rec, hi)
        return rec
    monkeypatch.setattr(vl, "record", record)
    return hi


def _commit_then(monkeypatch, commit: bool, after=lambda: None):
    real = vl._commit_rows

    def run(*a, **k):
        if commit:
            assert real(*a, **k)[1] == ""
        after()
        raise SLOW
    monkeypatch.setattr(vl, "_commit_rows", run)


def _rc(root):
    return vl.record_and_commit(TID, 1, "amber", identity="reviewer-x", root=root)


def _break_head(monkeypatch):
    def fail(root):
        raise vl.HistoryUnreadable("no answer")
    return lambda: monkeypatch.setattr(vl, "_head_checked", fail)


def test_a_row_head_holds_is_reported_committed(appended, monkeypatch):
    _commit_then(monkeypatch, True)
    out = _rc(appended)
    assert out["id"] == "V-1" and out["commit"] == vl._head_sha(appended)


def test_the_commit_named_is_the_one_that_holds_the_row(appended, monkeypatch):
    def another():
        # Its own identity: the host may have none (T-6017). pytest.fail, not check=True: the code
        # under test catches exceptions here, and would hide a commit that did not happen.
        r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                            "--allow-empty", "-m", "later"], cwd=appended, capture_output=True, text=True)
        if r.returncode:
            pytest.fail(f"the later commit failed: {r.stderr}")
    _commit_then(monkeypatch, True, another)
    before = vl._head_sha(appended)
    sha = _rc(appended)["commit"]
    assert sha and sha not in (before, vl._head_sha(appended))


@pytest.mark.parametrize("earlier", [False, True], ids=["no-ledger-in-head", "older-rows-in-head"])
def test_a_row_head_lacks_is_not_committed(appended, monkeypatch, earlier):
    if earlier:
        assert _rc(appended)["commit"]
    _commit_then(monkeypatch, False)
    rid = "V-2" if earlier else "V-1"
    with pytest.raises(vl.VerdictRefused) as e:
        _rc(appended)
    assert str(e.value) == (f"verdict {rid} appended but NOT committed: TimeoutExpired: "
                            f"git commit timed out after 60 s")


@pytest.mark.parametrize("commit", [True, False])
def test_when_head_cannot_answer_the_state_is_unknown(appended, monkeypatch, commit):
    _commit_then(monkeypatch, commit, _break_head(monkeypatch))
    with pytest.raises(vl.VerdictRefused, match="V-1 appended but commit state unknown; do not re-record") as e:
        _rc(appended)
    assert "NOT committed" not in str(e.value) and SECRET not in str(e.value)


def test_a_project_below_the_top_of_its_repository_is_answered_too(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    root = tmp_path / "sub"
    root.mkdir()
    vl._append(vl.VERDICTS, {"id": "V-1"}, root)
    assert vl._commit_holding(root, ["V-1"]) == ""               # no commit at all
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "add", "-f", str(vl.VERDICTS)], cwd=root, check=True)
    subprocess.run([*git, "commit", "-qm", "x"], cwd=root, check=True)
    assert vl._commit_holding(root, ["V-1"]) == vl._head_sha(root)
    assert vl._commit_holding(root, ["V-2"]) == ""
    with pytest.raises(vl.HistoryUnreadable):
        vl._commit_holding(root, ["V-1", "V-2"])


@pytest.mark.parametrize("state", ["held", "lacking", "unknown", "no-rows"])
def test_the_runtime_recording_for_a_seat_says_the_same(appended, monkeypatch, state):
    """`_record_for_worker_locked` commits through the same function."""
    ids = [] if state == "no-rows" else [vl.record()["id"]]
    _commit_then(monkeypatch, state == "held", _break_head(monkeypatch) if state == "unknown" else lambda: None)
    sha, err = vl._commit_verdicts(appended, [], "reviewer-x", "m", ids=ids, task=TID, dispatch_id="d")
    if state == "held":
        assert sha and not err
    else:
        assert not sha and err.startswith(vl.COMMIT_UNKNOWN) == (state != "lacking")


def test_the_seat_runtime_uses_it():
    import inspect
    src = inspect.getsource(vl._record_for_worker_locked)
    assert "_commit_verdicts(" in src and "_commit_rows(" not in src


@pytest.mark.parametrize("exc", g3.ERRORS + [PermissionError(errno.EACCES, SECRET, PRIVATE)],
                         ids=["timeout", "no-git", "file"])
@pytest.mark.parametrize("where", ["_uncommitted", "_commit_rows", "_ledger_lock", "_root"])
def test_commit_completion_returns_its_error(hi, monkeypatch, exc, where):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    rt.finish(hi, "rv-1")

    def fail(*a, **k):
        raise exc
    monkeypatch.setattr(vl, where, fail)
    sha, err = vl.commit_completion("rv-1", TID, None if where == "_root" else hi)
    assert sha == "" and err.startswith("completion row appended, commit not confirmed: ") and SECRET not in err


def _full_disk(monkeypatch, name):
    """Half of every line for the file `name` is written, then the disk is full."""
    real = Path.open

    def fopen(self, *a, **k):
        fh = real(self, *a, **k)
        if self.name != name or "a" not in (a[0] if a else k.get("mode", "r")):
            return fh

        class Full:
            def __enter__(self):
                return self

            def __exit__(self, *x):
                fh.close()

            def write(self, text):
                fh.write(text[:len(text) // 2])
                fh.flush()
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), PRIVATE)
        return Full()
    monkeypatch.setattr(Path, "open", fopen)


def test_a_failed_append_says_what_the_ledger_may_hold(hi, monkeypatch):  # noqa: F811
    _full_disk(monkeypatch, vl.VERDICTS.name)
    with pytest.raises(OSError):                                # callers that catch OSError still do
        vl._append(vl.VERDICTS, {"id": "V-1"}, hi)

    @vl._refuses
    def record():
        vl._append(vl.VERDICTS, {"id": "V-1"}, hi)
    with pytest.raises(vl.VerdictRefused) as e:
        record()
    msg = str(e.value)
    assert str(vl.VERDICTS) in msg and "may hold a partial line" in msg and "No space left on device" in msg
    assert "could not run a check" not in msg and SECRET not in msg


@pytest.mark.parametrize("ledger", [vl.VERDICTS, vl.RECORDED], ids=["the-row", "after-the-row"])
def test_a_verdict_whose_append_fails_is_refused_by_name(prod, monkeypatch, ledger):  # noqa: F811
    _dispatch(prod, "rv-1")
    _full_disk(monkeypatch, ledger.name)
    with pytest.raises(vl.VerdictRefused) as e:
        r3._record(prod, "rv-1")
    msg = str(e.value)
    assert "may hold a partial line" in msg and SECRET not in msg
    rows = vl._read(vl.VERDICTS, prod)
    if ledger == vl.RECORDED:                                   # the verdict row itself is on disk
        assert f"verdict {rows[-1]['id']} appended, but a step after it failed" in msg
        assert "do not re-record" in msg
    else:
        assert rows == []


# ── K4: the project root, asked for before the guarded function runs ────────

@pytest.mark.parametrize("argv", [
    ["digest", TID, "--ac", "1"], ["store-evidence", "x.png"], ["write-report", TID, "--ac", "1"],
    ["record", TID, "--ac", "1", "--outcome", "amber", "--rung", "r", "--reviewer", "x", "--digest", "d"]],
    ids=lambda a: a[0])
def test_a_verb_run_where_no_project_can_be_found_is_refused(monkeypatch, capsys, argv):
    def gone():
        raise FileNotFoundError(errno.ENOENT, "No such file", PRIVATE)
    monkeypatch.delenv("PROJECT_ROOT", raising=False)
    monkeypatch.setattr(vl.os, "getcwd", gone)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"report")))
    assert vl._cli(argv) == 1
    err = capsys.readouterr().err
    assert "the project cannot be found from the current directory" in err and SECRET not in err


def test_the_unrecorded_label_names_every_row_it_covers():
    doc = " ".join(vl.user_settings_label.__doc__.split())
    assert "unrecorded" in doc and "does not load the user settings" in doc
    assert vl.user_settings_label({"kind": "start"}) == "unrecorded"
