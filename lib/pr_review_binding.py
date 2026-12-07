#!/usr/bin/env python3
"""pr_review_binding.py — bind a verdict on an outside-PR task to that pull request's head (T-5624).

T-5586 (lib/issues.py `_review_row`) counts a pull request as reviewed only when a verdict row
names its number (`pr`) and its current head commit (`pr_head`). This module produces those two
fields for `verdict record` (lib/verdict_ledger.py `record`), from the task's intake fields
(T-5602, lib/pr_intake_paths.py): `prs:` and `pr_heads:` (the head the intake read the PR at).

Fail closed. The record is refused (no row) when the task has outside pull requests and:
the task, or its `prs:`, is not the same at the reviewed revision; it links more than one pull
request (one row binds one); the intake recorded no valid head for it; the head cannot be read
now; or the head moved since intake (the paths the rating used are no longer the PR's).
A task with no `prs:` gets no binding and records exactly as before.
"""
from __future__ import annotations

import re

_HEAD_RE = re.compile(r"^[0-9a-f]{40}$")


def _prs(fm) -> list[int] | None:
    """The task's outside pull requests; [] when none, None when the field is malformed."""
    v = (fm or {}).get("prs")
    if v is None or v == []:
        return []
    if not isinstance(v, list) or not all(str(x).isdigit() for x in v):
        return None
    return sorted({int(x) for x in v})


def _head(v) -> str:
    h = v.lower() if isinstance(v, str) else ""
    return h if _HEAD_RE.match(h) else ""


def current_head(n: int) -> str:
    """The pull request's head sha now, read as text (`gh api`); '' when it cannot be read."""
    try:
        try:
            from lib import issues
        except ImportError:
            import issues
        p = issues._gh(["api", f"repos/{issues._repo()}/pulls/{int(n)}", "--jq", ".head.sha"])
    except Exception:
        return ""
    return _head((p.stdout or "").strip()) if p.returncode == 0 else ""


def binding(fm_now: dict, fm_rev: dict | None, *, head_reader=None) -> tuple[dict | None, str]:
    """({'pr', 'pr_head'} | {}, '') to put on the row, or (None, reason) to refuse."""
    now = _prs(fm_now)
    rev = _prs(fm_rev) if fm_rev is not None else []
    if now == [] and rev == []:
        return {}, ""
    if now is None or rev is None:
        return None, "the task's prs: is not a list of pull request numbers"
    if fm_rev is None or now != rev:
        return None, (f"the task's outside pull requests {now} are not committed as such at the "
                      f"reviewed revision ({rev}) — commit the task after `fw issues sync`, then "
                      f"dispatch the review")
    if len(now) != 1:
        return None, (f"the task links {len(now)} outside pull requests {now}; a verdict row binds "
                      f"one pull request — split the review per pull request")
    n = now[0]
    heads = fm_rev.get("pr_heads")
    heads = heads if isinstance(heads, dict) else {}
    intake = _head(heads.get(str(n), heads.get(n)))
    if not intake:
        return None, (f"no intake head recorded for pull request #{n} (pr_heads: at the reviewed "
                      f"revision) — run `fw issues sync`, commit the task, then dispatch the review")
    cur = _head((head_reader or current_head)(n))
    if not cur:
        return None, f"the current head of pull request #{n} cannot be read — not recorded"
    if cur != intake:
        return None, (f"pull request #{n} head moved since intake ({intake[:12]} -> {cur[:12]}): "
                      f"its paths and rating are stale — run `fw issues sync` and review again")
    return {"pr": n, "pr_head": cur}, ""

