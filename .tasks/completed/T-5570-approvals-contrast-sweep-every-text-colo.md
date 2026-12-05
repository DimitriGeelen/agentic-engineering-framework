---
id: T-5570
name: "/approvals contrast sweep: every text colour against its background, every
  palette and mode, fixed in one pass"
description: >
  T-2026 has gone amber/red four times on /approvals contrast, each round naming the
  next two elements (T-5525, T-5540, T-5556, T-5568); it has used 3 of 5 counted review
  rounds. Latest (2026-12-05): the All filter button (web/templates/_approvals_content.html:666-669,
  palette accent as 12 px text: 3.0-3.8:1 in bone light, paper/slate/stone/linen dark)
  and the stale-age label (:810, text drawn in the fill token --wt-warn, 1.7-2.9:1
  on light). T-5568's worker also measured --wt-info-text, --wt-accent-text and --wt-success-text
  below 4.5:1 in several dark palettes. Stop fixing two at a time: (1) a test that
  enumerates EVERY colour/background token pair used for text, badges, pills, buttons,
  labels and tags in web/templates/approvals.html and _approvals_content.html (inline
  styles and classes), for all six palettes in light and dark, and asserts >= 4.5:1
  (>= 3:1 only for text >= 18 px or bold >= 14 px, stated per case); (2) fix every
  failure through the palette tokens in web/static/css/foundations.css (text tokens
  separate from fill tokens), never per-element overrides; (3) fw ux shots crops for
  the states the reviewer has not seen: NO-GO and NO-REC verdict pills, arc-closure
  pills, [HIGH]/[MED]/[LOW] severity tags, the filter row, the stale-age label, in
  every palette and mode, into T-2026's Visual Verification (from a fixture page state
  if the live page has none). Then the parent re-judges T-2026.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [bug, ui]
components: [tests/unit/test_approvals_content_tokens.py, tests/unit/test_approvals_state_contrast.py, tests/unit/test_approvals_style_tokens.py, web/static/css/foundations.css, web/templates/_approvals_content.html, web/templates/_origin_badge.html, web/templates/approvals.html]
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
created: 2026-12-05T11:17:54Z
last_update: 2026-12-05T18:33:50Z
date_finished: 2026-12-05T11:30:58Z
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
  - ts: '2026-12-05T11:18:18Z'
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
  - ts: '2026-12-05T11:30:27Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (7-fabric-paths, 729-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=365,acs=8)
    rubric_sha: e4a00f38e801
date_finalised: 2026-12-05T18:33:50Z
---

# T-5570: /approvals contrast sweep: every text colour against its background, every palette and mode, fixed in one pass

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** T-2026's reviewer has gone amber/red four times on /approvals contrast (T-5525, T-5540, T-5556, T-5568), each round naming two more elements. The 2026-12-05 round named the All filter button (accent as 12 px text, 3.0-3.8:1) and the stale-age label (fill token --wt-warn as text, 1.7-2.9:1); T-5568's worker also measured --wt-info-text, --wt-accent-text and --wt-success-text under 4.5:1 in several dark palettes.

**Problem / hypothesis:** Each round fixed only the elements named, and the contrast test only measured those. The remaining failures share two causes: templates draw text in fill tokens (--wt-warn, --wt-accent), and the dark arm resets every *-text token to its fill colour, which is not checked against the dark surfaces.

**Goal:** One test that enumerates every text colour/background pair on /approvals (both templates, inline styles and classes), in all six palettes, light and dark; every failure fixed through the palette tokens in foundations.css.

**Expected outcome:** The test is green for every pair, so the reviewer's next round has nothing left to name; future text-in-fill-token regressions on /approvals fail the test.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] A sweep test enumerates every text colour/background pair in approvals.html (style block) and _approvals_content.html (inline styles, per Jinja branch), for 6 palettes x light/dark, asserting >= 4.5:1 (3:1 only where the element is large/bold, stated per case)
- [x] The sweep test fails on the pre-fix stylesheet/templates (reproduction) and passes after the fix
- [x] Every fix goes through palette tokens in web/static/css/foundations.css or swaps a fill token for its *-text token in the template; no per-element hex overrides
- [x] Existing contrast tests (test_approvals_state_contrast.py, test_palette_contrast.py, test_theme_toggle_contrast.py) stay green
- [x] Visual Verification crops (fw ux shots) of pills, tags, filter row and stale-age label in each palette, dark mode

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
- [x] [REVIEW] Approvals page pills, tags, filter row and stale-age label read clearly in every palette, light and dark
  **Steps:**
  1. Open http://192.168.10.107:3000/approvals and toggle dark mode (moon button, top right); switch palettes under Settings / Appearance to look beyond the current one
  2. Look at the verdict pills (GO / NO-GO / NO-REC / DEFER / ?), the R:PASS / R:FAIL badges, the filter row above Human Acceptance Criteria (All, GO, DEFER, NO-GO, NO-REC, ?, Review, Rubber-stamp, Stale) and the age label (e.g. "12d ⚠") on stale cards
  3. For states the live queue does not show, open the crops in `.context/visual/T-5570/` (one PNG per palette, mode and width, rendered from the real template with fixture data)
  **Expected:** every label is easy to read on its background; links and the All button no longer look faded in dark mode; the stale age label is a readable amber, not pale yellow
  **If not:** note palette, mode and element; the sweep test `tests/unit/test_approvals_contrast_sweep.py` names the token to adjust
  **Reviewer verdict:** green V-20261205-647e38ea — reviewer-judge-t-5570-r5-antigravity-6e35bb5263c0:antigravity (rung rung-5-panel:antigravity), digest 2ca95b136ef8; dispatch judge-t-5570-r5-antigravity-6e35bb5263c0; evidence: .context/reviews/evidence/T-5570/AC1-judge-t-5570-r5-antigravity-6e35bb5263c0.md, .context/reviews/evidence/T-5570/01-approvals-palette-slate-mode-light-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/02-approvals-palette-slate-mode-dark-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/03-approvals-palette-linen-mode-light-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/04-approvals-palette-linen-mode-dark-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/05-approvals-palette-stone-mode-light-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/06-approvals-palette-stone-mode-dark-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/07-approvals-palette-paper-mode-light-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/08-approvals-palette-paper-mode-dark-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/09-approvals-palette-bone-mode-light-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/10-approvals-palette-bone-mode-dark-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/11-approvals-palette-console-mode-light-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/12-approvals-palette-console-mode-dark-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/slate-light@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/slate-light@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/slate-light@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/slate-dark@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/slate-dark@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/slate-dark@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/linen-light@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/linen-light@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/linen-light@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/linen-dark@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/linen-dark@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/linen-dark@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/stone-light@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/stone-light@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/stone-light@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/stone-dark@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/stone-dark@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/stone-dark@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/paper-light@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/paper-light@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/paper-light@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/paper-dark@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/paper-dark@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/paper-dark@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/bone-light@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/bone-light@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/bone-light@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/bone-dark@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/bone-dark@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/bone-dark@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/console-light@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/console-light@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/console-light@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/console-dark@1024-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/console-dark@1440-judge-t-5570-r5-antigravity-6e35bb5263c0.png, .context/reviews/evidence/T-5570/console-dark@1920-judge-t-5570-r5-antigravity-6e35bb5263c0.png; ledger .context/reviews/verdicts.jsonl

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
python3 -m pytest tests/unit/test_approvals_contrast_sweep.py tests/unit/test_approvals_state_contrast.py tests/unit/test_palette_contrast.py tests/unit/test_theme_toggle_contrast.py tests/unit/test_approvals_content_tokens.py tests/unit/test_approvals_style_tokens.py tests/unit/test_approvals_expand_overflow.py tests/web/test_inception_verdict_render.py -q > /tmp/.t5570 2>&1 && grep -q passed /tmp/.t5570 && ! grep -q failed /tmp/.t5570
grep -q -- "--pico-primary: var(--wt-accent-text);" web/static/css/foundations.css && grep -q -- "--pico-muted-color: var(--wt-muted-text);" web/static/css/foundations.css
! grep -q "is_stale %}var(--wt-warn){%" web/templates/_approvals_content.html
bin/fw vendor self --check --task T-5570
bin/fw watchtower current

## Visual Verification

Crops (`fw ux shots`, crop `#fixture`) of /approvals rendered from the real `_approvals_content.html` with fixture data (`tests/fixtures/t5570_approvals_states.py`): inception GO/NO-GO/DEFER/? pills, arc-closure CLOSE/KEEP-OPEN/NO-GO/DEFER/BLOCKED pills, [HIGH]/[MED]/[LOW]/[?] severity tags, the full filter row, verdict pills incl. NO-REC, R:PASS/R:FAIL, and the stale-age label. PNGs: `.context/visual/T-5570/<palette>-<mode>@<width>.png`.

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| slate-light | pills, tags, filter row, stale label | ok | ok | ok | |
| slate-dark | pills, tags, filter row, stale label | ok | ok | ok | |
| linen-light | pills, tags, filter row, stale label | ok | ok | ok | |
| linen-dark | pills, tags, filter row, stale label | ok | ok | ok | |
| stone-light | pills, tags, filter row, stale label | ok | ok | ok | |
| stone-dark | pills, tags, filter row, stale label | ok | ok | ok | |
| paper-light | pills, tags, filter row, stale label | ok | ok | ok | |
| paper-dark | pills, tags, filter row, stale label | ok | ok | ok | |
| bone-light | pills, tags, filter row, stale label | ok | ok | ok | |
| bone-dark | pills, tags, filter row, stale label | ok | ok | ok | |
| console-light | pills, tags, filter row, stale label | ok | ok | ok | |
| console-dark | pills, tags, filter row, stale label | ok | ok | ok | |

## RCA

**Symptom:** T-2026's reviewer found new /approvals contrast failures four rounds running (stale-age label 1.7-2.9:1, All button and links 3.0-3.8:1, info/accent/success text under 4.5:1 in dark palettes).

**Root cause:** Two token gaps. (1) Text was drawn in fill tokens: the stale label in --wt-warn, and the Pico bridge mapped --pico-primary (link and outline-button text) and --pico-muted-color to the fill tokens --wt-accent / --wt-muted. (2) The generic dark arm resets every *-text token to its fill colour, too dark on the warm and paper dark surfaces; no palette set its own dark text values except danger.

**Why structurally allowed:** Each contrast test measured the elements a reviewer had named, by selector. The T-5540 inline scanner split style attributes on Jinja tags, so a branch inside a property value (`color:{% if %}var(--wt-warn){% else %}…`) was never seen, and outline buttons with no inline colour were not modelled. The dark-mode model also resolved var() before the cascade (wrong for console dark).

**Prevention:** `tests/unit/test_approvals_contrast_sweep.py` enumerates instead of naming: every colour in the <style> block, every inline style branch (including branches inside a value, and ternaries), outline buttons, against bg, surface, sunken panel and every container tint, 6 palettes x 2 modes. A new text colour on /approvals that misses 4.5:1 fails it without anyone naming the element.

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

## Recommendation

<!-- T-2945: same shape as inception.md's block — the gate that reads it
     (audit_inception_recommendation, lib/task-audit.sh:117) is shared, so the
     shape is copied rather than reinvented.

     REQUIRED once this task reaches partial-complete: Agent ACs done, at least
     one `### Human` AC still unticked. `lib/review.sh:205-211` (T-2421) BLOCKS
     `fw task review` emission for build/refactor/test/decommission tasks in that
     state with no substantive block here — the operator would otherwise open
     /review/<id> to a blank Recommendation card and be asked to approve a form.

     Not required while every Human AC is ticked or the task has none: the gate
     only fires on the partial-complete transition. It is here from the start so
     you write it while you still have the evidence, not when the gate refuses.

     Format (the parser wants the `**Recommendation:**` line at the start of a
     line; a leading `-` or `*` bullet is also accepted):
     **Recommendation:** GO / NO-GO / DEFER
     **Rationale:** Why (cite evidence — what shipped, what was proven, what remains)
     **Evidence:**
     - Finding 1
     - Finding 2

     DEFER is for evidence gaps, not confidence gaps (CLAUDE.md §Presenting Work
     for Human Review). If the artefact is complete and you still don't want to
     commit, that is a calibration failure — recommend GO or NO-GO.
-->

**Recommendation:** GO
**Rationale:** The sweep measures every text/background pair on the approvals page (http://192.168.10.107:3000/approvals) in all 12 palette/mode combinations and is green; on the pre-fix files it failed all 12. Every fix is a token change in foundations.css or a swap from a fill token to its text token in the template. What remains is a human look at the result; then the parent re-judges T-2026.
**Evidence:**
- `tests/unit/test_approvals_contrast_sweep.py`: 16 passed (12 palette/mode sweeps + 4 guards); on the pre-fix files: 12 failed
- 120 colour cases measured against bg, surface, sunken panel and 4 container tints
- Neighbouring contrast and token tests: 203 passed
- 36 crops in `.context/visual/T-5570/` (12 palette/mode x 3 widths)

## Decisions

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

### 2026-12-05 — fix link/outline/muted text in the Pico bridge, not per template
- **Chose:** re-point `--pico-primary`, `--pico-primary-underline`, `--pico-primary-hover` and `--pico-muted-color` at text tokens (`--wt-accent-text`, new `--wt-muted-text`); fills and borders keep `--wt-accent` / `--wt-muted`.
- **Why:** the All button and every link draw in --pico-primary; fixing the token fixes them everywhere and keeps text and fill tokens separate.
- **Rejected:** inline `color:` on each outline button and link (per-element overrides; the next element would fail again). Accepted side effect: links and muted text on every Watchtower page get the same legible values.

### 2026-12-05 — token values by minimal lightness shift
- **Chose:** each failing *-text token moved in HLS lightness only (darker on light, lighter on dark) by the smallest step that clears 4.6:1 (3.1:1 for large text) on every background the sweep measures; hue kept.
- **Why:** smallest visible change, with a 0.1 margin over the threshold for rounding.

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-05T11:17:54Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5570-approvals-contrast-sweep-every-text-colo.md
- **Context:** Initial task creation

### 2026-12-05T11:18:16Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-05T11:30:58Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-9678fb4c
- **Timestamp:** 2026-12-05T11:31:27Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
