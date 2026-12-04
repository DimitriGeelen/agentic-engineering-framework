===VERDICT===
format: verdict/1
task: T-3843
reviewer: reviewer-judge-t-3843-r5-claude-code-1bcd38ba2729:claude-code
round: 1
vote: green
failed: []

## AC1 Close-recommendation card reads right on the arc close page
Vote: green
Evidence: image: .context/reviews/evidence/T-3843/03-arcs-readme-first-run-close-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,550,1200,510
Location: .context/reviews/evidence/T-3843/03-arcs-readme-first-run-close-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,550,1200,510
Evidence: image: .context/reviews/evidence/T-3843/03-arcs-readme-first-run-close-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,1075,1200,165
Location: .context/reviews/evidence/T-3843/03-arcs-readme-first-run-close-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,1075,1200,165
Evidence: image: .context/reviews/evidence/T-3843/04-arcs-arc-020-close-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,535,1200,140
Location: .context/reviews/evidence/T-3843/04-arcs-arc-020-close-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,535,1200,140
Evidence: image: .context/reviews/evidence/T-3843/04-arcs-arc-020-close-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,690,1200,145
Location: .context/reviews/evidence/T-3843/04-arcs-arc-020-close-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,690,1200,145
Evidence: "{% if _target %}task <a href=\"/tasks/{{ _target }}\">{{ _target }}</a>{% else %}the arc's close-out task (the agent sets <code>close_task: T-XXX</code> in the arc file){% endif %}:"
Location: web/templates/arc_close.html:131
Evidence: image: .context/reviews/evidence/T-3843/05-arcs-readme-first-run-review-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,550,1200,510
Location: .context/reviews/evidence/T-3843/05-arcs-readme-first-run-review-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,550,1200,510
Evidence: image: .context/reviews/evidence/T-3843/06-arcs-arc-020-review-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,535,1200,85
Location: .context/reviews/evidence/T-3843/06-arcs-arc-020-review-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 40,535,1200,85
Evidence: image: .context/reviews/evidence/T-3843/01-arcs-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 0,0,1280,2856
Location: .context/reviews/evidence/T-3843/01-arcs-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 0,0,1280,2856
Evidence: image: .context/reviews/evidence/T-3843/02-approvals-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 0,0,1280,16000
Location: .context/reviews/evidence/T-3843/02-approvals-judge-t-3843-r5-claude-code-1bcd38ba2729.png region 0,0,1280,16000
Rule: criterion title (restated): "with a recommendation, the Agent Recommendation card shows the verdict and a working link to its task above the §ACD prompt; without one, a bordered \"No close recommendation yet\" card names the task to write in, with \"Not ready for your decision\" and a collapsed override below it."
Conclusion: On readme-first-run close the Agent Recommendation card shows the KEEP-OPEN badge and "from close-out task T-5519" as a link, above the §ACD three-question box; on arc-020 close a red-bordered "No close recommendation yet" card says where to write (the arc's close-out task, set by close_task:, because arc-020 has none and its anchor T-3287 holds only a GO start recommendation; the template at line 131 names the task by ID when one is set) and gives the format, followed by "Not ready for your decision" and a collapsed "Override: close without the agent's recommendation", so the criterion is met.

## Counter-search
Searched: both close and review captures for a missing or broken task link, wrong placement relative to the ACD prompt, or a missing border; arc_close.html for the branch used when no close-out task is known; the arcs and approvals captures for layout regressions
Found: arc-020 has no close_task, so its card names the close-out task by role, not by ID (the template names the ID when close_task is set); the arc-020 review page uses a lighter dashed border than the close page, but the restated criterion is about the close page; no regressions on /arcs or the first 16,000 px of /approvals

## Change-my-mind
A capture of an arc that has close_task set but no recommendation, in which the "No close recommendation yet" card still does not show that task's ID with a link.
===END===

Notes: cannot reproduce (judged the supplied images only, as the brief instructs). T-3287 appears in the arc-020 card only as the task whose GO recommendation is ignored; the card correctly does not tell you to write there.
