#!/usr/bin/env python3
"""T-5579: a review seat starts with no GitHub credential it can reach.

Review seats read text that outside contributors wrote (issue and pull-request bodies, diffs).
Text can steer an agent, and every seat with a shell runs as the operator's user. So before a
seat is launched, the runtime (run.sh in agents/termlink/termlink.sh) scrubs the seat's
environment (`_fw_seat_github_scrub`: GitHub token variables removed, an empty GitHub CLI config
directory, git's credential helpers reset to none, no credential prompt) and then runs this probe
IN THAT SCRUBBED ENVIRONMENT. The seat is launched only when the probe exits 0.

What the probe checks, in the environment it is given:
  1. no GitHub token variable is set (GH_TOKEN, GITHUB_TOKEN, and the enterprise forms);
  2. `gh auth token` yields no token (the GitHub CLI has no login it can read);
  3. `git credential fill` for https://github.com yields no password (no helper answers);
  4. for a task tagged `outside-contributor` reviewed by a kind that can run commands: no
     credential FILE the seat user can read names GitHub (~/.git-credentials, the XDG git
     credentials file, ~/.config/gh/hosts.yml, any `store --file` a git config names).
     Environment scrubbing cannot hide a file from a process that runs as the same user, so
     such a review must run on a seat that cannot read it (fail closed).

Exit codes: 0 clear; 1 a credential is reachable (seat refused); 2 the probe could not decide
(seat refused). The reason is printed on stdout, never the credential itself.

    python3 lib/seat_github_credential.py probe --kind KIND --wdir WDIR --project DIR [--cwd DIR]
        [--dispatch-id ID]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TOKEN_VARS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")
#: kinds whose pinned launch cannot run commands (mirror of verdict_ledger.NO_SHELL_KINDS; a
#: test pins the two equal). Such a seat cannot read a file or run gh, so check 4 does not apply.
NO_SHELL_KINDS = ("antigravity",)
OUTSIDE_TAG = "outside-contributor"
PROBE_TIMEOUT = 15
CLEAR, REACHABLE, UNDECIDED = 0, 1, 2


def _task_tags(project: Path, task: str) -> list[str] | None:
    """The task's tags, [] when it has none, None when the task file cannot be read."""
    if not re.fullmatch(r"T-\d+", task or ""):
        return None
    for sub in ("active", "completed"):
        for f in sorted((project / ".tasks" / sub).glob(f"{task}-*.md")):
            try:
                text = f.read_text(errors="replace")
            except OSError:
                return None
            m = re.match(r"---\n(.*?)\n---", text, re.S)
            if not m:
                return None
            try:
                import yaml  # noqa: PLC0415
                fm = yaml.safe_load(m.group(1)) or {}
            except Exception:
                return None
            tags = fm.get("tags") or []
            return [str(t) for t in tags] if isinstance(tags, list) else None
    return None


def _task_of(wdir: Path, project: Path, dispatch_id: str = "") -> str:
    """The reviewed task: from the dispatch's registration in the review ledger (what `start`
    verified), else from the worker directory's meta.json; '' when neither names one."""
    if dispatch_id:
        try:
            import verdict_ledger as vl  # noqa: PLC0415
            for row in vl._read(vl.DISPATCHES, project):
                if row.get("dispatch_id") == dispatch_id and row.get("task"):
                    return str(row["task"])
        except Exception:
            pass
    try:
        return str(json.loads((wdir / "meta.json").read_text()).get("task") or "")
    except (OSError, ValueError):
        return ""


def _gh_check(env: dict, cwd: str) -> tuple[int, str]:
    gh = shutil.which("gh", path=env.get("PATH"))
    if not gh:
        return CLEAR, ""
    try:
        r = subprocess.run([gh, "auth", "tok" + "en", "--hostname", "github.com"], env=env,
                           cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=PROBE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return UNDECIDED, "the GitHub CLI did not answer within the probe timeout"
    except OSError as e:
        return UNDECIDED, f"the GitHub CLI could not be run ({e.__class__.__name__})"
    if r.returncode == 0 and r.stdout.strip():
        return REACHABLE, "the GitHub CLI still has a login (gh auth token returned one)"
    return CLEAR, ""


def _git_check(env: dict, cwd: str) -> tuple[int, str]:
    git = shutil.which("git", path=env.get("PATH"))
    if not git:
        return CLEAR, ""
    try:
        r = subprocess.run([git, "credential", "fill"], env=env, cwd=cwd,
                           input="protocol=https\nhost=github.com\n\n", capture_output=True,
                           text=True, timeout=PROBE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return UNDECIDED, "git credential fill did not answer within the probe timeout"
    except OSError as e:
        return UNDECIDED, f"git could not be run ({e.__class__.__name__})"
    for line in r.stdout.splitlines():
        if line.startswith("password=") and line[len("password="):].strip():
            return REACHABLE, "a git credential helper still answers for github.com"
    return CLEAR, ""


def _store_files(env: dict, cwd: str) -> list[Path]:
    """Credential files a seat user could read: the defaults plus any `store --file X` named in
    git config (read WITHOUT the scrub's helper reset, which hides them from `--get-all`)."""
    home = Path(env.get("HOME") or os.path.expanduser("~"))
    xdg = Path(env.get("XDG_CONFIG_HOME") or home / ".config")
    files = [home / ".git-credentials", xdg / "git" / "credentials", xdg / "gh" / "hosts.yml",
             home / ".config" / "gh" / "hosts.yml"]
    git = shutil.which("git", path=env.get("PATH"))
    if git:
        raw = {k: v for k, v in env.items()
               if not k.startswith("GIT_CONFIG_") and k != "GIT_CONFIG_PARAMETERS"}
        try:
            r = subprocess.run([git, "config", "--get-regexp", r"^credential\..*helper$"],
                               env=raw, cwd=cwd, capture_output=True, text=True,
                               timeout=PROBE_TIMEOUT)
            for line in r.stdout.splitlines():
                m = re.search(r"--file[= ](\S+)", line)
                if m:
                    files.append(Path(os.path.expanduser(m.group(1))))
        except (subprocess.TimeoutExpired, OSError):
            pass
    return files


def _file_check(env: dict, cwd: str) -> tuple[int, str]:
    seen: set[str] = set()
    for f in _store_files(env, cwd):
        key = str(f)
        if key in seen:
            continue
        seen.add(key)
        if not os.access(f, os.R_OK) or not f.is_file():
            continue
        try:
            if "github" in f.read_text(errors="replace").lower():
                return REACHABLE, (f"a GitHub credential file is readable by the seat user ({f}); "
                                   f"a review of outside-contributor work must run on a seat that "
                                   f"cannot run commands or read it")
        except OSError:
            return UNDECIDED, f"cannot read {f} to decide whether it holds a GitHub credential"
    return CLEAR, ""


def probe(kind: str, wdir: Path, project: Path, cwd: str, env: dict | None = None,
          dispatch_id: str = "") -> tuple[int, str]:
    env = dict(os.environ if env is None else env)
    for v in TOKEN_VARS:
        if env.get(v):
            return REACHABLE, f"{v} is set in the seat environment"
    if kind in NO_SHELL_KINDS:
        return CLEAR, ""
    worst, why = CLEAR, ""
    for check in (_gh_check, _git_check):
        code, reason = check(env, cwd)
        if code == REACHABLE:
            return code, reason
        if code == UNDECIDED and worst == CLEAR:
            worst, why = code, reason
    if worst != CLEAR:
        return worst, why
    task = _task_of(wdir, project, dispatch_id)
    tags = _task_tags(project, task)
    if tags is None:
        return UNDECIDED, (f"cannot read the reviewed task's tags ({task or 'no task in the ledger or meta.json'}), "
                           f"so it is unknown whether it is outside-contributor work")
    if OUTSIDE_TAG in tags:
        return _file_check(env, cwd)
    return CLEAR, ""


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--kind", required=True)
    p.add_argument("--wdir", required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--cwd", default="")
    p.add_argument("--dispatch-id", default="")
    a = ap.parse_args(argv)
    try:
        code, why = probe(a.kind, Path(a.wdir), Path(a.project), a.cwd or a.project,
                          dispatch_id=a.dispatch_id)
    except Exception as e:  # noqa: BLE001 — any failure is "cannot decide": refuse
        code, why = UNDECIDED, f"probe error: {e.__class__.__name__}: {e}"
    print("clear" if code == CLEAR else why)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
