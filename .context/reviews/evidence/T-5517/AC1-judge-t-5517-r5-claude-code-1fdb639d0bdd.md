===VERDICT===
format: verdict/1
task: T-5517
reviewer: reviewer-judge-t-5517-r5-claude-code-1fdb639d0bdd:claude-code
round: 1
vote: green
failed: []

## AC1 Arc pages no longer ask you to decide an arc the agent has not advised on
Vote: green
Evidence: image: .context/working/judge-evidence/T-5517/01-arcs-arc-020-close.png region 40,690,1200,150
Location: .context/working/judge-evidence/T-5517/01-arcs-arc-020-close.png region 40,690,1200,150
Evidence: image: .context/working/judge-evidence/T-5517/06-arcs-arc-020.png region 30,3590,1220,190
Location: .context/working/judge-evidence/T-5517/06-arcs-arc-020.png region 30,3590,1220,190
Evidence: image: .context/working/judge-evidence/T-5517/02-approvals.png region 40,440,1200,105
Location: .context/working/judge-evidence/T-5517/02-approvals.png region 40,440,1200,105
Evidence: "0"
Location: command: curl -s -m 60 http://192.168.10.107:3000/approvals | grep -c 'href="/arcs/[^"]*/close"'
Evidence: "0"
Location: command: curl -s -m 60 http://192.168.10.107:3000/approvals | grep -c "onboarding-shape-detection\|readme-first-run"
Evidence: "    return [r for r in _close_ready_arc_rows(threshold) if not r["blocked_reason"]]"
Location: web/blueprints/approvals.py:805
Evidence: image: .context/working/judge-evidence/T-5517/03-arcs-onboarding-shape-detection-close.png region 30,2820,1220,170
Location: .context/working/judge-evidence/T-5517/03-arcs-onboarding-shape-detection-close.png region 30,2820,1220,170
Evidence: image: .context/working/judge-evidence/T-5517/04-arcs-onboarding-shape-detection.png region 30,2820,1220,170
Location: .context/working/judge-evidence/T-5517/04-arcs-onboarding-shape-detection.png region 30,2820,1220,170
Evidence: image: .context/working/judge-evidence/T-5517/05-arcs.png region 655,1600,285,320
Location: .context/working/judge-evidence/T-5517/05-arcs.png region 655,1600,285,320
Evidence: image: .context/visual/T-5517/close-not-ready@1024.png region 37,787,950,170
Location: .context/visual/T-5517/close-not-ready@1024.png region 37,787,950,170
Evidence: image: .context/visual/T-5517/close-not-ready@1440.png region 120,703,1200,150
Location: .context/visual/T-5517/close-not-ready@1440.png region 120,703,1200,150
Evidence: image: .context/visual/T-5517/close-not-ready@1920.png region 235,667,1450,150
Location: .context/visual/T-5517/close-not-ready@1920.png region 235,667,1450,150
Evidence: image: .context/visual/T-5517/detail-not-ready@1024.png region 30,3410,970,160
Location: .context/visual/T-5517/detail-not-ready@1024.png region 30,3410,970,160
Evidence: image: .context/visual/T-5517/detail-not-ready@1440.png region 115,2925,1210,120
Location: .context/visual/T-5517/detail-not-ready@1440.png region 115,2925,1210,120
Evidence: image: .context/visual/T-5517/detail-not-ready@1920.png region 230,2725,1460,110
Location: .context/visual/T-5517/detail-not-ready@1920.png region 230,2725,1460,110
Rule: criterion title as restated 2026-12-04: "/approvals Arc Closure lists only arcs with a CLOSE or KEEP-OPEN recommendation; for an in-progress arc without one (e.g. http://192.168.10.107:3000/arcs/arc-020/close) the close page says "Not ready for your decision" with the form folded under an override, and its detail page has no Close button."
Conclusion: The arc-020 close page shows the heading "Not ready for your decision" with the form collapsed under "Override: close without the agent's recommendation" and no "You can still close" line, the arc-020 detail page shows a "Not ready for your decision." note naming T-3287 where a Close button would be, the same notice and note are visible and unclipped at 1024, 1440 and 1920 px, and /approvals lists no arc for closure at all (no arc close link, neither named arc) while no in-progress arc has a recommendation, so every clause of the restated title holds.

## Counter-search
Searched: all six page captures and all six width captures for a "Close this arc" button, a "You can still close" line, an open close form, clipped or overlapping text in the notice, and an arc card on /approvals; the live /approvals HTML for an Arc Closure heading or any /arcs/<slug>/close link (the 16,000 px capture ends inside Inception Decisions, so the section is below the cut); web/blueprints/approvals.py for the filter; tests/web/test_t5517_arc_close_not_ready.py and tests/unit/test_t5517_arc_close_recommendation.py (12 passed).
Found: none of them. The Arc Closure section renders empty (its template comment is followed directly by BVP Driver Proposals). Two limits: cannot reproduce the page captures (judged as given), and the brief states "State not present: no in-progress arc with a close recommendation (checked 19 arc(s) on /arcs/<slug>/close)", so no page shows an arc WITH a recommendation being listed; the title asks only that arcs without one are not listed, which is what is shown. The header moon icon wraps to a second line at 1024 px in both width captures; it is site chrome, not a control in the task's checklist, and stays visible.

## Change-my-mind
An /approvals page whose Arc Closure section lists an arc whose close task or anchor has no CLOSE or KEEP-OPEN recommendation, or an in-progress arc without one whose detail page shows a "Close this arc" button or whose close page shows the form open.
===END===

Notes for the operator
- The Expected clause still names onboarding-shape-detection and readme-first-run. Both are closed since today (captures 03, 04, 05 show "Arc closed" / the Closed column), so their pages no longer show the not-ready state. I judged by the restated title, on arc-020, plus the task's own width captures taken at 12:16Z while onboarding-shape-detection was still in progress.
- The /approvals clause rests on the live HTML and the filter code, not on the screenshot: the screenshot stops at 16,000 px of 56,279 and no crop of the section was supplied.
- Wording: the arc-020 close page shows two boxes saying nearly the same thing ("No close recommendation yet" and "Not ready for your decision"), and the first contains markdown literals. Readable, a little redundant; not a failure of the criterion.
