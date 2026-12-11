---
id: T-5724
name: "Screenshot retention slice 1: after a task closes, delete raw captures and
  review working copies that no ledger row or active review still cites (reference-aware,
  grace period, sweep log)"
description: >
  T-5723 GO (operator 2026-12-11: "go ahead with the three build slices"). Spec: docs/reports/T-5723-screenshot-storage.md
  (brief, measurements, outside consultation synthesis).

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: []
components: [bin/fw, lib/config.sh, lib/evidence_sweep.py, web/blueprints/config.py]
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
created: 2026-12-11T15:40:47Z
last_update: 2026-12-11T16:18:51Z
date_finished: 2026-12-11T16:18:51Z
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
  - ts: '2026-12-11T15:41:58Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 3
      D2: 2
      D3: 0
      D4: 0
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=3 (body:test-or-audit-check); D2=2 
      (body:telemetry-or-audit-entry); D3=0 (no-signal); D4=0 (no-signal); 
      F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0 (no-signal); F3=0 
      (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
cost_estimate_proposed:
  - ts: '2026-12-11T15:42:08Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (2-fabric-paths, 732-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=309,acs=7)
    rubric_sha: e4a00f38e801
---

# T-5724: Screenshot retention slice 1: after a task closes, delete raw captures and review working copies that no ledger row or active review still cites (reference-aware, grace period, sweep log)

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** operator 2026-12-11: screenshot storage is too large ("4 gigs for this session is a lot"); inception T-5723 GO, slice 1 of 3. Here: raw captures `.context/visual/` 303 MB PNG and review working copies `.context/working/judge-evidence/` 298 MB PNG, both untracked and never cleaned (docs/reports/T-5723-screenshot-storage.md).

**Problem / hypothesis:** nothing removes a task's screenshots once its review is over, so they accumulate forever. They cannot simply be deleted: verdict ledger rows cite some of them by path and SHA-256 (measured 2026-12-11 over .context/reviews/verdicts.jsonl: 39 citations under `.context/visual/`, 30 under `.context/working/judge-evidence/`, the rest in the evidence store), and a missing cited file fails verification.

**Goal:** a reference-aware sweep that deletes only screenshots no record or live review still needs, after a grace period, and logs what it did.

**Expected outcome:** `fw` has a sweep verb, dry-run by default, that lists and (with an explicit flag) deletes unreferenced raw captures and working copies of closed tasks; every cited file stays; `python3 lib/verdict_ledger.py audit` reports the same before and after; a log records each deletion. Scheduling it (cron) is the operator's call, not part of this slice.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] A sweep verb (e.g. `fw evidence sweep`, name the worker's choice, registered in `fw help`) is dry-run by default and deletes only with an explicit flag; it considers files under `.context/visual/<task>/` and `.context/working/judge-evidence/<task>/` only — `fw evidence sweep` (bin/fw route + `fw help` line, lib/evidence_sweep.py); dry-run unless `--apply`; walks only `.context/visual/T-*/` and `.context/working/judge-evidence/T-*/`
- [x] A file is deleted only when ALL hold: its task is closed (in `.tasks/completed/`) for longer than a grace period (a registry config key, default 14 days); no row in any `.context/reviews/*.jsonl` cites its path or its SHA-256; no review run for that task is in flight; and every evidence-store blob the task's rows cite re-verifies against its recorded hash — `sweep()`: completed-only + `date_finished` older than EVIDENCE_SWEEP_GRACE_DAYS (lib/config.sh + web/blueprints/config.py, default 14); text scan of every `.context/reviews/**/*.jsonl` line for path, ancestor directory, glob prefix or SHA-256; an open dispatch window or a run younger than the 4500 s TTL means in flight; store blobs cited by the task's rows (directly or via the migration map) re-hashed, any fault skips the whole task
- [x] Every deletion is appended to a sweep log (path, size, sha256, task, time); the verb prints counts and MB freed (or would free, in dry-run) — `.context/visual/sweep-log.jsonl` (git-ignored, append-only by the module), 142 rows from the real sweep; output prints files + MB deleted / would delete and kept-by-reason
- [x] `python3 lib/verdict_ledger.py audit` gives the same result before and after a real sweep on this repo (record both outputs); the dry-run figures for this repo are recorded in the task — before and after both "424 row(s), 0 failure(s) … exit 3: warnings only", `diff` empty; figures under ## Decisions
- [x] Regression tests in a fixture tree: a cited file is kept, an uncited file of a closed task past grace is deleted, an open task's files are kept, a file inside the grace period is kept, a failing blob re-verify aborts the sweep for that task; `tests/lint/config-registry-parity.bats` green; `bin/fw vendor self --check --task T-5724` clean — tests/unit/test_t5724_evidence_sweep.py 14 passed (also: SHA and directory citations kept, tampered and missing mapped blobs skip, in-flight dispatch and recent run keep, dry-run no-op); parity bats 3/3 ok; vendor check in sync

### Human
- [x] [REVIEW] The Watchtower configuration page shows the evidence-sweep grace setting with readable help text
  **Steps:**
  1. Open http://192.168.10.107:3000/config
  2. Find the row for `EVIDENCE_SWEEP_GRACE_DAYS`
  3. Read its default value and help text
  **Expected:** The row is present with default 14; its help text says it is the number of days after a task closes before `fw evidence sweep` may delete that task's screenshots that no review ledger cites; the row's layout matches the neighbouring rows and nothing is cut off.
  **If not:** Note what is missing or misrendered (row absent, text cut off); the entry lives in web/blueprints/config.py and lib/config.sh.
  **Evidence (producer, 2026-12-11):** Visual Verification state `config` shot with a steps file cropping to this row (`.context/visual/T-5724/config.steps.yaml`, crop step), one shot per width; Watchtower restarted first and `bin/fw watchtower current` passes.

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
  **Reviewer verdict:** green V-20261211-3b1719dc — reviewer-judge-t-5724-r3-2660cc9d99a7:reviewer (rung rung-3-termlink-single-reviewer), digest 2e2a9f5598e6; dispatch judge-t-5724-r3-2660cc9d99a7; evidence: .context/reviews/evidence/T-5724/AC1-judge-t-5724-r3-2660cc9d99a7.md, .context/reviews/evidence/blobs/2832ebe83e2b3ffd23a9a4a37a1f519e88ee6558eb4dea6fde72d14a86692958.webp, .context/reviews/evidence/blobs/b2e906ca8488684f70d1a049b19955c13613e35a039420f44122b04ce7f76f7a.webp, .context/reviews/evidence/blobs/dc551243e57955672529f1ffbf2a92b1e5886ad844897de3a4cbbbbe58c1e3d8.webp, .context/reviews/evidence/blobs/97a9e56de8ee282519cf5d54ba6a2f6b5c8152b41e5f7ced0261eca4895689c9.webp, .context/reviews/evidence/blobs/1b4d06a94a62384c16cbd1bb713476b92a55b080c5f0fdb70af93b0254cee7cd.webp, .context/reviews/evidence/blobs/edf7ce87d8b7445dbe0ad8021eabd1325357fc3c5dd36627e61b6d92b83e56c8.webp, .context/reviews/evidence/blobs/2278d96c47fc298e19dea0a43460031424362315a44e14a18f5a651b642a63b5.webp, .context/reviews/evidence/blobs/ee63900c754b80c2369c4c45be44f7e98abec9585dc97764ca794888525275c4.webp, .context/reviews/evidence/blobs/c20438a526af6833aec76ee4558923d779226783d6f5419cfc71eeb9c8769eb0.webp, .context/reviews/evidence/blobs/f0c50c0b141a4a2983eec6c904cff97f2ba91dd5a2981bb95f1846a5db4f4b32.webp, .context/reviews/evidence/blobs/2cecddfea7a5a22aea5402a775414f22f6223cd6c45190b3da4780ff83d59590.webp, .context/reviews/evidence/blobs/c969a997e2cf4bfa7d7f32a3577d90c6604ff8db48ca35b712160034480701be.webp, .context/reviews/evidence/blobs/a8b7c7d88ff9a8d6a5a55896c89034bc88a78a767b8005395781acb1c2261c33.webp, .context/reviews/evidence/blobs/f933c737e52d723849a81483cdda76827506c4273928639540e024107e8ddd91.webp, .context/reviews/evidence/blobs/35c049062a5aa3e007cef2cfbbd895d2079cdff4a1003c1663c9c0ac80d4773f.webp, .context/reviews/evidence/blobs/a6da137ee59ecf0844c3836c9cd48568f458a2803a1acb8cc912a94e5ceb393d.webp, .context/reviews/evidence/blobs/9c820f0a2b632c5581ee2b89188e7552b2d0620ed16958aab81c36ea640fddc5.webp, .context/reviews/evidence/blobs/7a3f659983bdc84e0f0952138257a38053fb2d77aca129db8dcf704d2128f693.webp, .context/reviews/evidence/blobs/bec250e2b7dd7dbad8106eeeb3fe6f3015bae52c3fedc3c4ce042600ded65951.webp; ledger .context/reviews/verdicts.jsonl

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| config | EVIDENCE_SWEEP_GRACE_DAYS row (default 14, help text) | ok | ok | ok | producer's observation: row present with default 14; help text wraps within its cell at every width, nothing cut off |

## Verification

bin/fw watchtower current
python3 -m pytest tests/unit/test_t5724_evidence_sweep.py -q > /tmp/.t5724-pytest 2>&1 && grep -q "14 passed" /tmp/.t5724-pytest
timeout 300 bats tests/lint/config-registry-parity.bats > /tmp/.t5724-bats 2>&1 && ! grep -q "^not ok" /tmp/.t5724-bats
test "$(grep -c '# skip' /tmp/.t5724-bats)" -eq 0
bin/fw evidence sweep --task T-0 > /tmp/.t5724-cli 2>&1 && grep -q "dry-run" /tmp/.t5724-cli
bin/fw help > /tmp/.t5724-help 2>&1; grep -q "evidence.*sweep" /tmp/.t5724-help
bin/fw vendor self --check --task T-5724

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

### 2026-12-11 — verb, log location, citation test
- **Chose:** `fw evidence sweep` (lib/evidence_sweep.py); log at `.context/visual/sweep-log.jsonl` (inside the already git-ignored `.context/visual/`, outside every `T-*` directory the sweep walks, append-only by the module); citations found by a text scan of every ledger line instead of by `verdict_ledger` field readers.
- **Why:** the scan covers every field verdict_ledger reads (`evidence`, `evidence_sha256`, run `captures`/`visual.shots`, completion `verdicts`, migration map) and keeps working when a ledger gains a field. A false "cited" keeps a file; a false "uncited" would break a row. In-flight is read from the dispatch/completion/run ledgers directly; unsigned rows count too, so it errs toward in flight.
- **Rejected:** reusing `verdict_ledger._read` per field (misses new fields, runs/captures); counting a bare `.context/visual` mention in prose as a directory citation (no row carries a scope root as a value, and counting prose kept every file). A scope root given as an exact JSON value still counts.

### 2026-12-11 — figures on this repo
- Dry-run: would delete 142 files, 11.6 MB; kept 1712 files, 614.1 MB (1061 cited by a review ledger, 479 closed less than 14 days ago, 172 task active).
- Real sweep (`--apply`): deleted the same 142 files / 11.6 MB across 51 tasks, 142 log rows. Backup of the deleted files: /tmp/t5724-backup/files.tar (local to this host, not durable).
- `python3 lib/verdict_ledger.py audit` before and after: identical (`diff` empty), "424 row(s), 0 failure(s), 5 acknowledged refusal(s), 0 void/provisional row(s), 35 not-checkable vote(s) — exit 3: warnings only".

### OPEN QUESTION — SHA-256 citations keep most of the space
The criterion keeps a file whose SHA-256 appears in any ledger row. On this repo almost every capture is hashed somewhere: review-runs `visual.shots[].sha256` / `captures[].sha256`, the T-5664 migration map's `old_sha256` (bytes the evidence store already holds), and verdict `evidence_sha256` values for the copy under `.context/reviews/evidence/`. So 1061 files (most of the ~600 MB) stay. Whether a hash recorded only in a run's capture list, or one whose bytes the store already holds, should still pin the raw file is a policy call this slice does not make. Narrowing it would free most of the space, but first needs proof that `verdict_ledger audit` never re-reads those files.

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

### 2026-12-11T15:40:47Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5724-screenshot-retention-slice-1-after-a-tas.md
- **Context:** Initial task creation

### 2026-12-11T15:41:56Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-11T16:18:51Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-297df936
- **Timestamp:** 2026-12-11T16:19:26Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 2

**Per-AC findings:**

- **AC#2 (Agent)** — A file is deleted only when ALL hold: its task is closed (in `.tasks/completed/`) for longer than a grace period (a registry config key, default 14 days); no row in any `.context/reviews/*.jsonl` cite
  - **AC-verify-mismatch** (narrow, heuristic) — `path=web/blueprints/config.py in: A file is deleted only when ALL hold: its task is closed (in `.tasks/completed/`) for longer than a grace period (a registry config key, default 14 da`
- **AC#3 (Agent)** — Every deletion is appended to a sweep log (path, size, sha256, task, time); the verb prints counts and MB freed (or would free, in dry-run) — `.context/visual/sweep-log.jsonl` (git-ignored, append-onl
  - **AC-verify-mismatch** (narrow, heuristic) — `path=context/visual/sweep-log.jsonl in: Every deletion is appended to a sweep log (path, size, sha256, task, time); the verb prints counts and MB freed (or would free, in dry-run) — `.contex`
