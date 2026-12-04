# Reviewer evidence — T-3843 AC#1

- dispatch: `judge-t-3843-r5-codex-f2f1c0e37896`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `e593c76abb51a3729f86efd00b10e38a219903a8`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `571b008a1cbbc26200b413302ada1cca72ca1dbb83d64472d188846c31a2003d`
- result.md sha256: `6d296a6f8b66679599d7887a2c60c3e0cbbb52f80861e35a8c52177dd75e188d`

## The worker's verdict block

```
## AC1 Close-recommendation card reads right
Vote: green
Evidence: image: .context/working/judge-evidence/T-3843/03-arcs-readme-first-run-close.png region 40,546,1190,682
Location: .context/working/judge-evidence/T-3843/03-arcs-readme-first-run-close.png region 40,546,1190,682
Evidence: image: .context/working/judge-evidence/T-3843/04-arcs-arc-020-close.png region 40,535,1200,300
Location: .context/working/judge-evidence/T-3843/04-arcs-arc-020-close.png region 40,535,1200,300
Evidence: image: .context/working/judge-evidence/T-3843/05-arcs-readme-first-run-review.png region 40,550,1200,580
Location: .context/working/judge-evidence/T-3843/05-arcs-readme-first-run-review.png region 40,550,1200,580
Evidence: image: .context/working/judge-evidence/T-3843/06-arcs-arc-020-review.png region 40,535,1200,200
Location: .context/working/judge-evidence/T-3843/06-arcs-arc-020-review.png region 40,535,1200,200
Evidence: image: .context/working/judge-evidence/T-3843/01-arcs.png region 28,650,860,1240
Location: .context/working/judge-evidence/T-3843/01-arcs.png region 28,650,860,1240
Evidence: image: .context/working/judge-evidence/T-3843/02-approvals.png region 0,0,1280,16000
Location: .context/working/judge-evidence/T-3843/02-approvals.png region 0,0,1280,16000
Evidence: "<span class=\"anchor-rec-sub\">from {% if recommendation.source == \"close_task\" %}close-out{% else %}anchor{% endif %} task <a href=\"/tasks/{{ recommendation.anchor_id }}\">{{ recommendation.anchor_id }}</a></span>"
Location: web/templates/arc_close.html:89
Evidence: "@bp.route(\"/tasks/<task_id>\")"
Location: web/blueprints/tasks.py:922
Rule: The accepted restated title requires a verdict and task link above §ACD when a recommendation exists, and a bordered missing-recommendation card identifying where to write it, followed by the readiness notice and collapsed override otherwise.
Conclusion: The screenshots show KEEP-OPEN and the T-5519 task link above §ACD, while the missing case identifies the close-out task and required format inside a bordered card above “Not ready for your decision” and a collapsed override; source inspection confirms the task-link route.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-3843
reviewer: codex
round: 1
vote: green
failed: []

## AC1 Close-recommendation card reads right
Vote: green
Evidence: image: .context/working/judge-evidence/T-3843/03-arcs-readme-first-run-close.png region 40,546,1190,682
Location: .context/working/judge-evidence/T-3843/03-arcs-readme-first-run-close.png region 40,546,1190,682
Evidence: image: .context/working/judge-evidence/T-3843/04-arcs-arc-020-close.png region 40,535,1200,300
Location: .context/working/judge-evidence/T-3843/04-arcs-arc-020-close.png region 40,535,1200,300
Evidence: image: .context/working/judge-evidence/T-3843/05-arcs-readme-first-run-review.png region 40,550,1200,580
Location: .context/working/judge-evidence/T-3843/05-arcs-readme-first-run-review.png region 40,550,1200,580
Evidence: image: .context/working/judge-evidence/T-3843/06-arcs-arc-020-review.png region 40,535,1200,200
Location: .context/working/judge-evidence/T-3843/06-arcs-arc-020-review.png region 40,535,1200,200
Evidence: image: .context/working/judge-evidence/T-3843/01-arcs.png region 28,650,860,1240
Location: .context/working/judge-evidence/T-3843/01-arcs.png region 28,650,860,1240
Evidence: image: .context/working/judge-evidence/T-3843/02-approvals.png region 0,0,1280,16000
Location: .context/working/judge-evidence/T-3843/02-approvals.png region 0,0,1280,16000
Evidence: "<span class=\"anchor-rec-sub\">from {% if recommendation.source == \"close_task\" %}close-out{% else %}anchor{% endif %} task <a href=\"/tasks/{{ recommendation.anchor_id }}\">{{ recommendation.anchor_id }}</a></span>"
Location: web/templates/arc_close.html:89
Evidence: "@bp.route(\"/tasks/<task_id>\")"
Location: web/blueprints/tasks.py:922
Rule: The accepted restated title requires a verdict and task link above §ACD when a recommendation exists, and a bordered missing-recommendation card identifying where to write it, followed by the readiness notice and collapsed override otherwise.
Conclusion: The screenshots show KEEP-OPEN and the T-5519 task link above §ACD, while the missing case identifies the close-out task and required format inside a bordered card above “Not ready for your decision” and a collapsed override; source inspection confirms the task-link route.

## Counter-search
Searched: All six supplied screenshots, both review-page variants, the recommendation link template, and its task route.
Found: No contrary visual evidence; the missing case distinguishes the anchor’s GO recommendation from a close recommendation and directs the agent to designate a close-out task using close_task; link navigation was not exercised, and the approvals capture covers only its supplied first 16,000 pixels.

## Change-my-mind
A captured navigation showing the T-5519 link failing, or a close-page capture showing the missing-recommendation card without the readiness notice or with the override expanded by default.
===END===
```
