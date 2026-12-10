---
id: T-3580
name: "T-3557 slice 3: fw reviewer judge - dispatch an independent interpreting reviewer
  on a criterion, rung chosen by the IW-7 impact-risk model"
description: >
  T-3557 GO. The interpreting reviewer used by hand 2026-09-29/30 (render reviews,
  escalation spike 10/10 per key) becomes a verb: fw reviewer judge T-XXX [--criterion
  N] dispatches a TermLink reviewer that is not the producer, gives it the criterion
  + evidence (screenshots for render criteria), and writes the slice-2 verdict record.
  Rung per IW-7: hard human gate recognised and escalated; else impact=max(cost_if_wrong,
  value_at_stake) picks rung 1-2 (same-vendor independent) / 3-4 (different model)
  / 5-7 (3-vendor panel); weekly spend ceiling degrades one rung and says so.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [arc:independent-review]
components: [agents/audit/audit.sh, agents/audit/unit-suite.sh, agents/context/sidecar-inbox.sh, agents/termlink/termlink.sh, bin/fw, lib/config.sh, lib/review_cost.py, lib/review_policy.py, lib/upgrade.sh, lib/verdict_ledger.py, tests/unit/t3579_verdict_close_path.bats, tests/unit/test_t3579_verdict_ledger.py, web/blueprints/config.py]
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
arc_id: independent-review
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
created: 2026-09-30T07:54:10Z
last_update: 2026-12-10T21:34:35Z
date_finished: 2026-12-10T21:34:35Z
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
  - ts: '2026-09-30T08:00:13Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? (no-components-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=277,acs=9)
    rubric_sha: e4a00f38e801
  - ts: '2026-11-23T15:11:59Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (9-fabric-paths, 771-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=496,acs=9)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-09-30T08:00:33Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 4
      D3: 3
      D4: 2
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 1
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=4 (body:fw-audit-or-doctor); D3=3
      (body:component-discoverability); D4=2 (body:env-class-handled); 
      F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0 (no-signal); F3=1 
      (body/components:prompt-incidental); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-09-30T21:45:18Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 4
      D3: 3
      D4: 2
      F-RECALL: 2
      F-AUTONOMY: 0
    rationale: D1=4 (body:structural-gate); D2=4 (body:fw-audit-or-doctor); D3=3
      (body:component-discoverability); D4=2 (body:env-class-handled); 
      F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0 (no-signal); F3=? 
      (unscored (no scorer for F3; not counted)); F1=? (unscored (no scorer for 
      F1; not counted)); F2=? (unscored (no scorer for F2; not counted))
    rubric_sha: e4a00f38e801
  - ts: '2026-10-01T21:45:32Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 4
      D3: 3
      D4: 3
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 1
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=4 (body:fw-audit-or-doctor); D3=3
      (body:component-discoverability); D4=3 (body:portability-abstraction); 
      F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0 (no-signal); F3=1 
      (body/components:prompt-incidental); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-3580: T-3557 slice 3: fw reviewer judge - dispatch an independent interpreting reviewer on a criterion, rung chosen by the IW-7 impact-risk model

## Context

**Background / trigger:** T-3557 GO: render reviews and an escalation spike were run by hand on 2026-09-29/30 and proved an interpreting reviewer can judge criteria the operator was ticking.

**Problem / hypothesis:** without a verb, every independent review was hand-assembled, so criteria routed to "reviewer-judged" had no close path and fell back to the operator.

**Goal:** `fw reviewer judge` dispatches a non-producer reviewer at the rung the task's risk requires (IW-7), hands it the criterion and evidence (screenshots for render criteria), and writes a verified verdict record, under a weekly spend ceiling.

**Expected outcome:** a reviewer-judged criterion closes through a recorded green verdict with no bypass flag (live proof criterion).

Build slice 3 of T-3557. Depends on T-3578 (routing) and T-3579 (verdict records). It turns
the manual reviews of 2026-09-29/30 into a verb: render reviews (docs/reports/T-3557-render-
review-2026-09-29.md, T-3564-render-review.md, T-3574-T-3575-render-review.md) and the
escalation spike (T-3557-spike-prompt.md / -verdicts.md). The spike prompt is the proven
reviewer brief; reuse it rather than writing a new one.

### Worker attribution requirements (from T-3581 round 3; slice 3 must meet these)

T-3581 proves that a verdict row names a review dispatch the dispatcher registered for this
task, that the reviewer/worker/introducing-commit identities are not producers, and that the
ledger history is append-only. It does NOT prove the registered worker authored the verdict:
a registration is evidence of registration. Slice 3 must bind the following to the dispatch
RESULT (the completion the worker itself posts, e.g. on the fw bus), and `verdict record`
/ `_row_fault` must verify them before a row can count:

1. **Fresh worker/session identity** — the session that ran the review is new (not the
   producer's or issuer's session), recorded in the dispatch result, and matches the identity
   the row's `reviewer` and the commit that introduces the row are attributed to.
2. **Reviewed revision** — the git revision (HEAD sha) of the repo the worker reviewed,
   recorded in the result and in the row; the row is refused if the task's criterion or the
   evidence it cites is not at that revision.
3. **Criterion digest** — the digest the worker read, in the result, equal to the row's `ac_digest`.
4. **Evidence** — the evidence paths (with content hashes) in the result equal the row's evidence.
5. **Exact verdict contents** — a hash over the canonical row body (outcome, guidance,
   evidence, digest, revision) is part of the signed dispatch result; a row whose bytes differ
   from what the worker reported is refused.
6. **Completion and commit attribution** — the dispatch is recorded as COMPLETED by that
   worker (a registration alone is not enough), and the commit introducing the row is
   attributed to that worker identity, not merely to a non-producer.

The producer may still be the dispatch ISSUER (T-3581 Decisions). Same-user residual gap:
an agent that reads .context/secrets/review-dispatch.key can still sign a coherent result;
this list makes that a deliberate forgery rather than an unattributed append, and is not a
claim of forgery resistance. Do not build this in T-3581.

### Cost system integration (T-3583, for round 3)

The judge must read backends from `policy/review-backends.yaml` (no hardcoded vendor list)
and log a cost record for each seat via `fw review cost log --task T-XXX --backend ID ...`.
When the chosen rung requires a paid backend (OpenRouter), emit a proposal instead of
dispatching: `fw review propose --backend openrouter --task T-XXX --why "..."`.

## Acceptance Criteria

### Agent
- [x] `fw reviewer judge T-XXX [--criterion N] [--dry-run]` selects the task's open REVIEWER_JUDGES criteria, builds a reviewer brief (the spike prompt shape: role, the operator's risk rule, verdict contract, evidence), and dispatches it via `fw termlink dispatch` to a worker that is not the producer
- [x] For a render-surface criterion, the verb captures screenshots of the pages the task touched (Playwright) and hands them to the reviewer; if capture fails, the reviewer is told so, and it must not return green on a page it did not see
- [x] The reviewer's output is parsed into T-3579 verdict records, one per criterion; malformed output is recorded as `unknown`, never as green
- [x] Rung selection follows IW-7: criteria in the hard human classes are never dispatched (reported as operator-only); otherwise `impact = max(cost_if_wrong, value_at_stake)` from existing fields (reversibility/blast_radius/consumer paths, BVP/voi) picks rung 1-2 (same-vendor independent agent) or 5-7 (3-vendor panel via codex/opencode/claude, stdin closed); the chosen rung and its reason are in the record
- [x] A weekly spend ceiling is a config key in both registries (lib/config.sh and web/blueprints/config.py); when reached, the rung drops one step and the verdict says so; nothing is silently skipped
- [x] `--dry-run` prints criteria, rung and brief without dispatching; tests cover selection, rung choice, the ceiling and output parsing, with a fake dispatcher
- [x] Live proof: run it on one real open render criterion, and the resulting record closes it through T-3579 with no bypass flag; `bin/fw vendor self --check` clean
  **Evidence (2026-10-22):** T-4361 AC1 (render-surface, REVIEWER-JUDGES), judged by `fw reviewer judge` dispatch judge-t-4361-r3-a8b91548f76d at rung 3 (committed green row V-20261020-7fae2184). `bin/fw reviewer verdict apply T-4361` ticked the box and wrote the verdict block; no `--skip-*`/`FW_ALLOW_*` flag, `.gate-bypass-log.yaml` has 0 T-4361 entries; `verdict audit`: 34 rows, 0 failures; `vendor self --check` clean. Closing T-4361 itself was not attempted from this task (focus-drift gate; its other gates are its owner's).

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
- [x] [REVIEW] The Watchtower configuration page shows the reviewer spend ceiling setting with readable help text
  **Steps:**
  1. Open http://192.168.10.107:3000/config
  2. Find the row for `REVIEWER_JUDGE_WEEKLY_SPEND_CEILING`
  3. Read its default value and help text
  **Expected:** The row is present with default 10000, and its help text says it is a weekly spend ceiling for `fw reviewer judge` and that reaching it drops the review one rung and records that in the verdict; the row's layout matches the neighbouring rows.
  **If not:** Note what is missing or misrendered (row absent, help text cut off or unreadable); the entry lives in web/blueprints/config.py and lib/config.sh.
  **Evidence (producer, 2026-12-10):** the Visual Verification state `config` is now shot with a steps file that crops to this row (`.context/visual/T-3580/config.steps.yaml`, crop step, T-4958), one shot per width, so the row itself is the view at 1024/1440/1920.
  **Reviewer verdict:** green V-20261210-2c379a74 — reviewer-judge-t-3580-r5-antigravity-841436cc9c38:antigravity (rung rung-5-panel:antigravity), digest 61e650cf5a6c; dispatch judge-t-3580-r5-antigravity-841436cc9c38; evidence: .context/reviews/evidence/T-3580/AC1-judge-t-3580-r5-antigravity-841436cc9c38.md, .context/reviews/evidence/blobs/df5ef4e7bfafd73fb7b1e48b2e6f9c3f3d5f15af0962be0e3715b8ebc023c91e.webp, .context/reviews/evidence/blobs/b2e906ca8488684f70d1a049b19955c13613e35a039420f44122b04ce7f76f7a.webp, .context/reviews/evidence/blobs/dc551243e57955672529f1ffbf2a92b1e5886ad844897de3a4cbbbbe58c1e3d8.webp, .context/reviews/evidence/blobs/97a9e56de8ee282519cf5d54ba6a2f6b5c8152b41e5f7ced0261eca4895689c9.webp, .context/reviews/evidence/blobs/1b4d06a94a62384c16cbd1bb713476b92a55b080c5f0fdb70af93b0254cee7cd.webp, .context/reviews/evidence/blobs/edf7ce87d8b7445dbe0ad8021eabd1325357fc3c5dd36627e61b6d92b83e56c8.webp, .context/reviews/evidence/blobs/2278d96c47fc298e19dea0a43460031424362315a44e14a18f5a651b642a63b5.webp, .context/reviews/evidence/blobs/ee63900c754b80c2369c4c45be44f7e98abec9585dc97764ca794888525275c4.webp, .context/reviews/evidence/blobs/c20438a526af6833aec76ee4558923d779226783d6f5419cfc71eeb9c8769eb0.webp, .context/reviews/evidence/blobs/f0c50c0b141a4a2983eec6c904cff97f2ba91dd5a2981bb95f1846a5db4f4b32.webp, .context/reviews/evidence/blobs/2cecddfea7a5a22aea5402a775414f22f6223cd6c45190b3da4780ff83d59590.webp, .context/reviews/evidence/blobs/c969a997e2cf4bfa7d7f32a3577d90c6604ff8db48ca35b712160034480701be.webp, .context/reviews/evidence/blobs/a8b7c7d88ff9a8d6a5a55896c89034bc88a78a767b8005395781acb1c2261c33.webp, .context/reviews/evidence/blobs/f933c737e52d723849a81483cdda76827506c4273928639540e024107e8ddd91.webp, .context/reviews/evidence/blobs/c00f11f654b8e9f7f1974dc59d6780110c0dc5633d13d5b6b3955d9824a419bd.webp, .context/reviews/evidence/blobs/dd76f8ffc5f96704b8ecc9532f39c0d8230db9ceea81e7423532bbf337f22dfa.webp, .context/reviews/evidence/blobs/2d425ebc1e3f63975c2a06f3caee24f4422cd6f85e23172cac953555f2abe3e6.webp, .context/reviews/evidence/blobs/acdec5282c47ce97ef8968e6ae231929a048ea1b085136f9a60ab8796e761dee.webp, .context/reviews/evidence/blobs/55f8f95f11f3a87e0dc14b73cc35ace54f1ea621cf70241e645bb2e913ee72f7.webp; ledger .context/reviews/verdicts.jsonl

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| config | REVIEWER_JUDGE_WEEKLY_SPEND_CEILING row (default, help text) | ok | ok | ok | producer's observation: no cell overflows (scrollWidth ≤ clientWidth at every width), help text wraps in full. Shot from a steps file cropped to the row (config.steps.yaml), one shot per width. |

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
# THE EXCEPTION — capture first, grep the capture:
#     out=$(cmd 2>&1); echo "$out" | grep -q "PATTERN"
# Valid ONLY while "$out" fits the 65536-byte pipe buffer, and it is on you to
# know that it does. Above that the form inverts and becomes the very failure
# L-387 describes: echo blocks on the full pipe, grep -q exits, echo takes
# SIGPIPE, rc=141 (T-2743 — measured on a 146,366-byte Watchtower page, 3/3 runs,
# deterministic not racy; rendered routes run 50-200KB, so anything that curls a
# page is over the line). It also discards cmd's exit code, so a 404 yields an
# empty capture that grep merely fails to match rather than a failed line.
# If you do use it: single pipe only, no intermediate tail/awk/sed stage between
# capture and grep (T-2090) — the middle stage is what `grep -q` slams its stdin
# on, and grep scans the whole captured string anyway, so the `tail -3` was
# cosmetic. `echo "$out" | grep -q PAT`, nothing between.
#
# TEST RUNNERS need a guard either way (T-2738). `set -e` is suppressed inside the
# `if` condition the gate runs each line in, so in `cmd1; cmd2` only cmd2 is the
# verdict — and the pass marker you grep for survives a partial failure: a suite
# printing "3 failed, 9 passed" satisfies `grep -q "9 passed"`, and generalising
# to `grep -qE "[0-9]+ passed"` matches the same output. Keep the exit code:
#     python3 -m pytest <file> -q > /tmp/.out 2>&1 && grep -q passed /tmp/.out
# or add the guard the exit code used to supply:
#     out=$(python3 -m pytest <file> -q 2>&1); echo "$out" | grep -q passed && ! echo "$out" | grep -q failed
#     out=$(bats <file> 2>&1); echo "$out" | grep -q '^ok 1 ' && ! echo "$out" | grep -q '^not ok'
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

python3 -m pytest tests/unit/t3580_judge_cli_test.py tests/unit/t3580_round2_test.py tests/unit/t3580_round3_test.py tests/unit/t3580_round4_test.py tests/unit/t3580_round5_test.py tests/unit/t3580_round6_test.py tests/unit/t3580_round7_test.py tests/unit/t3580_round8_test.py tests/unit/t3580_round9_test.py tests/unit/test_t3579_verdict_ledger.py tests/unit/test_t3581_ledger_integrity.py tests/unit/test_t3581_round4.py -q > /tmp/.t3580-py.out 2>&1 && grep -q passed /tmp/.t3580-py.out
timeout 600 bats tests/unit/t3579_verdict_close_path.bats > /tmp/.t3580-bats.out 2>&1 && ! grep -q "^not ok" /tmp/.t3580-bats.out
test "$(grep -c '# skip' /tmp/.t3580-bats.out)" -eq 0
bin/fw vendor self --check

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

### 2026-11-23 — closed out in the autonomous run (arc-029)
- **What changed:** all seven criteria were ticked in its own rounds; the task stayed open because it predates the T-4907 Context rule. The verb is in daily use: on 2026-11-23 alone it ran rung-5 panels that closed T-5374, T-5376 and T-4475 through recorded greens. Linked to arc-029 (independent review, O-3/O-6) by T-5378.
- **Plan impact:** none.
- **Triggered:** none.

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

### 2026-10-01 — Operator GO: accept the residuals and stop the review rounds
- **Chose:** GO (operator, 2026-10-01: "go recorded"). Nine rounds in, both model families say no HIGH is left (round 9: codex "HIGH LEFT: NO", Claude "HIGH LEFT: NO"). The remaining residuals are accepted as listed in CLAUDE.md "What the caller can still steer": user-level config, post-start edits, the dispatcher PATH and the served model. All are inside the same-user boundary the operator accepted in T-3581.
- **Sequence to close:** T-3582 makes codex and opencode (Z.ai) launchable panel seats and fixes R9-1 (a refused start must not launch; stderr appended; dirty-tree check scoped). Then the remaining Agent AC (live proof) runs on a real render criterion (T-3600 or T-3627) at its required rung, and the verdict closes it with no bypass flag. Then T-3580 closes.
- **Rejected:** a tenth review round (diminishing returns: mediums only, all on the same-user axis); capping the rung until T-3582 (operator ruled to keep the rung rule and build the seats, T-3582 Context).

### 2026-09-30 — round 3: who signs the worker completion
- **Chose:** the dispatch runtime (run.sh in agents/termlink/termlink.sh) calls `verdict_ledger.py complete` after `exit_code` is written; it binds session, exit state, result-stream hash, the revision registered at dispatch, and every row the worker left. `record` signs nothing. `complete` refuses inside the worker's environment and before exit; a second completion for a dispatch voids both.
- **Why:** round-2 review (HIGH): a completion built by `record` from its own row is self-asserted.
- **Rejected:** signing inside `record` with a stricter check (still the worker's own act).

### 2026-09-30 — round 3: work that lands after the reviewed revision
- **Chose:** the revision is captured by the judge before dispatch, registered with the dispatch, and used by `record`; a green is refused (at record and at every read) when a commit for the task touching anything outside `.context/` and `.tasks/` landed after it.
- **Rejected:** only re-binding the row to the reviewed sha (a green about code that no longer ships would still close the criterion).

### 2026-09-30 — round 3: seats and paid backends
- **Chose:** seats are the registry's internal backends that declare a `--worker-kind` match; the ones `fw termlink worker-kinds` accepts run, each logging one cost record. A seat no internal backend can fill gets a `fw review propose` on the registry's paid backend and waits; the judge never dispatches it. All seats stay required in the signed run, so the ledger keeps the criterion open.
- **Rejected:** a new registry field for worker kinds (the registry is operator-owned; its `match:` already names the worker kind).

### 2026-09-30 — round 4: completion needs a per-dispatch runtime secret (SUPERSEDED by round 6: registration issues no secret; the runtime's authenticated start does)
- **Chose:** `register_dispatch` writes a fresh secret (0600) to `<wdir>/.completion-secret` and registers only its sha256 (signed). run.sh reads it and deletes the file as its first act, never exports it, and passes it to `complete --secret-stdin` after the worker exits. `complete` refuses without it, with a wrong one, or for a dispatch registered without one. It also refuses a worker kind other than the registered one.
- **Why:** round-3 OpenAI HIGH: `complete` is public, and any caller holding a hand-written exit_code file could get a signed completion without the key.
- **Residual (stated, not closed):** a same-user process that reads the wdir between registration and run.sh's first line, or that reads run.sh's memory, can still act. So can one that reads `.context/secrets/review-dispatch.key` and signs a completion itself. This is inside the same-user boundary the operator accepted on T-3581. The secret removes the zero-effort path (write exit_code, call the public command), not a determined same-user forger.
- **Rejected:** a secret in the worker's env or argv (visible to the worker and in `ps`).

### 2026-09-30 — round 4: a vendor is what the dispatcher registered
- **Chose:** termlink.sh maps each worker kind to a vendor (`_worker_vendor`, printed by `worker-kinds --vendors`), and cmd_dispatch registers kind + vendor (signed) with every review dispatch. `_panel_fault` counts distinct VERIFIED registered vendors and refuses a seat with none (`panel-unverified-vendor`). The judge reports `degraded` when the dispatchable seats span fewer vendors than required.
- **Why:** round-3 OpenAI HIGH: three registry backend ids with one `--worker-kind` counted as three vendors.
- **Rejected:** counting worker kinds (two kinds may run one vendor); trusting the bind row's vendor argument (caller-supplied).

### 2026-09-30 — round 4: review waits require a finalised runtime
- **Chose:** cmd_dispatch writes `finalise_required` for review dispatches. run.sh writes `finalised` (signed|unsigned) after `complete` succeeds or fails, and `fw termlink wait` treats a review dispatch as done only when that marker exists. Non-review dispatches are unchanged.
- **Why:** round-3 OpenAI MEDIUM: `wait` returned on exit_code, before signing, so the judge could collect `unknown`.

### 2026-09-30 — round 4: Z.ai lows
- **Completion not committed (low 1) — not addressed:** a runtime commit into the shared main checkout races the parent session's index and hooks. A lost completions file fails closed: the rows become `unknown`, and audit reports no-completion. Left as is. The worker's committed rows plus the signed registry are the durable record.
- **Session binding nominal (low 2) — partly addressed:** `complete` now records `worker_session` from the result stream's `session_id`. It is not required, because the ollama-loop worker emits none; freshness still rests on the dispatch id's random suffix.
- **Consumer paths score medium (low 3) — held, recorded in the reason:** scoring every `lib/`/`agents/` path High would put nearly every framework task at rung 5. That needs a three-vendor panel, which cannot be dispatched until T-3582, so every such task would run degraded. The reason string now says the calibration is held at medium and points here. Changing it is the operator's call.
- **Default vendor (low 4) — fixed:** `_dispatch_real` has no default, and `_dispatch_reviewer` refuses an empty kind. `"claude"` is added to the no-hardcoded-vendor pin.

### 2026-09-30 — round 4: durable worker results
- **Chose:** run.sh copies a non-empty `result.md` to `<project>/.context/dispatch-results/<name>.md`. `fw termlink result` falls back to that copy when the /tmp wdir is gone. It is not committed automatically.

### 2026-09-30 — round 5: the vendor is derived from the kind, through ONE mapping
- **Chose:** `worker_kind` + `vendor` fields in policy/review-backends.yaml are the only kind→vendor mapping (validated by `lib/review_cost.py`: a kind needs a vendor; one kind never maps to two vendors). `register_dispatch` derives the vendor from the registered worker kind; `vendor=` is only an assertion and a mismatch is refused; a review kind the mapping does not know is refused. `register-dispatch` has no `--vendor` flag. `_panel_fault` re-derives the vendor at apply time and treats any row whose registered vendor differs as `panel-unverified-vendor`. termlink.sh's `_worker_vendor` / `worker-kinds --vendors` only print the mapping (`verdict_ledger.py kind-vendors`). The file is added to the self-vendored policy list so consumers carry it.
- **Why:** round-4 MEDIUM: free text passed to register-dispatch was counted; the round-4 "control" (three claude dispatches registered as anthropic / vendor-2 / vendor-3) was the attack. It is now a negative control (refused at registration; re-signed inconsistent rows unverified at apply), and the control uses three distinct registered kinds from a fixture registry (t3580_round5_test.TestVendorMapping).
- **Rejected:** a table inside verdict_ledger.py (the reviewer's suggestion) — the operator named policy/review-backends.yaml as the source, and it already is the backend registry.

### 2026-09-30 — round 5: the never-run dispatch (SUPERSEDED by round 6: the parent check is in the shared implementation, not CLI-only; by round 7: the documented --env/--prompt steering routes are closed)
- **Chose:** three layers. (1) A signed runtime START: run.sh's first ledger call (`verdict_ledger.py start`) needs the secret, the registered wdir, happens once, and must land before the registration's signed `start_by` (registration + 300 s); the CLI refuses unless its parent process is `<wdir>/run.sh`. `complete` and the apply-time validator (`no-start`) require exactly one valid start. (2) A TTL: registration signs `complete_by` (registration + dispatch timeout + 600 s); `complete` refuses after it and apply refuses a completion (`expired`) whose epoch lies outside the window. (3) The secret does not outlive its purpose: run.sh deletes the file as its first act and also on EXIT (trap), clears it from memory after signing; cmd_dispatch installs an EXIT trap before spawning (cmd_spawn can `die`) and after injecting waits up to `TERMLINK_REVIEW_START_WAIT` (60 s) for run.sh to take it, then deletes a leftover.
- **Proof:** registered + never run + leftover secret read + fake exit/result files + `complete` → refused (`no runtime start record`), apply ticks nothing (t3580_round5_test.TestNeverRun). The old round-4 "control" is renamed to what it is (a started runtime).
- **What remains inside the operator-accepted same-user boundary (T-3581):** a caller running as the same user who reads a leftover secret within the start window can call the Python `start()` directly (the parent check is on the CLI only, an honesty check like `--i-am-human`), or can write its own `<wdir>/run.sh` and run it — which is then, literally, running the dispatch. A caller can also self-register a dispatch with `register-dispatch` (no dispatcher marker is required) and so obtain a fresh secret and a wdir of its choosing. And anyone who reads `.context/secrets/review-dispatch.key` can sign any row directly. (SUPERSEDED by round 6/7: no registration secret exists any more, and round 7 closes the documented `--env`/`--prompt` steering routes.) None of these is reachable by the documented commands alone (register + cat + complete no longer suffices); all are deliberate forgery by the same user, which T-3581 accepted as the residual.

### 2026-09-30 — round 5: `finalised` is verified
- **Chose:** run.sh writes `signed:<completion sig>` or `unsigned:<reason>`. `_worker_done` accepts `signed:` only when the sig equals completion.json's, and in both cases only once no `<wdir>/run.sh` process is alive (the worker is run.sh's child, so an early marker from the worker is ignored while it runs). Tested (TestFinalisedVerified: bare marker, wrong sig, live runtime, control).

### 2026-09-30 — round 5: dispatch results are gitignored
- **Chose:** `.context/dispatch-results/` is in .gitignore: durable on disk (where `fw termlink result` falls back to it), never committed. The worker's own commits carry its real output under its own identity; the parent never commits worker output.
- **Rejected:** committing the copies under the worker's identity — run.sh would have to commit into the shared main checkout after the worker exits, racing the parent's index.

### 2026-09-30 — round 5: traceability note (converging write)
- The round-5 edits to agents/termlink/termlink.sh (_worker_vendor via the one mapping, start record in run.sh, secret trap/reap, verified finalised) were committed inside ba35b3559 ("T-3595: cleanup deletes per worker"), by a concurrent T-3595 worker that staged the whole file while this round was editing it; its vendor sync 581c7556a carries them too. Not rewritten (no history rewrite); recorded here so the T-3580 content of that commit is traceable.

### 2026-09-30 — round 5: the completions file under the append-only history check
- **Chose:** `history_fault` runs the same git-history walk `load_ledger` makes (each commit keeps the previous committed lines as a prefix; the working file keeps the last committed lines as its prefix) on review-completions.jsonl. Apply refuses (`completion-history`) and audit FAILs (`completions integrity`) when it breaks. Uncommitted rows are allowed — run.sh writes the completion after the worker's last commit and does not commit (same index-race reason as above) — and audit names that state as `WARN completions file untracked` instead of leaving it silent. Start records live in the same file, so they are covered too.

### 2026-09-30 — round 6: the ledger enforces the IW-7 rung (codex second-family HIGH)
- **Chose:** `lib/review_policy.py` is the ONE implementation of IW-7 (impact, required rung, rung labels, spend ceiling). `judge` calls it to choose the rung; the ledger calls it (`required_strength`) for each criterion at `record` and at every read (`_strength_fault`, inside the shared `_fault`). The requirement is the higher of the task now and the task at the reviewed revision, so lowering risk fields around a review does not lower it. (Extended in round 7: also the highest over every committed version of the task file.) Rung 1: any registered independent review dispatch. Rung 3/5: the dispatch must name, in its SIGNED REGISTRATION, a signed run whose rung is at least the required one; the row's `--rung` must equal the run's. A rung-5 run must demand 3 vendors over 3 seats. `--review-run/--review-seat` go from the judge through `fw termlink dispatch` into `register-dispatch`, which checks the run, task and seat and refuses a second dispatch for a seat. Post-launch `bind_dispatch` is removed and its rows are no longer read.
- **Step-down (SUPERSEDED by round 7, below):** only through `ceiling_decision` in the signed run (due, granted, spend, ceiling, the number of spend-log lines and the clock it used). The ledger re-derives it (`verify_ceiling_decision`) with the ceiling configured NOW. If the operator raises the ceiling, the step-down is withdrawn and the review is owed at full strength again.
- **Why:** a review dispatch could record a lower-rung green with no run, and apply ticked it on a task that needed a panel.
- **Rejected:** checking the rung only in the judge, which is what round 5 did; and a per-criterion rung table in the ledger, which would be a second policy that could drift.
- **Residual (SUPERSEDED by round 7 — the untracked spend log is gone):** the spend log is an untracked working file, so a same-user process can append lines to it and make a step-down derivable. `register_run` is public: a same-user caller can register a run, but it cannot register one below the policy without a derivable decision.

### 2026-09-30 — round 6: the completion capability is issued by the runtime (codex second-family MEDIUM)
- **Chose:** registration issues NO secret. It writes no `.completion-secret` file and registers no hash. `start` issues the secret: it returns the secret once, to run.sh's command substitution, and records only its hash in the signed start record. `complete` checks the secret against that start record. Both `start` and `complete` authenticate their caller in the shared Python implementation (`_runtime_fault`), not only in the CLI. The parent process must be a shell whose argv[1] is the registered `<wdir>/run.sh` (so a `-c` string that merely names it fails), and that file must be byte-identical to the runtime agents/termlink/termlink.sh writes. The round-5 reaper and secret-file traps are removed, because there is no longer a secret file to guard. `_completion_fault` refuses a start record that has no issued-secret hash.
- **Tests:** the round-5 control (`_never_ran` then Python start/complete, expecting a tick) is gone. In its place are refusal tests: Python `start`; Python `complete` holding a genuinely issued secret; `bash -c … <wdir>/run.sh`; an `exec` wrapper; a non-canonical run.sh; and the CLI. The positive control launches a worker: the real run.sh from termlink.sh runs a stub `claude` (t3580_round6_test.TestRuntimeCapability, t3580_round5_test.TestNeverRun). The in-process test double `_review_runtime.as_runtime()` replaces only `_runtime_fault`, and only while it is held.
- **Rejected:** keeping the registration secret and tightening the file mode. The file is still readable by the caller that registered it, which is the finding.
- **Residual, not closed (inside the same-user boundary T-3581 accepted):** a same-user process can write the canonical runtime into the registered directory and run it. That launches the worker, so it is a real run of the dispatch rather than a forgery of one. A same-user process can also patch `_runtime_fault` in its own Python process, fake its parent's argv, read run.sh's memory, or read `.context/secrets/review-dispatch.key` and sign any record. (CORRECTED in round 7: this sentence first said "None of these is reachable through the documented commands". That was wrong. The documented `fw termlink dispatch --task-type review --env PATH=…/--env ANTHROPIC_BASE_URL=…` and `--prompt`/`--prompt-file` flags could steer the worker program, the model and the brief without any key. Round 7 closes those routes; see its entry below.) What this round proves is that a signed completion needs an authenticated runtime start; it does not prove that the reviewer's judgement was genuine.
- **Consumer note:** the canonical runtime is read from the ledger's own framework copy (`<framework>/agents/termlink/termlink.sh`). If a dispatch was written by a different framework version's termlink.sh, its start is refused, so the check fails closed.

### 2026-09-30 — round 6: vendor provenance is the committed registry and a launchable kind (codex second-family LOW)
- **Chose:** `kind_vendors(root, revision)` reads policy/review-backends.yaml as committed in git, never from the working tree. It uses the project's copy at the dispatch's reviewed revision if one is tracked there; otherwise the vendored copy under the project; otherwise this framework's copy at HEAD. `verified_kind_vendors` keeps only the kinds the dispatcher can launch (`launchable_kinds`, which is DISPATCH_WORKER_KINDS in termlink.sh, the list `fw termlink worker-kinds` prints). Registration derives the vendor from that list, and `_panel_fault` re-derives it at apply. So an uncommitted declaration, a kind committed only after the reviewed revision, and a kind no worker can run (codex and opencode until T-3582; antigravity, which has no worker_kind) all count toward no panel.
- **Tests:** the round-5 three-vendor control used an uncommitted registry, which is exactly what the review flagged. It now commits the registry and marks codex and opencode launchable explicitly, "as if T-3582 had shipped" (`_review_runtime.commit_registry` / `launchable`). The negative controls are in t3580_round6_test.TestVendorProvenance: uncommitted; uncommitted edit; committed but unlaunchable (checked at both registration and apply); registry read at the reviewed revision; and antigravity.
- **Rejected (SUPERSEDED by round 7 — each seat re-derived its vendor at its own revision, so one kind could carry two vendor names across seats):** a separate "approved registry revision" field. The reviewed revision is already signed into every registration, so reading the registry at that revision binds it without a second pin. Also rejected: inventing a worker kind for antigravity, which the operator has not given one.
- **Residual:** whoever can commit can commit a registry change. The registry is operator-owned (T-3583), but an agent's commit to it is only gated by the existing registry-change rules, not by this ledger.

### 2026-09-30 — round 7: the ceiling step-down lever (codex HIGH-1 + MEDIUM-2, Claude F1)
- **Chose:** the ledger computes the ceiling decision itself, inside `register_run(rung_due=…)`, as of the run's own signed registration time; a caller can no longer pass a decision. `verify_ceiling_decision` refuses a decision whose `as_of` is not its run's `ts`, so a new run cannot reuse an old decision (codex's 2020 probe). Spend comes from the COMMITTED cost ledger `.context/costs/reviews.jsonl`: reviewer-judge rows at a recorded commit (`ledger_rev`, which must be an ancestor of HEAD) and line count, with the ledger append-only against git (`history_fault`). The judge now logs each seat's estimated cost (`RUNG_COST`) as `cost_amount` there. The untracked `.context/working/judge-spend.jsonl` is gone. Ceiling and spend must be finite and ≥ 0. NaN, infinity, negative values or text (in the config, a ledger row or a decision field) mean no step-down, with a controlled refusal and no exception.
- **Floor = 100 (estimated USD, the unit of RUNG_COST and of the cost ledger).** 100 USD pays for sixteen rung-5 panels (6 each) in a week. A lower ceiling is not a budget for the reviews IW-7 asks for; it only switches every high-impact review down to rung 3. So a ceiling below 100, including 0 and negatives, means "no step-down", never "always step down". The default is 10000.
- **Disclosure:** the ticked criterion's annotation carries `STEP-DOWN: rung R granted, rung D due, <reason>`. `verdict_ledger audit` prints `WARN step-down: …` for every stepped-down run, and `fw audit` shows it as a WARN (`_audit_review_step_downs`). The `lib/config.sh` description now says the signed run records the decision, not "the verdict".
- **Rejected:** keeping the spend log and committing it. That makes a second ledger for the same money, and the cost ledger is already append-only and audited. Also rejected: refusing step-downs outright. The operator ruled the ceiling a legitimate lever; it is now bounded and visible instead.
- **Residual (SUPERSEDED by round 8 N4 — free-text rows now count 0):** a same-user agent can log and commit a reviewer-judge cost row with `fw review cost log`. That row is committed, attributable, append-only, and every step-down it causes is WARNed by audit and shown on the criterion. The `metering` of a judge seat row reads `metered`, although the amount is an estimate. `lib/review_cost.py` was not changed in this targeted round.

### 2026-09-30 — round 7: the review worker cannot be steered by its caller (Claude F2) — SUPERSEDED in part by round 8 (allowlist now empty; env.sh replaced by env.json; prompt equality, not a suffix; --model pinned)
- **Chose:** a review dispatch accepts only the caller `--env` keys on a deny-by-default allowlist (`REVIEW_ENV_ALLOW`: the four GIT_AUTHOR_*/GIT_COMMITTER_* identity keys), both in `termlink.sh` (refused before anything is written) and in the ledger (`_env_fault` over env.sh at registration and again at `start`). PATH, *_BASE_URL, ANTHROPIC_*, OPENAI_*, CLAUDE_*, LD_*, BASH_ENV and model or binary overrides are refused because they are absent from the list, not because a denylist names them. The dispatcher resolves the worker binary to an absolute path at dispatch (`readlink -f $(command -v claude)`, or the ollama-loop script) and registers it as the signed `worker_bin`. run.sh launches `"$WORKER_BIN" -p …` for a review, never `claude` looked up on PATH. The judge signs `brief_sha256` for every seat into the run. Registration of a seat's dispatch requires brief.md (the caller's prompt, verbatim) to match that hash and prompt.md to end with it, and signs `prompt_sha256`. `start` refuses if prompt.md, worker_bin or env.sh changed after registration.
- **Why:** with documented flags alone, a producer could launch a stub or another model under a `claude` seat, or feed a real reviewer a "record green" brief. No key was needed, so this sat below the T-3581 line.
- **Rejected:** a denylist (the reviewer's list plus whatever comes next would always be one key short). Also rejected: hashing prompt.md into the run directly. The dispatcher prepends the consult stanza, so the run binds the judge's brief and the registration checks that prompt.md carries it.
- **Residual:** the absolute path is resolved on the dispatcher's own PATH, so a caller who launches the dispatcher with a doctored PATH chooses the binary. That path is signed into the registration and so visible. It is caller-environment tampering, inside the same-user boundary. The `--model` flag (and `OLLAMA_LOOP_MODEL` derived from it) is not constrained in this round, and the vendor is still counted from the kind, not from the model actually used (F3 part 3). Outcome, recorded at close 2026-12-10: T-3582 (completed) pinned a committed model per kind, removed the caller's model choice and made the ledger refuse a forged vendor label (its Agent AC 3); verifying which model actually serves a kind was not built and stays a residual, accepted under the operator's GO of 2026-10-01 (## Decisions: "accept the residuals and stop the review rounds").

### 2026-09-30 — round 7: one committed binding per review run (Claude F3, codex MEDIUM-4)
- **Chose:** the launchable-kinds list (`DISPATCH_WORKER_KINDS`) and the run.sh template (`_canonical_runtime`) are read from agents/termlink/termlink.sh AS COMMITTED, through the same resolver as the registry (`_committed_blob`): the project's copy at the revision, else the vendored copy, else this framework's copy at its HEAD, pinned to that commit's sha. The working tree is never read. `register_run` pins ONE reviewed `revision` (the judge passes the one it registered with) and the registry blob committed there (`registry`: where + sha256). A run seat's dispatch is refused at registration unless it is at the run's revision. `_panel_fault` derives the kind->vendor table once, at that revision, and refuses a seat dispatched at any other revision and a registry that no longer hashes to the pinned blob. That covers an external framework checkout that moved.
- **Negative control:** rev A maps opencode to anthropic, rev B remaps it to zai. A seat at rev B is refused at registration. A re-signed rev-B seat is refused at apply ("run's one binding"). All seats at rev A span two vendors and do not make a three-vendor panel. (t3580_round7_test.TestOneBinding.)
- **Rejected:** keeping per-seat derivation and checking the revisions agree only at apply. Registration is the earlier gate, and the judge already knows the one revision.
- **Not done here (preconditions of T-3582):** run.sh still routes every kind except ollama-loop to the claude binary, and the vendor is counted from the kind, not from the model actually used. Both must change before a codex or opencode seat can count.

### 2026-09-30 — round 7: cleanup waits for a review to finalise (codex MEDIUM-3)
- **Chose:** `cmd_cleanup` treats a worker dir with `exit_code` as finished only when `_worker_done` says so: the same check `fw termlink wait` uses (for a review, `finalised` present and matching completion.json's sig, or `unsigned:`, and run.sh no longer alive). A review dir between `exit_code` and `finalised` is KEPT. So is one whose runtime died without finalising. That is a leak an operator removes by hand, not a silent deletion of evidence. Ordinary workers (no `finalise_required`) are unchanged. Proven by tests/unit/t3580_round7_cleanup.bats (runtime paused in the window; the pre-fix script deletes it).
- **Rejected:** a time-based grace period. It would still race a slow signing step.

### 2026-09-30 — round 7: the required rung reads the task's committed history (Claude F4)
- **Chose:** `required_strength` takes the maximum rung over the task now, at the reviewed revision, and EVERY committed version of the task file reachable from HEAD (any slug, active or completed; `git log` over a glob pathspec, cached per HEAD). A producer who commits a lowered `cost_estimate.blast_radius` / `bvp_scores` / description before dispatch and leaves it lowered still owes the rung the task once had.
- **Rejected:** "since the first review dispatch" as the window. Whole history is simpler, and a task whose risk genuinely fell can still be judged at the old, higher rung, which errs in the safe direction.
- **Residual:** a risk field that was never committed high cannot be recovered. The history only holds what was committed.

### 2026-09-30 — round 7: docs (codex LOW-5, Claude guidance)
- **Chose:** the CLAUDE.md delegation paragraph now describes the enforced rungs, the step-down (who decides it, the spend source, the floor, withdrawal, disclosure, and that it is the only close path for high-impact criteria until T-3582), and what the path does NOT prove. The stale "until slice 3 (T-3580) dispatches reviewers … the path is effectively off" and "inception gates are rewired by T-3580" sentences are replaced. Decisions superseded by later rounds are marked SUPERSEDED at their heading or bullet. They are kept, not deleted, so the history stays readable.
- **Deferred:** Claude F5 (a consumer that does not commit `.agentic-framework/`) is filed as its own task, T-3608, as instructed.

### 2026-10-01 — round 8: the builder cannot message the reviewer (Claude N1)
- **Chose:** a review worker's prompt is EXACTLY `verdict_ledger.REVIEW_PREAMBLE` + a blank line + the brief (`review_prompt`). The dispatcher builds it through `verdict_ledger.py review-prompt` and never adds the peer-consult stanza for `task_type=review`. Registration and `start` both require byte equality with `review_prompt(brief.md)` (no suffix match), and `start` also re-checks brief.md against the signed `brief_sha256`, now recorded for every review dispatch. The dispatcher marks review workers `FW_REVIEW_WORKER=1`, and the sidecar-inbox UserPromptSubmit hook stays silent under it. `complete` reads every consult topic addressed to the worker from offset 0, without moving a cursor, and signs `consults` (count, sender, conversation, body hash) into the completion.
- **Why:** the stanza told every reviewer to obey its inbox, and a producer could write to that inbox with `fw sidecar send`, with no key needed.
- **Rejected:** restricting inbound consults to the judge's session. The reviewer has no legitimate need for consults, so dropping the channel is simpler than authenticating it.
- **Residual:** the preamble is a module constant. Whoever edits verdict_ledger.py edits the check itself, which is the same-user boundary. A hub that answers nothing reads as zero consults (`read: true, count: 0`); the sidecar reader cannot tell "empty" from "down".

### 2026-10-01 — round 8: the worker's model, tools and settings are not the caller's (Claude N2) — SUPERSEDED in part by round 9 (setting sources: user only + pinned --settings)
- **Chose:** review dispatches refuse `--mcp-config`, `--strict-mcp-config`, `--allowed-tools`, `--tools` and `--permission-mode` outright. No worker kind needs one today; if one ever does, it will come from committed config. `--model` is refused unless it equals the `model:` that policy/review-backends.yaml, as committed at the reviewed revision, pins for the kind. No pin means the worker default (''). The route cache and DISPATCH_MODEL_* are not consulted for review. The ledger signs `model` into the registration and `start` checks run.sh's argv[5] equals it; `_parent_argv` now keeps empty argv entries so '' is position-checked. `start` also refuses any flag file (tools.txt, …), and run.sh blanks those flags for review regardless. Review workers are launched with `--setting-sources user,project` (documented in `claude --help`; checked before use), so `.claude/settings.local.json` (untracked; env block and hooks) never applies. The wrong "Workers spawn --bare" comment is corrected.
- **Rejected:** `--bare` plus `--settings <committed file>`. `--bare` also skips CLAUDE.md and the project hooks the reviewer runs under, and the user settings carry the permission allows a non-interactive worker needs.
- **Residual:** user-level `~/.claude/settings.json` still applies. It is outside the repo and owned by the operator account, not the caller, and is inside the same-user boundary. The vendor is still counted from the kind, not the model actually served (T-3582).

### 2026-10-01 — round 8: the environment is data (codex 1)
- **Chose:** a review wdir carries env.json (a flat object of string keys and values), never env.sh. The dispatcher converts its own %q env.sh into env.json and deletes it. The registration signs `env_sha256`. Registration and `start` refuse an env.sh in a review wdir and any key outside the dispatcher's own. run.sh does not source anything for review: it reads NUL-delimited `KEY=VALUE` records from `verdict_ledger.py review-env` (which re-verifies the hash and keys) and runs `export "$kv"` per record, so no value is ever evaluated. It needs a final `__FW_ENV_END__` record, and without it the worker is not launched. Negative control: `$(touch MARK)` arrives literally and MARK is never created. Positive control: `; | & ' " \` $HOME \x` survives verbatim (real run.sh tests).
- **Rejected:** validating env.sh values as inert shell literals. Parsing shell to decide it is safe to run is the problem itself.

### 2026-10-01 — round 8: one requirement, read from git (codex 2, codex 3, Claude N3, N5)
- **Chose:** `verdict_ledger.task_required_strength(root, task, bodies, text, revision)` is THE requirement. `required_strength` (record/apply) delegates to it. `fw reviewer judge` plans with it (HEAD as the revision), and `register_run(rung_due=…)` refuses a due rung below it. It scores the task now, at the revision, every committed version (`git log --full-history --diff-filter=d`, so a side branch merged `-s ours` is not pruned) and, from git, the fabric components the task's commits changed. That last one uses close's resolution (T-224) with the cards read as committed at HEAD, because the frontmatter `components:` is filled only at close, after the last apply. "Could not read history" (`git log`/`show`/`ls-tree`/`grep` failing) raises `HistoryUnreadable`, is never cached, refuses the green and fails the judge. "No history" is an answer and stays [].
- **Rejected for `history_fault` (append-only walks):** `--full-history`. A parallel branch appending different rows would false-refuse, and a side-branch rewrite merged `-s ours` leaves HEAD's rows intact, which is what those walks protect.

### 2026-10-01 — round 8: the ceiling counts only signed, started seats (Claude N4, codex 4)
- **Chose:** a committed `reviewer-judge …` cost row counts only if its purpose is exactly `reviewer-judge <run> seat <seat> dispatch <did>`, the run and the dispatch are signed, the dispatch is registered for that run's seat and task (and the row's task), the runtime STARTED it (signed start record), each dispatch counts once, and the amount is capped at the run's per-seat rung cost. Anything else counts 0. `_money` catches OverflowError, and an aggregate that is not finite refuses a step-down.
- **Why:** one committed free-text row of 9995 stepped every rung-5 review down for a week, with no key needed.
- **Residual:** stepping down now takes about 16 genuinely started rung-5 panel seats' worth of runs. A same-user agent can still manufacture registered, started dispatches (run.sh really launched), each capped. That is visible in review-runs/dispatches/completions and WARNed at every step-down.
- **Tests:** the older ceiling-arithmetic suites (round 6/7, judge_cli) write hand-made rows, and they replace ONLY the binding via `rt.unbound_spend` (documented at each use). The judge-level flows, whose record runs in a subprocess, use `rt.bound_spend` (real signed, started seats).

### 2026-10-01 — round 8: no caller environment at all (Claude N7)
- **Chose:** `REVIEW_ENV_ALLOW` is empty in both places. A reviewer needs nothing from its caller's environment: identity, sidecar id, focus scope and revision are all the dispatcher's. The refusal says so and says to drop `--env`.

### 2026-10-01 — round 8: deferred (Claude N6, Q3)
- **Filed:** T-3619 (crashed review dirs are kept forever; the step-down WARN never expires or labels withdrawals) and T-3620 (step-downs on the handover's review-queue line).

### 2026-10-01 — round 9: what the review worker loads (Claude R8-1) — supersedes round 8 N2's `--setting-sources user,project`
- **Chose:** run.sh launches a review worker with `--setting-sources user --settings <wdir>/settings.json --strict-mcp-config` and no `--mcp-config`. `settings.json` is the committed `policy/review-worker-settings.json` (exactly `{"crossSessionInbound": "refuse"}`), copied in by registration from the commit at the reviewed revision. Registration refuses any other content and signs `settings_sha256`. `start` and `complete` re-check the hash. `crossSessionInbound` and its values (`accept`/`hold`/`refuse`) come from the installed claude binary's settings schema (`claude --help` lists `--settings`, `--setting-sources` and `--strict-mcp-config`). A `--settings` value outranks the user file in Claude Code's documented precedence, so inbound can be turned off per invocation, and the "refuse at start when the user settings accept inbound" fallback is not needed. `start` refuses while `CLAUDE.md`, `CLAUDE.local.md`, `.claude/` or `.mcp.json` have an uncommitted or untracked change, differ from the run's pinned revision, or (for `CLAUDE.local.md`) exist outside git. Any git failure refuses.
- **Rejected:** a clean `git archive` export of the reviewed revision as the worker's cwd. It is the stronger isolation, but a larger change: the reviewer's own `bin/fw reviewer verdict record` + commit must land in the main checkout. Also rejected: `disableAllHooks` in the pinned file. It would also switch off the operator's user hooks, and those are the operator's call.
- **Consequence:** project hooks (`.claude/settings.json`: the task gate, budget gate etc.) no longer run inside a review worker. The user settings keep the permission allows a non-interactive worker needs: `~/.claude/settings.json` has 999 allow entries, `defaultMode: auto` and no hooks or env today. Git hooks still run on the reviewer's commit.
- **Residual:** the user source is loaded, and the same user can edit it (env, hooks, plugins, `~/.claude/CLAUDE.md`). Parent-directory `CLAUDE.md` files are loaded too. Gitignored files under `.claude/` are not seen by the check. An edit made after `start` has passed is not seen (the check runs once). That inbound is actually refused rests on Claude Code's settings precedence and was not observed live. A refused start is still followed by the worker launch (pre-existing behaviour): its verdicts never count because no completion secret was issued, and the worker's own stderr overwrites the start's refusal reason in `stderr.log`.
- **Tests:** t3580_round9_test.py TestProjectConfigIsPinned, TestWorkerSettingsArePinned, TestRealRuntimeLaunch (the real run.sh: the stub claude's argv has `--setting-sources user`, `--settings <wdir>/settings.json` with the pinned content, `--strict-mcp-config`, and no `--mcp-config`).

### 2026-10-01 — round 9: HEAD lookup, components, spend window, complete (codex 1–3, Claude R8-2 note, R8-3/4/5)
- **Chose (codex 1 / R8-4):** `_head_checked` returns '' only when git answers that HEAD is unborn: `rev-parse --git-dir` succeeds, HEAD is a symbolic ref, and `show-ref --verify` says that ref does not exist. Anything else raises `HistoryUnreadable`. `_task_history_fms` and `_git_components` use it.
- **Chose (codex 2):** fabric cards are parsed as YAML (CSafeLoader; leading `./` stripped). Each of the task's commits is resolved against the cards committed AT that commit and at HEAD (caches: blob sha -> fields, (repo, commit) -> map), so removing, renaming or relocating a card later keeps the attribution. **(Claude R8-2 note):** only the task's own commits count, meaning a subject that opens with a task-id list naming it (`T-3580: …`, `T-3598, T-3601: …`). A commit that merely mentions the id (a follow-up, a vendor sync) does not.
- **Chose (codex 3 / R8-3):** the weekly window applies to the dispatch's signed start epoch (`review_policy._row_time`). The row's own `ts` is ignored, and each dispatch counts at most once across the whole ledger, before the window. The arithmetic-only suites' `rt.unbound_spend` now also substitutes the time source (the row ts), documented there.
- **Chose (R8-5):** `complete` re-checks env.json, settings.json, prompt.md and brief.md against the signed registration (shared `_inputs_fault` with `start`), refuses on any change, and signs their hashes into the completion as `inputs`.
- **Docs (codex 4):** CLAUDE.md now names what can still be steered after this round, says that no kind pins a concrete model today, bounds the consult read (500 per topic), and gives the step-down cost at the floor (about 16 panels) and at the default ceiling (about 1,666). The env.sh and suffix wording in docstrings is corrected.

### 2026-10-01 — round 9: rung distribution under the current rule (Claude R8-2) — NOT changed, operator's decision
- **Measured** with `task_required_strength` over every Human criterion body, at HEAD after round 9 (so components come from own commits only). The sample is the 30 most recent task ids named in commit subjects:

| Required rung | Tasks | Share | Examples |
|---|---:|---:|---|
| 5 (three-vendor panel) | 14 | 47% | T-3580 (13 components), T-3603 (13), T-3586 (13), T-3587 (10), T-3604 (9), T-3581, T-3579, T-3610 (6), T-3578, T-3593/T-3576 (not revertible), T-3600, T-3569, T-3583 |
| 3 (signed single-reviewer run) | 13 | 43% | T-3621, T-3598, T-3602, T-3595, T-3594, T-3596, T-3584, T-3090, T-3585, T-3591, T-3592, T-3590, T-3535 (inception GO) |
| 1 (any registered independent dispatch) | 3 | 10% | T-3601, T-3599, T-3556 |

- **Reading:** about half of recent tasks need a panel that cannot be assembled until T-3582, so their reviewer-judged criteria close only through a step-down. That needs about 1,666 rung-5 panels' worth of that week's genuinely started dispatches at the default ceiling. Restricting components to own commits did not move T-3610: its 6 components are its own commits.
- **Not changed:** the threshold, counting subsystems instead of cards, and the medium hold. These are the operator's call (IW-7 policy).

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

### 2026-09-30T07:54:10Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-3580-t-3557-slice-3-fw-reviewer-judge---dispa.md
- **Context:** Initial task creation

### 2026-09-30T08:12:12Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-23T17:35:07Z — status-update [task-update-agent]
- **Change:** tags: +arc:independent-review

### 2026-12-10T12:02:53Z — status-update [task-update-agent]
- **Change:** horizon: now → next
- **Change:** status: started-work → captured (auto-sync)

### 2026-12-10T15:49:26Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Change:** horizon: next → now (auto-sync)

### 2026-12-10T21:34:35Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-5d7f1b53
- **Timestamp:** 2026-12-10T21:42:39Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Per-AC findings:**

- **AC#5 (Agent)** — A weekly spend ceiling is a config key in both registries (lib/config.sh and web/blueprints/config.py); when reached, the rung drops one step and the verdict says so; nothing is silently skipped
  - **AC-verify-mismatch** (narrow, heuristic) — `path=web/blueprints/config.py in: A weekly spend ceiling is a config key in both registries (lib/config.sh and web/blueprints/config.py); when reached, the rung drops one step and the `
