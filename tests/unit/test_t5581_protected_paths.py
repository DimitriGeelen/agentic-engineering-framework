"""T-5581: the protected-path list (T-5006 SI-8) covers security configuration and every path
that runs without a human reading it, and fails closed on anything it cannot classify."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parents[2] / "lib"
sys.path.insert(0, str(LIB))
import protected_paths as pp  # noqa: E402
import review_policy as rp  # noqa: E402

# Every class SI-8 named, plus every class the T-5577 review found missing (gap 3).
MUST_PROTECT = [
    # SI-8 as published
    ".github/workflows/test.yml", ".claude/settings.json", "bin/fw", "lib/x.py", "agents/a/a.sh",
    "policy/review-backends.yaml", "web/app.py", ".tasks/templates/default.md", "tests/lint/x.bats",
    ".onedev-buildspec.yml", ".agentic-framework/lib/x.sh", "CLAUDE.md", "AGENTS.md",
    "FRAMEWORK.md", "agents/foo/AGENT.md", "docs/x/AGENT.md", "prompts/p.md",
    "policy/prompts/bvp.md", "docs/dispatch/prompts/a.md",
    # security configuration
    ".framework.yaml", ".secret-scan-patterns", ".secret-scan-allowlist",
    "policy/internal-identities.yaml", ".gitattributes", "docs/.gitattributes", ".gitmodules",
    ".mailmap", ".large-file-allowlist",
    # ledgers, decisions, cron, tracked context and tasks
    ".context/releases/decisions.jsonl", ".context/reviews/verdicts.jsonl",
    ".context/costs/reviews.jsonl", ".context/cron-registry.yaml", ".context/cron/x",
    ".tasks/active/T-1-x.md", ".tasks/completed/T-1-x.md", ".fabric/components/x.yaml",
    # install entry points, CI action, harness plugins and MCP
    "install.sh", "install/x", "action.yml", ".mcp.json", "sub/.mcp.json", "plugins/p/plugin.json",
    "Dockerfile",
    # tools, scripts, deploy, templates, vendored
    "tools/x.py", "scripts/node1/x", "deploy/x.yaml", "templates/x.md", "vendor/x/y.txt",
    # test harness auto-loaded helpers and dependency manifests
    "tests/unit/conftest.py", "tests/lint/setup_suite.bash", "tests/tmpdir_outside_repo.bash",
    "web/requirements.txt", "requirements-dev.txt", "package.json", "package-lock.json",
    "pyproject.toml", ".env", ".env.local",
    # hook and cron files anywhere; scripts by suffix anywhere
    "x/pre-push-hook", "etc/crontab", "docs/run.sh", "docs/x.py",
]

DOCS = ["docs/reports/T-1-x.md", "docs/contributing/pr-workflow-map.png", "README.md",
        "CONTRIBUTING.md", "LICENSE", "docs/reports/T-1-hook-design.md", "docs/a/b/c.svg"]


@pytest.mark.parametrize("path", MUST_PROTECT)
def test_listed_classes_are_protected(path):
    assert pp.classify(path), path


@pytest.mark.parametrize("path", DOCS)
def test_documentation_is_not_raised(path):
    assert pp.classify(path) is None, path


def test_docs_only_pr_not_raised():
    r = pp.assess(DOCS)
    assert r["risk"] == pp.RISK_NOT_RAISED and r["protected"] == []


@pytest.mark.parametrize("path", ["claude.md", "Claude.MD", ".GitHub/workflows/x.yml",
                                  "LIB/x.py", ".Framework.yaml", "Docs/AGENT.md"])
def test_case_variants_protected(path):
    assert pp.classify(path)


@pytest.mark.parametrize("path", ["", " docs/a.md", "docs/a.md ", "/etc/passwd", "docs/../lib/x",
                                  "docs/./a.md", "docs//a.md", "docs/a\x00.md", "docs/a\n.md",
                                  "docs\\a.md", None, 7])
def test_unreadable_paths_fail_closed(path):
    assert pp.classify(path) == pp.CANNOT_CLASSIFY
    assert pp.assess(["README.md", path])["risk"] == pp.RISK_HIGH


@pytest.mark.parametrize("path", ["NEWDIR/x.md", "status-transitions.yaml", "zzz-default.md",
                                  "docs/x.yaml", "docs/x.bin"])
def test_unlisted_paths_fail_closed(path):
    assert pp.classify(path) == pp.NOT_CLASSIFIED


@pytest.mark.parametrize("mode", ["100755", "120000", "160000"])
def test_special_modes_protected_even_under_docs(mode):
    assert pp.classify("docs/a.md", mode) == pp.R_MODE
    assert pp.classify("docs/a.md", "100644") is None


@pytest.mark.parametrize("bad", ["lib/x.py", {"a": 1}, 5])
def test_assess_non_list_fails_closed(bad):
    assert pp.assess(bad)["risk"] == pp.RISK_HIGH


def test_every_protected_path_listed_one_by_one():
    r = pp.assess(["README.md", "CLAUDE.md", ".framework.yaml", ".context/cron-registry.yaml"])
    assert r["risk"] == pp.RISK_HIGH
    assert [i["path"] for i in r["protected"]] == ["CLAUDE.md", ".framework.yaml",
                                                   ".context/cron-registry.yaml"]
    assert all(i["reason"] for i in r["protected"])


# ── CLI and git diff ─────────────────────────────────────────────────────────

def _cli(*args, stdin=None, cwd=None):
    return subprocess.run([sys.executable, str(LIB / "protected_paths.py"), "check", *args],
                          input=stdin, capture_output=True, text=True, cwd=cwd, timeout=60)


def test_cli_args_and_stdin():
    p = _cli("CLAUDE.md", "README.md")
    assert p.returncode == 1 and "risk: high" in p.stdout and "CLAUDE.md" in p.stdout
    p = _cli("-", stdin="README.md\ndocs/a.md\n")
    assert p.returncode == 0 and "risk: not raised" in p.stdout
    p = _cli("--json", ".mcp.json")
    assert p.returncode == 1 and json.loads(p.stdout)["protected"][0]["path"] == ".mcp.json"


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
                        "HOME": str(repo), "PATH": "/usr/bin:/bin"})


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "r"
    r.mkdir()
    _git(r, "init", "-q", "-b", "base")
    (r / "README.md").write_text("x\n")
    (r / "docs").mkdir()
    (r / "docs" / "guide.md").write_text("x\n")
    _git(r, "add", ".")
    _git(r, "commit", "-qm", "base")
    _git(r, "checkout", "-qb", "head")
    return r


def test_diff_docs_only_not_raised(repo):
    (repo / "docs" / "guide.md").write_text("y\n")
    _git(repo, "commit", "-qam", "doc")
    p = _cli("--base", "base", "--head", "head", "--root", str(repo))
    assert p.returncode == 0, p.stdout + p.stderr


def test_diff_rename_counts_both_sides(repo):
    _git(repo, "mv", "docs/guide.md", "CLAUDE.md")
    _git(repo, "commit", "-qm", "mv")
    p = _cli("--json", "--base", "base", "--head", "head", "--root", str(repo))
    rep = json.loads(p.stdout)
    assert p.returncode == 1 and {i["path"] for i in rep["protected"]} == {"CLAUDE.md"}
    assert rep["paths"] == 2  # docs/guide.md (deleted) and CLAUDE.md (added) both seen


def test_diff_symlink_under_docs_protected(repo):
    (repo / "docs" / "link.md").symlink_to("../README.md")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "ln")
    p = _cli("--base", "base", "--head", "head", "--root", str(repo))
    assert p.returncode == 1 and "docs/link.md" in p.stdout


def test_diff_executable_doc_protected(repo):
    (repo / "docs" / "guide.md").chmod(0o755)
    _git(repo, "commit", "-qam", "chmod")
    p = _cli("--base", "base", "--head", "head", "--root", str(repo))
    assert p.returncode == 1 and "docs/guide.md" in p.stdout


def test_diff_unknown_revision_cannot_decide(repo):
    p = _cli("--base", "base", "--head", "nope", "--root", str(repo))
    assert p.returncode == 2 and "cannot decide" in p.stderr and "high risk" in p.stderr
    p = _cli("--base", "--output=x", "--head", "head", "--root", str(repo))
    assert p.returncode == 2


# ── review policy (IW-7) ─────────────────────────────────────────────────────

OUT = {"name": "tidy a docstring", "description": "internal wording",
       "tags": ["outside-contributor"]}


def test_outside_pr_touching_protected_path_rated_high_and_listed():
    imp = rp.impact({**OUT, "pr_paths": ["docs/a.md", ".framework.yaml", "CLAUDE.md"]}, [])
    assert imp["tier"] == "high"
    why = "; ".join(imp["reasons"])
    assert ".framework.yaml" in why and "CLAUDE.md" in why and "docs/a.md" not in why
    assert rp.required_rung({**OUT, "pr_paths": ["CLAUDE.md"]}, [])[0] == 5


def test_outside_docs_only_pr_keeps_t5364_rating():
    assert rp.impact({**OUT, "pr_paths": ["docs/a.md", "README.md"]}, [])["tier"] == "medium"
    assert rp.impact(OUT, [])["tier"] == "medium"  # no pr_paths: unchanged


def test_outside_malformed_pr_paths_fail_closed():
    assert rp.impact({**OUT, "pr_paths": "CLAUDE.md"}, [])["tier"] == "high"


def test_outside_protected_component_rated_high():
    assert rp.impact({**OUT, "components": [".context/cron-registry.yaml"]}, [])["tier"] == "high"


def test_internal_task_not_affected():
    fm = {"name": "tidy a docstring", "description": "internal wording", "tags": [],
          "pr_paths": ["CLAUDE.md"]}
    imp = rp.impact(fm, [])
    assert imp["tier"] == "low" and "protected_paths" not in imp["inputs"]


def test_review_policy_loads_list_when_imported_as_package():
    code = ("import sys; sys.path.insert(0, %r); from lib import review_policy as r; "
            "print(r.impact({'name':'x','tags':['outside-contributor'],'pr_paths':['.mcp.json']},"
            "[])['tier'])" % str(LIB.parent))
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert p.stdout.strip() == "high", p.stderr
