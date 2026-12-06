#!/usr/bin/env python3
"""pr_grader.py — the required pull-request check grades with the base revision's code (T-5582, SI-2).

The required "PR checks" job (and the isolated test host) runs `agents/testhost/pr-checks.sh`
in a checkout of the change under test. Everything that PRODUCES the verdict must come from the
base revision; the change's own files are only the subject under test. This module is that rule:

  GRADER    the paths whose code or configuration decides the verdict: the check script, this
            module, the lint tests and their fixtures, the lint helpers under tools/, the shared
            bats helpers tests/*.bash, the checker a lint calls (lib/ci_credential_guard.py),
            test configuration that loads automatically (conftest.py, pytest.ini, setup.cfg,
            tox.ini, pyproject.toml) and the dependency manifest web/requirements.txt.

  overlay   replaces every grader path in the working tree with the base revision's version and
            removes any grader file the change added (index updated to match), before anything
            from the tree runs. It REFUSES (exit 2, "cannot grade") instead of guessing when:
              - the base revision does not resolve to a commit;
              - a grader path, or a directory above one, is a symlink in the tree under test;
              - the base revision holds a grader entry that is not a plain file (submodule);
              - the change adds or edits a Python module at the repository root whose import
                name shadows a standard-library or installed module (`python3 -`, `-c` and `-m`
                put the working directory first on sys.path, so such a file would run inside
                a base-revision checker).

  lint-coverage
            every `python3 <repo path>.py` a lint test runs must be a grader path, so a new lint
            cannot quietly call a checker the overlay leaves under the change's control.

Run it from the base revision and isolated, as pr-checks.sh does:
    git show BASE:lib/pr_grader.py > "$tmp/pr_grader.py"
    python3 -I "$tmp/pr_grader.py" overlay --base BASE

Exit codes: 0 done / clean, 1 lint-coverage violations, 2 cannot grade (refused).
There is no bypass: a grader path that must change is changed in review and takes effect once
it is in the base revision.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

# Grader rules: (kind, pattern). Patterns are repository-relative, exact case.
#   file   — exactly this path
#   tree   — this directory and everything under it (wholesale: change-added files are removed)
#   glob1  — files directly in this directory whose name ends with the suffix ("dir/", ".suffix")
#   base   — a file with this name at any depth
GRADER = (
    ("file", "agents/testhost/pr-checks.sh"),
    ("file", "lib/pr_grader.py"),
    ("file", "lib/ci_credential_guard.py"),
    ("file", "web/requirements.txt"),
    ("tree", "tests/lint/"),
    ("tree", "tools/"),
    ("glob1", ("tests/", ".bash")),
    ("base", "conftest.py"),
    ("base", "pytest.ini"),
    ("base", "setup.cfg"),
    ("base", "tox.ini"),
    ("base", "pyproject.toml"),
)

CANNOT = "cannot grade"
WHAT_TO_DO = ("The required check refuses rather than grade with code from the change. "
              "Rebase on the current base branch; if a grader path itself must change, that change "
              "takes effect for later pull requests once it is merged.")


class Refuse(Exception):
    pass


def is_grader(path: str) -> bool:
    for kind, pat in GRADER:
        if kind == "file" and path == pat:
            return True
        if kind == "tree" and path.startswith(pat):
            return True
        if kind == "glob1":
            d, suffix = pat
            if path.startswith(d) and "/" not in path[len(d):] and path.endswith(suffix):
                return True
        if kind == "base" and os.path.basename(path) == pat:
            return True
    return False


def _git(root, *args, input_bytes=None) -> bytes:
    r = subprocess.run(["git", "-C", root, *args], input=input_bytes,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise Refuse(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout


def _base_entries(root: str, base: str) -> dict:
    """{path: (mode, sha)} for every grader path in the base revision."""
    out = _git(root, "ls-tree", "-r", "-z", "--full-tree", base)
    entries = {}
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, typ, sha = meta.decode().split()
        p = path.decode("utf-8", "surrogateescape")
        if not is_grader(p):
            continue
        if typ != "blob" or mode not in ("100644", "100755"):
            raise Refuse(f"base grader entry {p} is not a plain file (mode {mode})")
        entries[p] = (mode, sha)
    return entries


def _tree_paths(root: str) -> tuple[list, list]:
    """(files, symlinks) in the working tree, repository-relative, never following links."""
    files, links = [], []
    for d, dirs, names in os.walk(root, followlinks=False):
        rel = os.path.relpath(d, root)
        rel = "" if rel == "." else rel + "/"
        if rel == "":
            dirs[:] = [x for x in dirs if x != ".git"]
            names = [x for x in names if x != ".git"]
        for x in list(dirs):
            if os.path.islink(os.path.join(d, x)):
                links.append(rel + x)
        for x in names:
            p = rel + x
            (links if os.path.islink(os.path.join(d, x)) else files).append(p)
    return files, links


def _grader_dirs() -> list:
    out = []
    for kind, pat in GRADER:
        if kind == "tree":
            out.append(pat.rstrip("/"))
        elif kind == "glob1":
            out.append(pat[0].rstrip("/"))
        elif kind == "file":
            out.append(os.path.dirname(pat))
    return [d for d in out if d]


def _check_symlinks(links: list, base_paths) -> None:
    """Refuse when a symlink sits at a grader path or at a directory above one."""
    above = set()
    for p in list(base_paths) + [d + "/x" for d in _grader_dirs()]:
        parts = p.split("/")
        for i in range(1, len(parts)):
            above.add("/".join(parts[:i]))
    for link in links:
        if link in above:
            raise Refuse(f"{link} is a symlink above a grader path")
        if is_grader(link):
            raise Refuse(f"{link} is a symlink at a grader path")


def _shadow_names() -> set:
    names = set(getattr(sys, "stdlib_module_names", ())) | set(sys.builtin_module_names)
    names |= {"sitecustomize", "usercustomize"}
    try:
        from importlib import metadata
        names |= set(metadata.packages_distributions())
    except Exception:  # noqa: BLE001 — older Python: stdlib names still checked
        pass
    return names


def _check_root_shadow(root: str, base: str, files: list) -> None:
    names = _shadow_names()
    for p in files:
        if "/" in p:
            if not p.endswith("/__init__.py") or p.count("/") != 1:
                continue
            mod = p.split("/")[0]
        elif p.endswith(".py"):
            mod = p[:-3]
        else:
            continue
        if mod not in names:
            continue
        here = _git(root, "hash-object", "--no-filters", "--", p).decode().strip()
        r = subprocess.run(["git", "-C", root, "rev-parse", "-q", "--verify", f"{base}:{p}"],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if r.returncode != 0 or r.stdout.decode().strip() != here:
            raise Refuse(f"{p} at the repository root shadows the Python module '{mod}'")


def overlay(root: str, base: str) -> dict:
    root = os.path.realpath(root)
    r = subprocess.run(["git", "-C", root, "rev-parse", "-q", "--verify", f"{base}^{{commit}}"],
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if r.returncode != 0:
        raise Refuse(f"base revision '{base}' does not resolve to a commit")
    base = r.stdout.decode().strip()
    entries = _base_entries(root, base)
    if "lib/pr_grader.py" not in entries or "agents/testhost/pr-checks.sh" not in entries:
        raise Refuse("the base revision has no grader (lib/pr_grader.py, agents/testhost/pr-checks.sh)")
    files, links = _tree_paths(root)
    _check_symlinks(links, entries)
    _check_root_shadow(root, base, files)

    removed = [p for p in files if is_grader(p) and p not in entries]
    for p in removed:
        os.unlink(os.path.join(root, p))
    replaced = 0
    for p, (mode, sha) in sorted(entries.items()):
        blob = _git(root, "cat-file", "blob", sha)
        dest = os.path.join(root, p)
        os.makedirs(os.path.dirname(dest) or root, exist_ok=True)
        if os.path.lexists(dest) and (os.path.islink(dest) or not os.path.isfile(dest)):
            raise Refuse(f"{p} is not a regular file in the tree under test")
        cur = open(dest, "rb").read() if os.path.exists(dest) else None
        if cur != blob:
            replaced += 1
        with open(dest, "wb") as fh:
            fh.write(blob)
        os.chmod(dest, 0o755 if mode == "100755" else 0o644)

    # The index follows the tree, so lint tests that compare tracked files see the same set.
    indexed = _git(root, "ls-files", "-z").decode("utf-8", "surrogateescape").split("\0")
    drop = [p for p in indexed if p and is_grader(p) and p not in entries]
    if drop:
        _git(root, "update-index", "--force-remove", "-z", "--stdin",
             input_bytes="\0".join(drop).encode("utf-8", "surrogateescape") + b"\0")
    if entries:
        info = "".join(f"{m} {s}\t{p}\0" for p, (m, s) in sorted(entries.items()))
        _git(root, "update-index", "--add", "-z", "--index-info",
             input_bytes=info.encode("utf-8", "surrogateescape"))
    return {"base": base, "grader_files": len(entries), "replaced": replaced,
            "removed": sorted(set(removed) | set(drop))}


_PY_CALL = re.compile(
    r"python3?\s+(?:-[A-Za-z]+\s+)*\"?(?:\$\{?(?:ROOT|REPO|PROJECT_ROOT|FRAMEWORK_ROOT)\}?/)?"
    r"((?:lib|tools|agents|bin|web|tests)/[A-Za-z0-9_./-]+\.py)")


def lint_coverage(root: str) -> list:
    """Python checkers a lint test runs that the overlay would leave to the change."""
    bad = []
    lint = os.path.join(root, "tests", "lint")
    for name in sorted(os.listdir(lint)):
        if not (name.endswith(".bats") or name.endswith(".bash")):
            continue
        with open(os.path.join(lint, name), encoding="utf-8", errors="replace") as fh:
            for n, line in enumerate(fh, 1):
                for m in _PY_CALL.finditer(line):
                    if not is_grader(m.group(1)):
                        bad.append(f"tests/lint/{name}:{n}: runs {m.group(1)}, not a grader path")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("overlay")
    o.add_argument("--base", required=True)
    o.add_argument("--root", default=".")
    c = sub.add_parser("lint-coverage")
    c.add_argument("--root", default=".")
    k = sub.add_parser("is-grader")
    k.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "is-grader":
        bad = [p for p in a.paths if not is_grader(p)]
        for p in bad:
            print(f"not a grader path: {p}")
        return 1 if bad else 0
    if a.cmd == "lint-coverage":
        bad = lint_coverage(a.root)
        for b in bad:
            print(b)
        if bad:
            print("Add the checker to GRADER in lib/pr_grader.py so the required check runs the "
                  "base revision's copy.")
        return 1 if bad else 0
    try:
        rep = overlay(a.root, a.base)
    except Refuse as e:
        print(f"pr-grader: {CANNOT}: {e}", file=sys.stderr)
        print(f"pr-grader: {WHAT_TO_DO}", file=sys.stderr)
        return 2
    print(f"pr-grader: grading with base {rep['base'][:12]}: {rep['grader_files']} grader files "
          f"from base ({rep['replaced']} differed in the change), {len(rep['removed'])} "
          f"change-added grader files removed")
    for p in rep["removed"]:
        print(f"pr-grader:   removed {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
