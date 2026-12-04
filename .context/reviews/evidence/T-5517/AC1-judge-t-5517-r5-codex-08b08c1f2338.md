# Reviewer evidence — T-5517 AC#1

- dispatch: `judge-t-5517-r5-codex-08b08c1f2338`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `d94566d33490e6c46b779c031e46588cd33dc02c`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `c6d1f91879ec9e934ee5c542b788898d20b573df7acb27a7ecca41c62c8d99e3`
- result.md sha256: `222eaaa359de9f6df0bebc082c77d0d23fd23eb8a5ebdd50de26a850721ded0f`

## The worker's verdict block

```
## AC1 Arc pages no longer ask you to decide an arc the agent has not advised on
Vote: amber
Evidence: image: .context/working/judge-evidence/T-5517/01-approvals.png region 0,0,1280,16000
Location: .context/working/judge-evidence/T-5517/01-approvals.png region 0,0,1280,16000
Evidence: image: .context/working/judge-evidence/T-5517/02-arcs-onboarding-shape-detection-close.png region 0,0,1280,3136
Location: .context/working/judge-evidence/T-5517/02-arcs-onboarding-shape-detection-close.png region 0,0,1280,3136
Evidence: image: .context/working/judge-evidence/T-5517/03-arcs-onboarding-shape-detection.png region 0,0,1280,3136
Location: .context/working/judge-evidence/T-5517/03-arcs-onboarding-shape-detection.png region 0,0,1280,3136
Evidence: image: .context/working/judge-evidence/T-5517/04-arcs.png region 0,0,1280,2856
Location: .context/working/judge-evidence/T-5517/04-arcs.png region 0,0,1280,2856
Evidence: image: .context/visual/T-5517/close-not-ready@1024.png region 37,656,950,300
Location: .context/visual/T-5517/close-not-ready@1024.png region 37,656,950,300
Evidence: image: .context/visual/T-5517/close-not-ready@1440.png region 120,571,1200,280
Location: .context/visual/T-5517/close-not-ready@1440.png region 120,571,1200,280
Evidence: image: .context/visual/T-5517/close-not-ready@1920.png region 235,535,1450,280
Location: .context/visual/T-5517/close-not-ready@1920.png region 235,535,1450,280
Evidence: image: .context/visual/T-5517/detail-not-ready@1024.png region 37,3130,950,470
Location: .context/visual/T-5517/detail-not-ready@1024.png region 37,3130,950,470
Evidence: image: .context/visual/T-5517/detail-not-ready@1440.png region 120,2720,1200,360
Location: .context/visual/T-5517/detail-not-ready@1440.png region 120,2720,1200,360
Evidence: image: .context/visual/T-5517/detail-not-ready@1920.png region 235,2520,1450,350
Location: .context/visual/T-5517/detail-not-ready@1920.png region 235,2520,1450,350
Rule: Expected clauses (1)–(3), plain wording, visual verification at every supplied width, and the instruction to return amber with a proposed restatement when the literal criterion is outdated.
Conclusion: The six not-ready screenshots satisfy the visible close/detail requirements at all three widths, but the current captures show onboarding-shape-detection already closed with an agent recommendation, making the named live-state premise outdated, while the approvals capture does not show the Arc Closure section.
Guidance: The close screenshots show “Not ready for your decision,” no “You can still close” sentence, and a collapsed override disclosure; the detail screenshots name T-2718, explain the missing recommendation, and show no “Close this arc” button, with these elements readable and unclipped at every supplied width.
  The current close-route capture instead displays the closed arc detail, corroborated by the detail capture and Closed kanban column; update the criterion to use a reproducible missing-recommendation state.
  PROPOSED RESTATEMENT: For in-progress arcs without a close recommendation, verify that the approvals Arc Closure section excludes them; their close pages say “Not ready for your decision,” omit “You can still close,” and fold the close form under “Override: close without the agent's recommendation”; their detail completion checks show no “Close this arc” button and plainly explain the missing agent recommendation while naming the anchor task.
  The supplied not-ready close/detail images meet those portions of the restatement; supply an Arc Closure section screenshot showing exclusion of both relevant arcs to evaluate the approvals portion.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-5517
reviewer: codex
round: 1
vote: amber
failed: [1]

## AC1 Arc pages no longer ask you to decide an arc the agent has not advised on
Vote: amber
Evidence: image: .context/working/judge-evidence/T-5517/01-approvals.png region 0,0,1280,16000
Location: .context/working/judge-evidence/T-5517/01-approvals.png region 0,0,1280,16000
Evidence: image: .context/working/judge-evidence/T-5517/02-arcs-onboarding-shape-detection-close.png region 0,0,1280,3136
Location: .context/working/judge-evidence/T-5517/02-arcs-onboarding-shape-detection-close.png region 0,0,1280,3136
Evidence: image: .context/working/judge-evidence/T-5517/03-arcs-onboarding-shape-detection.png region 0,0,1280,3136
Location: .context/working/judge-evidence/T-5517/03-arcs-onboarding-shape-detection.png region 0,0,1280,3136
Evidence: image: .context/working/judge-evidence/T-5517/04-arcs.png region 0,0,1280,2856
Location: .context/working/judge-evidence/T-5517/04-arcs.png region 0,0,1280,2856
Evidence: image: .context/visual/T-5517/close-not-ready@1024.png region 37,656,950,300
Location: .context/visual/T-5517/close-not-ready@1024.png region 37,656,950,300
Evidence: image: .context/visual/T-5517/close-not-ready@1440.png region 120,571,1200,280
Location: .context/visual/T-5517/close-not-ready@1440.png region 120,571,1200,280
Evidence: image: .context/visual/T-5517/close-not-ready@1920.png region 235,535,1450,280
Location: .context/visual/T-5517/close-not-ready@1920.png region 235,535,1450,280
Evidence: image: .context/visual/T-5517/detail-not-ready@1024.png region 37,3130,950,470
Location: .context/visual/T-5517/detail-not-ready@1024.png region 37,3130,950,470
Evidence: image: .context/visual/T-5517/detail-not-ready@1440.png region 120,2720,1200,360
Location: .context/visual/T-5517/detail-not-ready@1440.png region 120,2720,1200,360
Evidence: image: .context/visual/T-5517/detail-not-ready@1920.png region 235,2520,1450,350
Location: .context/visual/T-5517/detail-not-ready@1920.png region 235,2520,1450,350
Rule: Expected clauses (1)–(3), plain wording, visual verification at every supplied width, and the instruction to return amber with a proposed restatement when the literal criterion is outdated.
Conclusion: The six not-ready screenshots satisfy the visible close/detail requirements at all three widths, but the current captures show onboarding-shape-detection already closed with an agent recommendation, making the named live-state premise outdated, while the approvals capture does not show the Arc Closure section.
Guidance: The close screenshots show “Not ready for your decision,” no “You can still close” sentence, and a collapsed override disclosure; the detail screenshots name T-2718, explain the missing recommendation, and show no “Close this arc” button, with these elements readable and unclipped at every supplied width.
  The current close-route capture instead displays the closed arc detail, corroborated by the detail capture and Closed kanban column; update the criterion to use a reproducible missing-recommendation state.
  PROPOSED RESTATEMENT: For in-progress arcs without a close recommendation, verify that the approvals Arc Closure section excludes them; their close pages say “Not ready for your decision,” omit “You can still close,” and fold the close form under “Override: close without the agent's recommendation”; their detail completion checks show no “Close this arc” button and plainly explain the missing agent recommendation while naming the anchor task.
  The supplied not-ready close/detail images meet those portions of the restatement; supply an Arc Closure section screenshot showing exclusion of both relevant arcs to evaluate the approvals portion.

## Counter-search
Searched: All ten supplied screenshots, including each close and detail state at 1024, 1440, and 1920 pixels, for exposed close controls, contradictory wording, clipping, and evidence of the named arcs in approvals.
Found: No prohibited close button or sentence appears in the not-ready states; the override disclosures are visibly collapsed and unobstructed, but the approvals image ends within Inception Decisions and the current arc captures show a completed closure.

## Change-my-mind
An accepted restatement addressing the already-closed live example, together with a readable Arc Closure section capture demonstrating exclusion of the missing-recommendation arcs, would permit green when combined with the supplied passing not-ready close/detail images.
===END===
```
