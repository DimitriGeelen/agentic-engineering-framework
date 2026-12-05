---
id: T-2026
name: "arc-007 S3c2 — approvals content inline styles to semantic tokens"
description: >
  arc-007 S3c2 — approvals content inline styles to semantic tokens

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [arc:watchtower-redesign, ui, watchtower, approvals]
components: [tests/playwright/test_approvals_content_tokens.py, 
      tests/unit/test_approvals_content_tokens.py, 
      web/templates/_approvals_content.html]
related_tasks: [T-1990, T-1987, T-2023, T-2024, T-2025]
arc_id: watchtower-redesign
# arc_id:                         # T-1849: optional — slug (e.g. "arc-grooming") OR arc-NNN (e.g. "arc-005")
#                                 # When set, must resolve to .context/arcs/<id>.yaml; PreToolUse hook
#                                 # (check-arc-id) blocks save under agent control if it doesn't resolve.
#                                 # Empty/missing → unassigned (allowed). See CLAUDE.md §Task System.
created: 2026-05-24T11:27:06Z
last_update: 2026-12-05T19:44:25Z
date_finished: 2026-05-25T22:43:10Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── BVP scoring fields (T-1918, arc-006). See docs/reports/T-1915-bvp-inception.md for semantics. ──
# bvp_scores:                     # confirmed per-driver scores 0-5, set by `fw bvp confirm` (T-1924).
#                                 # Sovereignty boundary — only set after human or agent confirmation.
#                                 # Shape: {D1: <int 0-5>, D2: <int 0-5>, D3: <int 0-5>, D4: <int 0-5>, [<free-driver-id>: <int>]...}
# bvp_scores_proposed:            # estimator-proposed scores (T-1922 worker). Persists when ≥2 delta
#                                 # from bvp_scores: on any driver (M3 v2-delta). Shape: list of timestamped entries.
# cost_estimate:                  # F8 composite: 0.6×blast_radius + 0.3×tier + 0.1×effort.
#                                 # Q2 fallback: T-shirt S/M/L/XL mapped to 2/4/6/8 when blast_radius is not yet computable.
cost_estimate_proposed:
  - ts: '2026-05-24T11:30:02Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 0
      tier: 2
      effort: 8
    rationale: blast_radius=0 (no-signal); tier=2 (no-signal); effort=8 
      (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-09-29T08:24:22Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 2
      effort: 8
    rationale: blast_radius=3 (3-components); tier=2 (workflow:build); effort=8 
      (lines=224,acs=11)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-05-24T11:30:02Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 0
      D3: 2
      D4: 2
    rationale: D1=4 (body:structural-gate); D2=0 (no-signal); D3=2 
      (body:default-change); D4=2 (body:env-class-handled)
    rubric_sha: e4a00f38e801
  - ts: '2026-05-28T22:54:11Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 0
      D3: 2
      D4: 2
      F1: 1
      F2: 0
    rationale: "D1=4 (body:structural-gate); D2=0 (no-signal); D3=2 (body:default-change);
      D4=2 (body:env-class-handled); F1=1 (body/tag hits for 'F1': 1); F2=0 (no-signal)"
    rubric_sha: e4a00f38e801
  - ts: '2026-06-11T22:23:30Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 0
      D3: 2
      D4: 2
      F-RECALL: 0
      F-ORCH: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=0 (no-signal); D3=2 
      (body:default-change); D4=2 (body:env-class-handled); F-RECALL=0 
      (no-signal); F-ORCH=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal); 
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-08-16T22:24:04Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 0
      D3: 2
      D4: 2
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=0 (no-signal); D3=2 
      (body:default-change); D4=2 (body:env-class-handled); F-RECALL=0 
      (no-signal); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal);
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
date_finalised: 2026-12-05T19:44:25Z
---

# T-2026: arc-007 S3c2 — approvals content inline styles to semantic tokens

## Context

Completes the approvals-page tokenisation started in S3c (T-2025 = `approvals.html`
`<style>` block). This slice covers `_approvals_content.html` — the **inline-styled**
elements (~39 hexes): the agent verdict pills (3 blocks: inception / arc-closure /
partial-complete), the reviewer mechanical badges (2), the recommendation-summary
decision text, the "no recommendation" fallback box, the severity spans (high/med/low),
the GO/DEFER/NO-GO/NO-REC/review/rubber-stamp/stale filter buttons, the stale-age span,
and the batch-complete / complete-task submit buttons. All map onto foundation tokens so
the page honours the live `/settings/appearance` palette (honour-selected-preset).

Restyle ONLY — no markup, no buttons, no decision logic; approvals is a sovereignty
surface and this slice must NOT add bulk-decision UX. Worked precedent: T-2024 (verdict
pills, DEFER→warn gets `#1a1a1a` dark text), T-2025 (color-mix tints). One deliverable:
`_approvals_content.html` inline styles. Verdict-pill mapping: GO/CLOSE→success,
DEFER→warn (dark text), NO-GO→danger, NO-REC→info, KEEP-OPEN/?→muted; reviewer
good→success / bad→danger; severity high→danger, med→warn, low→muted.

## Acceptance Criteria

### Agent
- [x] All three verdict-pill blocks (inception / arc-closure / partial-complete) use semantic-token backgrounds (DEFER→`--wt-warn` with `#1a1a1a` text); no `#1b5e20/#e65100/#b71c1c/#0e7490/#616161` literals
- [x] Reviewer badges (2) use `var(--wt-danger)` (bad) / `var(--wt-success)` (good); no `#7f1d1d/#14532d` literals
- [x] Recommendation decision text + severity spans use tokens; no `#10b981/#ef4444/#6b7280/#f59e0b` literals in those rules
- [x] The "no recommendation" fallback box + stale-age spans use tokens / `color-mix`; no `#f59e0b…/#b45309/#e65100` literals there
- [x] All filter buttons (go/defer/nogo/norec/unknown/review/rubber-stamp/stale) use `var(--wt-*)` border+text; no hardcoded hexes
- [x] Batch-complete + complete-task submit buttons use `var(--wt-success)`; no `#10b981` literals
- [x] No hardcoded theme hex remains in `_approvals_content.html` (grep clean — only `#fff`/`#1a1a1a` contrast foregrounds + HTML entities)
- [x] Unit test asserts token usage + old hexes gone + template compiles; Playwright proves a content element re-themes on `[data-wt-palette]` switch with an eyes-on screenshot

### Human
<!-- Criteria requiring human verification (UI/UX, subjective quality). Not blocking.
     Remove this section if all criteria are agent-verifiable.
     Each criterion MUST include Steps/Expected/If-not so the human can act without guessing.

     ── Prefix routing (T-1811, T-1878): default to [REVIEWER] if Expected is grep-able ──
     If your Expected clause is grep-able / file-exists / structural (a deterministic
     shell check), prefer [REVIEWER] — that AC should be an Agent AC with the reviewer
     command in `## Verification` instead of a Human AC here. Only keep [REVIEW] if
     verification genuinely needs human taste (tone, feel, layout rhythm).
     See CLAUDE.md §AC Classification Guidance for the conversion rule.

     [REVIEW] example (genuine human judgment):
       - [ ] [REVIEW] Dashboard renders correctly
         **Steps:**
         1. Open https://example.com/dashboard in browser
         2. Verify all panels load within 2 seconds
         3. Check browser console for errors
         **Expected:** All panels visible, no console errors
         **If not:** Screenshot the broken panel and note the console error

     [REVIEWER] example (static-scan-verifiable — convert to Agent AC + Verification):
       - [ ] [REVIEWER] Block message names both bypass mechanisms
         **Steps:**
         1. Run `bin/fw reviewer T-XXX`
         **Expected:** Verdict: PASS; no findings on `block-message-completeness`
         **If not:** Inspect hook block-message string and add missing mechanism
       Conversion: this AC should be moved to ### Agent and
       `bin/fw reviewer T-XXX 2>&1 | grep -q "Overall:.*PASS"` added to ## Verification.
-->
- [x] [REVIEW] Approvals content reads cleanly under the selected palette; verdict pills, filter buttons, and severity tags keep contrast and the GO/NO-GO/DEFER signal stays unambiguous
  **Steps:**
  1. Ensure the dev Watchtower serves current templates (restart if needed): `cd /opt/999-Agentic-Engineering-Framework && bin/fw serve` (templates are cached)
  2. Open `$(bin/fw watchtower url)/approvals` and switch palettes at `/settings/appearance` across `linen / stone / paper / bone / console`
  3. Check the agent verdict pills (GO/DEFER/NO-GO/NO-REC), the arc-closure pills, the filter-button row (GO/DEFER/NO-GO/Review/Rubber-stamp/Stale), severity tags ([HIGH]/[MED]/[LOW]), and the green submit buttons
  **Expected:** Everything re-themes; the DEFER pill (`--wt-warn`) keeps `#1a1a1a` dark text and stays legible; GO reads green, NO-GO reads red — the recommendation signal must never be ambiguous on a sovereignty surface; filter-button outline text stays readable in all five palettes
  **If not:** Note the palette + element; a pill text colour (`#fff` vs `#1a1a1a`) may need flipping, or a filter outline may need a contrast tweak
  **Reviewer verdict:** green V-20261205-7e0d6e62 — reviewer-judge-t-2026-r3-2282e64389f2:reviewer (rung rung-3-termlink-single-reviewer), digest 8af4a1e9711a; dispatch judge-t-2026-r3-2282e64389f2; mention mark (MM-8cba9069); evidence: .context/reviews/evidence/T-2026/AC1-judge-t-2026-r3-2282e64389f2.md, .context/reviews/evidence/T-2026/01-settings-appearance-palette-slate-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/02-approvals-palette-slate-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/03-settings-appearance-palette-slate-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/04-approvals-palette-slate-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/05-settings-appearance-palette-linen-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/06-approvals-palette-linen-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/07-settings-appearance-palette-linen-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/08-approvals-palette-linen-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/09-settings-appearance-palette-stone-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/10-approvals-palette-stone-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/11-settings-appearance-palette-stone-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/12-approvals-palette-stone-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/13-settings-appearance-palette-paper-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/14-approvals-palette-paper-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/15-settings-appearance-palette-paper-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/16-approvals-palette-paper-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/17-settings-appearance-palette-bone-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/18-approvals-palette-bone-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/19-settings-appearance-palette-bone-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/20-approvals-palette-bone-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/21-settings-appearance-palette-console-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/22-approvals-palette-console-mode-light-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/23-settings-appearance-palette-console-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/24-approvals-palette-console-mode-dark-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-37-approvals-palette-slate-mode-light-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-38-approvals-palette-slate-mode-light-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-40-approvals-palette-slate-mode-dark-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-41-approvals-palette-slate-mode-dark-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-43-approvals-palette-linen-mode-light-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-44-approvals-palette-linen-mode-light-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-46-approvals-palette-linen-mode-dark-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-47-approvals-palette-linen-mode-dark-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-49-approvals-palette-stone-mode-light-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-50-approvals-palette-stone-mode-light-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-52-approvals-palette-stone-mode-dark-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-53-approvals-palette-stone-mode-dark-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-55-approvals-palette-paper-mode-light-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-56-approvals-palette-paper-mode-light-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-58-approvals-palette-paper-mode-dark-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-59-approvals-palette-paper-mode-dark-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-61-approvals-palette-bone-mode-light-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-62-approvals-palette-bone-mode-light-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-64-approvals-palette-bone-mode-dark-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-65-approvals-palette-bone-mode-dark-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-67-approvals-palette-console-mode-light-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-68-approvals-palette-console-mode-light-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-70-approvals-palette-console-mode-dark-verdict-pills-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/crop-71-approvals-palette-console-mode-dark-filter-button-row-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-slate-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-slate-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-slate-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-slate-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-slate-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-slate-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-slate-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-slate-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-slate-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-slate-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-slate-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-slate-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-slate-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-slate-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-linen-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-linen-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-linen-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-linen-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-linen-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-linen-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-linen-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-linen-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-linen-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-linen-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-linen-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-linen-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-linen-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-linen-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-stone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-stone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-stone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-stone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-stone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-stone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-stone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-stone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-stone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-stone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-stone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-stone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-stone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-stone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-paper-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-paper-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-paper-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-paper-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-paper-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-paper-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-paper-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-paper-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-paper-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-paper-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-paper-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-paper-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-paper-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-paper-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-bone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-bone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-bone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-bone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-bone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-bone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-bone-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-bone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-bone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-bone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-bone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-bone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-bone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-bone-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-console-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-console-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-console-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-console-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-console-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-console-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-console-light@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxfilters-console-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxgo-console-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnogo-console-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxnorec-console-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/defer-console-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxseverity-console-dark@1440-judge-t-2026-r3-2282e64389f2.png, .context/reviews/evidence/T-2026/fxarcs-console-dark@1440-judge-t-2026-r3-2282e64389f2.png; ledger .context/reviews/verdicts.jsonl

## Verification

# Shell commands that MUST pass before work-completed. One per line.
# Lines starting with # are comments (skipped). Empty lines ignored.
# The completion gate runs each command — if any exits non-zero, completion is blocked.
#
# Toolchain hint (L-291): if you edited *.vbproj/*.csproj/*.xaml add `dotnet build`;
# *.go → `go build ./...`; Cargo.toml → `cargo check`; tsconfig.json → `tsc --noEmit`;
# pom.xml → `mvn -q compile`. P-011 runs only what you write — broken builds slip
# past otherwise (origin: 003-NTB-ATC-Plugin T-077, broken WPF DLL on master 5 days).
#
# Pipefail/SIGPIPE hint (L-387): P-011 runs each command under `set -eo pipefail`.
# `cmd | grep -q PATTERN` exits 141 (SIGPIPE) when grep matches and closes stdin
# while the upstream is still writing — verification then "fails" even though
# the pattern was present. Safe pattern: capture first, grep the capture:
#     out=$(cmd 2>&1); echo "$out" | grep -q "PATTERN"
# Or:
#     cmd > /tmp/.out 2>&1 && grep -q "PATTERN" /tmp/.out
# Origin: L-387, captured 4× (T-1716, T-1838, T-1862, T-1863) before this hint.
#
# Enforcement-baseline hint (L-398, T-1886): if you edited `.claude/settings.json`
# (added/removed/reorganised hooks), add `bin/fw enforcement baseline` to your
# Verification block. Otherwise the canonical hash diverges and `fw doctor`
# reports a FAIL ("Enforcement baseline CHANGED") that accumulates silently.
# Origin: T-1849/T-1730/T-1731 each added a legitimate hook without refreshing
# the baseline — FAIL sat for multiple sessions until T-1886 cleaned up.
python3 -m pytest tests/unit/test_approvals_content_tokens.py -q
python3 -c "from web.app import app; app.jinja_env.get_template('_approvals_content.html')"

## Visual Verification

Evidence for the [REVIEW] criterion, first added by T-5547 and **re-taken in full by T-5589 on 2026-12-05 (after the T-5556 dark-mode fix and the T-5570 contrast sweep)**; criterion text unchanged. Every shot dated 2026-12-04 was deleted; every image under `.context/visual/T-2026/` is from the 2026-12-05 run (see each `<state>.capture.json` for its timestamp and sha256). /approvals is far taller than the judge's full-page limit, so each element is a `fw ux shots` crop. Captured with `bin/fw ux shots T-2026 <state>=@.context/visual/T-2026/<state>.steps.yaml`; images are `.context/visual/T-2026/<state>@1024.png`, `@1440.png` and `@1920.png`. States are named `<element>-<palette>-<mode>`, for all six palettes (slate, linen, stone, paper, bone, console) in light and dark: 9 elements x 12 = 108 states, 324 images.

**Live page states** (steps: open http://192.168.10.107:3000/settings/appearance in a fresh browser session, click the mode and the palette, reload to confirm both are pressed, open http://192.168.10.107:3000/approvals, crop one element):

- `filters-*`: the live filter-button row above "Ready for you" (crop `div:has(> .ac-filter-btn)`).
- `go-*`: the first card with a GO verdict pill (T-1843; crop `.approval-card:has(.verdict-badge[data-verdict="GO"])`). Also shows the stale-age label (197d ⚠) and the Human-AC panel.
- `defer-*`: the first card with a DEFER verdict pill (inception T-5030 under Decisions; it also shows the GO / NO-GO / DEFER decision-form labels).

**Fixture states** (`fx*`), for the states the live page does not have (no NO-GO or NO-REC card, no close-ready arc, no paused dispatch). `.context/visual/T-2026/fixture/make_fixture.py` renders the real `approvals.html` / `_approvals_content.html` through the real Flask app, with the live context as the base and synthetic rows (task ids T-90xx, names prefixed `[fixture]`) added, once per palette and mode, to `fixture/approvals-<palette>-<mode>.html`. A `<base href>` to the running Watchtower makes the page load the CSS it currently serves; the 10 s htmx poll is disabled so live content cannot replace the rows. Steps: open the file, wait until `html[data-wt-palette][data-theme]` match, crop. Nothing was written to any ledger.

- `fxfilters-*`: the filter row with every button: All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d.
- `fxgo-*`, `fxnogo-*`, `fxnorec-*`: a partial-complete card with a GO / NO-GO / NO-REC verdict pill, each with its Human-AC panel; `fxgo` also has the stale-age label (12d ⚠).
- `fxarcs-*`: the Arc Closure section with CLOSE, KEEP-OPEN, NO-GO, DEFER and BLOCKED arc pills.
- `fxseverity-*`: the Paused Dispatches section with the [HIGH], [MED] and [LOW] severity tags.

Contrast notes are observations for the reviewer, not a verdict; the cells below grade layout only (ok / clipped / hidden / overlap / unreachable).

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| filters-slate-light | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-slate-dark | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-linen-light | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-linen-dark | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-stone-light | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-stone-dark | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-paper-light | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-paper-dark | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-bone-light | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-bone-dark | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-console-light | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| filters-console-dark | Filter buttons, live (All, GO, DEFER, ?, Review, Rubber-stamp, Stale) | ok | ok | ok | live page; all in one row |
| go-slate-light | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-slate-dark | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-linen-light | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-linen-dark | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-stone-light | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-stone-dark | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-paper-light | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-paper-dark | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-bone-light | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-bone-dark | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-console-light | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| go-console-dark | GO verdict pill, live (T-1843 card: stale-age label, Human-AC panel) | ok | ok | ok | live page; white on dark green; 197d ⚠ stale-age label |
| defer-slate-light | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-slate-dark | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-linen-light | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-linen-dark | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-stone-light | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-stone-dark | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-paper-light | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-paper-dark | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-bone-light | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-bone-dark | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-console-light | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| defer-console-dark | DEFER verdict pill, live (first DEFER card) | ok | ok | ok | live page; dark text on amber |
| fxfilters-slate-light | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-slate-dark | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-linen-light | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-linen-dark | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-stone-light | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-stone-dark | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-paper-light | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-paper-dark | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-bone-light | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-bone-dark | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-console-light | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxfilters-console-dark | Filter buttons, fixture (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale >7d) | ok | ok | ok | fixture; all in one row |
| fxgo-slate-light | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-slate-dark | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-linen-light | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-linen-dark | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-stone-light | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-stone-dark | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-paper-light | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-paper-dark | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-bone-light | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-bone-dark | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-console-light | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxgo-console-dark | GO verdict pill + stale-age label + Human-AC panel, fixture | ok | ok | ok | fixture; 12d ⚠ stale-age label |
| fxnogo-slate-light | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-slate-dark | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-linen-light | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-linen-dark | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-stone-light | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-stone-dark | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-paper-light | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-paper-dark | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-bone-light | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-bone-dark | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-console-light | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnogo-console-dark | NO-GO verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-slate-light | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-slate-dark | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-linen-light | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-linen-dark | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-stone-light | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-stone-dark | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-paper-light | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-paper-dark | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-bone-light | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-bone-dark | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-console-light | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxnorec-console-dark | NO-REC verdict pill + Human-AC panel, fixture | ok | ok | ok | fixture |
| fxarcs-slate-light | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-slate-dark | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-linen-light | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-linen-dark | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-stone-light | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-stone-dark | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-paper-light | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-paper-dark | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-bone-light | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-bone-dark | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-console-light | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxarcs-console-dark | Arc-closure pills CLOSE / KEEP-OPEN / NO-GO / DEFER / BLOCKED, fixture | ok | ok | ok | fixture |
| fxseverity-slate-light | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-slate-dark | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-linen-light | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-linen-dark | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-stone-light | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-stone-dark | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-paper-light | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-paper-dark | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-bone-light | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-bone-dark | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-console-light | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |
| fxseverity-console-dark | Severity tags [HIGH] / [MED] / [LOW], fixture (Paused Dispatches) | ok | ok | ok | fixture |

## RCA

<!-- REQUIRED for bug-class tasks (workflow_type=build with bug-tag, OR title matches
     fix/bug/rca/broken/crash/error/regression/fail/hotfix).
     Non-bug-class tasks may leave this section empty or remove it.

     For bug-class, fill in:
       **Symptom:** what was observed (the user-facing manifestation).
       **Root cause:** the specific structural/logical gap — not "the code was wrong".
       **Why structurally allowed:** what in the framework/code/tooling let this go undetected.
       **Prevention:** what catches the next instance (test/lint/gate/doc/learning) — distinct from the fix itself.

     The completion gate (T-1550, G-019) blocks --status work-completed when
     bug-class AND this section is empty/template-only. Use --skip-rca to bypass (logged).
-->

## Evolution

<!-- REQUIRED for arc-tagged build tasks (tags include arc:*). Captures how
     understanding evolved during build — what was learned that wasn't known at
     filing, what in the original plan no longer fits, what triggered pivots
     or new sub-tasks. Mandatory at slice boundaries (when applicable) and
     before --status work-completed.

     Origin: T-1717 grill Q4 — "the understanding of what we need and want
     evolves with the process of materialisation." Structural counter to §ACD:
     spec-vs-build divergence is logged as soon as it happens, not lost as
     folklore.

     Format (one entry per slice boundary or significant insight):
       ### YYYY-MM-DD — [topic]
       - **What changed:** [what we learned that we didn't know at filing]
       - **Plan impact:** [what in the plan no longer fits]
       - **Triggered:** [new sub-task / pivot / scope cut, with task ID if filed]

     The completion gate (T-1718) blocks --status work-completed when this
     section exists but is empty/template-only. Use --skip-evolution to bypass
     (logged Tier-2). Non-arc tasks may leave this empty.
-->

### 2026-05-24 — verdict pills now share one source of truth across 5 surfaces
- **What changed:** The same GO/DEFER/NO-GO/NO-REC/? verdict-pill colour vocabulary is
  now tokenised in the cockpit (T-2024) AND all three approvals blocks (this slice) AND
  the filter buttons. Five render sites, one token set — a verdict's colour is now defined
  once (the foundation token) instead of copy-pasted hexes that drift (cf. L-312 cross-
  surface count divergence — same class, colour edition).
- **Plan impact:** Closes the approvals page colour work (S3c + S3c2). S3b (cockpit
  density) and T-1994 (Fabric+Arcs) remain.
- **Triggered:** No new sub-tasks; approvals page colour tokenisation complete.

## Decisions

### 2026-05-24 — filter buttons keep outline (token text), pills keep fill (DEFER dark text)
- **Chose:** Filter buttons stay outline — `border-color` + `color` both `var(--wt-X)` on
  transparent bg (so white-vs-dark text is moot). Verdict pills stay solid fill with white
  text, except DEFER (`--wt-warn`) which takes `#1a1a1a` dark text (T-2024 precedent).
- **Why:** Two different affordances: filter buttons are toggles (outline reads as
  "clickable filter"); verdict pills are status indicators (solid reads as "this IS the
  verdict"). Preserving the existing visual grammar while only swapping the colour source.
- **Rejected:** Unifying both into one style (loses the toggle-vs-status distinction);
  uniform white text on all pills (DEFER on light warn fails contrast).

## Recommendation

- **Recommendation:** GO
- **Rationale:** All 8 Agent ACs pass. `_approvals_content.html`'s ~39 inline theme hexes
  now reference foundation semantic tokens — the three verdict-pill blocks, both reviewer
  badges, the recommendation decision text, the "no recommendation" fallback box, severity
  spans, all eight filter buttons, the stale-age span, and the batch-complete/complete-task
  submit buttons. Only `#fff`/`#1a1a1a` contrast foregrounds remain (HTML numeric entities
  are not colours). Together with S3c (T-2025) this completes the approvals-page colour
  tokenisation. Re-theming is pinned by a unit test (7 green: token usage, old hexes gone,
  no residual hex, template compiles) and a Playwright test (a `.verdict-badge` background
  changes across `paper`→`console`). Eyes-on under `bone` confirmed the page renders
  cleanly with the GO pills re-themed. Restyle only — no markup/buttons/decision logic
  touched (sovereignty surface).
- **Evidence:**
  - `web/templates/_approvals_content.html` — grep shows only `#fff`/`#1a1a1a` + HTML entities
  - `tests/unit/test_approvals_content_tokens.py` — 7 passed in 0.66s
  - `tests/playwright/test_approvals_content_tokens.py` — 2 passed (verdict-pill re-theme + screenshot)
  - `web/static/ux-review/T-2026-approvals-content-tokens.png` — eyes-on artefact (bone palette)
  - Reviewer: see `## Reviewer Verdict` below
- **Human [REVIEW] remaining:** GO/NO-GO/DEFER legibility + filter-button contrast across
  all 5 palettes (the sovereignty-load-bearing Human AC).
- **Scope note:** the arc-closure "Approve / Override" buttons are pico-primary (no inline
  hex) — they follow the palette accent already and were not in this slice's hex scope.

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-05-24T11:27:06Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-2026-arc-007-s3c2--approvals-content-inline-s.md
- **Context:** Initial task creation

## Reviewer Verdict (v1.5)

- **Scan ID:** R-98007cfa
- **Timestamp:** 2026-05-25T22:43:13Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Needs Human:** no
- **Findings:** none

### 2026-05-25T22:43:10Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
