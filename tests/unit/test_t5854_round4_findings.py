"""T-5854 round 4: start reads the user settings once and that one reading refuses, warns and is signed
(H1); nothing private from them reaches a log or the committed rows (H2); a rule that cannot be parsed
and a git failure behind a seat verb are refusals, and a row without the field is "unrecorded" (H3).
"""
from __future__ import annotations

import json
import re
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
from t3580_round7_test import hi  # noqa: E402,F401
from test_t5854_round2_seat_identity import _allow, _registered, _start, _user  # noqa: E402

repo, home = r3.repo, g3.home   # fixtures
SECRET = "s3cret"


# ── H1: one reading at start ────────────────────────────────────────────────

def _readings(monkeypatch, *texts):
    """The reader returns each of `texts` in turn; a further read fails the test."""
    left, real = list(texts), vl._load_user_settings

    def load(path):
        assert left, "the user settings were read once too often"
        path.parent.mkdir(exist_ok=True)
        path.write_text(left.pop(0))
        return real(path)
    monkeypatch.setattr(vl, "_load_user_settings", load)
    return left


@pytest.mark.parametrize("text", ["{not json", '{"permissions": []}'])
def test_settings_that_become_unreadable_before_start_refuse_it(hi, home, monkeypatch, text):  # noqa: F811
    left = _readings(monkeypatch, "{}", text)              # registration, then start
    rt.dispatch(hi, "rv-1", TID)
    with pytest.raises(vl.VerdictRefused, match="cannot be checked"):
        _start(hi)
    assert not left and not vl._starts_for(hi, "rv-1")


def test_start_signs_and_warns_about_the_reading_it_checked(hi, home, monkeypatch, capsys):  # noqa: F811
    """A second reading at start would see the broken file, or fail as one read too many."""
    rt.dispatch(hi, "rv-1", TID)
    capsys.readouterr()
    left = _readings(monkeypatch, _allow("Bash(env:*)"))
    row, _s = _start(hi)
    err = capsys.readouterr().err
    assert not left and row["user_settings"] == [{"code": "wrapper-rule", "count": 1, "names": ["Bash(env *)"]}]
    assert vl._signed_ok(hi, row) and not vl._signed_ok(hi, {**row, "user_settings": []})
    assert "Bash(env *) #1" in err
    assert "at start (wrapper-rule (1)) are not what the dispatch row records (no known route found)" in err


def test_unchecked_settings_are_never_recorded():
    with pytest.raises(vl.VerdictRefused, match="why"):
        vl._warn_user_settings([vl.UserFinding(vl.UNCHECKED, (), "why")])


# ── H2: nothing private leaves the settings ─────────────────────────────────

PRIVATE_RULES = [
    f'Bash(PGPASSWORD="two {SECRET}*)', f'Bash(PGPASSWORD="{SECRET} words*)', f'Bash("TOKEN={SECRET}"*)',
    f"Bash(TOKEN={SECRET} bin/fw audit)", f"Bash(TOKEN='{SECRET} x'*)", f"Bash({SECRET}/*)",
    f"Bash({SECRET}/bin/fw audit)", f"Bash(/home/{SECRET}/bash *)", f"Bash(bin/fw config set TOKEN {SECRET})",
    f"Bash(env TOKEN={SECRET} *)", f"Bash(bash {SECRET}/*)", f"Bash(./{SECRET}*)"]


def test_nothing_private_reaches_stderr_or_a_signed_row(hi, home, capsys):  # noqa: F811
    _user(home, json.dumps({
        "permissions": {"allow": ["Read", *PRIVATE_RULES], "defaultMode": SECRET},
        "env": {"PATH": SECRET, "FW_" + "A" * 200: SECRET}, "hooks": {"H" * 200: [{"command": SECRET}]}}))
    rt.dispatch(hi, "rv-1", TID)
    row = _registered(hi)
    start, _s = _start(hi)
    err = capsys.readouterr().err
    for text in (err, (hi / vl.DISPATCHES).read_text(), (hi / vl.COMPLETIONS).read_text()):
        assert SECRET not in text and "A" * 41 not in text and "H" * 41 not in text
    assert start["user_settings"] == row["user_settings"]
    got = {f["code"]: f["names"] for f in row["user_settings"]}
    assert got["default-mode"] == ["other"] and "PATH" in got["env"]
    assert set(got) == {"relative-launcher", "wrapper-rule", "launcher-glob", "env", "hooks", "default-mode"}
    # Every rule was found (so the absences above mean something) and can be found again.
    assert sum(f["count"] for f in row["user_settings"] if f["code"] in list(got)[:3]) == len(PRIVATE_RULES)


@pytest.mark.parametrize("rule", PRIVATE_RULES)
def test_a_refusal_names_the_rule_by_position_only(hi, home, monkeypatch, rule):  # noqa: F811
    monkeypatch.setattr(vl, "USER_SETTINGS_REFUSE", True)
    _user(home, _allow("Read", "Bash(bin/fw:*)", rule))
    w = FakeWorker()
    res = _judge(hi, dispatcher=w)
    assert res["code"] == 1 and "Bash(bin/fw *) #2" in res["error"] and not w.calls
    assert SECRET not in res["error"]


@pytest.mark.parametrize("rule, label", [
    ("Bash", "Bash"), ("Bash(*)", "Bash(*)"), ("Bash(bin/fw:*)", "Bash(bin/fw *)"), ("Bash(bin/fw*)", "Bash(bin/fw*)"),
    ("Bash(./.agentic-framework/bin/fw x)", "Bash(./.agentic-framework/bin/fw …)"), ("Bash(/bin/bash:*)", "Bash(bash *)"),
    ("Bash(sub/bin/fw:*)", "Bash(…) #7"), ("Bash(X=1 bin/fw)", "Bash(…) #7"), ("Bash(tests/*)", "Bash(…) #7")])
def test_a_label_shows_only_a_known_first_word(rule, label):
    assert vl._rule_label(rule, 7) == label


@pytest.mark.parametrize("mode", ["acceptEdits", "auto", "bypassPermissions"])
def test_a_known_loose_mode_is_named(home, mode):
    assert g3._find(home, permissions={"defaultMode": mode})["default-mode"]["names"] == [mode]


# ── H3: uncheckable rules, failing git, unrecorded rows ─────────────────────

def test_a_long_wrapper_chain_is_uncheckable_not_a_crash(hi, home):  # noqa: F811
    ok = "env " * (vl._WRAP_LIMIT - 1)
    assert set(g3._find(home, permissions={"allow": [f"Bash({ok}bash *)"]})) == {"wrapper-rule"}
    assert g3._find(home, permissions={"allow": [f"Bash({ok}bash /x/run.sh)"]}) == {}
    for n in (vl._WRAP_LIMIT + 1, 50_000):
        _user(home, _allow("Read", f"Bash({'env ' * n}/x/{SECRET})"))
        with pytest.raises(vl.VerdictRefused, match=r"rule #2 cannot be checked") as e:
            rt.dispatch(hi, "rv-1", TID)
        assert SECRET not in str(e.value)
    assert _registered(hi) is None


def test_an_unknown_launcher_is_the_modules_refusal(hi):  # noqa: F811
    with pytest.raises(vl.LauncherPathError, match="not an fw launcher"):
        vl.launcher_path(hi, "bin/other")


def _seat_calls(hi):  # noqa: F811
    """Each function behind a seat verb, and the completion commit, called as the CLI calls it."""
    drec = _registered(hi)
    kw = dict(reviewer="r", rung="r", guidance="g", digest="d", dispatch_id="rv-1", root=hi)
    return {
        "record": lambda: vl.record(TID, 1, "amber", **kw),
        "record-commit": lambda: vl.record_and_commit(TID, 1, "amber", identity="reviewer-rv-1", **kw),
        "write-report": lambda: vl.write_seat_report(hi, TID, 1, b"text"),
        "digest": lambda: vl._digest_lines(hi, TID, 1),
        "seat-evidence": lambda: vl._seat_evidence_fault(hi, drec, TID, 1, []),
        "commit-completion": lambda: vl.commit_completion("rv-1", TID, hi)}


@pytest.mark.parametrize("exc", g3.ERRORS, ids=["timeout", "no-git"])
@pytest.mark.parametrize("entry", ["record", "record-commit", "commit-completion"])
def test_git_failing_behind_a_verb_is_a_refusal(hi, monkeypatch, entry, exc):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    assert rt.take_secret(hi, "rv-1")
    kw = {}
    if entry != "commit-completion":     # get past the merits, to the first question put to git
        kw["digest"] = vl.criterion_digest(r3._crit(hi))
    calls = _seat_calls(hi)
    g3._break_git(monkeypatch, exc)
    with pytest.raises(vl.VerdictRefused):
        calls[entry]()
    assert not vl._read(vl.VERDICTS, hi)


@pytest.mark.parametrize("entry", ["record", "record-commit", "write-report", "digest", "seat-evidence",
                                   "commit-completion"])
def test_an_unreadable_file_behind_a_verb_is_a_refusal(hi, monkeypatch, entry):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    calls = _seat_calls(hi)

    def fail(*a, **k):
        raise PermissionError(13, "Permission denied")
    for name in ("dispatch_record", "seat_dispatch", "_task_ctx", "_brief_text", "_uncommitted", "seat_report_path"):
        monkeypatch.setattr(vl, name, fail)
    with pytest.raises(vl.VerdictRefused, match="could not run a check it depends on"):
        calls[entry]()


def test_store_evidence_turns_a_read_error_into_a_refusal(hi, monkeypatch, tmp_path):  # noqa: F811
    from lib import evidence_store
    shot = tmp_path / "x.png"
    shot.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)

    def put(*a, **k):
        raise subprocess.TimeoutExpired("git", 60)
    monkeypatch.setattr(evidence_store, "put", put)
    with pytest.raises(vl.VerdictRefused, match="could not run a check it depends on"):
        vl.store_evidence([str(shot)], hi)


@pytest.mark.parametrize("exc", g3.ERRORS, ids=["timeout", "no-git"])
def test_a_row_whose_commit_could_not_run_is_named(hi, monkeypatch, exc):  # noqa: F811
    monkeypatch.setattr(vl, "record", lambda *a, **k: {"id": "V-1"})

    def fail(*a, **k):
        raise exc
    monkeypatch.setattr(vl, "_commit_rows", fail)
    with pytest.raises(vl.VerdictRefused, match="verdict V-1 appended but NOT committed: " + type(exc).__name__):
        vl.record_and_commit(TID, 1, "amber", identity="reviewer-x", root=hi)


def test_a_row_without_the_field_is_unrecorded_not_clean(hi, home, monkeypatch, capsys):  # noqa: F811
    assert vl.user_settings_label({}) == "unrecorded"
    assert vl.user_settings_label({"user_settings": []}) == "no known route found"
    rt.dispatch(hi, "rv-1", TID)
    p = hi / vl.DISPATCHES                       # as signed before round 3
    row = {k: v for k, v in json.loads(p.read_text().splitlines()[-1]).items() if k not in ("sig", "user_settings")}
    row["sig"] = vl._sign(vl._dispatch_key(hi), row)
    p.write_text(json.dumps(row) + "\n")
    capsys.readouterr()
    start, _s = _start(hi)
    assert start["user_settings"] == []
    assert re.search(r"at start \(no known route found\) .* records \(unrecorded\)", capsys.readouterr().err)
