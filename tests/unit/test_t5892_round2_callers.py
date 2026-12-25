"""T-5892 round 2 — the `task_commits` command line and what its callers do with it.

"Could not be determined" is an exit code of its own, never an empty answer, and no file name can read
as two. Every caller in the repository keeps that difference.
"""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from test_t5892_commit_record_framing import ROOT, TID, Repo, fresh_memos, repo  # noqa: F401

from lib import commit_records, task_commits
from lib.reviewer import judge_cli

CLI = ROOT / "lib" / "task_commits.py"
#: File names a line-based listing would misread, in the bytes git stores.
ODD = [b"src/a\nlib/b.py", b"src/caf\xe9.py", b"src/ lead", b"src/t\tab", b"src/caf\xc3\xa9.py"]


def cli(path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args, "--root", str(path)], capture_output=True,
                          env={**os.environ, **(env or {})})


def add(repo: Repo, names: list[bytes]) -> str:
    for n in names:
        p = os.path.join(os.fsencode(repo.path), n)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(b"1\n")
    return repo.commit(f"{TID}: names\n", {})


def lose_tree(repo: Repo) -> None:
    """Remove the tree object of the task's commit: the commit still reads, its files do not."""
    sha = repo.commit(f"{TID}: work\n", {"web/templates/a.html": "1\n"})
    tree = repo.git("rev-parse", f"{sha}^{{tree}}").strip()
    repo.commit("T-2: later\n", {"src/b.py": "1\n"})
    (repo.path / ".git" / "objects" / tree[:2] / tree[2:]).unlink()


# ── failures are errors (M1) ─────────────────────────────────────────────────


@pytest.mark.parametrize("what", [["files"], ["files", "-z"], ["shas"]])
def test_a_missing_tree_is_exit_3(repo, what):
    lose_tree(repo)
    r = cli(repo.path, *what, TID)
    assert (r.returncode, r.stdout) == (3, b"") and r.stderr.startswith(b"task_commits: ")


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("git", 1), OSError("no git"),
                                   subprocess.CalledProcessError(128, "git", b"", b"fatal: x"),
                                   commit_records.HistoryRecordError("x")], ids=lambda e: type(e).__name__)
def test_every_failure_is_exit_3(repo, monkeypatch, capsys, error):
    def fail(*a, **k):
        raise error
    monkeypatch.setattr(commit_records, "commits", fail)
    assert task_commits.main(["files", TID, "--root", str(repo.path)]) == 3
    out = capsys.readouterr()
    assert out.out == "" and "task_commits: " in out.err


def test_no_repository_is_no_files_and_a_broken_one_is_not(repo, tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    r = cli(plain, "files", TID)
    assert (r.returncode, r.stdout) == (0, b"")
    (repo.path / ".git" / "HEAD").write_text("garbage\n")
    assert cli(repo.path, "files", TID).returncode == 3


def test_an_empty_repository_has_no_files(tmp_path):
    r = Repo(tmp_path / "new")
    assert cli(r.path, "files", TID).returncode == 0


# ── framing of the output (M3) ───────────────────────────────────────────────


def test_z_prints_the_exact_paths(repo):
    add(repo, ODD)
    for env in ({}, {"LC_ALL": "C", "PYTHONIOENCODING": "ascii"}):
        r = cli(repo.path, "files", "-z", TID, env=env)
        assert r.returncode == 0 and r.stdout.endswith(b"\0")
        assert sorted(r.stdout[:-1].split(b"\0")) == sorted(ODD)


@pytest.mark.parametrize("name", ODD[:2])
def test_line_mode_refuses_what_a_line_cannot_carry(repo, name):
    add(repo, [name, b"src/ok.py"])
    r = cli(repo.path, "files", TID)
    assert (r.returncode, r.stdout) == (3, b"") and b"use -z" in r.stderr


def test_line_mode_prints_other_paths(repo):
    add(repo, ODD[2:])
    r = cli(repo.path, "files", TID)
    assert r.returncode == 0 and sorted(r.stdout[:-1].split(b"\n")) == sorted(ODD[2:])


# ── the callers ──────────────────────────────────────────────────────────────


def surface(repo: Repo, tmp_path, call: str) -> subprocess.CompletedProcess:
    task = tmp_path / f"{TID}-x.md"
    task.write_text(f"---\nid: {TID}\n---\nno path is named here\n")
    return subprocess.run(["bash", "-c", f'set -eo pipefail; source "$1"; {call} "$2"', "_",
                           str(ROOT / "lib" / "render_surface.sh"), str(task)],
                          cwd=repo.path, capture_output=True, text=True)


def test_render_surface_undetermined_counts_as_touching(repo, tmp_path):
    lose_tree(repo)
    r = surface(repo, tmp_path, "task_touches_render_surface")
    assert r.returncode == 0 and "could not say" in r.stderr
    assert "could not say" in surface(repo, tmp_path, "render_surface_files_in").stdout


def test_render_surface_reads_whole_file_names(repo, tmp_path):
    add(repo, [b"src/x\nweb/templates/a.html"])
    assert surface(repo, tmp_path, "task_touches_render_surface").returncode == 1
    add(repo, [b"web/templates/caf\xe9\nb.html"])
    assert surface(repo, tmp_path, "task_touches_render_surface").returncode == 0
    r = subprocess.run(["bash", "-c", 'source "$1"; render_surface_files_in "$2" | wc -l', "_",
                        str(ROOT / "lib" / "render_surface.sh"), str(tmp_path / f"{TID}-x.md")],
                       cwd=repo.path, capture_output=True, text=True)
    assert r.stdout.strip() == "1"


def test_the_judge_refuses_when_the_changed_pages_are_unknown(repo, tmp_path):
    assert judge_cli._changed_web_files(tmp_path, TID, "web/app.py") == ["web/app.py"]
    lose_tree(repo)
    with pytest.raises(commit_records.HistoryRecordError):
        judge_cli._changed_web_files(repo.path, TID, "web/app.py")


def test_close_reads_paths_by_nul_and_says_when_it_cannot():
    text = (ROOT / "agents" / "task-create" / "update-task.sh").read_text()
    call = next(ln for ln in text.splitlines() if "lib/task_commits.py\" files" in ln)
    assert " -z " in call and "2>/dev/null" not in call and "|| true" not in call
    assert "components: left unchanged" in text and 'row["files_unknown"]' in text
