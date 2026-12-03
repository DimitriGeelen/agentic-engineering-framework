===VERDICT===
format: verdict/1
task: T-4394
reviewer: reviewer-judge-t-4394-r3-9eebcac8a813:reviewer
round: 1
vote: amber
failed: [1]

## AC1 /approvals looks and groups exactly as before
Vote: amber
Evidence: image: .context/reviews/evidence/T-4394/01-approvals-judge-t-4394-r3-9eebcac8a813.png region 40,440,1200,160
Location: .context/reviews/evidence/T-4394/01-approvals-judge-t-4394-r3-9eebcac8a813.png region 40,440,1200,160
Evidence: "warm /approvals 7.5-8.4 s before and 8.4 s after two real commits (47f59178e/0c76fd224 and another worker's 6a1137ac9). The cold-readiness jump is gone."
Location: .tasks/active/T-4394-approvals-readiness-cache-is-discarded-o.md:410
Rule: criterion: "layout and grouping unchanged; a reload after an unrelated commit no longer pays the cold readiness cost"
Conclusion: The capture shows the top of /approvals rendering normally (header, brake card, 43/83/2/95/41/263 summary tiles, DECISIONS section, no console errors) and the code change touched only the cache key in web/shared.py, but the viewport-only screenshot of a 58,769 px page with no before baseline cannot show that every task sits in the same section with the same reason, and the reload-speed clause rests only on the producer's own measurement, not on anything in the image.
Guidance: Supply evidence for the parts the screenshot cannot show: (a) a before/after diff of the /approvals section membership (task id -> section -> reason) taken at the parent of 47f59178e and at ad4e430a3, e.g. extracted from the rendered HTML, or fw ux shots crops of the Waiting / Verifications sections; (b) a timed reload right after an unrelated commit (log or timing output) showing no cold recompute. Also the criterion names a "Ready" section that the current page does not label as such (sections shown: Decisions, Waiting, Arc closure, BVP proposals, Verifications).
  PROPOSED RESTATEMENT: /approvals looks and groups exactly as before: the Decisions / Waiting / Arc closure / BVP proposals / Verifications sections hold the same tasks with the same reasons, and a reload after an unrelated commit no longer pays the cold readiness cost
  The current evidence meets the restatement only for the top-of-page layout; grouping and timing still need the evidence above.

## Counter-search
Searched: the commits 47f59178e and 0c76fd224 for any template or grouping change; the task's measurements section; capture-notes.json for errors
Found: only web/shared.py cache-key code and tests changed (no template change), producer measured 0 recomputes after a ref move, browser recorded 0 console errors; nothing that compares section membership before vs after

## Change-my-mind
A before/after listing of every /approvals task's section and reason that matches exactly, plus a reload timing after an unrelated commit without the ~14 s cold recompute.
===END===
Notes: cannot reproduce the before state or the reload timing from images; judged the supplied screenshot only.
