#!/usr/bin/env python3
"""T-5570: render /approvals states the live queue may not have, for every palette and mode.

The live page rarely shows every verdict pill (NO-GO, NO-REC), arc-closure pills,
[HIGH]/[MED]/[LOW] severity tags, the full filter row and the stale-age label at
once, and its palette is a server-wide setting. This renders the real
_approvals_content.html with fixture data, wraps it with the real stylesheets
(pico.min.css, foundations.css, approvals.html's <style> block) and writes one
static page per palette and mode for `fw ux shots`:

    python3 tests/fixtures/t5570_approvals_states.py OUT_DIR
    -> OUT_DIR/<palette>-<mode>.html, each with <main id="fixture"> to crop on
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("PROJECT_ROOT", str(ROOT))
sys.path.insert(0, str(ROOT))

PALETTES = ["slate", "linen", "stone", "paper", "bone", "console"]
MODES = ["light", "dark"]


def _inception(tid, verdict):
    return {"task_id": tid, "name": f"Fixture inception {verdict}", "status": "captured",
            "problem_excerpt": "Fixture problem", "problem_full": "Fixture problem",
            "assumption_counts": {"total": 0, "validated": 0, "source": "ledger"},
            "artifacts": [], "rationale_hint": "", "verdict": verdict,
            "recommendation": f"**Recommendation:** {verdict}\n\n**Rationale:** fixture",
            "rec_decision": verdict if verdict in ("GO", "DEFER", "NO-GO") else "",
            "go_nogo_criteria": "", "origin": {"kind": "agent", "inferred": False},
            "reviewer": {"overall": "PASS"}}


def _ac_task(tid, verdict, state, stale, reviewer_bad):
    return {"task_id": tid, "name": f"Fixture task ({state or verdict})", "verdict": verdict,
            "state": state or verdict, "is_stale": stale, "age_days": 12 if stale else 2,
            "sort_priority": 0 if verdict != "GO" else 2, "human_acs": [], "unchecked_count": 0,
            "origin": {"kind": "peer", "inferred": False} if stale else None,
            "reviewer": {"overall": "FAIL" if reviewer_bad else "PASS",
                         "findings": 2 if reviewer_bad else 0, "needs_human": False}}


def context() -> dict:
    pending_go = [_inception("T-9101", v) for v in ("GO", "NO-GO", "DEFER", "?")]
    pending_acs = [_ac_task("T-9201", "GO", None, False, False),
                   _ac_task("T-9202", "NO-GO", None, True, True),
                   _ac_task("T-9203", "DEFER", None, True, False),
                   _ac_task("T-9204", "?", "NO-REC", False, False),
                   _ac_task("T-9205", "?", None, False, False)]
    arc = {"completed": 9, "total": 10, "completion_ratio": 0.9, "anchor": "T-9401",
           "headline_mechanic": "fixture", "readiness": {}}
    arcs = [dict(arc, slug=f"fixture-{v.lower()}", verdict=v, name=f"Arc {v}", blocked_reason="")
            for v in ("CLOSE", "KEEP-OPEN", "NO-GO", "DEFER")]
    arcs.append(dict(arc, slug="fixture-blocked", verdict="", name="Arc blocked",
                     blocked_reason="anchor advisory missing"))
    paused = [{"severity": s, "dispatch_id": f"D-{i}", "task_id": "T-9301",
               "question_short": f"Fixture question ({s or 'none'})"}
              for i, s in enumerate(("high", "medium", "low", None))]
    return dict(pending_tier0=[], pending_go=pending_go, decided_unclosed=[],
                decided_unclosed_count=0, stale_keystones=[], waiting_acs=[],
                paused_dispatches=paused, paused_count=len(paused),
                arcs_close_ready=arcs, arc_close_count=len(arcs),
                bvp_proposals=[], bvp_proposal_count=0, pending_acs=pending_acs,
                resolved_tier0=[], tier0_count=0, ac_count=len(pending_acs),
                ac_task_count=len(pending_acs), go_count=len(pending_go), ready_count=0,
                deferred_count=0, total_count=len(pending_go))


def render_body() -> str:
    from flask import Flask, render_template
    app = Flask(__name__, template_folder=str(ROOT / "web" / "templates"))
    app.config["SECRET_KEY"] = "fixture"

    @app.context_processor
    def _csrf():
        return {"csrf_token": lambda: "fixture"}

    with app.test_request_context("/approvals"):
        return render_template("_approvals_content.html", **context())


def page(body: str, palette: str, mode: str) -> str:
    tpl = (ROOT / "web" / "templates" / "approvals.html").read_text(encoding="utf-8")
    style = tpl[tpl.index("<style>"): tpl.index("</style>") + len("</style>")]
    static = (ROOT / "web" / "static").as_uri()
    return (f'<!doctype html>\n<html lang="en" data-theme="{mode}" data-wt-palette="{palette}">\n'
            f'<head><meta charset="utf-8"><title>T-5570 {palette}/{mode}</title>\n'
            f'<link rel="stylesheet" href="{static}/pico.min.css">\n'
            f'<link rel="stylesheet" href="{static}/css/foundations.css">\n{style}</head>\n'
            f'<body><main class="container" id="fixture">\n'
            f'<p><strong>T-5570 fixture — {palette} / {mode}</strong></p>\n{body}\n</main></body></html>\n')


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    body = render_body()
    for p in PALETTES:
        for m in MODES:
            (out / f"{p}-{m}.html").write_text(page(body, p, m), encoding="utf-8")
    print(f"wrote {len(PALETTES) * len(MODES)} pages to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".context" / "visual" / "T-5570" / "fixture")
