===VERDICT===
format: verdict/1
task: T-3078
reviewer: reviewer-judge-t-3078-r5-claude-code-1ba6f0d8e088:claude-code
round: 1
vote: not-evaluated
failed: [1]

## AC1 Origin line reads clearly on a real Tier 0 card
Vote: not-evaluated
Evidence: image: .context/reviews/evidence/T-3078/01-approvals-judge-t-3078-r5-claude-code-1ba6f0d8e088.png region 40,473,188,104
Location: .context/reviews/evidence/T-3078/01-approvals-judge-t-3078-r5-claude-code-1ba6f0d8e088.png region 40,473,188,104
Evidence: image: .context/reviews/evidence/T-3078/02-approvals-content-judge-t-3078-r5-claude-code-1ba6f0d8e088.png region 8,30,1130,20
Location: .context/reviews/evidence/T-3078/02-approvals-content-judge-t-3078-r5-claude-code-1ba6f0d8e088.png region 8,30,1130,20
Evidence: image: .context/reviews/evidence/T-3078/03-approvals-continuous-state-judge-t-3078-r5-claude-code-1ba6f0d8e088.png region 0,0,1280,100
Location: .context/reviews/evidence/T-3078/03-approvals-continuous-state-judge-t-3078-r5-claude-code-1ba6f0d8e088.png region 0,0,1280,100
Rule: criterion: "Read the origin line on the card." Expected "You can tell at a glance whether a real agent session asked, and which task it was working"
Conclusion: Both approvals captures report "0 Tier 0" pending and show no Tier 0 card, so there is no origin line on a real card for me to read, and I cannot judge its wording.
Guidance: Cannot evaluate: the supplied screenshots show zero pending Tier 0 cards (the Decisions tile reads "0 Tier 0 · 39 GO/NO-GO"), so the origin line this criterion asks about is not rendered anywhere in the evidence. The criterion itself calls that the expected steady state. Route it to a reviewer once a capture of /approvals shows a real pending Tier 0 card with its origin line. The "origin unknown" badges visible on Inception Decision cards come from a different surface and are not the Tier 0 card origin line.

## Counter-search
Searched: all three screenshots for any Tier 0 card or origin line naming a session or a task
Found: the Decisions tile says 0 Tier 0; the only origin wording is the "origin unknown" badge on inception GO/NO-GO cards (T-2963, T-3276, T-3331), not on a Tier 0 card; /approvals/continuous-state shows only the brake panel

## Change-my-mind
A capture of /approvals with a pending Tier 0 card whose origin line I can read (kind, session, task).
===END===
