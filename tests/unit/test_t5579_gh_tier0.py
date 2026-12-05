"""T-5579: GitHub CLI write / login / token commands are Tier 0; GitHub reads are not.

Runs the real Tier 0 hook (agents/context/check-tier0.sh) on PreToolUse payloads, plus the
classifier module directly. T5579_HOOK_ROOT may point at another copy of the framework (for
example an export of the pre-fix revision) to show the gap the fix closes.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HOOK_ROOT = Path(os.environ.get("T5579_HOOK_ROOT") or REPO)
HOOK = HOOK_ROOT / "agents" / "context" / ("check-tier" + "0.sh")
sys.path.insert(0, str(REPO / "lib"))
import gh_command_risk as g  # noqa: E402

T = "tok" + "en"
BLOCKED = [
    "gh pr merge 12 --admin",
    "gh pr comment 3 --body hi",
    "gh issue close 9",
    "gh issue edit 9 --add-label x",
    "gh release create v9.9.9",
    "gh repo delete owner/repo --yes",
    "gh secret set X --body y",
    "gh workflow run test.yml",
    "gh api -X POST repos/o/r/issues",
    "gh api --method=DELETE repos/o/r/git/refs/heads/x",
    "gh api repos/o/r/issues -f title=t",
    "gh api repos/o/r/pulls/1/merge --input body.json",
    "gh api graphql -f query='mutation { addStar(input:{}) { clientMutationId } }'",
    "gh api graphql -F query=@q.graphql",
    f"gh auth {T}",
    "gh auth status --show-" + T,
    "gh auth status -t",
    "gh auth login --with-" + T,
    "gh auth setup-git",
    "gh alias set co 'pr merge'",
    "gh extension install owner/gh-x",
    "gh frobnicate",                                   # unknown: fail closed
    f'curl -H "Authorization: {T} $(gh auth {T})" https://api.github.com/user',
    f"X=`gh auth {T}`",
    'bash -c "gh pr merge 1 --admin"',
    "sh -lc 'gh issue comment 1 -b x'",
    "sudo -u someone gh pr close 3",
    "env GH_DEBUG=1 gh pr merge 2",
    "GH_TOKEN=abc gh pr merge 2",
    "echo 1 | xargs gh pr merge",
    "timeout 30 gh pr merge 4",
    "/usr/bin/gh repo edit --visibility public",
    "cd /tmp && gh pr review 5 --approve",
    "eval gh pr merge 6",
    "git credential fill",
    "git -C /tmp credential fill",
    "git credential-store get",
    "git-credential-store get",
]
ALLOWED = [
    "gh pr view 12",
    "gh pr view 12 --json title,body",
    "gh pr list -R owner/repo --state open --limit 5",
    "gh pr diff 12",
    "gh pr checks 12",
    "gh issue list --label bug",
    "gh issue view 3 --comments",
    "gh run view 99 --log-failed",
    "gh run list --limit 3",
    "gh release list",
    "gh api repos/o/r/pulls",
    "gh api -X GET search/issues -f q=repo:o/r",
    "gh api graphql -f query='query { viewer { login } }'",
    "gh auth status",
    "gh --version",
    "gh search prs --author x",
    "git push origin bleeding-edge",                   # agents push their own commits
    "git push",
    "git status",
    "grep -rnw gh lib",                                # gh as an argument, not a command
    "git commit -m 'T-1: gate gh pr merge'",           # gh inside a message
    "git commit -m 'T-1: wire the credential probe'",
    "echo pr merge is gated for gh",
    "bin/fw audit --section structure",
    "python3 -m pytest tests/unit -q",
    "ls lib",
]


def run_hook(cmd: str, root: Path, env_extra: dict | None = None) -> subprocess.CompletedProcess:
    payload = json.dumps({"tool_name": "Bash", "tool_use_id": "toolu_t5579", "cwd": str(root),
                          "tool_input": {"command": cmd}})
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE",)}
    env["PROJECT_ROOT"] = str(root)
    env.update(env_extra or {})
    return subprocess.run(["bash", str(HOOK)], input=payload, capture_output=True, text=True,
                          env=env, timeout=60)


@pytest.fixture()
def proj():
    d = Path(tempfile.mkdtemp())
    (d / ".context" / "working").mkdir(parents=True)
    (d / ".tasks" / "active").mkdir(parents=True)
    yield d
    shutil.rmtree(d, ignore_errors=True)


@pytest.mark.parametrize("cmd", BLOCKED)
def test_github_write_token_login_is_tier0(cmd, proj):
    r = run_hook(cmd, proj)
    assert r.returncode == 2, f"not blocked: {cmd!r}\n{r.stderr[-400:]}"
    assert "GITHUB" in r.stderr


@pytest.mark.parametrize("cmd", ALLOWED)
def test_reads_and_ordinary_work_pass(cmd, proj):
    r = run_hook(cmd, proj)
    assert r.returncode == 0, f"blocked: {cmd!r}\n{r.stderr[-600:]}"


@pytest.mark.parametrize("cmd", BLOCKED)
def test_classifier_flags(cmd):
    assert g.classify(cmd), cmd


@pytest.mark.parametrize("cmd", ALLOWED)
def test_classifier_passes(cmd):
    assert g.classify(cmd) == [], cmd


def test_unparseable_gh_command_is_refused():
    assert g.classify("gh pr merge 'unterminated") == [g.RISK_UNPARSED]


def test_missing_module_fails_closed(proj, tmp_path):
    """With lib/gh_command_risk.py absent, a gh command is refused, a plain command is not."""
    root = tmp_path / "fw"
    for sub in ("agents/context", "lib", "bin"):
        shutil.copytree(REPO / sub, root / sub, symlinks=True,
                        ignore=shutil.ignore_patterns("__pycache__"))
    (root / "lib" / "gh_command_risk.py").unlink()
    hook = root / "agents" / "context" / HOOK.name
    payload = lambda c: json.dumps({"tool_name": "Bash", "tool_use_id": "toolu_t5579b",  # noqa: E731
                                    "cwd": str(proj), "tool_input": {"command": c}})
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    env["PROJECT_ROOT"] = str(proj)
    r = subprocess.run(["bash", str(hook)], input=payload("gh pr view 1"), capture_output=True,
                       text=True, env=env, timeout=60)
    assert r.returncode == 2 and "GITHUB CLI UNCHECKED" in r.stderr, r.stderr[-400:]
    r = subprocess.run(["bash", str(hook)], input=payload("ls lib"), capture_output=True,
                       text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr[-400:]
