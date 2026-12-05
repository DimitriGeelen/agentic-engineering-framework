"""T-5583: lib/ci_credential_guard.py — no CI definition may hold a GitHub write credential."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import ci_credential_guard as guard  # noqa: E402

# The buildspec job as it stood before T-5583 (shape only).
OLD_BUILDSPEC = """\
version: 37
jobs:
  - name: Push to GitHub Mirror
    jobExecutor: server-docker
    steps:
      - !PushRepository
        name: Push to GitHub
        remoteUrl: https://github.com/example/repo.git
        userName: someone
        passwordSecret: github-push-token
        force: false
        condition: ALL_PREVIOUS_STEPS_WERE_SUCCESSFUL
    triggers: []
    retryCondition: never
"""

EMPTY_BUILDSPEC = "version: 37\njobs: []\n"

GOOD_WORKFLOW = """\
name: Test
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  t:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: echo ${{ secrets.GITHUB_TOKEN }} >/dev/null
"""


def _repo(tmp_path, buildspec=None, workflows=None):
    if buildspec is not None:
        (tmp_path / ".onedev-buildspec.yml").write_text(buildspec)
    if workflows:
        wdir = tmp_path / ".github" / "workflows"
        wdir.mkdir(parents=True)
        for name, text in workflows.items():
            (wdir / name).write_text(text)
    return tmp_path


def _run(root):
    return subprocess.run([sys.executable, str(ROOT / "lib" / "ci_credential_guard.py"), str(root)],
                          capture_output=True, text=True)


# --- reproduction: the pre-fix files fail ---------------------------------------------------

def test_old_push_job_is_a_violation(tmp_path):
    found = guard.check(_repo(tmp_path, buildspec=OLD_BUILDSPEC))
    assert any("!PushRepository" in f for f in found)
    assert any("passwordSecret" in f for f in found)


def test_workflow_without_permissions_is_a_violation(tmp_path):
    wf = GOOD_WORKFLOW.replace("permissions:\n  contents: read\n", "")
    found = guard.check(_repo(tmp_path, workflows={"test.yml": wf}))
    assert any("no top-level `permissions:`" in f for f in found)


def test_cli_exit_1_names_the_problem(tmp_path):
    r = _run(_repo(tmp_path, buildspec=OLD_BUILDSPEC))
    assert r.returncode == 1
    assert "PushRepository" in r.stderr


# --- other violations --------------------------------------------------------------------------

@pytest.mark.parametrize("snippet", [
    "      - !CommandStep\n        commands: echo @secret:tok@\n",
    "      - !CommandStep\n        commands: git push https://x:@job_token@@host/r.git\n",
    "      - !PullRepository\n        remoteUrl: https://github.com/a/b.git\n",
    "      - !CommandStep\n        accessTokenSecret: tok\n",
])
def test_buildspec_secret_or_cross_repo_step(tmp_path, snippet):
    spec = "version: 37\njobs:\n  - name: j\n    steps:\n" + snippet
    assert guard.check(_repo(tmp_path, buildspec=spec))


@pytest.mark.parametrize("old,new", [
    ("  contents: read\n", "  contents: write\n"),
    ("permissions:\n  contents: read\n", "permissions: write-all\n"),
    ("  pull_request:\n", "  pull_request_target:\n"),
    ("  pull_request:\n", "  workflow_run:\n    workflows: [x]\n  pull_request:\n"),
    ("secrets.GITHUB_TOKEN", "secrets.PUSH_PAT"),
    ("secrets.GITHUB_TOKEN", "secrets['PUSH_PAT']"),
    ("    runs-on: ubuntu-latest\n", "    runs-on: ubuntu-latest\n    permissions:\n      pull-requests: write\n"),
])
def test_workflow_write_paths(tmp_path, old, new):
    wf = GOOD_WORKFLOW.replace(old, new)
    assert wf != GOOD_WORKFLOW
    assert guard.check(_repo(tmp_path, workflows={"ci.yml": wf}))


def test_yaml_extension_is_checked_too(tmp_path):
    wf = GOOD_WORKFLOW.replace("  contents: read\n", "  contents: write\n")
    assert guard.check(_repo(tmp_path, workflows={"ci.yaml": wf}))


# --- negative controls: ordinary CI passes -----------------------------------------------------

def test_fixed_files_pass(tmp_path):
    root = _repo(tmp_path, buildspec=EMPTY_BUILDSPEC, workflows={"test.yml": GOOD_WORKFLOW})
    assert guard.check(root) == []
    r = _run(root)
    assert r.returncode == 0, r.stderr


def test_read_all_and_none_pass(tmp_path):
    wf = GOOD_WORKFLOW.replace("permissions:\n  contents: read\n",
                               "permissions: read-all\n")
    wf2 = GOOD_WORKFLOW.replace("  contents: read\n", "  contents: read\n  issues: none\n")
    root = _repo(tmp_path, workflows={"a.yml": wf, "b.yml": wf2})
    assert guard.check(root) == []


def test_no_ci_files_at_all_passes(tmp_path):
    assert guard.check(tmp_path) == []


# --- fail closed --------------------------------------------------------------------------------

def test_unparseable_buildspec_is_refused(tmp_path):
    root = _repo(tmp_path, buildspec="version: 37\njobs: [\n  - : :\n")
    with pytest.raises(guard.Refusal):
        guard.check(root)
    r = _run(root)
    assert r.returncode == 2
    assert "REFUSED" in r.stderr and "re-run" in r.stderr


def test_workflow_without_triggers_is_refused(tmp_path):
    root = _repo(tmp_path, workflows={"x.yml": "name: x\njobs: {}\n"})
    assert _run(root).returncode == 2


def test_non_mapping_workflow_is_refused(tmp_path):
    root = _repo(tmp_path, workflows={"x.yml": "- just\n- a list\n"})
    assert _run(root).returncode == 2


# --- the live repository ------------------------------------------------------------------------

def test_live_repository_holds_no_github_write_credential():
    r = _run(ROOT)
    assert r.returncode == 0, r.stderr
