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

T-5545: a CLOSE recommendation counts only when the demo it suggests (the first
docs/reports path, else URL, in its Evidence; the close page pre-fills it) passes the
close gate's own validation (`fw arc demo-check <arc> --demo <demo>`, lib/arc.sh). A
refused demo leaves the arc on the agent's list with the gate's message; a URL that
cannot be judged without the network does not hold the arc back.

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


# T-5545: same pattern and preference as web/blueprints/arcs.py:_suggest_demo (the
# close page pre-fill). tests/unit/test_t5545_arc_close_demo_check.py pins the parity.
_DEMO_HINT_RE = re.compile(
    r"(docs/reports/[^\s)\]\"'<>`]+|https?://[^\s)\]\"'<>`]+)"
)


def suggest_demo(evidence: "str | None") -> str:
    """First docs/reports/* repo path in the evidence, else the first URL, '' when none."""
    hits = [m.group(1).rstrip(".,;:!?)") for m in _DEMO_HINT_RE.finditer(evidence or "")]
    for h in hits:
        if not h.startswith(("http://", "https://")):
            return h
    return hits[0] if hits else ""


_DEMO_CACHE: dict = {}


def _mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return -1.0


def demo_check(arc: dict, demo: str, project_root=None) -> dict:
    """{'state': valid|invalid|indeterminate, 'detail': str} for one suggested demo.

    Shells out to `fw arc demo-check <arc> --demo <demo>` so the close gate's rules
    (lib/arc.sh _arc_validate_demo_path) are the only copy. Cached on the inputs'
    mtimes: /approvals asks about the same arc more than once per render.
    """
    import subprocess

    root = _project_root(project_root)
    slug = str(arc.get("slug") or arc.get("id") or "").strip()
    if not slug or not demo:
        return {"state": "indeterminate", "detail": "no arc or no demo to check"}
    local = root / demo if not demo.startswith(("http://", "https://", "/")) else Path(demo)
    key = (str(root), slug, demo, _mtime(local),
           _mtime(root / ".context" / "arcs" / f"{slug}.yaml"))
    if key in _DEMO_CACHE:
        return _DEMO_CACHE[key]
    env = dict(os.environ, PROJECT_ROOT=str(root))
    try:
        p = subprocess.run([str(_FW / "bin" / "fw"), "arc", "demo-check", slug, "--demo", demo],
                           capture_output=True, text=True, timeout=30, cwd=str(root), env=env)
    except (OSError, subprocess.SubprocessError):
        return {"state": "indeterminate", "detail": "demo-check could not be run"}
    lines = [ln.strip() for ln in ((p.stdout or "") + (p.stderr or "")).splitlines() if ln.strip()]
    if p.returncode == 0:
        out = {"state": "valid", "detail": lines[0] if lines else ""}
    elif p.returncode == 1:
        errs = [ln for ln in lines if ln.startswith(("Error:", "absent:"))]
        out = {"state": "invalid", "detail": (errs or lines or ["refused"])[0]}
    else:
        out = {"state": "indeterminate", "detail": lines[0] if lines else f"exit {p.returncode}"}
    _DEMO_CACHE[key] = out
    return out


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
    ignored_task / ignored_verdict — the first task skipped for a non-close verdict;
    suggested_demo / demo_state / demo_detail — T-5545: the demo a CLOSE verdict
    suggests and the close gate's verdict on it ('' when not checked);
    demo_refused — the suggested demo when the gate would refuse it ('' otherwise).
    A refused demo makes present False: the arc is not ready for the operator.
    """
    root = _project_root(project_root)
    close_task = _tid(arc, "close_task")
    anchor = _tid(arc, "anchor_task")
    out: dict[str, Any] = {
        "present": False, "verdict": "?", "rec": {}, "anchor_id": "", "source": "",
        "expected_task": close_task or anchor, "ignored_task": "", "ignored_verdict": "",
        "suggested_demo": "", "demo_state": "", "demo_detail": "", "demo_refused": "",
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
    # T-5545: only a CLOSE asks the operator to close the arc, so only its demo is
    # judged. KEEP-OPEN closes nothing.
    if out["present"] and out["verdict"] == "CLOSE":
        demo = suggest_demo(out["rec"].get("evidence", ""))
        if demo:
            chk = demo_check(arc, demo, root)
            out.update(suggested_demo=demo, demo_state=chk["state"], demo_detail=chk["detail"])
            if chk["state"] == "invalid":
                out.update(present=False, demo_refused=demo)
    return out


def missing_reason(arc: dict, rec: dict) -> str:
    """Plain sentence: what the agent still has to write, and where. '' when present."""
    if rec.get("present"):
        return ""
    if rec.get("demo_refused"):
        slug = arc.get("slug") or arc.get("id") or "?"
        return (f"{rec.get('anchor_id') or '?'}'s CLOSE recommendation suggests demo "
                f"{rec['demo_refused']}, which the close gate would refuse: "
                f"{rec.get('demo_detail') or 'refused'} The agent owes a valid demo (one the "
                f"close gate accepts, traceable to arc '{slug}' or a task on it) in the "
                f"recommendation's Evidence before the operator is asked to close.")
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
                  f"close recommendation the operator can act on, so there is nothing for the "
                  f"operator to decide yet.", file=sys.stderr)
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
