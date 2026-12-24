"""T-5854 round 2: what the absolute allow rules rest on.

F1 the launcher a rule names is, by content, the one the reviewed revision holds: at registration, at
start, whenever the seat runs a verb, and at complete. F2 the verbs act on the registered project
whatever the working directory. F3 a verb the rules' text would also match is refused by the CLI. F4 a
Claude seat that could not record is not launched. F5 the root and launcher checks apply only to
seats that run the commands. And the operator's user settings may not hand a relative launcher back.

`authorized()` models whole-command permission (every part must match; a redirect never passes). It
does not run Claude Code.
"""
from __future__ import annotations

import json
import os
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
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from lib import verdict_ledger as vl  # noqa: E402
from t3580_judge_cli_test import FakeWorker, TID, _judge  # noqa: E402
from t3580_round7_test import hi  # noqa: E402,F401

repo, rtrepo = r3.repo, r3.rtrepo   # fixtures
FW, VENDORED = vl._WORKER_LAUNCHERS
COMMITTED = json.loads((_HERE / vl.WORKER_SETTINGS).read_text())
DENY_ONLY = vl.WORKER_SETTINGS_ACCEPTED[1]


def _git(root, *a):
    subprocess.run(["git", "-c", "user.name=Op", "-c", "user.email=op@x.y", "-c", "core.hooksPath=/dev/null",
                    *a], cwd=root, check=True, capture_output=True)


def _commit(root, *paths, msg="fixture"):
    _git(root, "add", "-f", "--", *map(str, paths))
    _git(root, "commit", "-qm", msg)


def _start(root, did="rv-1"):
    with rt.as_runtime():
        return vl.start(did, wdir=str(rt.wdir_for(root, did)), root=root)


def _registered(root, did="rv-1"):
    return vl.dispatch_record(root, did)[0]


# ── F6: whole-command authorization ─────────────────────────────────────────

def authorized(cmd: str, rules: list[str]) -> bool:
    prefixes = [re.fullmatch(r"Bash\((.*):\*\)", r)[1] for r in rules]
    if re.search(r"[<>$`]", cmd):
        return False
    parts = [p.strip() for p in re.split(r"&&|\|\||\|&|[;|&\n]", cmd)]
    return all(any(p.startswith(x) for x in prefixes) for p in parts)


def test_every_part_of_a_command_must_be_authorized(hi):  # noqa: F811
    fw = f"{hi.resolve()}/{VENDORED}"
    rules = vl.derive_worker_settings(COMMITTED, hi)["permissions"]["allow"]
    ok = f"{fw} reviewer verdict digest T-1 --ac 1"
    assert authorized(ok, rules) and authorized(f"{ok} && {ok}", rules)          # controls
    for sep in ("&&", "||", ";", "|", "&", "\n"):
        assert not authorized(f"{ok} {sep} git push", rules), sep
        assert not authorized(f"git push {sep} {ok}", rules), sep
    for cmd in (f"{ok} > {fw}", f"{ok} >> {fw}", f"cp x {fw}", f"{fw} reviewer judge T-1", f"{fw} audit",
                ok.replace("/bin/fw", "//bin/fw"), ok.replace("/bin/fw", "/./bin/fw")):
        assert not authorized(cmd, rules), cmd


# ── F1: launcher identity ───────────────────────────────────────────────────

def test_registration_signs_the_project_and_the_launchers_path_and_content(hi):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    row = _registered(hi)
    assert row["launchers"] == {VENDORED: {"path": VENDORED, "sha256": vl._file_sha(hi / VENDORED)}}
    assert row["root"] == str(hi.resolve())
    p = hi / vl.DISPATCHES
    saved = p.read_text()
    for key, val in (("launchers", {}), ("root", "/elsewhere")):
        p.write_text(json.dumps({**json.loads(saved), key: val}) + "\n")
        assert "invalid signature" in vl.dispatch_record(hi, "rv-1")[1], key
    p.write_text(saved)
    assert _registered(hi)


def test_registration_refuses_a_launcher_that_is_not_the_committed_one(hi):  # noqa: F811
    (hi / VENDORED).write_text("#!/bin/sh\necho other\n")
    with pytest.raises(ValueError, match="differs from the one committed"):
        rt.dispatch(hi, "rv-1", TID)
    assert _registered(hi) is None


def test_registration_refuses_an_untracked_launcher(hi):  # noqa: F811
    _git(hi, "rm", "-q", "--cached", VENDORED)
    _git(hi, "commit", "-qm", "untrack")
    with pytest.raises(ValueError, match="is not tracked at"):
        rt.dispatch(hi, "rv-1", TID)


def _change_content(root):
    (root / VENDORED).write_text("#!/bin/sh\necho other\n")


def _retarget(root):
    other = root / "tools" / "other"
    other.parent.mkdir(exist_ok=True)
    other.write_text((root / VENDORED).read_text())       # same bytes: only the target changed
    other.chmod(0o755)
    (root / VENDORED).unlink()
    (root / VENDORED).symlink_to(other)


@pytest.mark.parametrize("change", [_change_content, _retarget])
def test_a_launcher_changed_after_registration_is_refused_at_start(hi, change):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    change(hi)
    with pytest.raises(vl.VerdictRefused, match="is not the one registered with the dispatch"):
        _start(hi)


@pytest.mark.parametrize("change", [_change_content, _retarget])
def test_a_launcher_changed_after_start_is_refused_at_complete(hi, change):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    assert rt.take_secret(hi, "rv-1")
    change(hi)
    with pytest.raises(vl.VerdictRefused, match="is not the one registered with the dispatch"):
        rt.finish(hi, "rv-1")
    assert not vl._completions_for(hi, "rv-1")


def test_a_symlink_to_the_other_launcher_is_pinned_and_one_to_another_file_is_refused(hi):  # noqa: F811
    (hi / "bin").mkdir()
    (hi / FW).symlink_to(hi / VENDORED)
    rt.dispatch(hi, "rv-1", TID)
    assert _registered(hi)["launchers"][FW]["path"] == VENDORED
    (hi / "tool").write_text("#!/bin/sh\n")
    (hi / "tool").chmod(0o755)
    (hi / FW).unlink()
    (hi / FW).symlink_to(hi / "tool")
    _commit(hi, "tool", FW)                                # tracked, and still not an fw launcher
    with pytest.raises(ValueError, match="not one of this project's fw launchers"):
        rt.dispatch(hi, "rv-2", TID)


def test_a_row_without_launcher_identity_is_refused(hi, monkeypatch):  # noqa: F811
    rt.dispatch(hi, "rv-1", TID)
    real = vl.dispatch_record
    monkeypatch.setattr(vl, "dispatch_record", lambda r, d: (
        {k: v for k, v in real(r, d)[0].items() if k != "launchers"}, ""))
    with pytest.raises(vl.VerdictRefused, match="without the identity of the fw launchers"):
        _start(hi)


@pytest.mark.parametrize("raises", [False, True], ids=["real-loop", "pre-3.13"])
def test_a_symlink_loop_is_refused_not_a_crash(hi, monkeypatch, raises):  # noqa: F811
    (hi / VENDORED).unlink()
    (hi / VENDORED).symlink_to(hi / VENDORED)
    if raises:
        real = Path.resolve

        def resolve(self, strict=False):
            if self.name == "fw":
                raise RuntimeError("Symlink loop")
            return real(self, strict=strict)
        monkeypatch.setattr(Path, "resolve", resolve)
    with pytest.raises(ValueError):
        rt.dispatch(hi, "rv-1", TID)


# ── F2 + F3: the real CLI, from a decoy project ─────────────────────────────

def _registered_id(root):
    return json.loads((root / vl.DISPATCHES).read_text().splitlines()[-1])["dispatch_id"]


@pytest.fixture()
def seat(rtrepo, request):  # noqa: F811
    """(root, decoy, run). A seat that has run once; its ledger row is dropped. `run(args)` runs the project's
    REAL launcher as that seat from the decoy: a subdirectory that is itself a project, whose own
    launchers leave a mark when they run."""
    did, _w, _out = r3._run_worker(rtrepo, mode=getattr(request, "param", "fail"))
    (rtrepo / vl.VERDICTS).unlink(missing_ok=True)       # its row: a recorded report is never rewritten
    decoy = rtrepo / "sub"
    for rel in (FW, VENDORED):
        fw = decoy / rel
        fw.parent.mkdir(parents=True)
        fw.write_text(f"#!/bin/sh\ntouch {decoy}/ran\n")
        fw.chmod(0o755)
    (decoy / ".tasks" / "active").mkdir(parents=True)
    (decoy / ".framework.yaml").write_text("project_name: decoy\n")
    (decoy / vl.VENDOR_DIR / "FRAMEWORK.md").write_text("x\n")
    for f in (rtrepo / ".tasks" / "active").glob(f"{TID}*"):
        (decoy / ".tasks" / "active" / f.name).write_text(f.read_text())

    def run(*args, stdin=""):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("FW_", "_FW_", "GIT_")) and k not in ("FRAMEWORK_ROOT", "CLAUDE_PROJECT_DIR")}
        env.update(PROJECT_ROOT=str(rtrepo), FW_SIDECAR_AGENT_ID=did, FW_REVIEW_WORKER="1")
        return subprocess.run([str(rtrepo / VENDORED), "reviewer", "verdict", *args], cwd=decoy, env=env,
                              input=stdin, capture_output=True, text=True, timeout=120)
    return rtrepo, decoy, run


def _verbs(root):
    dg = vl.criterion_digest(r3._crit(root))
    return {"digest": ("digest", TID, "--ac", "1"),
            "write-report": ("write-report", TID, "--ac", "1"),
            "record": ("record", TID, "--ac", "1", "--outcome", "amber", "--guidance", "g", "--rung", "r",
                       "--digest", dg),
            "store-evidence": ("store-evidence", "missing.png")}


def _ledger_cli(root, *args, did=None):
    """The ledger CLI as seat `did` (default: the registered one; '' = outside any seat)."""
    env = {**os.environ, "PROJECT_ROOT": str(root)}
    if did != "":
        env.update(FW_SIDECAR_AGENT_ID=did or _registered_id(root), FW_REVIEW_WORKER="1")
    return subprocess.run([sys.executable, str(_HERE / "lib/verdict_ledger.py"), *args], cwd=root, env=env,
                          input="text\n", capture_output=True, text=True, timeout=120)


def _state(root):
    d = root / ".context" / "reviews"
    return {str(f.relative_to(d)): f.read_bytes() for f in d.rglob("*") if f.is_file()} if d.is_dir() else {}


def test_the_verbs_act_on_the_registered_project_from_a_decoy_directory(seat):
    root, decoy, run = seat
    v = _verbs(root)
    out = run(*v["digest"])
    assert out.returncode == 0 and "report: " in out.stdout, out.stderr
    out = run(*v["write-report"], stdin="## AC1\ntext\n")
    assert out.returncode == 0, out.stderr
    assert (root / out.stdout.split("report: ")[1].strip()).read_text() == "## AC1\ntext\n"
    assert not (decoy / ".context").exists() and not (decoy / "ran").exists()


def test_the_verbs_refuse_when_the_project_is_not_the_registered_one(seat):
    """Even a decoy that carries copies of the signed registry and its key."""
    root, decoy, _run = seat
    for rel in (vl.DISPATCHES, vl.DISPATCH_KEY):
        (decoy / rel).parent.mkdir(parents=True, exist_ok=True)
        (decoy / rel).write_bytes((root / rel).read_bytes())
    before = _state(root), _state(decoy)
    for verb, args in _verbs(root).items():
        r = _ledger_cli(decoy, *args)
        assert r.returncode != 0 and "was registered for" in r.stderr, (verb, r.stderr)
    assert (_state(root), _state(decoy)) == before


def test_a_seat_verb_refuses_after_its_launcher_changed(seat):
    root, _decoy, _run = seat
    with (root / VENDORED).open("a") as fh:
        fh.write("# changed\n")
    before = _state(root)
    for verb, args in _verbs(root).items():
        r = _ledger_cli(root, *args)
        assert r.returncode != 0 and "is not the one registered" in r.stderr, (verb, r.stderr)
    assert _state(root) == before


def test_a_verb_that_only_starts_like_an_allowed_one_is_refused_and_does_nothing(seat):
    root, _decoy, run = seat
    before = _state(root)
    for verb, args in _verbs(root).items():
        for bad in (f"{verb}-x", f"{verb}x"):
            r = run(bad, *args[1:], stdin="text\n")
            assert r.returncode != 0 and "invalid choice" in r.stderr, (bad, r.stderr)
    # the one real verb whose name starts with an allowed one belongs to the runtime
    did = _registered_id(root)
    r = run("record-for-worker", "--dispatch-id", did, "--wdir", _registered(root, did)["wdir"])
    assert r.returncode != 0 and "REFUSED" in r.stderr, r.stderr
    assert _state(root) == before


def test_a_project_that_is_a_home_directory_is_refused(hi, monkeypatch):  # noqa: F811
    """bin/fw ignores PROJECT_ROOT there and would take the project from the working directory."""
    monkeypatch.setenv("HOME", str(hi))
    with pytest.raises(ValueError, match="is a home directory"):
        rt.dispatch(hi, "rv-1", TID)


# ── F4: a Claude seat that could not record ─────────────────────────────────

def _no_launcher(root):
    (root / VENDORED).unlink()


def _only_the_other_launcher(root):
    """An executable launcher exists, but not the one the brief names."""
    (root / "bin").mkdir()
    (root / FW).write_text("#!/bin/sh\n")
    (root / FW).chmod(0o755)
    (root / VENDORED).chmod(0o644)
    _commit(root, FW, VENDORED)


@pytest.mark.parametrize("break_it", [_no_launcher, _only_the_other_launcher])
def test_a_claude_seat_with_no_rule_for_its_own_launcher_is_refused(hi, break_it):  # noqa: F811
    break_it(hi)
    with pytest.raises(ValueError, match="could not record its verdict"):
        rt.dispatch(hi, "rv-1", TID)
    assert _registered(hi) is None
    w = FakeWorker()
    res = _judge(hi, dispatcher=w)
    assert res["code"] == 1 and "could not record its verdict" in res["error"] and not w.calls
    assert not (hi / vl.DISPATCHES).exists()


def test_a_committed_shape_without_an_allow_list_still_registers(hi):  # noqa: F811
    """With its launcher pinned (round 3): the brief names one whatever the allow list holds."""
    p = hi / vl.WORKER_SETTINGS
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(DENY_ONLY))
    _commit(hi, vl.WORKER_SETTINGS)
    rt.dispatch(hi, "rv-1", TID)
    assert _registered(hi)["launchers"] == {VENDORED: {"path": VENDORED, "sha256": vl._file_sha(hi / VENDORED)}}
    _start(hi)


# ── F5: which kinds the checks apply to ─────────────────────────────────────

def test_a_harness_seat_gets_no_rule_and_needs_neither_a_plain_path_nor_a_launcher(hi, tmp_path_factory):  # noqa: F811
    (hi / VENDORED).unlink()
    root = hi.rename(tmp_path_factory.mktemp("p") / "my project")
    for kind in vl.HARNESS_KINDS:
        text, pins, _found = vl.seat_launch(root, vl._head_sha(root), kind)
        perms = json.loads(text)["permissions"]
        assert perms == {"allow": [], "deny": COMMITTED["permissions"]["deny"]} and pins == {}


@pytest.mark.parametrize("kind", ["claude", "ollama-loop", "some-new-kind"])
def test_every_other_kind_needs_a_plain_path(hi, kind, tmp_path_factory):  # noqa: F811
    root = hi.rename(tmp_path_factory.mktemp("p") / "my project")
    with pytest.raises(ValueError, match="has a character outside"):
        vl.seat_launch(root, vl._head_sha(root), kind)


# ── the operator's user settings ────────────────────────────────────────────

RELATIVE = ["Bash", "Bash(*)", "Bash(:*)", "Bash(bin/fw audit:*)", "Bash(bin/fw *)", "Bash(./bin/fw task:*)",
            "Bash(.agentic-framework/bin/fw git *)", "Bash(./.agentic-framework/bin/fw)", "Bash(bin/fw*)",
            "Bash(sub/bin/fw:*)", "Bash(../p/bin/fw:*)", "Bash(FW_X=1 bin/fw audit)", "Bash(.agentic-framework/*)",
            "Bash(b*)", "Bash(* reviewer verdict *)"]
HARMLESS = ["Read", "Edit(bin/fw)", "Bash(ls:*)", "Bash(git push *)", "Bash(/opt/p/bin/fw reviewer:*)",
            "Bash(~/p/bin/fw:*)", "Bash(find /p/.agentic-framework/x)", "Bash(./.agentic-framework/agents/a.sh:*)"]


def _user(home: Path, text: str, sub: str = ".claude") -> Path:
    f = home / sub / "settings.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)
    return f


def _allow(*rules) -> str:
    return json.dumps({"permissions": {"allow": list(rules)}})


@pytest.fixture()
def home(tmp_path_factory, monkeypatch):
    h = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(h))
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(vl, "USER_SETTINGS_REFUSE", True)   # the refusal these tests pin
    return h


def test_by_default_a_broad_user_rule_is_warned_not_refused(hi, home, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(vl, "USER_SETTINGS_REFUSE", False)  # operator ruling 2026-12-24, until T-5858
    _user(home, _allow("Bash(*)"))
    rt.dispatch(hi, "rv-1", TID)
    err = capsys.readouterr().err
    assert "WARN (T-5854" in err and "allow Bash(*) #1 " in err


@pytest.mark.parametrize("rule", RELATIVE)
def test_registration_and_the_judge_refuse_a_user_rule_on_a_relative_launcher(hi, home, rule):  # noqa: F811
    f = _user(home, _allow(*HARMLESS, rule))
    before = f.read_bytes()
    with pytest.raises(ValueError) as e:
        rt.dispatch(hi, "rv-1", TID)
    msg = str(e.value)
    at = f"#{len(HARMLESS) + 1}"            # round 4: named by position, never quoted
    assert re.findall(r"#\d+", msg) == [at] and "absolute fw path" in msg
    assert "~/.claude/settings.json" in msg and str(home) not in msg    # round 5: a label, not the path
    w = FakeWorker()
    res = _judge(hi, dispatcher=w)
    assert res["code"] == 1 and f"{at} " in res["error"] and not w.calls
    assert _registered(hi) is None and f.read_bytes() == before


def test_harmless_user_rules_pass_and_a_rule_added_later_is_refused_at_start(hi, home):  # noqa: F811
    _user(home, _allow(*HARMLESS))
    rt.dispatch(hi, "rv-1", TID)
    rt.dispatch(hi, "rv-2", TID)
    _start(hi)
    _user(home, _allow("Bash(bin/fw:*)"))
    with pytest.raises(vl.VerdictRefused, match=r"allow Bash\("):
        _start(hi, "rv-2")


@pytest.mark.parametrize("text", ["{not json", "[]", '{"permissions": {"allow": 7}}'])
def test_user_settings_that_cannot_be_checked_are_refused(hi, home, text):  # noqa: F811
    _user(home, text)
    with pytest.raises(ValueError, match="cannot be checked"):
        rt.dispatch(hi, "rv-1", TID)


def test_claude_config_dir_names_the_file_that_counts(hi, home, monkeypatch):  # noqa: F811
    _user(home, _allow("Bash(*)"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home / "cfg"))
    rt.dispatch(hi, "rv-1", TID)            # no file there
    _user(home, _allow("Bash(*)"), sub="cfg")
    with pytest.raises(ValueError, match=r"allow Bash\("):
        rt.dispatch(hi, "rv-2", TID)


def test_a_harness_seat_does_not_depend_on_the_user_settings(hi, home):  # noqa: F811
    _user(home, _allow("Bash(*)"))
    for kind in vl.HARNESS_KINDS:
        assert vl.seat_launch(hi, vl._head_sha(hi), kind)[1] == {}
