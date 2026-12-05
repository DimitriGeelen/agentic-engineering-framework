"""T-5579: a review seat starts with no GitHub credential it can reach.

Fixtures only: a temporary HOME, a temporary git repo whose local config names a `store` helper
over a fixture credentials file, and a stub `gh` on PATH. No real GitHub login is read and no
GitHub call is made.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "lib"))
import seat_github_credential as s  # noqa: E402
import verdict_ledger  # noqa: E402

RUNTIME = REPO / "agents" / "termlink" / "termlink.sh"
FAKE = "ghp_" + "x" * 36


def _fns() -> str:
    text = RUNTIME.read_text()
    out = []
    for name in ("_fw_seat_github_scrub", "_fw_seat_github_probe"):
        m = re.search(r"^" + name + r"\(\) \{.*?^\}\n", text, re.S | re.M)
        assert m, name
        out.append(m.group(0))
    return "\n".join(out)


@pytest.fixture()
def world(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    bindir = tmp_path / "bin"
    bindir.mkdir()
    creds = tmp_path / "creds"
    # a fixture value, assembled so the file holds no URL-with-password literal (secret scan)
    creds.write_text("https" + "://" + "someone" + ":" + FAKE + "@" + "github.com\n")
    proj = tmp_path / "proj"
    (proj / ".tasks" / "active").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(proj)], check=True)
    subprocess.run(["git", "-C", str(proj), "config", "credential.helper",
                    f"store --file {creds}"], check=True)
    wdir = tmp_path / "wdir"
    wdir.mkdir()
    (wdir / "meta.json").write_text(json.dumps({"task": "T-9001"}))

    def task(tags):
        (proj / ".tasks" / "active" / "T-9001-x.md").write_text(
            f"---\nid: T-9001\nname: x\ntags: {json.dumps(tags)}\n---\n# x\n")

    def gh(script):
        p = bindir / "gh"
        p.write_text("#!/bin/sh\n" + script + "\n")
        p.chmod(0o755)

    task([])
    gh("exit 1")                              # a gh with no login
    env = {"PATH": f"{bindir}:/usr/bin:/bin", "HOME": str(home)}
    return dict(home=home, proj=proj, wdir=wdir, creds=creds, env=env, task=task, gh=gh,
                tmp=tmp_path)


def scrubbed(env: dict, wdir: Path) -> dict:
    """The environment _fw_seat_github_scrub produces, read back from bash."""
    r = subprocess.run(["bash", "-c", _fns() + '\nWDIR="$1"; _fw_seat_github_scrub; env -0', "_",
                        str(wdir)], env=env, capture_output=True, text=True, check=True)
    return dict(kv.split("=", 1) for kv in r.stdout.split("\0") if "=" in kv)


def probe(w, env, kind="claude"):
    return s.probe(kind, w["wdir"], w["proj"], str(w["proj"]), env=env)


# ── the gap, reproduced on fixtures: the unscrubbed environment reaches GitHub credentials ──

def test_unscrubbed_git_helper_reaches_credential(world):
    code, why = probe(world, world["env"])
    assert code == s.REACHABLE and "git credential helper" in why


def test_unscrubbed_token_variable_reaches(world):
    code, why = probe(world, {**world["env"], "GH_TOKEN": FAKE})
    assert code == s.REACHABLE and "GH_TOKEN" in why


# ── the fix: the scrubbed environment does not ──

def test_scrub_removes_tokens_and_resets_helpers(world):
    env = scrubbed({**world["env"], "GH_TOKEN": FAKE, "GITHUB_TOKEN": FAKE,
                    "SSH_AUTH_SOCK": "/tmp/agent.sock"}, world["wdir"])
    for v in ("GH_TOKEN", "GITHUB_TOKEN", "SSH_AUTH_SOCK"):
        assert v not in env
    assert env["GH_CONFIG_DIR"] == str(world["wdir"] / "gh-none")
    assert not any((world["wdir"] / "gh-none").iterdir())
    assert env["GIT_TERMINAL_PROMPT"] == "0"
    assert (env["GIT_CONFIG_KEY_0"], env["GIT_CONFIG_VALUE_0"]) == ("credential.helper", "")
    code, why = probe(world, env)
    assert code == s.CLEAR, why


def test_gh_with_login_is_refused(world):
    world["gh"](f"echo {FAKE}")
    code, why = probe(world, scrubbed(world["env"], world["wdir"]))
    assert code == s.REACHABLE and "GitHub CLI" in why and FAKE not in why


def test_gh_that_hangs_is_undecided(world, monkeypatch):
    world["gh"]("sleep 5")
    monkeypatch.setattr(s, "PROBE_TIMEOUT", 1)
    code, _ = probe(world, scrubbed(world["env"], world["wdir"]))
    assert code == s.UNDECIDED


def test_outside_contributor_review_refused_when_file_readable(world):
    world["task"](["bug", "outside-contributor"])
    env = scrubbed(world["env"], world["wdir"])
    code, why = probe(world, env, kind="claude")
    assert code == s.REACHABLE and str(world["creds"]) in why and FAKE not in why
    # a seat that cannot run commands cannot read it
    assert probe(world, env, kind="antigravity")[0] == s.CLEAR
    # and an ordinary review is not refused for the file
    world["task"](["bug"])
    assert probe(world, env, kind="claude")[0] == s.CLEAR


def test_unknown_task_is_undecided(world):
    (world["wdir"] / "meta.json").write_text(json.dumps({"task": "T-424242"}))
    code, _ = probe(world, scrubbed(world["env"], world["wdir"]))
    assert code == s.UNDECIDED


def test_no_shell_kinds_mirror_the_ledger():
    assert tuple(s.NO_SHELL_KINDS) == tuple(verdict_ledger.NO_SHELL_KINDS)


# ── the runtime: refusal is written to stderr.log and the probe's exit decides the launch ──

def _runtime_probe(world, env, kind="claude"):
    script = _fns() + '\nWDIR="$1"; PROJECT_DIR="$2"; FRAMEWORK_ROOT="$3"\n' \
        '_fw_seat_github_probe "$4" "$2"'
    return subprocess.run(["bash", "-c", script, "_", str(world["wdir"]), str(world["proj"]),
                           str(REPO), kind], env=env, capture_output=True, text=True)


def test_runtime_probe_clear_launches(world):
    r = _runtime_probe(world, world["env"])
    assert r.returncode == 0, (world["wdir"] / "stderr.log").read_text() \
        if (world["wdir"] / "stderr.log").exists() else r.stderr


def test_runtime_probe_refuses_and_says_why(world):
    world["gh"](f"echo {FAKE}")
    r = _runtime_probe(world, world["env"])
    assert r.returncode == 1
    log = (world["wdir"] / "stderr.log").read_text()
    assert "not launched" in log and "T-5579" in log and FAKE not in log


def test_runtime_probe_missing_module_refuses(world, tmp_path):
    script = _fns() + '\nWDIR="$1"; PROJECT_DIR="$2"; FRAMEWORK_ROOT="$3"\n' \
        '_fw_seat_github_probe claude "$2"'
    r = subprocess.run(["bash", "-c", script, "_", str(world["wdir"]), str(world["proj"]),
                        str(tmp_path / "nowhere")], env=world["env"], capture_output=True,
                       text=True)
    assert r.returncode == 1
    assert "not launched" in (world["wdir"] / "stderr.log").read_text()


def test_every_launch_path_is_wired():
    text = RUNTIME.read_text()
    assert '_fw_seat_env() { export PROJECT_ROOT="$TREE"; unset FRAMEWORK_ROOT; _fw_seat_github_scrub; }' in text
    assert 'elif ! _fw_seat_github_probe "$WORKER_KIND" "$WDIR"; then' in text
    assert '! _fw_seat_github_probe claude "$PROJECT_DIR"; then' in text
    assert '[ "$TASK_TYPE" = "review" ] && _fw_seat_github_scrub' in text
    for kind in ("codex", "opencode", "vibe", "antigravity"):
        line = next(ln for ln in text.splitlines() if ln.strip().startswith(f"{kind})"))
        assert line
    # every harness launch line runs inside _fw_seat_env
    launches = [ln for ln in text.splitlines() if 'exec ${SEAT_PIDNS[@]+' in ln]
    assert len(launches) == 4 and all("_fw_seat_env &&" in ln for ln in launches)


def test_task_comes_from_the_ledger_registration(world):
    """The reviewed task is the one the dispatch was registered for (meta.json may lack it)."""
    (world["wdir"] / "meta.json").unlink()
    led = world["proj"] / ".context" / "reviews" / "review-dispatches.jsonl"
    led.parent.mkdir(parents=True)
    led.write_text(json.dumps({"dispatch_id": "judge-x-1", "task": "T-9001"}) + "\n")
    env = scrubbed(world["env"], world["wdir"])
    world["task"](["outside-contributor"])
    code, _ = s.probe("claude", world["wdir"], world["proj"], str(world["proj"]), env=env,
                      dispatch_id="judge-x-1")
    assert code == s.REACHABLE
    code, _ = s.probe("claude", world["wdir"], world["proj"], str(world["proj"]), env=env)
    assert code == s.UNDECIDED          # no ledger row, no meta.json: refuse
