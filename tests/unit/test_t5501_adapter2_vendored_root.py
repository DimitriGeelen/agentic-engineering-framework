"""T-5501 — adapter2 resolves the CONSUMER project root in a vendored install.

010-termlink msg bfd17557: in a vendored consumer the receiver (PROJECT_ROOT set, no
CLAUDE_PROJECT_DIR) got an empty sidecar socket, because adapter2._project_root() was
`parents[2]` of the file = `<project>/.agentic-framework`, which has no .framework.yaml.
main_session.sidecar_sessions() then returned None: "sidecar status unreadable".

Each case runs in a fresh interpreter against a COPY of lib/sidecar placed under
<tmp>/proj/.agentic-framework, so the module under test really lives at the vendored path.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
SOCK = "/run/t5501-test.send.sock"

PROBE = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from lib.sidecar import adapter2, main_session
seen = {}
class P:
    stdout = json.dumps({"activity": {"sessions": {"s1": {"ended": False}}}})
def runner(argv, **kw):
    seen["sock"] = kw["env"].get("TERMLINK_SIDECAR_SOCKET")
    return P()
print(json.dumps({"root": str(adapter2._project_root()), "sock": adapter2.socket_path(),
                  "sessions": main_session.sidecar_sessions(runner=runner),
                  "runner_sock": seen.get("sock")}))
'''


@pytest.fixture()
def proj(tmp_path):
    p = tmp_path / "proj"
    vend = p / ".agentic-framework" / "lib"
    vend.mkdir(parents=True)
    (vend / "__init__.py").write_text("")
    shutil.copytree(FW_ROOT / "lib" / "sidecar", vend / "sidecar",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (p / ".framework.yaml").write_text(f"TERMLINK_SIDECAR_SOCKET: {SOCK}\n")
    return p


def _probe(fw_dir: Path, cwd: Path, **env_over) -> dict:
    env = {k: v for k, v in os.environ.items()
           if k not in ("CLAUDE_PROJECT_DIR", "PROJECT_ROOT", "FRAMEWORK_ROOT",
                        "TERMLINK_SIDECAR_SOCKET", "FW_TERMLINK_SIDECAR_SOCKET")}
    env.update(env_over)
    out = subprocess.run([sys.executable, "-c", PROBE, str(fw_dir)], cwd=str(cwd), env=env,
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_vendored_receiver_env_reads_project_socket(proj, tmp_path):
    """010's reproduction: PROJECT_ROOT=<proj>, no CLAUDE_PROJECT_DIR, socket env unset."""
    r = _probe(proj / ".agentic-framework", tmp_path, PROJECT_ROOT=str(proj))
    assert r["root"] == str(proj)
    assert r["sock"] == SOCK
    assert r["runner_sock"] == SOCK
    assert r["sessions"] == {"s1": {"ended": False}}


def test_vendored_without_project_root_strips_agentic_framework(proj, tmp_path):
    """No PROJECT_ROOT, cwd outside the project: the vendored dir's parent, never the dir."""
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    r = _probe(proj / ".agentic-framework", outside)
    assert r["root"] == str(proj)
    assert r["sock"] == SOCK


def test_vendored_cwd_inside_project(proj):
    r = _probe(proj / ".agentic-framework", proj / ".agentic-framework" / "lib")
    assert r["root"] == str(proj)
    assert r["sock"] == SOCK


def test_claude_project_dir_still_wins(proj, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (other / ".framework.yaml").write_text("TERMLINK_SIDECAR_SOCKET: /run/other.sock\n")
    r = _probe(proj / ".agentic-framework", tmp_path,
               CLAUDE_PROJECT_DIR=str(other), PROJECT_ROOT=str(proj))
    assert r["root"] == str(other)
    assert r["sock"] == "/run/other.sock"


def test_framework_repo_itself_unchanged(tmp_path):
    """Run in place (not vendored), cwd outside: the framework repo is its own project."""
    r = _probe(FW_ROOT, tmp_path)
    assert r["root"] == str(FW_ROOT)
