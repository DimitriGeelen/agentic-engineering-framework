"""T-5630: `fw approvals withdraw --help` / `-h` print usage and exit 0.

Field report (aef-greenfield-test, be.106): `--help` reached the id lookup and was
refused as "not a card id or command hash". Help is answered before any id parsing.
Every case runs against a throwaway project in tmp_path; the live queue is never touched.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
FW = ROOT / "bin" / "fw"

import approval_withdraw as aw  # noqa: E402


@pytest.fixture()
def proj(tmp_path):
    (tmp_path / ".context" / "working").mkdir(parents=True)
    (tmp_path / ".context" / "approvals").mkdir(parents=True)
    (tmp_path / ".framework.yaml").write_text(f"framework_root: {ROOT}\n")
    return tmp_path


def _fw(proj: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PROJECT_ROOT=str(proj), CLAUDECODE="1")
    return subprocess.run([str(FW), "approvals", "withdraw", *args], cwd=proj, env=env,
                          capture_output=True, text=True, timeout=60)


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_cli_help_prints_usage_exit_0(proj, flag):
    r = _fw(proj, flag)
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "Usage: fw approvals withdraw" in r.stdout
    assert "Refused" not in out
    assert not (proj / ".context" / "working" / "tier0-withdrawals.jsonl").exists()


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_cli_help_after_id_still_help(proj, flag):
    r = _fw(proj, "abc123abc123", flag)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Usage: fw approvals withdraw" in r.stdout


def test_cli_no_argument_still_refuses_with_usage(proj):
    r = _fw(proj)
    assert r.returncode != 0
    assert "Usage: fw approvals withdraw" in r.stderr


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_module_help_exit_0(flag, capsys):
    assert aw._main(["withdraw", flag]) == 0
    assert "usage" in capsys.readouterr().out.lower()
