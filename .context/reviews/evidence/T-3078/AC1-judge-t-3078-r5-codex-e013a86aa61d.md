# Reviewer evidence — T-3078 AC#1

- dispatch: `judge-t-3078-r5-codex-e013a86aa61d`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `8a26daaa397c9a61bb1c399e0374c8b12f44ba69`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `d38e9556bd8c994d079a47bf1f10970a3dc095d03f51054e6ef85ea37fef2edf`
- result.md sha256: `cf726669603c2cae84656aeb4bdea31456f5307f9713c088f2dc82cad19892ff`

## The worker's verdict block

```
## AC1 Origin line on an approval card
Vote: green
Evidence: image: .context/working/judge-evidence/T-3078/01-approvals.png region 40,473,187,104
Location: .context/working/judge-evidence/T-3078/01-approvals.png region 40,473,187,104
Evidence: image: .context/working/judge-evidence/T-3078/02-approvals-content.png region 8,30,1135,36
Location: .context/working/judge-evidence/T-3078/02-approvals-content.png region 8,30,1135,36
Evidence: image: .context/working/judge-evidence/T-3078/03-approvals-continuous-state.png region 8,8,1260,88
Location: .context/working/judge-evidence/T-3078/03-approvals-continuous-state.png region 8,8,1260,88
Rule: Step 2 explicitly accepts no pending Tier 0 card as the expected steady state and defers checking its wording until a card appears.
Conclusion: Both queue screenshots report zero Tier 0 cards, satisfying the expressly permitted steady state; the origin wording on a future Tier 0 card remains unverified.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-3078
reviewer: codex
round: 1
vote: green
failed: []

## AC1 Origin line on an approval card
Vote: green
Evidence: image: .context/working/judge-evidence/T-3078/01-approvals.png region 40,473,187,104
Location: .context/working/judge-evidence/T-3078/01-approvals.png region 40,473,187,104
Evidence: image: .context/working/judge-evidence/T-3078/02-approvals-content.png region 8,30,1135,36
Location: .context/working/judge-evidence/T-3078/02-approvals-content.png region 8,30,1135,36
Evidence: image: .context/working/judge-evidence/T-3078/03-approvals-continuous-state.png region 8,8,1260,88
Location: .context/working/judge-evidence/T-3078/03-approvals-continuous-state.png region 8,8,1260,88
Rule: Step 2 explicitly accepts no pending Tier 0 card as the expected steady state and defers checking its wording until a card appears.
Conclusion: Both queue screenshots report zero Tier 0 cards, satisfying the expressly permitted steady state; the origin wording on a future Tier 0 card remains unverified.

## Counter-search
Searched: All three supplied screenshots for a pending Tier 0 card or contradictory origin information.
Found: The visible inception cards show “origin unknown” beside task links, but are GO/NO-GO cards; both queue summaries explicitly report zero Tier 0 cards, and the continuous-state screenshot contains only the brake controls.

## Change-my-mind
A screenshot showing a pending Tier 0 card whose origin line fails to identify whether a real agent session requested it and which task that session was working would change this vote.
===END===
```
