"""T-5578: a push must not publish a security analysis (lib/security_analysis_guard.py).

Every case runs the module as a subprocess against a throw-away git repo, the way the
structure audit runs it at pre-push (PROJECT_ROOT + FW_PUSH_RANGE).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
GUARD = FW_ROOT / "lib" / "security_analysis_guard.py"
MARKED = "---\ntitle: x\nvisibility: private-until-fixed\n---\n# Analysis\n"


def _git(repo: Path, *args: str) -> str:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, env=env).stdout.strip()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _git(r, "config", "commit.gpgsign", "false")
    (r / "README.md").write_text("hello\n")
    (r / "docs").mkdir()
    (r / "docs" / "old.md").write_text("old\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "base")
    return r


def _commit(repo: Path, files: dict[str, str | None], force: bool = False) -> str:
    for rel, content in files.items():
        p = repo / rel
        if content is None:
            _git(repo, "rm", "-q", rel)
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        _git(repo, "add", *(["-f"] if force else []), rel)
    _git(repo, "commit", "-q", "-m", "change")
    return _git(repo, "rev-parse", "HEAD")


def _run(repo: Path, push_range: str | None, **env_extra: str):
    env = {k: v for k, v in os.environ.items()
           if k not in ("CLAUDECODE", "FW_ALLOW_SECURITY_ANALYSIS_PUSH", "FW_PUSH_RANGE")}
    env.update(PROJECT_ROOT=str(repo), **env_extra)
    if push_range is not None:
        env["FW_PUSH_RANGE"] = push_range
    return subprocess.run([sys.executable, str(GUARD), "audit"], capture_output=True, text=True,
                          env=env, cwd=str(repo))


def _range(repo: Path, base: str) -> str:
    return f"{base}..{_git(repo, 'rev-parse', 'HEAD')}"


# --- refusals -------------------------------------------------------------------------------

def test_refuses_file_force_added_under_private_location(repo):
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {".context/private/security/T-1/notes.md": "plain\n"}, force=True)
    r = _run(repo, _range(repo, base))
    assert r.returncode == 2, r.stdout
    assert ".context/private/" in r.stdout
    assert "FW_ALLOW_SECURITY_ANALYSIS_PUSH" in r.stdout and ".context/private/security/" in r.stdout


@pytest.mark.parametrize("name", ["docs/reports/T-9-threat-model.md", "docs/T-9_Threat_Model.txt",
                                  "notes/attack-paths.md", "a/attackpath.json"])
def test_refuses_by_name(repo, name):
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {name: "body\n"})
    r = _run(repo, _range(repo, base))
    assert r.returncode == 2, r.stdout
    assert "name says" in r.stdout


def test_refuses_by_front_matter_marker_any_extension(repo):
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {"docs/reports/T-9-review.md": MARKED, "docs/data.json": MARKED})
    r = _run(repo, _range(repo, base))
    assert r.returncode == 2, r.stdout
    assert r.stdout.count("front matter") == 2


def test_refuses_a_change_to_an_already_published_analysis(repo):
    _commit(repo, {"docs/reports/T-1-threat-model.md": "v0.1\n"})
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {"docs/reports/T-1-threat-model.md": "v0.2 with new findings\n"})
    assert _run(repo, _range(repo, base)).returncode == 2


def test_refuses_file_added_in_an_earlier_commit_and_removed_later(repo):
    """History is published too: a later deletion does not undo the push."""
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {"docs/x.md": MARKED})
    _commit(repo, {"docs/x.md": None})
    assert _run(repo, _range(repo, base)).returncode == 2


# --- passing controls -----------------------------------------------------------------------

def test_passes_ordinary_changes(repo):
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {"lib/code.py": "print(1)\n", "docs/old.md": "new\n",
                   "agents/x/02-threat-modeler.txt": "role prompt\n",
                   "docs/about-marker.md": f"Write `{MARKED.splitlines()[2]}` in front matter.\n"})
    r = _run(repo, _range(repo, base))
    assert r.returncode == 0, r.stdout
    assert "none in the pushed commits" in r.stdout


def test_marker_outside_front_matter_is_not_a_declaration(repo):
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {"docs/a.md": "---\ntitle: x\n---\nvisibility: private-until-fixed\n"})
    assert _run(repo, _range(repo, base)).returncode == 0


def test_passes_deleting_a_published_analysis(repo):
    _commit(repo, {"docs/reports/T-1-threat-model.md": "v0.1\n"})
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {"docs/reports/T-1-threat-model.md": None})
    assert _run(repo, _range(repo, base)).returncode == 0


def test_tree_mode_judges_location_and_marker_not_name(repo):
    _commit(repo, {"docs/reports/T-1-threat-model.md": "published by ruling\n"})
    r = _run(repo, None)
    assert r.returncode == 0, r.stdout
    _commit(repo, {"docs/y.md": MARKED})
    r = _run(repo, None)
    assert r.returncode == 2 and "docs/y.md" in r.stdout


# --- fail closed ----------------------------------------------------------------------------

@pytest.mark.parametrize("bad", ["not-a-range", "deadbeef..cafebabe", "HEAD..HEAD;rm"])
def test_cannot_decide_is_exit_3(repo, bad):
    r = _run(repo, bad)
    assert r.returncode == 3, r.stdout
    assert "could not decide" in r.stdout


def test_not_a_repository_is_exit_3(tmp_path):
    r = _run(tmp_path, None)
    assert r.returncode == 3


# --- bypass ---------------------------------------------------------------------------------

def test_operator_bypass_is_honoured_and_logged(repo):
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {"docs/reports/T-9-threat-model.md": "fixed, released\n"})
    r = _run(repo, _range(repo, base), FW_ALLOW_SECURITY_ANALYSIS_PUSH="1",
             FW_BYPASS_RATIONALE="fix landed in T-9")
    assert r.returncode == 0, r.stdout
    log = (repo / ".context" / "working" / ".gate-bypass-log.yaml").read_text()
    assert "security-analysis-push" in log and "T-9-threat-model.md" in log
    assert "fix landed in T-9" in log


def test_bypass_refused_under_agent_control(repo):
    base = _git(repo, "rev-parse", "HEAD")
    _commit(repo, {"docs/reports/T-9-threat-model.md": "x\n"})
    r = _run(repo, _range(repo, base), FW_ALLOW_SECURITY_ANALYSIS_PUSH="1", CLAUDECODE="1")
    assert r.returncode == 2
    assert "refused under agent control" in r.stdout
    assert not (repo / ".context" / "working" / ".gate-bypass-log.yaml").exists()


# --- repository wiring ----------------------------------------------------------------------

def test_private_location_is_ignored_by_tracked_gitignore():
    rules = (FW_ROOT / ".gitignore").read_text().splitlines()
    assert ".context/private/" in [r.strip() for r in rules]


def test_structure_audit_runs_the_guard_and_fails_when_missing():
    src = (FW_ROOT / "agents" / "audit" / "audit.sh").read_text()
    assert "lib/security_analysis_guard.py" in src
    assert "Security analyses: lib/security_analysis_guard.py is missing" in src
