"""T-5483: operator-action notices are sent as the project, never as a worker.

Origin: Watchtower restarted from inside dispatched worker w-t5464 inherited its
FW_SIDECAR_AGENT_ID; the 2026-12-03 GO notices for T-5479/T-5481 arrived "from
w-t5464". These tests set a worker identity in the environment and prove the
sender (a stub `fw` that resolves the sidecar sender the way `fw sidecar send`
does) still resolves to the project, and that the Watchtower launcher strips
the session variables. No real sidecar message is sent.
"""
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest

FRAMEWORK_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FRAMEWORK_ROOT))

from lib import agent_notice  # noqa: E402

WORKER_ENV = {
    "FW_SIDECAR_AGENT_ID": "w-test5464",
    "FW_DISPATCHED_WORKER": "1",
    "FW_FOCUS_SESSION_KEY": "worker-key",
    "FW_SESSION_SCOPED_FOCUS": "1",
    "TERMLINK_SESSION": "w-test5464",
    "CLAUDECODE": "1",
    "CLAUDE_CODE_SESSION_ID": "abc",
}


def _stub_fw(tmp_path: Path) -> Path:
    """A stand-in for bin/fw: records the sender `fw sidecar send` would use."""
    out = tmp_path / "sender.txt"
    stub = tmp_path / "fw"
    stub.write_text(
        f"#!{sys.executable}\n"
        "import os, sys\n"
        f"sys.path.insert(0, {str(FRAMEWORK_ROOT)!r})\n"
        "from lib.sidecar import circuit\n"
        "leaked = sorted(k for k in os.environ if k in ('FW_SIDECAR_AGENT_ID','FW_DISPATCHED_WORKER',"
        "'FW_FOCUS_SESSION_KEY','FW_SESSION_SCOPED_FOCUS','TERMLINK_SESSION','CLAUDECODE') "
        "or k.startswith('CLAUDE_'))\n"
        f"open({str(out)!r}, 'w').write(circuit.agent_name() + '\\n' + ','.join(leaked))\n")
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    return stub


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "proj-t5483"
    (root / ".context" / "working").mkdir(parents=True)
    return root


def _read(tmp_path):
    name, leaked = (tmp_path / "sender.txt").read_text().split("\n")
    return name, leaked


def test_explicit_worker_env_still_sends_as_project(tmp_path, project):
    stub = _stub_fw(tmp_path)
    env = {**os.environ, **WORKER_ENV, "PROJECT_ROOT": str(project)}
    ok, detail = agent_notice.send_notice(str(stub), "proj-t5483", "x", cwd=project, env=env)
    assert ok, detail
    name, leaked = _read(tmp_path)
    assert name == "proj-t5483"
    assert leaked == ""


def test_inherited_worker_env_still_sends_as_project(tmp_path, project, monkeypatch):
    """The Watchtower case: the identity sits in os.environ and no env is passed."""
    for k, v in WORKER_ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("PROJECT_ROOT", str(project))
    stub = _stub_fw(tmp_path)
    ok, detail = agent_notice.send_notice(str(stub), "proj-t5483", "x", cwd=project)
    assert ok, detail
    name, leaked = _read(tmp_path)
    assert name == "proj-t5483"
    assert leaked == ""


def test_control_worker_identity_would_win_without_the_strip(tmp_path, project):
    """Control leg: the stub really does report a worker id when one reaches it."""
    stub = _stub_fw(tmp_path)
    env = {**os.environ, **WORKER_ENV, "PROJECT_ROOT": str(project)}
    subprocess.run([str(stub)], env=env, check=True)
    name, _ = _read(tmp_path)
    assert name == "w-test5464"


def test_project_env_keeps_the_rest(monkeypatch):
    env = agent_notice.project_env({"PATH": "/bin", "PROJECT_ROOT": "/p", "GIT_DIR": "/g",
                                    **WORKER_ENV})
    assert env == {"PATH": "/bin", "PROJECT_ROOT": "/p"}


def test_decide_runner_notice_uses_project_identity(tmp_path, project, monkeypatch):
    """web/decide_runner._send_notice (the GO-notice path) inherits the strip."""
    for k, v in WORKER_ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("PROJECT_ROOT", str(project))
    from web import decide_runner
    import web.shared as shared
    monkeypatch.setattr(shared, "PROJECT_ROOT", project, raising=False)
    stub = _stub_fw(tmp_path)
    ok, detail = decide_runner._send_notice(str(stub), "proj-t5483", "x")
    assert ok, detail
    name, leaked = _read(tmp_path)
    assert name == "proj-t5483"
    assert leaked == ""


def _launcher_fn() -> str:
    src = (FRAMEWORK_ROOT / "bin" / "watchtower.sh").read_text()
    m = re.search(r"^watchtower_session_env_names\(\) \{.*?^\}", src, re.S | re.M)
    assert m, "watchtower_session_env_names not found in bin/watchtower.sh"
    return m.group(0)


def test_watchtower_launcher_strips_session_env():
    script = _launcher_fn() + "\nwatchtower_session_env_names\n"
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), **WORKER_ENV}
    out = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True,
                         check=True).stdout.split()
    for k in WORKER_ENV:
        assert k in out, k
    assert "PATH" not in out


def test_watchtower_launch_lines_use_the_strip():
    src = (FRAMEWORK_ROOT / "bin" / "watchtower.sh").read_text()
    launches = [l for l in src.splitlines()
                if "python3 -m web.app" in l and not l.lstrip().startswith("#")]
    assert launches
    for l in launches:
        assert '"${_wt_env[@]}"' in l or "exec python3" in l, l
    assert "watchtower_session_env_names); do unset" in src
