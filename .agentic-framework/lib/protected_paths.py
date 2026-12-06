#!/usr/bin/env python3
"""protected_paths.py — the ONE protected-path list for outside pull requests (T-5581, SI-8).

T-5006 SI-8: an outside pull request that changes a protected path is rated high, and the review
recommendation lists every protected path it changes, one by one. Until T-5581 the list existed
only as prose in docs/reports/T-5006-threat-model.md, and the T-5577 review found it incomplete:
it left out security configuration, release, review and cost ledgers, the cron registry, install
entry points, harness plugin and MCP configuration, vendored copies and tracked task and context
files. This module is the list; `lib/review_policy.py` and the PR intake read it.

Order of decision for one path (first match wins):
  1. A path that cannot be read safely (empty, absolute, `.`/`..`/empty component, control
     character, backslash) is protected: "cannot classify".
  2. A symlink, submodule or executable file (from `git diff --raw` modes) is protected.
  3. A path matching a PROTECTED rule is protected, with that rule's reason. Matching is
     case-insensitive, so a spelling that differs only by case is still caught.
  4. A path on the DOCUMENTATION allowlist (exact case) is not protected.
  5. Anything else is protected: "not classified" — a new top-level file or directory is treated
     as protected until someone adds it to one list or the other.

So the list fails closed: forgetting a path makes it protected, never silently safe.

CLI:
  python3 lib/protected_paths.py check [PATH ...]           paths as arguments
  python3 lib/protected_paths.py check -                    paths on stdin, one per line
  python3 lib/protected_paths.py check --base B --head H    the diff B...H in this repo
  Exit 0 = risk not raised, 1 = risk high (protected paths listed), 2 = cannot decide.
  Add --json for a machine-readable report.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

RISK_HIGH = "high"
RISK_NOT_RAISED = "not raised"
CANNOT_CLASSIFY = "cannot classify: the path is not a plain repository-relative path"
NOT_CLASSIFIED = ("not classified: neither a protected path nor documentation, treated as "
                  "protected until it is added to lib/protected_paths.py")

# Reasons, one per class. Public text: what the class is, not how it could be abused.
R_INSTRUCTION = "agent instruction file: steers every agent session (instruction files are code)"
R_HARNESS = "agent harness configuration: plugins, MCP servers, hooks and settings run automatically"
R_CI = "CI or build configuration: runs on every push or pull request"
R_CODE = "framework code: runs in every session and ships to every consumer"
R_SCRIPT = "executable script"
R_SECURITY = "security configuration: changes what the framework checks, trusts or sends"
R_STATE = ("tracked framework state: tasks, ledgers, decisions and the cron registry are read or "
           "executed by the framework")
R_VENDOR = "vendored copy: a second delivery surface to consumers"
R_TESTS = "test code: runs in CI and on the test host, and helpers there load automatically"
R_GRADER = "pull-request grader: the lint tests decide whether checks pass"
R_DEPS = "dependency or environment manifest: installs or loads code"
R_HOOK_CRON = "hook or cron file: runs without a human reading it"
R_INSTALL = "install entry point: run by people installing the framework"
R_MODE = "symlink, submodule or executable file"

# (kind, pattern, reason). Patterns are lower-case; the path is lower-cased before matching.
#   prefix   — the path starts with this directory (pattern ends in "/")
#   exact    — the whole path
#   base     — the file name, at any depth
#   dir      — any directory component equals this name
#   suffix   — the file name ends with this
PROTECTED = (
    # agent instruction files (OD-2)
    ("base", "claude.md", R_INSTRUCTION),
    ("base", "claude.local.md", R_INSTRUCTION),
    ("base", "agents.md", R_INSTRUCTION),
    ("base", "agent.md", R_INSTRUCTION),
    ("base", "gemini.md", R_INSTRUCTION),
    ("base", "copilot-instructions.md", R_INSTRUCTION),
    ("base", ".cursorrules", R_INSTRUCTION),
    ("base", ".windsurfrules", R_INSTRUCTION),
    ("exact", "framework.md", R_INSTRUCTION),
    ("dir", "prompts", R_INSTRUCTION),
    # agent harness configuration, plugins, MCP
    ("dir", ".claude", R_HARNESS),
    ("base", ".mcp.json", R_HARNESS),
    ("dir", ".codex", R_HARNESS),
    ("dir", ".opencode", R_HARNESS),
    ("base", "opencode.json", R_HARNESS),
    ("dir", ".vibe", R_HARNESS),
    ("dir", ".gemini", R_HARNESS),
    ("dir", ".cursor", R_HARNESS),
    ("prefix", "plugins/", R_HARNESS),
    # CI and build
    ("prefix", ".github/", R_CI),
    ("base", ".onedev-buildspec.yml", R_CI),
    ("base", "action.yml", R_CI),
    ("base", "action.yaml", R_CI),
    ("base", ".gitlab-ci.yml", R_CI),
    ("base", "dockerfile", R_CI),
    ("base", ".dockerignore", R_CI),
    ("base", "makefile", R_CI),
    # install entry points
    ("exact", "install.sh", R_INSTALL),
    ("prefix", "install/", R_INSTALL),
    # framework code and the directories that ship or run with it
    ("prefix", "bin/", R_CODE),
    ("prefix", "lib/", R_CODE),
    ("prefix", "agents/", R_CODE),
    ("prefix", "web/", R_CODE),
    ("prefix", "tools/", R_CODE),
    ("prefix", "scripts/", R_CODE),
    ("prefix", "deploy/", R_CODE),
    ("prefix", "templates/", R_CODE),
    # security configuration
    ("prefix", "policy/", R_SECURITY),
    ("exact", ".framework.yaml", R_SECURITY),
    ("exact", ".framework.yaml.example", R_SECURITY),
    ("base", ".secret-scan-patterns", R_SECURITY),
    ("base", ".secret-scan-allowlist", R_SECURITY),
    ("base", ".large-file-allowlist", R_SECURITY),
    ("base", ".mailmap", R_SECURITY),
    ("base", ".gitattributes", R_SECURITY),
    ("base", ".gitmodules", R_SECURITY),
    ("base", ".gitignore", R_SECURITY),
    # tracked framework state: tasks (Verification lines run at close), every tracked .context/
    # file (cron registry, release decisions, review and cost ledgers), fabric cards (they set
    # review strength), pickups
    ("prefix", ".tasks/", R_STATE),
    ("prefix", ".context/", R_STATE),
    ("prefix", ".fabric/", R_STATE),
    ("prefix", ".pickup/", R_STATE),
    # vendored copies
    ("prefix", ".agentic-framework/", R_VENDOR),
    ("prefix", "vendor/", R_VENDOR),
    # tests: the graders first, so they carry their own reason
    ("prefix", "tests/lint/", R_GRADER),
    ("prefix", "tests/", R_TESTS),
    # dependency and environment manifests, at any depth
    ("base", "package.json", R_DEPS),
    ("base", "package-lock.json", R_DEPS),
    ("base", "npm-shrinkwrap.json", R_DEPS),
    ("base", "yarn.lock", R_DEPS),
    ("base", "pnpm-lock.yaml", R_DEPS),
    ("base", ".npmrc", R_DEPS),
    ("base", "pyproject.toml", R_DEPS),
    ("base", "setup.py", R_DEPS),
    ("base", "setup.cfg", R_DEPS),
    ("base", "pip.conf", R_DEPS),
    ("base", "conftest.py", R_DEPS),
    ("base", "cargo.toml", R_DEPS),
    ("base", "cargo.lock", R_DEPS),
    ("base", "go.mod", R_DEPS),
    ("base", "go.sum", R_DEPS),
    ("base", "gemfile", R_DEPS),
    ("base", ".envrc", R_DEPS),
    ("base", ".pre-commit-config.yaml", R_DEPS),
    ("dir", ".githooks", R_HOOK_CRON),
    ("dir", ".husky", R_HOOK_CRON),
    # scripts by suffix, at any depth
    ("suffix", ".sh", R_SCRIPT),
    ("suffix", ".bash", R_SCRIPT),
    ("suffix", ".zsh", R_SCRIPT),
    ("suffix", ".bats", R_SCRIPT),
    ("suffix", ".py", R_SCRIPT),
    ("suffix", ".js", R_SCRIPT),
    ("suffix", ".mjs", R_SCRIPT),
    ("suffix", ".cjs", R_SCRIPT),
    ("suffix", ".ts", R_SCRIPT),
    ("suffix", ".rb", R_SCRIPT),
    ("suffix", ".pl", R_SCRIPT),
    ("suffix", ".ps1", R_SCRIPT),
    ("suffix", ".bat", R_SCRIPT),
    ("suffix", ".cmd", R_SCRIPT),
)

_REQUIREMENTS_RE = re.compile(r"^requirements[\w.-]*\.(txt|in)$")
_ENV_RE = re.compile(r"^\.env(\.|$)")
_HOOK_CRON_RE = re.compile(r"hook|cron")

# Documentation allowlist — exact case. Only paths here (and matching no protected rule) are
# "not raised". Everything unlisted is protected (NOT_CLASSIFIED).
DOC_SUFFIXES = (".md", ".markdown", ".rst", ".txt", ".adoc",
                ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".pdf")
DOC_PREFIXES = ("docs/",)
DOC_FILES = ("README.md", "CONTRIBUTING.md", "SECURITY.md", "LICENSE", "NOTICE", "header.svg")

_BAD_CHAR_RE = re.compile(r"[\x00-\x1f\x7f\\]")


def _readable(path) -> bool:
    if not isinstance(path, str) or not path or path != path.strip():
        return False
    if path.startswith("/") or _BAD_CHAR_RE.search(path):
        return False
    return all(part not in ("", ".", "..") for part in path.split("/"))


def _is_doc(path: str) -> bool:
    if path in DOC_FILES:
        return True
    return path.startswith(DOC_PREFIXES) and path.endswith(DOC_SUFFIXES)


def classify(path, mode: str = "") -> str | None:
    """The reason `path` is protected, or None when it is documentation. `mode` is the git file
    mode from a raw diff (e.g. 100644, 100755, 120000, 160000); empty when unknown."""
    if not _readable(path):
        return CANNOT_CLASSIFY
    if mode and mode not in ("000000", "100644"):
        return R_MODE
    low = path.lower()
    parts = low.split("/")
    base = parts[-1]
    for kind, pat, reason in PROTECTED:
        if ((kind == "prefix" and low.startswith(pat)) or (kind == "exact" and low == pat)
                or (kind == "base" and base == pat) or (kind == "dir" and pat in parts[:-1])
                or (kind == "suffix" and base.endswith(pat))):
            return reason
    if _REQUIREMENTS_RE.match(base) or _ENV_RE.match(base):
        return R_DEPS
    # Hook or cron files anywhere; prose about hooks under docs/ is documentation, not a hook.
    if _HOOK_CRON_RE.search(base) and not _is_doc(path):
        return R_HOOK_CRON
    if _is_doc(path):
        return None
    return NOT_CLASSIFIED


def assess(paths, modes: dict | None = None) -> dict:
    """Risk for a set of changed paths: {'risk', 'protected': [{'path', 'reason'}], 'paths'}.
    Any protected or unreadable path makes the risk high. An empty set is not raised. A set that
    is not a list of paths at all is high (cannot classify)."""
    modes = modes or {}
    if isinstance(paths, str) or not isinstance(paths, (list, tuple, set)):
        return {"risk": RISK_HIGH, "paths": 0,
                "protected": [{"path": repr(paths)[:80], "reason": CANNOT_CLASSIFY}]}
    seen, out = set(), []
    for p in paths:
        key = p if isinstance(p, str) else repr(p)
        if key in seen:
            continue
        seen.add(key)
        reason = classify(p, modes.get(p, "") if isinstance(p, str) else "")
        if reason:
            out.append({"path": key, "reason": reason})
    return {"risk": RISK_HIGH if out else RISK_NOT_RAISED, "paths": len(seen), "protected": out}


class DiffError(Exception):
    pass


def diff_paths(base: str, head: str, root: str = ".") -> tuple[list, dict]:
    """Changed paths and their new modes for `base...head`, both sides of a rename and both sides
    of a mode change. Raises DiffError when git cannot answer."""
    for rev in (base, head):
        if not rev or rev.startswith("-"):
            raise DiffError(f"not a revision: {rev!r}")
    cmd = ["git", "-C", root, "-c", "core.quotepath=off", "diff", "--raw", "-z", "--no-renames",
           "--no-abbrev", "--no-ext-diff", "--no-textconv", f"{base}...{head}", "--"]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise DiffError(f"git diff failed: {e}")
    if p.returncode != 0:
        raise DiffError("git diff failed: " + p.stderr.decode("utf-8", "replace").strip()[:300])
    fields = p.stdout.split(b"\0")
    paths, modes = [], {}
    i = 0
    while i < len(fields):
        meta = fields[i]
        if not meta:
            i += 1
            continue
        if not meta.startswith(b":") or i + 1 >= len(fields):
            raise DiffError("unexpected git diff output")
        parts = meta[1:].split(b" ")
        try:
            path = fields[i + 1].decode("utf-8")
        except UnicodeDecodeError:
            path = fields[i + 1].decode("utf-8", "replace") + "\x7f"  # unreadable → protected
        old_mode, new_mode = parts[0].decode(), parts[1].decode()
        paths.append(path)
        # The stricter of the two modes: a file that was a symlink or executable stays flagged.
        modes[path] = new_mode if new_mode not in ("000000", "100644") else old_mode
        i += 2
    return paths, modes


def _render(report: dict) -> str:
    lines = [f"risk: {report['risk']} ({report['paths']} changed path(s), "
             f"{len(report['protected'])} protected)"]
    for item in report["protected"]:
        lines.append(f"  {item['path']}: {item['reason']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="protected_paths.py",
                                 description="Rate a pull request by the paths it changes (SI-8).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("paths", nargs="*")
    c.add_argument("--base")
    c.add_argument("--head")
    c.add_argument("--root", default=".")
    c.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    modes: dict = {}
    if a.base or a.head:
        if not (a.base and a.head) or a.paths:
            print("protected_paths: give --base and --head together, without paths", file=sys.stderr)
            return 2
        try:
            paths, modes = diff_paths(a.base, a.head, a.root)
        except DiffError as e:
            print(f"protected_paths: cannot decide: {e}\n  Fetch both revisions into this "
                  "repository and run again; until then treat the pull request as high risk.",
                  file=sys.stderr)
            return 2
    elif a.paths == ["-"]:
        paths = [ln.rstrip("\n") for ln in sys.stdin if ln.rstrip("\n")]
    else:
        paths = list(a.paths)
    report = assess(paths, modes)
    print(json.dumps(report, indent=2) if a.json else _render(report))
    return 1 if report["risk"] == RISK_HIGH else 0


if __name__ == "__main__":
    sys.exit(main())
