#!/usr/bin/env python3
"""T-5623: count the <file>.upstream template copies left in a project.

`fw upgrade` (lib/upgrade_template_sync.py, T-3955) keeps a consumer-customised
template and writes the new one beside it as <file>.upstream. The T-4814 summary
named only the files the current run wrote, so copies from earlier upgrades were
never shown again (150-skills-manager, be.105: be.94 and be.97 copies sat
unmerged and were later committed). This helper counts every one in the project.

Subcommands (ROOT = project root):
  list    ROOT                      one root-relative path per line
  summary ROOT [--new REL ...]      one upgrade-summary line, or nothing
  doctor  ROOT --days N             "WARN\t<msg>" (exit 1) when any is older than
                                    N days, "INFO\t<msg>" (exit 0) otherwise,
                                    nothing (exit 0) when there are none

Advisory only. Skipped: .git/, .agentic-framework/ (its own `.upstream` sentinel,
T-2232, and the vendored framework's files), node_modules/, virtualenvs,
__pycache__/ and .context/scratch/ (git-ignored clones). A file named just `.upstream` has no template stem and is skipped.
"""
import argparse
import os
import sys
import time

SUFFIX = ".upstream"
SKIP_DIRS = {".git", ".agentic-framework", "node_modules", ".venv", "venv", "__pycache__"}
SKIP_PATHS = {os.path.join(".context", "scratch")}   # git-ignored clones (T-4703)
LIST_CMD = ("find . -name '*.upstream' -not -path './.git/*' "
            "-not -path './.agentic-framework/*' -not -path './.context/scratch/*' "
            "-not -path '*/node_modules/*'")


def scan(root):
    """Root-relative paths of every *.upstream in the project, sorted."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS
                       and os.path.relpath(os.path.join(dirpath, d), root) not in SKIP_PATHS]
        for name in filenames:
            if name.endswith(SUFFIX) and len(name) > len(SUFFIX):
                found.append(os.path.relpath(os.path.join(dirpath, name), root))
    return sorted(found)


def _norm(rel):
    rel = os.path.normpath(rel)
    return rel if rel.endswith(SUFFIX) else rel + SUFFIX


def summary(root, new):
    files = scan(root)
    if not files:
        return ""
    new_set = {_norm(n) for n in new}
    n_new = sum(1 for f in files if f in new_set)
    n_old = len(files) - n_new
    return (f"  {len(files)} .upstream file(s) in this project: {n_new} new from this run, "
            f"{n_old} left from earlier runs. Resolve each, then delete it. "
            f"List them: cd {root} && {LIST_CMD}")


def doctor(root, days):
    files = scan(root)
    if not files:
        return 0, ""
    now = time.time()
    ages = []
    for f in files:
        try:
            ages.append((now - os.path.getmtime(os.path.join(root, f))) / 86400.0)
        except OSError:
            ages.append(0.0)
    old = sum(1 for a in ages if a > days)
    oldest = max(ages)
    head = f"{len(files)} .upstream file(s) (template updates beside your edited files) not yet resolved"
    if old:
        return 1, (f"WARN\t{head}, {old} older than {days} day(s) (oldest {int(oldest)}d) "
                   f"— list: {LIST_CMD}")
    return 0, f"INFO\t{head}, none older than {days} day(s) — list: {LIST_CMD}"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Count <file>.upstream template copies in a project (T-5623).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("root")
    p = sub.add_parser("summary"); p.add_argument("root"); p.add_argument("--new", action="append", default=[])
    p = sub.add_parser("doctor"); p.add_argument("root"); p.add_argument("--days", type=int, default=14)
    a = ap.parse_args(argv)
    if not os.path.isdir(a.root):
        print(f"not a directory: {a.root}", file=sys.stderr)
        return 2
    if a.cmd == "list":
        for f in scan(a.root):
            print(f)
        return 0
    if a.cmd == "summary":
        line = summary(a.root, a.new)
        if line:
            print(line)
        return 0
    rc, line = doctor(a.root, a.days)
    if line:
        print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
