"""T-5892 round 3 — a damaged repository is not "no repository", and closing a task keeps "could not
be determined" apart from "nothing"."""
from __future__ import annotations

import json
import os
import subprocess

import pytest
import yaml

from test_t5892_commit_record_framing import ROOT, TID, Repo, fresh_memos, repo  # noqa: F401
from test_t5892_round2_callers import cli

from lib import commit_records, human_ac_ticks


# ── a damaged repository (N6) ────────────────────────────────────────────────


@pytest.mark.parametrize("damage", ["HEAD", "HEAD-gone", "objects-gone", "refs-gone"])
@pytest.mark.parametrize("where", ["top", "below"])
def test_a_damaged_bare_repository_is_exit_3(repo, tmp_path, damage, where):
    bare = tmp_path / "bare"
    subprocess.run(["git", "clone", "-q", "--bare", str(repo.path), str(bare)], check=True, capture_output=True)
    assert cli(bare, "files", TID).returncode == 0
    if damage == "HEAD":
        (bare / "HEAD").write_text("garbage\n")
    else:
        (bare / damage.partition("-")[0]).rename(tmp_path / "moved")
    root = bare if where == "top" else bare / "info"
    root.mkdir(exist_ok=True)
    r = cli(root, "files", TID)
    assert (r.returncode, r.stdout) == (3, b"") and r.stderr
    assert not commit_records.no_repository(root)
    assert human_ac_ticks.audit(root)[0] == 3


def test_a_plain_directory_is_no_repository(tmp_path):
    (tmp_path / "refs").mkdir()
    assert commit_records.no_repository(tmp_path)
    assert cli(tmp_path, "files", TID).returncode == 0


def test_another_failure_of_git_is_not_no_repository(tmp_path, monkeypatch):
    (tmp_path / "bin").mkdir()
    fake = tmp_path / "bin" / "git"
    fake.write_text("#!/bin/sh\necho 'fatal: something else' >&2\nexit 128\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    assert not commit_records.no_repository(tmp_path)
    assert cli(tmp_path, "files", TID).returncode == 3


# ── the close (N8, N10) ──────────────────────────────────────────────────────

TASK = f"""---
id: {TID}
name: "fixture"
status: started-work
workflow_type: build
owner: agent
horizon: now
tags: []
components: [comp-old]
created: 2026-08-31T00:00:00Z
last_update: 2026-08-31T00:00:00Z
---

# {TID}: fixture

## Context

x

## Acceptance Criteria

### Agent
- [x] done

## Verification

# verification: none — nothing executable

## Decisions

"""


def close(repo: Repo, damage, *args: str) -> tuple[subprocess.CompletedProcess, dict, dict]:
    """Close the task with the real script; (result, the task's frontmatter, its servicing row)."""
    repo.commit(f"{TID}: work\n", {
        f".tasks/active/{TID}-fixture.md": TASK, ".context/working/.keep": "", ".tasks/completed/.keep": "",
        ".fabric/components/a.yaml": "id: comp-a\nlocation: src/a.py\n", "src/a.py": "1\n"})
    last = repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    damage(repo, last)
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "AI_AGENT", "FW_DISPATCHED_WORKER")}
    r = subprocess.run(["bash", str(ROOT / "agents/task-create/update-task.sh"), TID, "--status", "work-completed", *args],
                       cwd=repo.path, capture_output=True, text=True, timeout=240,
                       env={**env, "PROJECT_ROOT": str(repo.path), "FRAMEWORK_ROOT": str(ROOT)})
    task = next((repo.path / ".tasks").glob(f"*/{TID}-fixture.md"))
    ledger = repo.path / ".context/audits/verification-servicing.jsonl"
    assert ledger.is_file(), r.stdout + r.stderr
    return r, yaml.safe_load(task.read_text().split("---\n")[1]), json.loads(ledger.read_text().splitlines()[-1])


def unreadable(repo: Repo, last: str) -> None:
    """The oldest commit's object is gone: HEAD still reads, the history does not."""
    first = repo.git("rev-parse", f"{last}~2").strip()
    (repo.path / ".git" / "objects" / first[:2] / first[2:]).unlink()


def shallow(repo: Repo, last: str) -> None:
    (repo.path / ".git" / "shallow").write_text(f"{last}\n")


@pytest.mark.parametrize("damage", [unreadable, shallow])
def test_a_close_that_cannot_read_the_history_says_unknown(repo, damage):
    r, fm, row = close(repo, damage, "--skip-render-review", "fixture")
    assert row["files"] == [] and row["files_unknown"], r.stdout + r.stderr
    assert fm["status"] == "work-completed", r.stdout + r.stderr
    assert fm["components"] == ["comp-old"] and "could not say" in fm["components_unknown"]
    assert "components_unknown" in r.stderr


def test_a_close_that_cannot_read_the_history_asks_for_the_render_review(repo):
    r, fm, _ = close(repo, shallow)
    assert r.returncode and fm["status"] == "started-work" and "could not say" in r.stdout + r.stderr


def test_a_close_that_can_read_it_resolves_the_components(repo):
    r, fm, row = close(repo, lambda *a: None)
    assert fm["status"] == "work-completed", r.stdout + r.stderr
    assert "src/a.py" in row["files"] and "files_unknown" not in row
    assert fm["components"] == ["comp-a"] and "components_unknown" not in fm
