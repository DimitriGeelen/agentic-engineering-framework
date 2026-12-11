---
id: T-5725
name: "Screenshot capture shape slice 2: fw ux shots segments tall pages at capture
  (segments + manifest, never the full-page file) and crops to the checked element
  by default, keeping one full-page pass at one width"
description: >
  T-5723 GO (operator 2026-12-11: "go ahead with the three build slices"). Spec: docs/reports/T-5723-screenshot-storage.md
  (brief, measurements, outside consultation synthesis).

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: []
components: [agents/ux-review/ux_shots.py, bin/fw, lib/config.sh, web/blueprints/config.py]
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
created: 2026-12-11T15:40:48Z
last_update: 2026-12-11T17:09:52Z
date_finished: 2026-12-11T17:09:52Z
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
  - ts: '2026-12-11T15:44:09Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 3
      D2: 0
      D3: 0
      D4: 0
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=3 (body:test-or-audit-check); D2=0 (no-signal); D3=0 
      (no-signal); D4=0 (no-signal); F-RECALL=2 (body:lightly-promoted); 
      F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 
      (no-signal)
    rubric_sha: e4a00f38e801
cost_estimate_proposed:
  - ts: '2026-12-11T15:44:13Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (3-fabric-paths, 732-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=306,acs=7)
    rubric_sha: e4a00f38e801
---

# T-5725: Screenshot capture shape slice 2: fw ux shots segments tall pages at capture (segments + manifest, never the full-page file) and crops to the checked element by default, keeping one full-page pass at one width

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** operator 2026-12-11, inception T-5723 GO, slice 2 of 3. Census: 112 of 848 captures are taller than 4000 px and hold 224 of 297 MB (~75%); one was 95 megapixels (docs/reports/T-5723-screenshot-storage.md).

**Problem / hypothesis:** `fw ux shots` writes a full-page PNG at every width (agents/ux-review/ux_shots.py `capture()`, `page.screenshot(..., full_page=True)`) and keeps it as the working copy; the evidence store then cuts it into viewport-height WebP segments (lib/evidence_store.py `put_page`), but a review seat sees at most 20 images, so most of a very tall page is stored and never reviewed. All three outside seats: segment at capture, never write the full-page file, keep one full-page pass at one width, never truncate silently.

**Goal:** captures cost bytes only for what a review can see, without hiding layout defects.

**Expected outcome:** a tall page is captured as segments at capture time, full height at one width and a bounded band at the others unless a crop step says otherwise; anything not captured is named in the manifest and the output; review and Visual Verification gates still pass on existing tasks.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] `fw ux shots` no longer writes a full-page image: each width is captured as viewport-height segments (clip per band) straight into the evidence store, with the manifest recording offsets and total page height; no single written image exceeds the store's MAX_SIDE — evidence: `shoot_bands`/`capture` in agents/ux-review/ux_shots.py; test_t5725 `test_tall_page_is_bands_never_a_full_page_file` (every PNG and segment ≤ 1000 px tall); live /approvals: 67 segments, store entry has `page_height` and per-segment top/bottom
- [x] Full page height is captured at one width only (a registry config key, default 1440); other widths capture the top band up to a cap (a registry key, default 2 segments) unless the steps file ends in a crop step, which applies at every width as today — evidence: UX_SHOT_FULL_WIDTH / UX_SHOT_BAND_SEGMENTS in lib/config.sh + web/blueprints/config.py, wired in bin/fw; live /approvals 1440: 63 bands (full), 1024/1920: 2 bands; `test_crop_still_crops_at_every_width`
- [x] When a page is cut short, the capture output and the manifest say so (state, width, captured vs total height) — never silent; a page taller than what one review seat can receive (the existing 20-image cap) is reported with the crop-step hint, as segment_report does today — evidence: live run printed `CUT SHORT — approvals@1024: captured the top 2,000 of 68,071 px` and the 63-segment seat-cap WARNING; manifest `cut_short` list; horizontal overflow also reported (`OVERFLOW`, `overflow_x_px`)
- [x] Existing review consumers still work: the judge evidence path, `fw reviewer judge --dry-run` on a render task with a Visual Verification table, and the check-visual-verification gate; their suites stay green (name each suite and its counts in the task) — evidence: `bin/fw reviewer judge T-5725 --dry-run` rc 0, cites the 3 store blobs; 93 consumer Python test files 1470 passed / 0 failed / 0 skipped (before the scroll fix), ux_shots + new suites 117 passed after it; bats t4212 (5), t4213_visual_checklist (10), t5632_visual_gate_scoped_focus (7) = 22 ok, t4381 (9) + t4916 (8) ok
- [x] Regression tests with a fixture page taller than the cap: segments written, no full-page file, cut-short reported; a crop step still crops at every width; `tests/lint/config-registry-parity.bats` green; `bin/fw vendor self --check --task T-5725` clean — evidence: tests/unit/test_t5725_capture_bands.py 13 passed, 0 skipped (real Chromium); parity 3 ok; vendor check "in sync"

### Human
- [x] [REVIEW] The Watchtower configuration page shows the two new screenshot settings with readable help text
  **Steps:**
  1. Open http://192.168.10.107:3000/config
  2. Find the rows for `UX_SHOT_FULL_WIDTH` and `UX_SHOT_BAND_SEGMENTS`
  3. Read each row's default value and help text
  **Expected:** Both rows are present, `UX_SHOT_FULL_WIDTH` with default 1440 and `UX_SHOT_BAND_SEGMENTS` with default 2. The first help text says it is the one width shot at full page height. The second says how many 1000 px bands are shot at the other widths and that a cut is named in the output and the manifest. Both rows' layout matches the neighbouring rows and nothing is cut off.
  **If not:** Note what is missing or misrendered (row absent, text cut off); the entries live in web/blueprints/config.py and lib/config.sh.
  **Evidence (producer, 2026-12-11):** Visual Verification state `config` shot with a steps file cropping to these two rows (`.context/visual/T-5725/config.steps.yaml`, crop step), one shot per width; Watchtower restarted first and `bin/fw watchtower current` passes.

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
  **Reviewer verdict:** green V-20261211-c121c2f3 — reviewer-judge-t-5725-r3-711a87c04287:reviewer (rung rung-3-termlink-single-reviewer), digest b0a8e183682d; dispatch judge-t-5725-r3-711a87c04287; evidence: .context/reviews/evidence/T-5725/AC1-judge-t-5725-r3-711a87c04287.md, .context/reviews/evidence/blobs/56f292a363d2e82729842789b37c290a6883e40b6247c2a55af59b7b26cd3604.webp, .context/reviews/evidence/blobs/dcdf7935cf4fc67192b067280ea51c49a8fcc088f782eae49ab536d0c8332696.webp, .context/reviews/evidence/blobs/cfdde175ea157e78840864ade9554011a6d8019027625f90318d9a60803b7e2f.webp, .context/reviews/evidence/blobs/574708a231ffaab05ab4b5da26ea76c96cdfbd91e9bae4876aa9c22ed34dd30f.webp, .context/reviews/evidence/blobs/79ec682834743ad0d2c6f24d7ab195611530e266f3a7ea8e1cd0d1f679c1a1a9.webp, .context/reviews/evidence/blobs/f90efe333641fb677ab24f77053d04823683dddbe892e8321f9fa38604eb7fb5.webp, .context/reviews/evidence/blobs/759b0b36edd12ca16baebafbe34759079e899d48e1f08129225c3015c4c16b6d.webp, .context/reviews/evidence/blobs/5d72e51ec36c9b149f6cab39277ead13adc2b1a0c2748af24ed98eaf8645eea2.webp, .context/reviews/evidence/blobs/f909a71a0de03ad5bf140242fe6529b43b6a4d86e10b52d71c6c0bc5c52b30d9.webp, .context/reviews/evidence/blobs/e3ba9041bb743536964cfbc16de12ff2e9c49abaac0a56832d1d4f4e643c6815.webp, .context/reviews/evidence/blobs/da6e7eaf380288a534d35993db16f316c1b7325d241d101e7d2688c8a55146f3.webp, .context/reviews/evidence/blobs/e64467c9508ce547ca5cd60e2c52067cfc7a60e1ad9c741d7b50506bca7d7d2d.webp, .context/reviews/evidence/blobs/9d617f05ff03912786cd5ef6ec549821b7b8a46c535969ab659a13de180a9a32.webp, .context/reviews/evidence/blobs/ffbc1fced8c8ef647062a9e58c507c29a40d907eae5dc0aea4eda3cc7ac583a5.webp, .context/reviews/evidence/blobs/795327ab3ea8805b2909d34bee4c334db9e342ced40f62b2e7bfbd7177ea2648.webp, .context/reviews/evidence/blobs/c6f72b29612c2c156b7dececffe8b58c4eadc78a8b2704518e908d79a152838b.webp, .context/reviews/evidence/blobs/f77a42f2b273218e287aee207aac9c12b081a3d7637ed565db33bb3112e3d82b.webp, .context/reviews/evidence/blobs/bedf44df5974bf4d38d94f8c1a9ca198b5d0c5698b2c00e2ea0b2deb06f9c56d.webp, .context/reviews/evidence/blobs/5c9dda961bac6229b8a636b154bc5d8be0163d4a677ef38d5bcb29b4dbc338c9.webp; ledger .context/reviews/verdicts.jsonl

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| config | UX_SHOT_FULL_WIDTH and UX_SHOT_BAND_SEGMENTS rows (defaults 1440 and 2, help text) | ok | ok | ok | producer's observation: both rows present with their defaults; help text wraps within its cell at every width, nothing cut off |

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

bin/fw watchtower current
python3 -m pytest tests/unit/test_t5725_capture_bands.py -q -rs > /tmp/.t5725-new 2>&1 && grep -q "13 passed" /tmp/.t5725-new && ! grep -qi "skipped" /tmp/.t5725-new
python3 -m pytest tests/unit/test_ux_shots.py tests/unit/test_t4391_ux_steps.py tests/unit/test_t5662_store_captures.py tests/unit/test_t5686_seat_attach_cap.py tests/unit/test_t5173_oversized_evidence.py -q > /tmp/.t5725-ux 2>&1 && grep -q " passed" /tmp/.t5725-ux && ! grep -qE "failed|error" /tmp/.t5725-ux
timeout 300 bats tests/unit/t4212_ux_shots.bats tests/unit/t4213_visual_checklist.bats tests/unit/t5632_visual_gate_scoped_focus.bats > /tmp/.t5725-bats 2>&1 && ! grep -q "^not ok" /tmp/.t5725-bats
test "$(grep -c '# skip' /tmp/.t5725-bats)" -eq 0
timeout 300 bats tests/lint/config-registry-parity.bats > /tmp/.t5725-parity 2>&1 && ! grep -q "^not ok" /tmp/.t5725-parity
bin/fw vendor self --check --task T-5725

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

## Decisions

### 2026-12-11 — what sits at the convention path `.context/visual/<task>/<state>@<width>.png`
- **Chose:** the first band (top 1000 px, or the top of the crop band) as a PNG. The evidence is the store segments named in the manifest; the PNG is the local working copy.
- **Why:** `agents/context/visual_checklist.py` (the check-visual-verification gate) only checks that the file exists, and `judge_cli._gather_visual` cites the store blob when the manifest names one, falling back to the PNG only for captures made before T-5662. The first band keeps both working with no code change and is never a full-page image.
- **Rejected:** no file at all (the gate would refuse every new capture); a small JSON index at a `.png` path (breaks every image reader that opens it).

### 2026-12-11 — how a band is shot
- **Chose:** scroll to each 1000 px band and clip it out of the viewport, at the viewport width. Horizontal overflow is measured, printed (`OVERFLOW`) and recorded as `overflow_x_px` in the manifest, so it is never dropped silently.
- **Why:** the first version used `page.screenshot(clip=band, full_page=True)`. It took 0.07 s per band on a simple 50,000 px fixture, but on the live 63,000 px /approvals each band re-laid out the whole document and ran past Playwright's 30 s timeout. The old `frame_band` comment had already recorded that class.
- **Cost accepted:** fixed and sticky elements appear in every band they cover, as they do for a reader scrolling the page, and not once as in a full-page shot.
- **Rejected:** full_page clips (timeouts on real tall pages); a full-page shot cut afterwards (writes the very file this task removes).
- **Also:** any browser error while shooting a band is now NOT CHECKED (exit 3) with no files left. The first version let a Playwright timeout escape as a traceback.
- **Crop steps** keep their existing framing (`frame_band`: the viewport is sized to the band) and are cut into 1000 px bands inside it. A crop is captured whole at every width, never capped.

### 2026-12-11 — full-height width not in UX_SHOT_WIDTHS
- **Chose:** the nearest configured width (the wider one on a tie) is shot at full height, so every capture has exactly one full-height pass. The manifest records it as `full_height_width`.
- **Rejected:** refusing the capture (a project with widths 800,1280,1920 would be locked out by the default); shooting no width at full height (hides layout defects, which T-5723 ruled out).

### 2026-12-11 — a band the store cannot hold
- **Chose:** NOT CHECKED (exit 3), and none of the run's convention files are kept. Silently falling back to the PNG would record one band as the whole shot.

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

### 2026-12-11T15:40:48Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5725-screenshot-capture-shape-slice-2-fw-ux-s.md
- **Context:** Initial task creation

### 2026-12-11T16:30:14Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-11T17:09:52Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-a05634f8
- **Timestamp:** 2026-12-11T17:11:31Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Per-AC findings:**

- **AC#2 (Agent)** — Full page height is captured at one width only (a registry config key, default 1440); other widths capture the top band up to a cap (a registry key, default 2 segments) unless the steps file ends in a
  - **AC-verify-mismatch** (narrow, heuristic) — `path=web/blueprints/config.py in: Full page height is captured at one width only (a registry config key, default 1440); other widths capture the top band up to a cap (a registry key, d`
