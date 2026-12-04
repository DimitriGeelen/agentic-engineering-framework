# Reviewer evidence — T-3843 AC#1

- dispatch: `judge-t-3843-r5-codex-3aaf99ee30c7`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `343e8edc548a23bafc24f7c2b696842d277ebb33`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `8b7e9cb905450521a08b960abc3806e29843de1ad4bdf0263fc0e49d1ba55585`
- result.md sha256: `e81336c8bdc38a32f4b987ea6c106991ce0c59106459bc03bd087fb5c69ebcca`

## The worker's verdict block

```
## AC1 Close-recommendation card wording and placement
Vote: not-evaluated
Evidence: image: .context/working/judge-evidence/T-3843/03-approvals.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-3843/03-approvals.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-3843/04-approvals-content.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-3843/04-approvals-content.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-3843/05-approvals-continuous-state.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-3843/05-approvals-continuous-state.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-3843/06-arcs.png region 0,0,892,2048
Location: .context/working/judge-evidence/T-3843/06-arcs.png region 0,0,892,2048
Rule: Verify the recommendation and missing-recommendation cards on /arcs/<slug>/close and /arcs/<slug>/review, including wording, placement, task links, and usable form.
Conclusion: All four supplied images are viewable, but none shows the required /close or /review pages, so the criterion cannot be evaluated.
Guidance: Supply captures of /arcs/<slug>/close and /arcs/<slug>/review for in-progress arcs both with and without a recommendation, showing the cards, task links, §ACD prompt, and form.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-3843
reviewer: codex
round: 1
vote: not-evaluated
failed: [1]

## AC1 Close-recommendation card wording and placement
Vote: not-evaluated
Evidence: image: .context/working/judge-evidence/T-3843/03-approvals.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-3843/03-approvals.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-3843/04-approvals-content.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-3843/04-approvals-content.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-3843/05-approvals-continuous-state.png region 0,0,1280,900
Location: .context/working/judge-evidence/T-3843/05-approvals-continuous-state.png region 0,0,1280,900
Evidence: image: .context/working/judge-evidence/T-3843/06-arcs.png region 0,0,892,2048
Location: .context/working/judge-evidence/T-3843/06-arcs.png region 0,0,892,2048
Rule: Verify the recommendation and missing-recommendation cards on /arcs/<slug>/close and /arcs/<slug>/review, including wording, placement, task links, and usable form.
Conclusion: All four supplied images are viewable, but none shows the required /close or /review pages, so the criterion cannot be evaluated.
Guidance: Supply captures of /arcs/<slug>/close and /arcs/<slug>/review for in-progress arcs both with and without a recommendation, showing the cards, task links, §ACD prompt, and form.

## Counter-search
Searched: All four supplied screenshots for the required close/review cards and surrounding form.
Found: The images show approvals, approvals content, continuous-run state, and the arcs listing; no close or review page is shown.

## Change-my-mind
Captures of both required pages for both recommendation states showing the specified wording, placement, links, and form would permit evaluation.
===END===
```
