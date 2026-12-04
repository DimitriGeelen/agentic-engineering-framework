# Reviewer evidence — T-3078 AC#1

- dispatch: `judge-t-3078-r5-antigravity-a67b5025c0a2`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `8a26daaa397c9a61bb1c399e0374c8b12f44ba69`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `c37275a4c7389e989846f0b254ef0d2f33c4167c37337be4d52f17662d0f612d`
- result.md sha256: `9040149bd6e113a0f9b76fa779ac48dc8258685100f0d33f948a6398cf076314`

## The worker's verdict block

```
## AC1 Origin line reads clearly on a real card
Vote: amber
Evidence: image: .context/working/judge-evidence/T-3078/01-approvals.png selector .approvals-summary
Location: .context/working/judge-evidence/T-3078/01-approvals.png selector .approvals-summary
Evidence: image: .context/working/judge-evidence/T-3078/02-approvals-content.png selector .approvals-summary
Location: .context/working/judge-evidence/T-3078/02-approvals-content.png selector .approvals-summary
Evidence: image: .context/working/judge-evidence/T-3078/03-approvals-continuous-state.png selector .continuous-halt
Location: .context/working/judge-evidence/T-3078/03-approvals-continuous-state.png selector .continuous-halt
Evidence: "{% if pending_tier0 %}"
Location: web/templates/_approvals_content.html:86
Evidence: "<small>{% if tier0_origin_summary %}{{ tier0_origin_summary }} — requires your decision{% else %}Requires your decision{% endif %}</small>"
Location: web/templates/_approvals_content.html:92
Evidence: "via {{ _o.ancestry[:3] | join(' ← ') }}"
Location: web/templates/_approvals_content.html:120
Evidence: "'origin': _origin(),"
Location: agents/context/check-tier0.sh:1019
Evidence: "def _tier0_origin_summary(approvals) -> str:"
Location: web/blueprints/approvals.py:174
Evidence: "classify(signals, sandbox, env)"
Location: lib/tier0_origin.py:199
Rule: criterion: "The origin line reads clearly on a real card and gives you what you need to judge an approval" / "Read the origin line on the card. Expected: You can tell at a glance whether a real agent session asked, and which task it was working, without opening a terminal."
Conclusion: The provenance pipeline, Tier 0 origin template, and error-free steady-state /approvals captures (0 Tier 0 pending) are all in place, but because none of the three supplied screenshots renders a pending Tier 0 card, the rendered origin line's clarity and legibility on a real card cannot be visually verified.
Guidance: Cannot reproduce a live Tier 0 card capture from this read-only seat; supply a rendered screenshot of /approvals with at least one pending Tier 0 card (e.g. an agent-origin card with origin.task populated, captured from a fixture/sandbox PROJECT_ROOT or the next live gate trip) so the rendered .approval-origin badge, task link, ancestry context, and visual contrast can be verified directly.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-3078
reviewer: antigravity
round: 1
vote: amber
failed: [1]

## AC1 Origin line reads clearly on a real card
Vote: amber
Evidence: image: .context/working/judge-evidence/T-3078/01-approvals.png selector .approvals-summary
Location: .context/working/judge-evidence/T-3078/01-approvals.png selector .approvals-summary
Evidence: image: .context/working/judge-evidence/T-3078/02-approvals-content.png selector .approvals-summary
Location: .context/working/judge-evidence/T-3078/02-approvals-content.png selector .approvals-summary
Evidence: image: .context/working/judge-evidence/T-3078/03-approvals-continuous-state.png selector .continuous-halt
Location: .context/working/judge-evidence/T-3078/03-approvals-continuous-state.png selector .continuous-halt
Evidence: "{% if pending_tier0 %}"
Location: web/templates/_approvals_content.html:86
Evidence: "<small>{% if tier0_origin_summary %}{{ tier0_origin_summary }} — requires your decision{% else %}Requires your decision{% endif %}</small>"
Location: web/templates/_approvals_content.html:92
Evidence: "via {{ _o.ancestry[:3] | join(' ← ') }}"
Location: web/templates/_approvals_content.html:120
Evidence: "'origin': _origin(),"
Location: agents/context/check-tier0.sh:1019
Evidence: "def _tier0_origin_summary(approvals) -> str:"
Location: web/blueprints/approvals.py:174
Evidence: "classify(signals, sandbox, env)"
Location: lib/tier0_origin.py:199
Rule: criterion: "The origin line reads clearly on a real card and gives you what you need to judge an approval" / "Read the origin line on the card. Expected: You can tell at a glance whether a real agent session asked, and which task it was working, without opening a terminal."
Conclusion: The provenance pipeline, Tier 0 origin template, and error-free steady-state /approvals captures (0 Tier 0 pending) are all in place, but because none of the three supplied screenshots renders a pending Tier 0 card, the rendered origin line's clarity and legibility on a real card cannot be visually verified.
Guidance: Cannot reproduce a live Tier 0 card capture from this read-only seat; supply a rendered screenshot of /approvals with at least one pending Tier 0 card (e.g. an agent-origin card with origin.task populated, captured from a fixture/sandbox PROJECT_ROOT or the next live gate trip) so the rendered .approval-origin badge, task link, ancestry context, and visual contrast can be verified directly.

## Counter-search
Searched: all three supplied screenshots (01-approvals.png, 02-approvals-content.png, 03-approvals-continuous-state.png), web/templates/_approvals_content.html, web/templates/_origin_badge.html, web/templates/_continuous_halt.html, web/blueprints/approvals.py, agents/context/check-tier0.sh, lib/tier0_origin.py, tests/unit/test_tier0_origin.py, and tests/unit/tier0_card_provenance.bats for either a rendered Tier 0 card (supporting green) or a defect in the origin pipeline/template (supporting red)
Found: 0 Tier 0 cards are pending in any screenshot (01-approvals.png and 02-approvals-content.png both show "0 Tier 0 · 39 GO/NO-GO" and go straight to Inception Decisions; the "origin unknown" badges on T-2963, T-3276, and T-3331 come from _origin_badge.html for T-3897, not T-3078 Tier 0 cards; 03-approvals-continuous-state.png shows only the continuous brake fragment); Section A renders above Inception Decisions so it was not truncated by the 16,000 px screenshot limit, and no defect was found in the T-3078 derivation logic, unit tests, or template markup

## Change-my-mind
A rendered screenshot of /approvals showing a pending Tier 0 card whose .approval-origin line displays a legible uppercase origin badge (e.g. AGENT), clickable task T-XXXX link, and process/path context clearly distinguishing a real agent session from a test or unknown-origin card would change this vote to green.
===END===

Summary: 0 green, 1 amber, 0 red, 0 escalate, 0 not-evaluated
```
