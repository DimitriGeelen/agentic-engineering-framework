"""T-5951: a worker's own TermLink key stays the worker's. Sidecar calls made by the worker sign
with it; project processes a worker (re)starts, and notices sent as the project, never do."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))
sys.path.insert(0, str(FW_ROOT / "lib"))

from lib import agent_notice  # noqa: E402
from lib.sidecar import identity  # noqa: E402
import termlink_worker  # noqa: E402


@pytest.fixture
def proj(tmp_path, monkeypatch):
    root = tmp_path / "proj"
    (root / ".context").mkdir(parents=True)
    (root / ".context/rail-identity.key").write_text("k")
    (root / ".framework.yaml").write_text(
        "RAIL_IDENTITY_FILE: .context/rail-identity.key\nSIDECAR_RAIL_IDENTITY: 1\n")
    for k in ("FW_RAIL_IDENTITY_FILE", "FW_SIDECAR_RAIL_IDENTITY", "FW_DISPATCHED_WORKER",
              *identity.IDENTITY_ENV, identity.APPLIED_MARKER):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    return root


@pytest.fixture
def worker_env(proj):
    return {"PATH": "/bin", "FW_DISPATCHED_WORKER": "1",
            "TERMLINK_IDENTITY_FILE": str(proj / ".context/dispatch/w/w.worker-identity.key")}


def test_worker_sidecar_calls_sign_as_the_worker(worker_env):
    own = worker_env["TERMLINK_IDENTITY_FILE"]
    env = dict(worker_env)
    assert identity.apply(env) is None
    assert env["TERMLINK_IDENTITY_FILE"] == own
    assert identity.APPLIED_MARKER not in env


def test_project_process_respawned_by_a_worker_signs_as_the_project(proj, worker_env):
    env = identity.respawn_env(worker_env, root=str(proj))
    assert env["TERMLINK_IDENTITY_FILE"] == str(proj / ".context/rail-identity.key")


def test_leaked_worker_key_is_dropped_when_no_project_key_is_configured(proj, worker_env):
    (proj / ".framework.yaml").write_text("")
    del worker_env["FW_DISPATCHED_WORKER"]
    assert identity.apply(worker_env) is None
    assert "TERMLINK_IDENTITY_FILE" not in worker_env


def test_notice_posted_from_a_worker_signs_as_the_project(proj, worker_env):
    env = identity.termlink_env(agent_notice.project_env(worker_env))
    assert env["TERMLINK_IDENTITY_FILE"] == str(proj / ".context/rail-identity.key")


def test_the_main_and_an_operator_choice_are_unchanged(proj):
    key = str(proj / ".context/rail-identity.key")
    assert identity.termlink_env({})["TERMLINK_IDENTITY_FILE"] == key
    assert identity.termlink_env({"TERMLINK_IDENTITY_FILE": key})["TERMLINK_IDENTITY_FILE"] == key
    assert identity.termlink_env({"TERMLINK_IDENTITY_FILE": "/o/x.key"})["TERMLINK_IDENTITY_FILE"] == "/o/x.key"


def test_resolver_dispatch_row_names_the_worker_key(tmp_path, monkeypatch):
    import spawn
    monkeypatch.setattr(spawn, "DISPATCHES_LOG", tmp_path / "dispatches.jsonl")
    spawn.DISPATCHES_LOG.write_text(json.dumps({"dispatch_id": "d1", "outcome": "pending"}) + "\n")
    monkeypatch.setattr(spawn, "_git_state", lambda: None)
    # spawn imports termlink_worker at call time; another test file may have
    # replaced the module in sys.modules, so patch the one spawn will get.
    import importlib
    tw = sys.modules.get("termlink_worker") or importlib.import_module("termlink_worker")

    class W(tw.TermLinkWorker):
        def prompt(self, message):
            self.wdir = tmp_path / "w"
            self.wdir.mkdir()
            (self.wdir / "meta.json").write_text('{"identity_fingerprint": "abcd1234abcd1234"}')
            yield {"type": "result", "is_error": False}
    monkeypatch.setattr(tw, "TermLinkWorker", W)
    spawn.spawn_dispatch({"worker_kind": "TermLink", "dispatch_id": "d1", "model": "m", "prompt": "p",
                 "task_id": "T-1", "cwd": str(tmp_path), "blob_dir": str(tmp_path / "blob")})
    row = json.loads(spawn.DISPATCHES_LOG.read_text())
    assert row["worker_identity"] == "abcd1234abcd1234"


def _watchtower_env_names(env):
    import os
    import re
    import subprocess
    src = (FW_ROOT / "bin" / "watchtower.sh").read_text()
    fn = re.search(r"^watchtower_session_env_names\(\) \{.*?^\}", src, re.S | re.M).group(0)
    return subprocess.run(["bash", "-c", fn + "\nwatchtower_session_env_names\n"],
                          env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), **env},
                          capture_output=True, text=True, check=True).stdout.split()


def test_watchtower_started_by_a_worker_drops_the_worker_key():
    out = _watchtower_env_names({"TERMLINK_IDENTITY_FILE": "/d/w1/w1.worker-identity.key",
                                 "TERMLINK_AGENT_ID": "x"})
    assert "TERMLINK_IDENTITY_FILE" in out and "TERMLINK_AGENT_ID" in out


def test_watchtower_keeps_the_project_key():
    out = _watchtower_env_names({"TERMLINK_IDENTITY_FILE": "/p/.context/rail-identity.key"})
    assert "TERMLINK_IDENTITY_FILE" not in out
