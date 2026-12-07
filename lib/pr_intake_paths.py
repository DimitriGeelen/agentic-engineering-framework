#!/usr/bin/env python3
"""pr_intake_paths.py — the outside-PR intake records a pull request's changed paths (T-5602).

T-5581 (SI-8) rates an outside-contributor task high when its `pr_paths:` touch the protected-path
list in lib/protected_paths.py. This module is what writes `pr_paths:`. `fw issues sync`
(lib/issues.py `_pr_process`) calls it for every open outside pull request whose task it can
resolve, and it records on that task:

  prs:            [N, ...]          the outside pull requests seen for the task (union)
  pr_paths:       [path, ...]       every changed path, both sides of a rename (union, never shrinks)
  pr_modes:       {path: mode}      paths whose git mode is not a plain file (symlink, executable,
                                    submodule) or could not be read ("unknown")
  pr_paths_error: "..."             set when a pull request's paths could not be read completely

lib/review_policy.py reads all four: `pr_modes:` is passed to protected_paths.assess, a
`pr_paths_error:` is itself a protected entry ("cannot decide"), and `prs:` makes the task count as
outside-contributor even without the tag.

The pull request is read as TEXT only (T-5592: no pull-request code on this host): the file list
from the REST API and the unified diff from `gh pr diff`, both captured in memory, never written
to disk and never applied.

Fail closed. Each of these makes the read an error (`pr_paths_error:` → rated high) rather than a
partial list: gh fails; the listed file count differs from the pull request's changed_files (the
API caps the list); the diff cannot be fetched; a diff block names a file the list does not; a
listed file has no diff block or more than one. A block without any mode line records mode
"unknown", which protected_paths classifies as protected.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import yaml

PLAIN_MODES = ("000000", "100644")
UNKNOWN_MODE = "unknown"
_MODE_LINE = re.compile(r"^(?:old mode|new mode|new file mode|deleted file mode) ([0-7]{6})$")
_INDEX_LINE = re.compile(r"^index [0-9a-f]+\.\.[0-9a-f]+(?: ([0-7]{6}))?$")
_FM = re.compile(r"\A---\n(.*?\n)---\n", re.S)
_HEAD = re.compile(r"^[0-9a-f]{40}$")


class ReadError(Exception):
    """The pull request's paths could not be read completely."""


def _gh_ok(gh, args: list) -> str:
    try:
        p = gh(args)
    except Exception as e:  # IssuesError (gh missing) or OSError: cannot decide
        raise ReadError(f"gh failed: {e}")
    if p.returncode != 0:
        raise ReadError(f"gh {' '.join(args[:2])} failed: {(p.stderr or '').strip()[:200]}")
    return p.stdout or ""


def _files(repo: str, n: int, gh) -> list[tuple[str, str]]:
    """(filename, previous_filename or '') for every changed file, checked against changed_files."""
    want = _gh_ok(gh, ["api", f"repos/{repo}/pulls/{n}", "--jq", ".changed_files"]).strip()
    if not want.isdigit():
        raise ReadError(f"changed_files unreadable: {want[:40]!r}")
    out = _gh_ok(gh, ["api", "--paginate", f"repos/{repo}/pulls/{n}/files?per_page=100",
                      "--jq", '.[] | [.filename, (.previous_filename // "")] | @json'])
    files = []
    for ln in out.splitlines():
        if not ln.strip():
            continue
        try:
            row = json.loads(ln)
        except ValueError:
            raise ReadError("file list unreadable")
        if (not isinstance(row, list) or len(row) != 2
                or not all(isinstance(x, str) for x in row) or not row[0]):
            raise ReadError("file list unreadable")
        files.append((row[0], row[1]))
    if len(files) != int(want):
        raise ReadError(f"file list incomplete: {len(files)} listed, {want} changed "
                        "(the API lists at most 3000)")
    return files


def parse_diff_modes(diff: str, files: list[tuple[str, str]]) -> dict:
    """Mode per listed file from a unified diff. Every `diff --git` header must be exactly the one
    a listed file produces, and every listed file must have exactly one block."""
    expect = {}
    for name, prev in files:
        expect[f"diff --git a/{prev or name} b/{name}"] = (name, prev)
    seen: dict = {}
    cur = None
    for ln in diff.split("\n"):
        if ln.startswith("diff --git "):
            if ln not in expect:
                raise ReadError("diff names a file the file list does not (or quotes its path)")
            if ln in seen:
                raise ReadError("diff has two blocks for one file")
            cur = ln
            seen[cur] = []
            continue
        if cur is None:
            continue
        m = _MODE_LINE.match(ln) or _INDEX_LINE.match(ln)
        if m and m.group(1):
            seen[cur].append(m.group(1))
    missing = [h for h in expect if h not in seen]
    if missing:
        raise ReadError(f"{len(missing)} listed file(s) have no diff block")
    modes = {}
    for header, found in seen.items():
        odd = [x for x in found if x not in PLAIN_MODES]
        mode = odd[0] if odd else ("100644" if found else UNKNOWN_MODE)
        name, prev = expect[header]
        for p in (name, prev):
            if p:
                modes[p] = mode
    return modes


def _head_after(repo: str, n: int, gh, listed_head) -> str:
    """T-5624: the head the paths were read at — the head the PR list showed, confirmed unchanged
    after the diff was read; '' when it is unknown, unreadable or moved during the read."""
    want = listed_head.lower() if isinstance(listed_head, str) else ""
    if not _HEAD.match(want):
        return ""
    try:
        now = _gh_ok(gh, ["api", f"repos/{repo}/pulls/{n}", "--jq", ".head.sha"]).strip().lower()
    except ReadError:
        return ""
    return want if now == want else ""


def fetch(repo: str, n: int, gh, listed_head=None) -> dict:
    """{'pr', 'paths', 'modes', 'error', 'head'} for pull request `n`. `gh(args)` returns a
    completed process; nothing is written to disk. `error` is '' on a complete read; `head` is
    the head commit the read was made at, '' when not known (T-5624)."""
    try:
        files = _files(repo, n, gh)
        diff = _gh_ok(gh, ["pr", "diff", str(n), "--repo", repo])
        modes = parse_diff_modes(diff, files)
    except ReadError as e:
        return {"pr": n, "paths": [], "modes": {}, "error": f"PR #{n}: {e}", "head": ""}
    paths = sorted({p for f in files for p in f if p})
    return {"pr": n, "paths": paths, "modes": modes, "error": "",
            "head": _head_after(repo, n, gh, listed_head)}


def _drop_key(lines: list[str], key: str) -> list[str]:
    out, skipping = [], False
    for ln in lines:
        if skipping and (ln.startswith((" ", "\t", "- ")) or ln.strip() == "-"):
            continue
        skipping = False
        if re.match(rf"^{re.escape(key)}\s*:", ln):
            skipping = True
            continue
        out.append(ln)
    return out


def merged_fields(fm: dict, results: list[dict]) -> tuple[dict, list[str]]:
    """New values for the task's PR fields from this sync's `results`, and keys to remove."""
    prs = fm.get("prs") if isinstance(fm.get("prs"), list) else []
    prs = sorted({int(x) for x in prs if str(x).isdigit()} | {int(r["pr"]) for r in results})
    old_paths = fm.get("pr_paths")
    old_modes = fm.get("pr_modes")
    paths = set(old_paths) if isinstance(old_paths, list) else set()
    modes = dict(old_modes) if isinstance(old_modes, dict) else {}
    errors = [r["error"] for r in results if r["error"]]
    for r in results:
        if not r["error"]:
            paths |= set(r["paths"])
            modes.update({p: m for p, m in r["modes"].items() if m not in PLAIN_MODES})
    fields: dict = {"prs": prs}
    remove: list = []
    if old_paths is not None and not isinstance(old_paths, list):
        # A value that is not a list cannot be merged; keep it so it still rates high.
        errors = errors or [f"pr_paths was not a list: {str(old_paths)[:60]}"]
    else:
        fields["pr_paths"] = sorted(paths)
    if old_modes is not None and not isinstance(old_modes, dict):
        errors = errors or ["pr_modes was not a mapping"]
    elif modes:
        fields["pr_modes"] = dict(sorted(modes.items()))
    if errors:
        fields["pr_paths_error"] = "; ".join(errors)[:500]
    else:
        remove.append("pr_paths_error")
    # T-5624: the head each pull request's paths were read at. A read that failed or whose head
    # is unknown drops that PR's entry, so a verdict cannot bind to a head the paths do not match.
    old_heads = fm.get("pr_heads")
    heads = {str(k): v for k, v in old_heads.items()} if isinstance(old_heads, dict) else {}
    for r in results:
        if not r["error"] and r.get("head"):
            heads[str(r["pr"])] = r["head"]
        else:
            heads.pop(str(r["pr"]), None)
    if heads:
        fields["pr_heads"] = dict(sorted(heads.items()))
    else:
        remove.append("pr_heads")
    return fields, remove


def record(task_path: Path, results: list[dict], dry_run: bool = False) -> str:
    """Write this sync's results onto the task file. Returns one report line."""
    tid = task_path.name.split("-")[0] + "-" + task_path.name.split("-")[1]
    try:
        text = task_path.read_text()
    except OSError as e:
        return f"WARN {tid}: task unreadable, PR paths not recorded ({e})"
    m = _FM.match(text)
    try:
        fm = yaml.safe_load(m.group(1)) if m else None
    except yaml.YAMLError:
        fm = None
    if not isinstance(fm, dict):
        return f"WARN {tid}: no readable frontmatter, PR paths not recorded"
    fields, remove = merged_fields(fm, results)
    lines = m.group(1).splitlines(keepends=True)
    for key in list(fields) + remove:
        lines = _drop_key(lines, key)
    for key, val in fields.items():
        lines.append(f"{key}: {json.dumps(val, ensure_ascii=True)}\n")
    new_fm = "".join(lines)
    try:
        back = yaml.safe_load(new_fm)
    except yaml.YAMLError:
        back = None
    if not isinstance(back, dict) or any(back.get(k) != v for k, v in fields.items()):
        return f"WARN {tid}: frontmatter would not round-trip, PR paths not recorded"
    new = f"---\n{new_fm}---\n" + text[m.end():]
    prs = ", ".join(f"#{r['pr']}" for r in results)
    what = (f"paths unreadable ({fields['pr_paths_error'][:120]})" if "pr_paths_error" in fields
            else f"{len(fields.get('pr_paths', []))} path(s)")
    if new == text:
        return f"{tid}: PR paths current for {prs}: {what}"
    if dry_run:
        return f"{tid}: would record PR paths for {prs}: {what} (dry-run)"
    tmp = task_path.with_name(f".{task_path.name}.t5602.tmp")
    tmp.write_text(new)
    os.replace(tmp, task_path)
    return f"{tid}: recorded PR paths for {prs}: {what}"
