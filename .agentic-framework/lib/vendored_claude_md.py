#!/usr/bin/env python3
"""Keep a consumer's .agentic-framework/CLAUDE.md from going stale (T-5500).

`fw vendor` copies a fixed include list (bin/fw do_vendor) and has never listed
CLAUDE.md, so a copy left in .agentic-framework/ by an older install path was
refreshed by nothing and reported by nothing. Claude Code loads a subdirectory's
CLAUDE.md whenever an agent reads files there, so the stale copy acted as
governance: 150-skills-manager's v1.3.0 copy (200K window, absolute budget
ladder) misfiled a task while the code ran the R-ladder at 800K.

The vendored tree does not ship a full CLAUDE.md. When one is present it is
replaced by a short pointer (STUB) to the guides that ARE refreshed: the
project-root CLAUDE.md (upgrade step 1) and the vendored FRAMEWORK.md.

Classification of an existing .agentic-framework/CLAUDE.md:
  absent                      -> nothing (no stale copy to fix)
  carries STUB_MARKER          -> ours; rewritten only when the text changed
  listed in .fwvendor-preserve -> left alone, reported
  bytes are a git object of    -> framework-shipped copy; replaced by the stub
  the vendor source
  anything else                -> may be a local edit: moved to
                                  CLAUDE.md.local-<UTC stamp>, stub written,
                                  reported as a WARN naming the backup

Usage: vendored_claude_md.py --source SRC --target PROJECT [--dry-run]
Exit 0 always on a classification; 2 on bad arguments or a failed write.
"""
import argparse
import datetime
import os
import subprocess
import sys

NAME = "CLAUDE.md"
STUB_MARKER = "<!-- fw-vendor-stub: T-5500 -->"
STUB = f"""{STUB_MARKER}
# .agentic-framework/ — vendored framework copy

This directory is a vendored copy of the Agentic Engineering Framework. `fw upgrade`
and `fw vendor` replace its contents; do not edit files here.

This is NOT the project's governance guide. Read these instead:

- **Project governance** (task gate, enforcement tiers, budget bands): the
  project-root `CLAUDE.md`, whose governance sections `fw upgrade` refreshes.
- **Framework guide** (provider-neutral): `FRAMEWORK.md` in this directory,
  rewritten on every vendor.
- **Live values, never a copy of them:** context window
  `.agentic-framework/bin/fw config get CONTEXT_WINDOW`; budget band and free tokens
  `.agentic-framework/agents/context/checkpoint.sh budget`.

A full CLAUDE.md used to be left here by older installs. Nothing refreshed it, so it
went stale and was read as current guidance (T-5500). `fw vendor` now keeps this
pointer in its place.
"""

PRESERVE_MANIFEST = ".fwvendor-preserve.yaml"


def _preserved(target):
    """True when .fwvendor-preserve.yaml lists CLAUDE.md (reuses vendor_preserve)."""
    if not os.path.isfile(os.path.join(target, PRESERVE_MANIFEST)):
        return False
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import vendor_preserve  # noqa: WPS433
    except ImportError:
        # Cannot read the manifest: protect the file rather than guess.
        return True
    try:
        manifest = vendor_preserve.load_manifest(target)
    except SystemExit:
        return True  # malformed manifest must not mean "protect nothing"
    return vendor_preserve.preserved(NAME, manifest)


def _framework_shipped(source, path):
    """True when the file's bytes are a git object in the vendor source.

    Every committed version of the framework's CLAUDE.md is an object in its
    repository, so a byte-identical copy of any of them is the framework's, not
    the consumer's. No git or no repository -> False (treated as possibly edited).
    """
    if not os.path.isdir(os.path.join(source, ".git")) and \
            not os.path.isfile(os.path.join(source, ".git")):
        return False
    try:
        blob = subprocess.run(["git", "hash-object", "--no-filters", path],
                              capture_output=True, text=True, timeout=30,
                              check=True).stdout.strip()
        rc = subprocess.run(["git", "-C", source, "cat-file", "-e", blob],
                            capture_output=True, timeout=30).returncode
    except (OSError, subprocess.SubprocessError):
        return False
    return rc == 0


def classify(source, target):
    dest = os.path.join(target, ".agentic-framework", NAME)
    if not os.path.lexists(dest):
        return "absent", dest
    if os.path.islink(dest) or not os.path.isfile(dest):
        return "local", dest
    with open(dest, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    if STUB_MARKER in text.split("\n", 1)[0]:
        return ("current" if text == STUB else "old-stub"), dest
    if _preserved(target):
        return "preserved", dest
    if _framework_shipped(source, dest):
        return "stale", dest
    return "local", dest


def _write_stub(dest):
    tmp = dest + ".fw-tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(STUB)
    os.replace(tmp, dest)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Keep .agentic-framework/CLAUDE.md from going stale (T-5500).")
    ap.add_argument("--source", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    kind, dest = classify(a.source, a.target)
    rel = ".agentic-framework/" + NAME
    pre = "WOULD " if a.dry_run else ""
    try:
        if kind in ("absent", "current"):
            return 0
        if kind == "preserved":
            print(f"  ! {rel} listed in {PRESERVE_MANIFEST} — left as is "
                  f"(it is not refreshed by upgrade; T-5500)")
            return 0
        if kind in ("stale", "old-stub"):
            why = ("a framework-shipped copy, refreshed by nothing"
                   if kind == "stale" else "older pointer text")
            print(f"  {pre}REPLACE {rel} with a pointer to the current guides ({why}; T-5500)")
            if not a.dry_run:
                _write_stub(dest)
            return 0
        # local: bytes the framework never shipped (or unverifiable) — keep them.
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = f"{dest}.local-{stamp}"
        print(f"  WARN {rel} differs from every framework version — may hold local edits (T-5500)")
        print(f"       {pre}MOVE it to {os.path.relpath(backup, a.target)} and write the pointer.")
        print(f"       Project-specific guidance belongs in the project-root CLAUDE.md;"
              f" to keep this file in place instead, list it in {PRESERVE_MANIFEST}.")
        if not a.dry_run:
            os.replace(dest, backup)
            _write_stub(dest)
        return 0
    except OSError as exc:
        print(f"  ERROR {rel}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
