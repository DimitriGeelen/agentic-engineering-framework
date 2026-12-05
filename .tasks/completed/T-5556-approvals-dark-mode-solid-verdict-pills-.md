---
id: T-5556
name: "/approvals dark mode: solid verdict pills and green submit buttons below 4.5:1
  (T-2026 reviewer red)"
description: >
  Reviewer on T-2026 AC#1 (2026-12-04 23:47Z, red, with element crops per palette
  and mode): in dark mode the solid badges GO, R:PASS, NO-GO, NO-REC, the fallback
  '?' pill and the green submit buttons (.btn-approve, BVP Approve, Complete Task)
  do not reach 4.5:1. T-5525/T-5540 fixed light mode. Fix in web/static/css/foundations.css:
  separate solid-badge fill/ink tokens from text-on-surface tokens (or keep dark fills
  under white ink / flip pill ink to dark in dark mode) for every palette; extend
  tests/unit/test_approvals_state_contrast.py to both modes for pills and buttons.
  Then re-judge T-2026.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [bug, ui]
components: [tests/unit/test_approvals_content_tokens.py, 
      tests/unit/test_approvals_state_contrast.py, 
      tests/unit/test_approvals_style_tokens.py, web/static/css/foundations.css, 
      web/templates/_approvals_content.html, web/templates/approvals.html]
related_tasks: []
# write_set:                      # T-3512: optional — globs (relative to PROJECT_ROOT)
#                                 # naming the files this task intends to write. Declared
#                                 # at CAPTURE, unlike components: which the framework
#                                 # resolves from git history at close. Feeds TWO things:
#                                 #   1. `fw write-set check T-A T-B` — without it the
#                                 #      comparison has nothing to compare and every real
#                                 #      pair exits 2 (undecidable). 0 of 3032 tasks
#                                 #      declared it, so that gate has never had an input.
#                                 #   2. BVP blast_radius before close — the 0.6-weighted
#                                 #      cost term, unavailable for 85% of rankable tasks
#                                 #      because components: only exists once the task is
#                                 #      finished (T-3471).
#                                 # Example: write_set: ["lib/bvp.sh", "tests/unit/t*_bvp*"]
#                                 # An EMPTY list is a real declaration ("writes nothing"),
#                                 # which is not the same as omitting the field. Omitted
#                                 # means unknown, and unknown must never score as cheap.
# arc_id:                         # T-1849: optional — slug (e.g. "arc-grooming") OR arc-NNN (e.g. "arc-005")
#                                 # When set, must resolve to .context/arcs/<id>.yaml; PreToolUse hook
#                                 # (check-arc-id) blocks save under agent control if it doesn't resolve.
#                                 # Empty/missing → unassigned (allowed). See CLAUDE.md §Task System.
# demo_target: true               # T-2286: optional — marks task as reserved for an orchestrated demo
#                                 # worker (e.g. arc-010 HM-A dispatches via mcp__fw__work_on). When set,
#                                 # `fw work-on T-XXX` refuses unless --i-am-demo-orchestrator (CLI) or
#                                 # FW_I_AM_DEMO_ORCHESTRATOR=1 (env) is passed. Prevents the parent
#                                 # session from consuming the captured→started-work transition the demo
#                                 # worker expects to drive. Origin OBS-057.
created: 2026-12-05T00:00:35Z
last_update: 2026-12-05T02:18:37Z
date_finished: 2026-12-05T00:21:00Z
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
bvp_scores_proposed:
  - ts: '2026-12-05T00:01:45Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 1
      D2: 0
      D3: 0
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=1 (body:fix-without-learning); D2=0 (no-signal); D3=0 
      (no-signal); D4=0 (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 
      (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
cost_estimate_proposed:
  - ts: '2026-12-05T00:30:35Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 5
      tier: 2
      effort: 8
    rationale: blast_radius=5 (6-components-medium-blast); tier=2 
      (workflow:build); effort=8 (lines=326,acs=7)
    rubric_sha: e4a00f38e801
date_finalised: 2026-12-05T02:18:37Z
---

# T-5556: /approvals dark mode: solid verdict pills and green submit buttons below 4.5:1 (T-2026 reviewer red)

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** The reviewer on T-2026 AC#1 (2026-12-04 23:47Z, red, with element crops per palette and mode) measured the solid badges on /approvals (GO, R:PASS, NO-GO, NO-REC, the fallback `?` pill) and the green submit buttons (`.btn-approve`, BVP Approve, Complete Task) below 4.5:1 in dark mode. T-5525/T-5540 fixed light mode only.

**Problem / hypothesis:** T-5525 made the solid fills use the `--wt-*-text` tokens, which are dark in light mode. The dark arm of foundations.css resets every `--wt-*-text` token to its bright base colour (correct for text on a dark surface), so in dark mode the same fills turn bright while the white label stays white. One token was doing two jobs: text on a surface, and a fill under white ink. The same holds for `--wt-muted` fills under white ink.

**Goal:** Give solid fills their own tokens (`--wt-*-solid` fill plus `--wt-on-solid` ink) that stay dark-enough under white ink in both modes, in every palette, and use them on /approvals.

**Expected outcome:** Every solid pill and green button on /approvals clears 4.5:1 in light and dark mode in all six palettes, checked by tests/unit/test_approvals_state_contrast.py for both modes.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] foundations.css defines `--wt-success-solid`, `--wt-danger-solid`, `--wt-info-solid`, `--wt-muted-solid` and `--wt-on-solid` in every palette, and the dark arm does not reset them
- [x] /approvals solid pills and green submit buttons (approvals.html `.btn-approve`, inline fills in _approvals_content.html) use the solid tokens, not `--wt-*-text` or `--wt-muted` under white ink
- [x] test_approvals_state_contrast.py measures solid fills in dark mode too (all palettes) and failed on the pre-fix stylesheet
- [x] Nearby tests (those importing/reading foundations.css or the approvals templates) stay green

### Human
- [x] [REVIEW] Dark-mode verdict pills and green buttons on the approvals page read clearly in your palette
  **Steps:**
  1. Open http://192.168.10.107:3000/settings/appearance and pick Mode: dark (keep your usual palette)
  2. Open http://192.168.10.107:3000/approvals
  3. Look at the GO / R:PASS / `?` pills on the verification cards, the Approve / Reject buttons under "BVP Driver Proposals", and the green "Complete N Ready Tasks" button
  4. Optionally compare the crops in .context/visual/T-5556/ (pills-, bvp-, batch-, unknown-<palette>-dark@<width>.png)
  **Expected:** Each pill and button is a dark solid fill with white text that reads without effort; GO/PASS still read as green, NO-GO/FAIL as red, `?` as grey
  **If not:** Note the palette and the element (and screenshot it); the fill colours are the `--wt-*-solid` tokens in web/static/css/foundations.css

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

<!--
  Render-touching build tasks (web/templates, web/static, web/blueprints, web/shared.py,
  web/app.py …) add a section headed "Visual Verification" (level-2 heading) after
  Verification, with one checklist table — the check-visual-verification gate reads it
  at commit time (T-4213; T-4202 GO):

    | state | control | 1024 | 1440 | 1920 | note |
    |-------|---------|------|------|------|------|
    | toolbar | Load | ok | ok | ok | |

  Cells: ok / clipped / hidden / overlap / unreachable (non-ok needs a note). Each
  listed state needs screenshots at every UX_SHOT_WIDTHS width:
  fw ux shots <T-ID> <state>=<URL>. This comment is inert: the gate ignores it.
-->
  **Reviewer verdict:** green V-20261205-2c4019a5 — reviewer-judge-t-5556-r5-antigravity-bbe2ca69ce4c:antigravity (rung rung-5-panel:antigravity), digest 767e3fb459e6; dispatch judge-t-5556-r5-antigravity-bbe2ca69ce4c; evidence: .context/reviews/evidence/T-5556/AC1-judge-t-5556-r5-antigravity-bbe2ca69ce4c.md, .context/reviews/evidence/T-5556/01-settings-appearance-palette-slate-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/02-approvals-palette-slate-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/03-settings-appearance-palette-slate-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/04-approvals-palette-slate-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/05-settings-appearance-palette-linen-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/06-approvals-palette-linen-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/07-settings-appearance-palette-linen-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/08-approvals-palette-linen-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/09-settings-appearance-palette-stone-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/10-approvals-palette-stone-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/11-settings-appearance-palette-stone-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/12-approvals-palette-stone-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/13-settings-appearance-palette-paper-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/14-approvals-palette-paper-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/15-settings-appearance-palette-paper-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/16-approvals-palette-paper-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/17-settings-appearance-palette-bone-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/18-approvals-palette-bone-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/19-settings-appearance-palette-bone-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/20-approvals-palette-bone-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/21-settings-appearance-palette-console-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/22-approvals-palette-console-mode-light-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/23-settings-appearance-palette-console-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/24-approvals-palette-console-mode-dark-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-slate-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-slate-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-slate-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-linen-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-linen-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-linen-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-stone-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-stone-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-stone-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-paper-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-paper-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-paper-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-bone-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-bone-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-bone-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-console-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-console-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/pills-console-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-slate-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-slate-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-slate-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-linen-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-linen-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-linen-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-stone-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-stone-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-stone-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-paper-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-paper-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-paper-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-bone-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-bone-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-bone-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-console-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-console-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/bvp-console-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-slate-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-slate-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-slate-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-linen-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-linen-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-linen-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-stone-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-stone-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-stone-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-paper-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-paper-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-paper-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-bone-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-bone-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-bone-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-console-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-console-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/batch-console-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/unknown-slate-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/unknown-slate-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/unknown-slate-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/unknown-console-dark@1024-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/unknown-console-dark@1440-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png, .context/reviews/evidence/T-5556/unknown-console-dark@1920-judge-t-5556-r5-antigravity-bbe2ca69ce4c.png; ledger .context/reviews/verdicts.jsonl

## Verification

<!-- T-4906: guidance is an HTML comment so GitHub does not render its `#` lines as
     headings; the completion gate strips HTML comments before running anything.
     Write your commands BELOW this comment, one per line.
# Shell commands that MUST pass before work-completed. One per line.
# Lines starting with # are comments (skipped). Empty lines ignored.
# The completion gate runs each command — if any exits non-zero, completion is blocked.
# End a line with `# needs: fixture` if it must not be re-run unattended later by the audit (CTL-013, verify-queue); the gate still runs it (T-5268).
# Build/refactor/decommission tasks with NO command here are refused. If nothing can be
# run, add the line `# verification: none — <why nothing can be run>`; it is serviced
# (queued for review: add a check / other evidence / accept). See docs/reports/T-4024-servicing-loop.md.
#
# Toolchain hint (L-291): if you edited *.vbproj/*.csproj/*.xaml add `dotnet build`;
# *.go → `go build ./...`; Cargo.toml → `cargo check`; tsconfig.json → `tsc --noEmit`;
# pom.xml → `mvn -q compile`. P-011 runs only what you write — broken builds slip
# past otherwise (origin: 003-NTB-ATC-Plugin T-077, broken WPF DLL on master 5 days).
#
# ── Mutable-corpus anchor (T-3326) ────────────────────────────────────────────
# Do NOT anchor a verification line (or a unit test it runs) to MUTABLE corpus
# state — an exact live count, or a grep of live `fw audit`/`fw doctor` output
# for a specific corpus entity (a named arc, a task count, a census number).
# The corpus moves under the check, and the line rots: it goes red (or vanishes
# its pattern) for reasons unrelated to the code under test, blocking closes.
# Pin the INVARIANT (categories sum, count > 0, property holds) or run the code
# against a COMMITTED FIXTURE — never the live count or a live-audit line.
# Origin: T-2969 line grepping live audit for one arc's status; T-2871's census
# test pinning exact live counts (56→74 files) — both blocked closes (OBS-377).
#
# ── Pipefail/SIGPIPE: grepping a command's output (L-387, T-2090, T-2743, T-2738) ──
#
# THE DEFAULT — redirect to a file, then grep the file:
#     cmd > /tmp/.out 2>&1 && grep -q "PATTERN" /tmp/.out
#     curl -sf "$(bin/fw watchtower url)/page" -o /tmp/.out && grep -q "PAT" /tmp/.out
# Correct at any output size, and `&&` keeps the PRODUCING command's exit code in
# the verdict. Reach for this first; the alternative below is the special case.
#
# Why not `cmd | grep -q PAT` (L-387): P-011 runs each line with PIPEFAIL LIVE
# (errexit is not — see below). When grep matches it exits and closes stdin while cmd is still
# writing, cmd takes SIGPIPE, the pipeline exits 141 — verification "fails" with
# the pattern present. Captured 4× (T-1716, T-1838, T-1862, T-1863).
#
# THE EXCEPTION — capture first, grep the capture with a HERE-STRING:
#     out=$(cmd 2>&1); grep -q "PATTERN" <<<"$out"
# No pipe, so no SIGPIPE at any size. Do NOT write `echo "$out" | grep -q PAT`:
# it is not safe "below 64 KB" as this file used to say (T-4921, 832 T-1340). The
# builtin writes a multi-line value line by line, so grep -q can exit before the
# last write at ANY size (measured 4 in 3,000 for a 40-line value), and above the
# pipe buffer it fails every time (T-2743: 146,366-byte page, 3/3). In a gate that
# allows on "no match" that is a fail-OPEN (T-4920: the Tier 0 pre-filter).
# The capture still discards cmd's exit code, so a 404 yields an empty capture that
# grep merely fails to match rather than a failed line — prefer THE DEFAULT above.
#
# TEST RUNNERS need a guard either way (T-2738). `set -e` is suppressed inside the
# `if` condition the gate runs each line in, so in `cmd1; cmd2` only cmd2 is the
# verdict — and the pass marker you grep for survives a partial failure: a suite
# printing "3 failed, 9 passed" satisfies `grep -q "9 passed"`, and generalising
# to `grep -qE "[0-9]+ passed"` matches the same output. Keep the exit code:
#     python3 -m pytest <file> -q > /tmp/.out 2>&1 && grep -q passed /tmp/.out
# or add the guard the exit code used to supply:
#     out=$(python3 -m pytest <file> -q 2>&1); grep -q passed <<<"$out" && ! grep -q failed <<<"$out"
#     out=$(bats <file> 2>&1); grep -q '^ok 1 ' <<<"$out" && ! grep -q '^not ok' <<<"$out"
# The close gate refuses the unguarded form. Bypass: FW_ALLOW_UNJUDGED_TEST_RUN=1.
#
# ── A SKIPPED BATS TEST REPORTS `ok` (T-3217) ─────────────────────────────────
#
# `! grep -q "^not ok"` does NOT mean the suite ran. Bats emits a skip as
#     ok 6 <name> # skip <reason>
# which is not a `not ok`, so the gate passes and the report says ok while the
# thing the test covers was measured NOWHERE. Origin: T-3213 guarded a test with
# `[ "$(id -u)" -eq 0 ] && skip` — the suite runs as root here and in CI, so it
# skipped on every run that mattered, for as long as it existed.
#
# Add a skip clause to any bats verification line. `# skip` is the marker bats
# writes; counting it is the whole check:
#     timeout 300 bats <file> > /tmp/.out 2>&1 && ! grep -q "^not ok" /tmp/.out
#     test "$(grep -c '# skip' /tmp/.out)" -eq 0
# Two lines, because they answer different questions — "did anything fail" and
# "did everything run". If some skips are legitimate on your host (an optional
# dependency is genuinely absent), assert the COUNT you expect rather than zero,
# and say in the task why that number is right.
#
# Corpus-wide, the same check runs from `bin/fw test lint`
# (tools/bats-silent-skip-lint.py): static mode flags guards that are fixed for
# a deployment rather than probing an optional dependency, and `--tap FILE`
# reports the skips a real run actually fired.
#
# REHEARSING A LINE BY HAND DOES NOT REHEARSE THE GATE (T-2743). Your interactive
# shell has no pipefail. A line has returned 0 by hand and 141 under P-011, from
# the same directory, the same second. To rehearse for real:
#     bash -c 'set -o pipefail; <your verification line>'
#
# NOTE THE MISSING `-e` — it is not a typo (T-3203). This file used to prescribe
# `set -eo pipefail` here, which is NOT the gate: it adds errexit the gate does
# not have, so it FAILS lines the gate PASSES. Measured, 10 lines, 3 diverged:
#     line                            gate    set -eo (old)   set -o (this)
#     false; true                     PASS    FAIL  wrong     PASS  ok
#     cd /nonexistent; echo ok        PASS    FAIL  wrong     PASS  ok
#     grep -q MISS file; true         PASS    FAIL  wrong     PASS  ok
# The divergence is one-directional and that is the trap: the old rehearsal only
# ever fails lines the gate accepts, so it produces false REDS, and an author
# who "fixes" a line to satisfy it is fixing something that was never broken —
# while the line that actually is broken (`cmd1; cmd2` where cmd1 fails) passes
# both. Re-derive rather than trust this table — it is pinned, not asserted:
#     bats tests/unit/t3203_p011_gate_semantics.bats
#
# ── `cmd1; cmd2` IS JUDGED ONLY ON cmd2 (T-3203) ──────────────────────────────
#
# The gate runs each line as the CONDITION of an `if` (update-task.sh:1215), and
# POSIX suppresses errexit for a compound command in an `if` condition — through
# the subshell. So pipefail applies and `set -e` does not, and in a sequence only
# the LAST command's status reaches the verdict. `cd /nonexistent; echo ok` passes.
# 2,644 of 10,997 verification lines in this corpus contain `;` (re-derive with
# the query in docs/reports/T-3203-p011-gate-semantics.md).
#
# SAFE SHAPES — both verified biting, each against a passing control:
#   A. one command whose own status is the verdict (prefer this):
#        out=$(cmd 2>&1); echo "$out" | grep -q PAT && ! echo "$out" | grep -q BAD
#      the leading assignments are setup; the trailing `&&` chain is the verdict.
#   B. an explicit sub-shell, whose errexit the outer `if` cannot reach into:
#        bash -c 'set -eo pipefail; cmd1; cmd2'
#      use when you genuinely need every command in the sequence to count.
#
# The rule of thumb: put the assertion LAST, and make sure it is an assertion.
#
# Enforcement-baseline hint (L-398, T-1886): if you edited `.claude/settings.json`
# (added/removed/reorganised hooks), add `bin/fw enforcement baseline` to your
# Verification block. Otherwise the canonical hash diverges and `fw doctor`
# reports a FAIL ("Enforcement baseline CHANGED") that accumulates silently.
# Origin: T-1849/T-1730/T-1731 each added a legitimate hook without refreshing
# the baseline — FAIL sat for multiple sessions until T-1886 cleaned up.
#
# Vendored-path hint (T-3236, T-4419): if you edited bin/fw, lib/, agents/, policy/,
# web/, tools/ or .tasks/templates/, run `bin/fw vendor self` and add
#     bin/fw vendor self --check --task T-XXXX
# (your own task id). It checks only the files your commits changed, so another
# worker's uncommitted edit does not block your close; that drift is listed as
# "in flight, not this task". The whole-tree `--check` stays for audit/pre-push.
-->
python3 -m pytest tests/unit/test_approvals_state_contrast.py tests/unit/test_approvals_content_tokens.py tests/unit/test_approvals_style_tokens.py tests/unit/test_palette_contrast.py -q > /tmp/.t5556-out 2>&1 && grep -q passed /tmp/.t5556-out
grep -q -- "--wt-on-solid" web/static/css/foundations.css && ! grep -q "background:var(--wt-success-text); color:#fff" web/templates/_approvals_content.html
bin/fw vendor self --check --task T-5556
bin/fw watchtower current

## Visual Verification

Dark-mode crops per palette, `fw ux shots T-5556` (files in .context/visual/T-5556/). `pills` = verification card with GO + R:PASS; `bvp` = BVP Approve/Reject; `batch` = Complete N Ready Tasks; `unknown` = `?` pill card.

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| pills-slate-dark | GO / R:PASS pills | ok | ok | ok | |
| pills-linen-dark | GO / R:PASS pills | ok | ok | ok | |
| pills-stone-dark | GO / R:PASS pills | ok | ok | ok | |
| pills-paper-dark | GO / R:PASS pills | ok | ok | ok | |
| pills-bone-dark | GO / R:PASS pills | ok | ok | ok | |
| pills-console-dark | GO / R:PASS pills | ok | ok | ok | |
| bvp-slate-dark | Approve / Reject | ok | ok | ok | |
| bvp-linen-dark | Approve / Reject | ok | ok | ok | |
| bvp-stone-dark | Approve / Reject | ok | ok | ok | |
| bvp-paper-dark | Approve / Reject | ok | ok | ok | |
| bvp-bone-dark | Approve / Reject | ok | ok | ok | |
| bvp-console-dark | Approve / Reject | ok | ok | ok | |
| batch-slate-dark | Complete Ready Tasks | ok | ok | ok | |
| batch-linen-dark | Complete Ready Tasks | ok | ok | ok | |
| batch-stone-dark | Complete Ready Tasks | ok | ok | ok | |
| batch-paper-dark | Complete Ready Tasks | ok | ok | ok | |
| batch-bone-dark | Complete Ready Tasks | ok | ok | ok | |
| batch-console-dark | Complete Ready Tasks | ok | ok | ok | |
| unknown-slate-dark | ? pill | ok | ok | ok | |
| unknown-console-dark | ? pill | ok | ok | ok | |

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

**Symptom:** In dark mode, the solid GO / R:PASS / NO-GO / NO-REC / `?` pills and the green Approve / Complete buttons on /approvals had white text on a bright fill: 2.3–4.4:1 (slate GO 2.54, console 2.28, NO-REC info 2.77, muted `?` 2.56).

**Root cause:** T-5525/T-5540 made those fills use `--wt-*-text`, a token meant for coloured TEXT on the surface. The dark arm of foundations.css correctly resets every `--wt-*-text` to its bright base colour (text on a dark surface must be light), which flipped the fills to bright under the unchanged white ink. `--wt-muted` fills had the same flaw. One token served two jobs that need opposite values in dark mode. The fallback `?` pill on verification cards (pico muted text on the border colour) was below 4.5:1 in both modes (light 3.6–4.5, console dark 4.38).

**Why structurally allowed:** test_approvals_state_contrast.py resolved tokens from the light palette blocks only, so the dark arm's reset was never measured; the per-palette check covered half the modes it claimed to protect.

**Prevention:** The contrast test now builds each palette as the browser resolves it in dark mode (light block → generic dark arm with var() resolved → palette dark block) and measures every solid fill under its ink in both modes, plus a guard that no inline fill under white ink uses a `*-text` or `--wt-muted` token and that the dark arm never resets a `*-solid` token. A bite test recomputes the reviewer's dark-mode finding on the pre-fix markup (38 reds on the pre-fix stylesheet).

## Evolution

<!-- Non-arc task: left empty. -->

## Recommendation

**Recommendation:** GO
**Rationale:** Solid fills now have their own tokens (`--wt-success|danger|info|muted-solid` with `--wt-on-solid` ink), defined per palette and untouched by the dark arm, so every solid pill and green button on http://192.168.10.107:3000/approvals clears 4.5:1 in light and dark in all six palettes. The contrast test failed 38 checks on the pre-fix code and passes 156 checks across the four approvals/palette test files now. Light-mode colours are unchanged (solid values equal the light `*-text`/muted values that T-5525 already verified), except the verification-card `?` pill, which moves from a faint grey-on-border pill (below AA) to the same grey solid pill the inception cards use.
**Evidence:**
- tests/unit/test_approvals_state_contrast.py: dark-mode resolver plus 6 new checks; 135 passed (pre-fix: 38 failed)
- Dark crops per palette in .context/visual/T-5556/ (pills, bvp, batch, unknown × widths 1024/1440/1920)
- Watchtower restarted; `bin/fw watchtower current` exits 0
- Not fixed here, out of scope: the "N more verifications" summary (white on `--wt-accent`, `_approvals_content.html:774`) is below AA in console dark and bone light; text-on-surface `*-text` in dark mode is not measured (linen `--wt-danger` on the dark surface ≈ 3:1)

## Decisions

### 2026-12-05 — solid-fill tokens vs. flipping ink in dark mode
- **Chose:** new `--wt-*-solid` fill tokens + `--wt-on-solid` ink, literal hex per palette, not reset by the dark arm
- **Why:** keeps one meaning per token (text-on-surface vs fill-under-ink); dark fills under white ink read as the same state in both modes; one place per palette to tune
- **Rejected:** flipping pill ink to dark in dark mode (needs per-palette dark ink and bright fills, more glare); defining solid as `var(--wt-*-text)` (custom properties resolve on the same element as the dark arm, so it would inherit the bright reset)

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-05T00:00:35Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5556-approvals-dark-mode-solid-verdict-pills-.md
- **Context:** Initial task creation

### 2026-12-05T00:01:43Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-05T00:21:00Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-8eec1806
- **Timestamp:** 2026-12-05T00:21:19Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
