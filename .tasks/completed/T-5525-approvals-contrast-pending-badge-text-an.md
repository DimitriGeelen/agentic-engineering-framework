---
id: T-5525
name: "/approvals contrast: PENDING badge text and console-palette Approve/Reject/stat
  colours below 4.5:1"
description: >
  Reviewer panel on T-2025 AC#1 (2026-12-04, red, two vendors agree, 12 full-page
  captures, one per palette): PENDING badge text is 1.6-2.5:1 on its tint in all five
  palettes; console palette (light page): stat values cyan #67e8f9 1.45:1 and green
  #22c55e 2.28:1, Approve white-on-#22c55e 2.28:1, Reject #f87171 2.61:1. Approve/reject
  distinction itself is clear. Fix with semantic tokens (darker warning text token;
  console light-mode variants or dedicated safety colours for approve/reject), >=4.5:1
  for text, measured in a test per palette; then re-judge T-2025.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [bug, ui]
components: [tests/unit/test_approvals_state_contrast.py, 
      tests/unit/test_approvals_style_tokens.py, web/static/css/foundations.css, 
      web/templates/approvals.html]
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
created: 2026-12-04T12:56:44Z
last_update: 2026-12-04T21:36:38Z
date_finished: 2026-12-04T13:12:05Z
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
  - ts: '2026-12-04T12:57:37Z'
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
  - ts: '2026-12-04T13:15:28Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 5
      tier: 2
      effort: 8
    rationale: blast_radius=5 (4-components-medium-blast); tier=2 
      (workflow:build); effort=8 (lines=366,acs=7)
    rubric_sha: e4a00f38e801
date_finalised: 2026-12-04T21:36:38Z
---

# T-5525: /approvals contrast: PENDING badge text and console-palette Approve/Reject/stat colours below 4.5:1

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** The reviewer panel on T-2025 AC#1 (2026-12-04, verdict red, two vendors agree, 12 full-page captures of /approvals, one per palette) measured text contrast on /approvals. PENDING badge text measured 1.6-2.5:1 on its tint in all five palettes. The console palette (light page) measured stat values in cyan #67e8f9 at 1.45:1 and green #22c55e at 2.28:1, the Approve button (white on #22c55e) at 2.28:1, and Reject #f87171 at 2.61:1.

**Problem / hypothesis:** The PENDING badge draws its text in `--wt-warn`, an amber chosen as a fill colour, and amber is too light to be text on a light page. The console palette defines its state tokens (`--wt-success/--wt-danger/--wt-info`) with dark-mode neon values, and those values are also used on its light page, where they are too pale for text or for white button labels.

**Goal:** Every text use of these state colours on /approvals reaches WCAG AA (4.5:1) in every palette, fixed in the semantic tokens (web/static/css/foundations.css), not with per-element overrides. Approve and Reject must stay clearly distinct.

**Expected outcome:** A test computes contrast from the token values for the PENDING badge text on its tint and for the console approve/reject/stat colours, per palette, and requires >= 4.5:1. It fails on the old values and passes on the new ones. T-2025 can then be judged again.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] A unit test computes WCAG contrast from the foundations.css tokens: PENDING badge text on its tint (on the page surface) and console-palette approve label, reject colour and stat colours, per palette, each >= 4.5:1; it fails against the pre-fix token values
- [x] The fix is made in the palette/semantic tokens in web/static/css/foundations.css (plus at most the badge rule using a semantic text token), with no per-element colour overrides
- [x] Approve (success hue) and Reject (danger hue) stay different hues in every palette, checked in the same test
- [x] Tests that import or read foundations.css / approvals.html stay green; vendored copies in sync; Watchtower restarted and current

### Human
- [x] [REVIEW] The Approvals page reads cleanly in every palette: PENDING badge, Approve/Reject buttons and stat numbers are easy to read, and Approve vs Reject is still unmistakable
  **Steps:**
  1. Open http://192.168.10.107:3000/settings/appearance and choose the slate palette (light mode).
  2. Open http://192.168.10.107:3000/approvals and look at the PENDING badges, the Approve and Reject buttons and the coloured numbers in the summary bar.
  3. Repeat steps 1-2 for linen, stone, paper, bone and console.
  4. In console, also switch to dark mode once and check the page still has its green-on-dark look.
  **Expected:** All of that text reads without effort in every palette; Approve is a solid green button with white text, Reject a red outlined button; console dark mode looks as before.
  **If not:** Note the palette, the element and what is hard to read; the colour lives in the matching `--wt-*-text` token in web/static/css/foundations.css.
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
  **Reviewer verdict:** green V-20261204-029c5adc — reviewer-judge-t-5525-r3-fix-6f9e343a36d7:antigravity (rung rung-3-termlink-single-reviewer), digest 7af8804959b2; dispatch judge-t-5525-r3-fix-6f9e343a36d7; evidence: .context/reviews/evidence/T-5525/AC1-judge-t-5525-r3-fix-6f9e343a36d7.md, .context/reviews/evidence/T-5525/01-settings-appearance-palette-slate-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/02-approvals-palette-slate-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/03-settings-appearance-palette-slate-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/04-approvals-palette-slate-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/05-settings-appearance-palette-linen-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/06-approvals-palette-linen-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/07-settings-appearance-palette-linen-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/08-approvals-palette-linen-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/09-settings-appearance-palette-stone-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/10-approvals-palette-stone-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/11-settings-appearance-palette-stone-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/12-approvals-palette-stone-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/13-settings-appearance-palette-paper-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/14-approvals-palette-paper-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/15-settings-appearance-palette-paper-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/16-approvals-palette-paper-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/17-settings-appearance-palette-bone-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/18-approvals-palette-bone-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/19-settings-appearance-palette-bone-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/20-approvals-palette-bone-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/21-settings-appearance-palette-console-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/22-approvals-palette-console-mode-light-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/23-settings-appearance-palette-console-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/24-approvals-palette-console-mode-dark-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/pending-card@1024-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/pending-card@1440-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/pending-card@1920-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/summary@1024-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/summary@1440-judge-t-5525-r3-fix-6f9e343a36d7.png, .context/reviews/evidence/T-5525/summary@1920-judge-t-5525-r3-fix-6f9e343a36d7.png; ledger .context/reviews/verdicts.jsonl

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
python3 -m pytest tests/unit/test_approvals_state_contrast.py tests/unit/test_approvals_style_tokens.py tests/unit/test_palette_contrast.py -q > /tmp/.t5525-v1 2>&1 && grep -q passed /tmp/.t5525-v1
python3 -m pytest tests/unit/test_approvals_content_tokens.py tests/unit/test_appearance_validation.py tests/unit/test_cockpit_inline_tokens.py tests/unit/test_cockpit_status_pills.py tests/unit/test_arcs_pages_tokens.py -q > /tmp/.t5525-v2 2>&1 && grep -q passed /tmp/.t5525-v2
grep -q -- "--wt-warn-text" web/static/css/foundations.css && grep -q "color: var(--wt-warn-text)" web/templates/approvals.html
bin/fw vendor self --check --task T-5525
bin/fw watchtower current

## Visual Verification

Shots in `.context/visual/T-5525/` (`fw ux shots T-5525 summary=@… pending-card=@…`, live palette at capture time, 2026-12-04). Per-palette contrast is measured in tests/unit/test_approvals_state_contrast.py, because switching palette in a capture would change the operator's saved appearance setting.

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| pending-card | PENDING badge | ok | ok | ok | dark amber text on its tint |
| pending-card | Approve button | ok | ok | ok | white on darker green |
| pending-card | Reject button | ok | ok | ok | red outline and text |
| summary | stat values | ok | ok | ok | |

## RCA

**Symptom:** On /approvals the PENDING badge text was 1.6-2.7:1 on its tint in every palette, and in the console palette (light page) the Approve label, Reject text and stat numbers were 1.45-2.8:1 (reviewer panel on T-2025 AC#1, 2026-12-04).

**Root cause:** The state tokens `--wt-success/warn/danger/info` were authored as fill colours (tints, borders, stripes) and then reused as text colours and as the fill under a white label. Mid-tone amber, emerald and the console neons are fine as fills and too light as text on a light surface. The console palette also kept its dark-page accent (#22c55e) on its light page.

**Why structurally allowed:** The only contrast guard (tests/unit/test_palette_contrast.py, T-2007) checked one pair per palette, accent-ink on accent. Nothing checked a state colour used as text, so T-2025 re-pointed the page at the tokens with no contrast check, and the gap surfaced only at the render review.

**Prevention:** tests/unit/test_approvals_state_contrast.py reads the actual approvals.html rules, resolves each colour from the light palette blocks and requires >= 4.5:1 per palette for every state text use on the page. foundations.css now separates fill tokens from `--wt-*-text` tokens and says which to use for text.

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

**Recommendation:** GO
**Rationale:** Every state colour drawn as text on the Approvals page now clears WCAG AA 4.5:1 on its background in all six palettes (light mode), measured by a test that reads the real rules. The fix is in the palette tokens (new `--wt-*-text` tokens, console light accent darkened), not per-element overrides. Dark mode keeps its previous colours. Approve and Reject keep green and red hues. What remains is the visual check, and re-judging T-2025.
**Evidence:**
- tests/unit/test_approvals_state_contrast.py: 87 checks, 59 failed on the old values, all pass now (PENDING badge was 1.64-2.73:1 and is now 4.6:1 or higher; slate approve label was 2.54:1 and is now 5.48:1; console cyan stat was 1.45:1 and is now 5.36:1)
- Older token tests updated and green; Playwright approvals/theme/appearance tests 9 passed; changed-range unit suite 40/40 files green; `fw test invariants` green
- Live capture after the Watchtower restart: http://192.168.10.107:3000/approvals (PENDING badge readable, Approve solid green, Reject red outline). Cycle palettes at http://192.168.10.107:3000/settings/appearance
- Not covered: the small AGENT origin badge and other pages that use `--wt-*` as text (the test covers the Approvals page only)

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

## Decisions

### 2026-12-04 — separate text tokens instead of darkening the fill tokens
- **Chose:** add `--wt-success-text/warn-text/danger-text/info-text/accent-text` per light palette (dark mode resets each to its base token), and darken only the console palette's light accent (#22c55e/#06140b restored in console dark).
- **Why:** `--wt-warn` is also Pico's `<mark>` background with dark text over it, and the base tokens drive tints and borders across many pages; darkening them in place would have changed every page. Text tokens fix the text uses on /approvals and leave fills alone.
- **Rejected:** darkening `--wt-*` in place (site-wide side effects, mark backgrounds too dark); per-element hex overrides in approvals.html (what T-2025 removed).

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

### 2026-12-04T12:56:44Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5525-approvals-contrast-pending-badge-text-an.md
- **Context:** Initial task creation

### 2026-12-04T12:57:34Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-04T13:12:05Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-77ed4e38
- **Timestamp:** 2026-12-04T13:12:28Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
