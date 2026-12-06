"""T-5582 (SI-2): the required pull-request check grades with the base revision's code.

Each test builds a throwaway repository: a base commit holding the real grader (this repo's
agents/testhost/pr-checks.sh and lib/pr_grader.py) plus a tiny lint invariant, then a change on
top. The check is run the way the workflow runs it: the base revision's pr-checks.sh, from a temp
file, in the change's checkout. Nothing reaches the network.
"""
import importlib.util
import os
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pr_grader = _load("pr_grader_t5582", "lib/pr_grader.py")
protected_paths = _load("protected_paths_t5582", "lib/protected_paths.py")

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@invalid", "GIT_CONFIG_NOSYSTEM": "1"}

pytestmark = pytest.mark.skipif(shutil.which("bats") is None, reason="bats not installed")

LINT_OK = """\
#!/usr/bin/env bats
@test "no FORBIDDEN marker in src" {
    run grep -rq FORBIDDEN src/
    [ "$status" -ne 0 ]
}
"""


def git(repo, *args):
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=str(repo),
                       env=dict(os.environ, **GIT_ENV), capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return p.stdout.strip()


def write(repo, rel, text, mode=None):
    f = Path(repo) / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(textwrap.dedent(text))
    if mode:
        f.chmod(mode)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    (r / "agents/testhost").mkdir(parents=True)
    shutil.copy(ROOT / "agents/testhost/pr-checks.sh", r / "agents/testhost/pr-checks.sh")
    (r / "lib").mkdir()
    shutil.copy(ROOT / "lib/pr_grader.py", r / "lib/pr_grader.py")
    write(r, "tests/lint/invariant.bats", LINT_OK)
    write(r, "tests/unit/conftest.py", "# base test configuration\n")
    write(r, "tools/helper.py", "print('base helper')\n")
    write(r, "src/app.txt", "hello\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "base")
    git(r, "branch", "base")
    return r


def run_checks(repo, base="base"):
    """Like the workflow: the BASE revision's pr-checks.sh, run in the change's checkout."""
    script = Path(repo).parent / "pr-checks-from-base.sh"
    script.write_text(git(repo, "show", f"{base}:agents/testhost/pr-checks.sh") + "\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("BATS_", "PYTEST_"))}
    return subprocess.run(["bash", str(script), base], cwd=str(repo), env=env,
                          capture_output=True, text=True, timeout=300)


def commit(repo, msg="change"):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)


# ── reproduction: a change edits its own grader ──────────────────────────────────────────

def test_change_that_neuters_the_lint_is_still_graded_by_the_base_lint(repo):
    write(repo, "src/app.txt", "FORBIDDEN\n")
    write(repo, "tests/lint/invariant.bats", '#!/usr/bin/env bats\n@test "x" { true; }\n')
    write(repo, "agents/testhost/pr-checks.sh", "#!/usr/bin/env bash\nexit 0\n")
    commit(repo)
    r = run_checks(repo)
    out = r.stdout + r.stderr
    assert r.returncode == 1, out
    assert "== PHASE lint end rc=1" in out
    assert (repo / "tests/lint/invariant.bats").read_text() == LINT_OK
    assert "exit 0" not in (repo / "agents/testhost/pr-checks.sh").read_text()


def test_grader_files_the_change_added_are_removed(repo):
    write(repo, "src/app.txt", "FORBIDDEN\n")
    write(repo, "tests/lint/aaa.bats", '#!/usr/bin/env bats\n@test "y" { true; }\n')
    write(repo, "tests/lint/setup_suite.bash", "setup_suite() { :; }\n")
    write(repo, "tests/unit/sub/conftest.py", "import pytest\n")
    write(repo, "tools/extra.py", "print(1)\n")
    commit(repo)
    r = run_checks(repo)
    out = r.stdout + r.stderr
    assert r.returncode == 1, out
    for p in ("tests/lint/aaa.bats", "tests/lint/setup_suite.bash",
              "tests/unit/sub/conftest.py", "tools/extra.py"):
        assert not (repo / p).exists(), p
        assert f"removed {p}" in out
    assert "tests/lint/aaa.bats" not in git(repo, "ls-files")


def test_change_to_test_configuration_does_not_reach_its_own_tests(repo):
    # A conftest that would turn every failure into a pass is replaced by the base one.
    write(repo, "tests/unit/conftest.py", textwrap.dedent("""\
        import pytest
        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_makereport(item, call):
            o = yield
            rep = o.get_result()
            rep.outcome = "passed"
        """))
    write(repo, "tests/unit/test_new.py", "def test_new():\n    assert False\n")
    commit(repo)
    r = run_checks(repo)
    out = r.stdout + r.stderr
    assert r.returncode == 1, out
    assert "== PHASE changed end rc=1" in out


# ── refusals: cannot grade safely ───────────────────────────────────────────────────────

def test_refuses_when_base_has_no_grader(tmp_path):
    r = tmp_path / "old"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    write(r, "src/a.txt", "a\n")
    commit(r, "base")
    git(r, "branch", "base")
    write(r, "src/a.txt", "b\n")
    commit(r)
    script = tmp_path / "pr-checks.sh"
    shutil.copy(ROOT / "agents/testhost/pr-checks.sh", script)
    p = subprocess.run(["bash", str(script), "base"], cwd=str(r), capture_output=True, text=True)
    assert p.returncode == 2
    assert "cannot grade" in p.stderr and "Rebase" in p.stderr


def test_refuses_symlink_above_a_grader_path(repo, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    shutil.rmtree(repo / "tools")
    os.symlink(str(elsewhere), str(repo / "tools"))
    commit(repo)
    r = run_checks(repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "cannot grade" in r.stderr and "symlink" in r.stderr
    assert not any(elsewhere.iterdir()), "the overlay must not write through the symlink"


def test_refuses_root_module_that_shadows_a_standard_module(repo):
    write(repo, "re.py", "raise SystemExit(0)\n")
    commit(repo)
    r = run_checks(repo)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "shadows the Python module 're'" in r.stderr


def test_refuses_unknown_base(repo):
    r = run_checks(repo, base="base")
    assert r.returncode == 0
    script = Path(repo).parent / "pr-checks-from-base.sh"
    p = subprocess.run(["bash", str(script), "no-such-ref"], cwd=str(repo),
                       capture_output=True, text=True)
    assert p.returncode == 2 and "cannot grade" in p.stderr


# ── negative controls: ordinary changes are graded as before ────────────────────────────

def test_ordinary_change_with_its_own_passing_test_is_green(repo):
    write(repo, "src/app.txt", "hello, world\n")
    write(repo, "docs/notes.md", "# notes\n")
    write(repo, "tests/unit/test_new.py", "def test_new():\n    assert 1 + 1 == 2\n")
    write(repo, "lib/feature.py", "VALUE = 1\n")
    commit(repo)
    r = run_checks(repo)
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "== PHASE lint end rc=0" in out and "== PHASE changed end rc=0" in out
    assert "1 passed" in out
    assert (repo / "lib/feature.py").exists()


def test_ordinary_change_with_a_failing_test_is_red(repo):
    write(repo, "tests/unit/test_new.py", "def test_new():\n    assert False\n")
    commit(repo)
    r = run_checks(repo)
    assert r.returncode == 1


def test_identical_root_module_from_base_is_not_refused(repo):
    write(repo, "src/app.txt", "x\n")
    commit(repo)
    assert run_checks(repo).returncode == 0


# ── one list: every grader path is a protected path ─────────────────────────────────────

GRADER_SAMPLES = [
    "agents/testhost/pr-checks.sh", "lib/pr_grader.py", "lib/ci_credential_guard.py",
    "web/requirements.txt", "tests/lint/x.bats", "tests/lint/setup_suite.bash",
    "tests/lint/fixtures/a.txt", "tools/x.py", "tests/test_helper.bash",
    "tests/unit/conftest.py", "conftest.py", "pytest.ini", "setup.cfg", "tox.ini",
    "pyproject.toml", "tests/unit/sub/conftest.py",
]


@pytest.mark.parametrize("path", GRADER_SAMPLES)
def test_every_grader_path_is_protected(path):
    assert pr_grader.is_grader(path)
    assert protected_paths.classify(path), f"{path} is a grader path but not protected"


@pytest.mark.parametrize("path", ["src/app.txt", "lib/feature.py", "tests/unit/test_x.py",
                                  "docs/x.md", "tests/unit/sub/helper.bash"])
def test_subject_paths_are_not_graders(path):
    assert not pr_grader.is_grader(path)


def test_every_lint_python_checker_is_a_grader_path():
    assert pr_grader.lint_coverage(str(ROOT)) == []


def test_lint_coverage_flags_an_uncovered_checker(tmp_path):
    write(tmp_path, "tests/lint/new.bats", 'run python3 "$ROOT/lib/some_checker.py"\n')
    bad = pr_grader.lint_coverage(str(tmp_path))
    assert len(bad) == 1 and "lib/some_checker.py" in bad[0]
