#!/usr/bin/env python3
"""T-5517 (G-141): the one decision point for "does this arc have a close recommendation?".

An arc is ready for the operator's close decision only when its close-out task
(`close_task:`, else `anchor_task:`) carries a `## Recommendation` whose verdict is
CLOSE or KEEP-OPEN. A GO / NO-GO / DEFER is about STARTING the arc (T-4320) and does
not count; no section, or no `**Recommendation:** <word>` line (T-3843), does not count.

Inceptions (T-2204, T-5226) and partial-complete reviews (T-2421) already refuse the
handoff until the agent's recommendation exists. Arcs did not, so /approvals, the arc
close page and `fw operator pending` presented unfinished agent work as an operator
decision. Every surface now asks this module:

  web/blueprints/arcs.py:_anchor_recommendation   (close page, /arcs/<slug>, approvals)
  web/blueprints/approvals.py:_load_close_ready_arcs / _load_arcs_owing_close_recommendation
  lib/review.sh emit_review                       (`fw task review` on the close task)
  agents/audit/audit.sh, agents/handover          (the agent's list: `owed`)

CLI:
  arc_close_recommendation.py check-task T-XXX   exit 1 + message when T-XXX is the
                                                 close-recommendation task of an
                                                 in-progress arc that has none
  arc_close_recommendation.py owed [--json]      close-ready arcs the agent owes a
                                                 close recommendation on
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

_FW = Path(__file__).resolve().parents[1]

CLOSE_VERDICTS = ("CLOSE", "KEEP-OPEN")

# Mirrors the grep in audit_inception_recommendation (lib/task-audit.sh).
REC_LINE_RE = re.compile(
    r"^[ \t]*[-*]?[ \t]*\*\*Recommendation:\*\*[ \t]*\*{0,2}[A-Za-z]", re.MULTILINE
)


def _project_root(project_root=None) -> Path:
    if project_root is not None:
        return Path(project_root)
    return Path(os.environ.get("PROJECT_ROOT") or _FW)


def _tid(arc: dict, key: str) -> str:
    val = str(arc.get(key) or "").strip()
    return "" if val in ("null", "~") else val


def task_file(project_root, tid: str) -> Path | None:
    for sub in ("active", "completed"):
        cands = sorted((Path(project_root) / ".tasks" / sub).glob(f"{tid}-*.md"))
        if cands:
            return cands[0]
    return None


def _extract(body: str) -> dict:
    if str(_FW) not in sys.path:
        sys.path.insert(0, str(_FW))
    from web.shared import extract_recommendation
    return extract_recommendation(body)


def close_recommendation(arc: dict[str, Any], project_root=None) -> dict[str, Any]:
    """The decision point. Keys (always present):

    present (bool) — a CLOSE / KEEP-OPEN recommendation exists;
    verdict, rec (the extract_recommendation dict, {} when none);
    anchor_id / source — the task it was read from ('close_task' | 'anchor_task');
    expected_task — where the agent writes one (close_task, else anchor_task);
    ignored_task / ignored_verdict — the first task skipped for a non-close verdict.
    """
    root = _project_root(project_root)
    close_task = _tid(arc, "close_task")
    anchor = _tid(arc, "anchor_task")
    out: dict[str, Any] = {
        "present": False, "verdict": "?", "rec": {}, "anchor_id": "", "source": "",
        "expected_task": close_task or anchor, "ignored_task": "", "ignored_verdict": "",
    }
    for source, tid in (("close_task", close_task), ("anchor_task", anchor)):
        if not tid:
            continue
        path = task_file(root, tid)
        if path is None:
            continue
        try:
            body = path.read_text(encoding="utf-8")
        except OSError:
            continue
        r = _extract(body)
        if not (r.get("raw") and REC_LINE_RE.search(r["raw"])):
            continue
        if r.get("verdict") not in CLOSE_VERDICTS:
            if not out["ignored_task"]:
                out["ignored_task"] = tid
                out["ignored_verdict"] = r.get("verdict") or "?"
            continue
        out.update(present=True, verdict=r.get("verdict", "?"), rec=r,
                   anchor_id=tid, source=source)
        break
    return out


def missing_reason(arc: dict, rec: dict) -> str:
    """Plain sentence: what the agent still has to write, and where. '' when present."""
    if rec.get("present"):
        return ""
    target = rec.get("expected_task") or ""
    if rec.get("ignored_task"):
        return (f"{rec['ignored_task']} holds only Recommendation: {rec.get('ignored_verdict') or '?'}, "
                f"a decision about starting the arc, not a close verdict (CLOSE or KEEP-OPEN). "
                f"The agent sets close_task: on the arc and writes one there, with demo evidence.")
    if target:
        return (f"{target} has no close recommendation (CLOSE or KEEP-OPEN) in its "
                f"## Recommendation section. The agent writes one there, with demo evidence.")
    return ("the arc names no close_task or anchor_task, so there is nowhere for the close "
            "recommendation to live. The agent sets close_task: on the arc and writes one there.")


def _load_arcs(root: Path) -> list[dict]:
    import yaml
    arcs = []
    for f in sorted((root / ".context" / "arcs").glob("*.yaml")):
        try:
            arc = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            continue
        if isinstance(arc, dict):
            arc.setdefault("slug", f.stem)
            arcs.append(arc)
    return arcs


def close_tasks_owing(project_root=None) -> dict[str, list[dict]]:
    """{task_id: [{slug, reason, task}]} for every in-progress arc whose close
    recommendation belongs on task_id and is missing. One pass over the arcs.

    The anchor counts only when the arc names no close_task, and an anchor that is an
    inception is skipped: its own handoff is the start decision (T-2204), not a close.
    """
    root = _project_root(project_root)
    out: dict[str, list[dict]] = {}
    for arc in _load_arcs(root):
        if str(arc.get("status") or "").strip() != "in-progress":
            continue
        close_task, anchor = _tid(arc, "close_task"), _tid(arc, "anchor_task")
        target = close_task or anchor
        if not target:
            continue
        if not close_task:
            p = task_file(root, target)
            try:
                if p is not None and re.search(r"^workflow_type:\s*inception\s*$",
                                               p.read_text(encoding="utf-8"), re.M):
                    continue
            except OSError:
                pass
        rec = close_recommendation(arc, root)
        if not rec["present"]:
            out.setdefault(target, []).append(
                {"slug": str(arc.get("slug")), "reason": missing_reason(arc, rec), "task": target})
    return out


def arcs_owing_for_task(task_id: str, project_root=None) -> list[dict]:
    """In-progress arcs whose close recommendation belongs on `task_id` and is missing."""
    return close_tasks_owing(project_root).get(task_id, [])


def owed(project_root=None) -> list[dict]:
    """Close-ready arcs (same predicate as /approvals) with no close recommendation."""
    if str(_FW) not in sys.path:
        sys.path.insert(0, str(_FW))
    from web.blueprints.approvals import _load_arcs_owing_close_recommendation
    return _load_arcs_owing_close_recommendation()


def owed_line(row: dict) -> str:
    return (f"arc {row['slug']} is close-ready but has no close recommendation "
            f"(agent owes it on {row.get('anchor') or 'a close_task it must name'})")


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    cmd = argv[0]
    if cmd == "check-task" and len(argv) == 2:
        rows = arcs_owing_for_task(argv[1])
        if not rows:
            return 0
        for r in rows:
            print(f"BLOCKED: {argv[1]} is the close-out task of arc '{r['slug']}', which has no "
                  f"close recommendation, so there is nothing for the operator to decide yet.",
                  file=sys.stderr)
            print(f"  {r['reason']}", file=sys.stderr)
        print("  Write it in the close-out task's ## Recommendation section:", file=sys.stderr)
        print("    **Recommendation:** CLOSE | KEEP-OPEN", file=sys.stderr)
        print("    **Rationale:** why: what shipped, what remains", file=sys.stderr)
        print("    **Evidence:** the demo (docs/reports/... or URL) and the checks behind it",
              file=sys.stderr)
        return 1
    if cmd == "owed":
        rows = owed()
        if "--json" in argv[1:]:
            print(json.dumps([{"slug": r["slug"], "task": r.get("anchor", ""),
                               "reason": r.get("blocked_reason", "")} for r in rows]))
        else:
            for r in rows:
                print(owed_line(r))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
