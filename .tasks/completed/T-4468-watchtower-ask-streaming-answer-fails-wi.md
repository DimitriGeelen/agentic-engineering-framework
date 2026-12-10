---
id: T-4468
name: "Watchtower /ask streaming answer fails with ImportError: discovery.py imports
  _db_built_at, renamed to _db_opened_at in 0ed2f00f2"
description: >
  Found by w4463 (T-4463, termlink item 19) and verified 2026-10-20: web/blueprints/discovery.py:401
  'from web.embeddings import rag_retrieve, _db, _db_built_at, DB_PATH, STALE_SECONDS';
  web.embeddings has _db_opened_at (line 133), not _db_built_at (renamed in 0ed2f00f2).
  Every /search/ask streaming answer fails at import. Silent-ish: the SSE stream errors
  after the page loads. Fix the import (and every use of the old name in discovery.py),
  and add a test that imports the /ask code path (or calls the generator with a stub
  index) so a rename breaks a test, not the page. termlink carries the same fix locally
  (their T-3370). WEB-TOUCHING: watchtower restart + 'bin/fw watchtower current' in
  Verification; render gate [REVIEW] Human AC (it can go through fw reviewer judge).

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [arc:embeddings-strategy]
components: [tests/unit/test_t4468_ask_stream_import.py, C-003]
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
arc_id: embeddings-strategy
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
created: 2026-10-20T12:32:51Z
last_update: 2026-12-10T17:00:49Z
date_finished: 2026-12-10T17:00:49Z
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
  - ts: '2026-10-20T12:33:27Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 4
      D3: 3
      D4: 2
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=4 (body:fw-audit-or-doctor); D3=3
      (body:component-discoverability); D4=2 (body:env-class-handled); 
      F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0 (no-signal); F3=0 
      (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-22T07:46:12Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 3
      D2: 1
      D3: 0
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=3 (body:test-or-audit-check); D2=1 (body:log-or-error-line); 
      D3=0 (no-signal); D4=0 (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 
      (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-31T13:15:35Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 3
      D2: 1
      D3: 3
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=3 (body:test-or-audit-check); D2=1 (body:log-or-error-line); 
      D3=3 (body:component-discoverability); D4=0 (no-signal); F-RECALL=0 
      (no-signal); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal);
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
cost_estimate_proposed:
  - ts: '2026-10-20T12:45:27Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? (no-components-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=315,acs=6)
    rubric_sha: e4a00f38e801
  - ts: '2026-11-23T15:00:50Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (4-fabric-paths, 729-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=321,acs=6)
    rubric_sha: e4a00f38e801
---

# T-4468: Watchtower /ask streaming answer fails with ImportError: discovery.py imports _db_built_at, renamed to _db_opened_at in 0ed2f00f2

## Context

**Background / trigger:** found by worker w4463 (T-4463, TermLink item 19) and verified 2026-10-20: every Ask question on Watchtower's /search page failed.
**Problem / hypothesis:** the Ask stream's lazy import in web/blueprints/discovery.py still named `_db_built_at`, which T-3012 had renamed to `_db_opened_at`, so the SSE stream died with an ImportError (details under ## RCA).
**Goal:** Ask on /search streams answers again.
**Expected outcome:** asking a question shows status messages, then a streamed answer; a regression test drives the stream through the Flask test client.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] web/blueprints/discovery.py no longer references `_db_built_at`; the /search/ask stream imports `_db_opened_at`
- [x] Regression test tests/unit/test_t4468_ask_stream_import.py drives /search/ask through the Flask test client (stub index + stub LLM) and fails on the pre-fix import
- [x] Watchtower restarted; `bin/fw watchtower current` passes

### Human
- [x] [REVIEW] /search Ask streams an answer in the browser
  **Steps:**
  1. Open http://192.168.10.107:3000/search in a browser
  2. Click "Ask AI" and ask a question (e.g. "what is the release train?")
  **Expected:** status messages, then a streamed answer appear; no "ImportError" or a stream that dies silently
  **If not:** check the browser network tab for the /search/ask SSE response and note the error event
  **Evidence (producer, 2026-12-10):** raw stream `curl -sN "$(bin/fw watchtower url)/search/ask?q=what+is+the+release+train%3F"` → events model ×1, status ×2, token ×78, sources ×1, done ×1 (no error event). In a browser (Playwright, steps files under .context/visual/T-4468/): after Send the status line read "Searching knowledge base..." at 2 s and 8 s (state `ask-status`), then an assistant message streamed in and the Send button left its busy state (state `ask-answer`). Noted, not part of this criterion: the model in use is `dengcao/Qwen3-Reranker-0.6B:latest`, whose answer reads as visible reasoning, and the model drop-down text is cut at its 200 px max-width.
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
  **Reviewer verdict:** green V-20261210-38f65f5f — reviewer-judge-t-4468-r3-d203174c172a:reviewer (rung rung-3-termlink-single-reviewer), digest 8b7ca731f45b; dispatch judge-t-4468-r3-d203174c172a; evidence: .context/reviews/evidence/T-4468/AC1-judge-t-4468-r3-d203174c172a.md, .context/reviews/evidence/blobs/315546f1b183e8cbfb7ff7d84be33139074a26b74f4e1bd5e1aef4909b1a069e.webp, .context/reviews/evidence/blobs/3ea8a894671a62ed9bd6cfe428c62015a4943ce96e11d55c0cd00011c1ca9941.webp, .context/reviews/evidence/blobs/f89d95fb9a5118978c8f48be365339b26ee305c4e4ca55399dd2609aabffbabe.webp, .context/reviews/evidence/blobs/e73fdb5c3095291bc7a018124b1f6c653148d69a898dce5fdcd4bde685b8c67e.webp, .context/reviews/evidence/blobs/c02ecd75242ffc848209ba12570b2d1c96f37bd02337a76bb75b56bf51535d42.webp, .context/reviews/evidence/blobs/483a3da101acc1b83e9d5bc64d873de1bdd46953686aa98558df6016960429cc.webp, .context/reviews/evidence/blobs/0d116a219a300c6605b34bac69936857fb6939a15ad7f76d52965dc922101fb0.webp, .context/reviews/evidence/blobs/6454dadec668fa5648c62f570da79222b103f4c4527115c47badee4afd03de14.webp, .context/reviews/evidence/blobs/1892f7f0ca7928e968168ed5d433ebeda5bad6ea7e68f159f4c115c20a5f627b.webp, .context/reviews/evidence/blobs/868dc5eb2d915beb78542da18f8389217545ff1aafa15a16be314ed37f21f768.webp, .context/reviews/evidence/blobs/4ecae6974b94a7238860d01089053aa55d9b6f8c3a0ad4bd26301d46939153d2.webp, .context/reviews/evidence/blobs/0b0e11b72a03d5e4221ccb2c2cd0d4fbdfde451191ff3e9a4566040dffb2a888.webp, .context/reviews/evidence/blobs/5790da3b8cca0ce9b221d0f2a7fbe75f70132a38eced98ae45f7a9e8b1e2611f.webp, .context/reviews/evidence/blobs/b3cd2b3ef0211433d20e999e199a8ddec25bcf165a8a6149e7a4211e1a8f5ba5.webp, .context/reviews/evidence/blobs/76fadcda00eadbd92736673f5e3716150f62948488f9f3ab47738cb7d9da792a.webp, .context/reviews/evidence/blobs/341a04c5722a440784f9620a032136a1812206626c9dc24ae1cdcfe6cdf1632d.webp, .context/reviews/evidence/blobs/0f06df6ec9169c78e56eb23271bb8ab7783feb326b5fbd669af1439f4641ee02.webp, .context/reviews/evidence/blobs/a792fc6515c44af75dbe61779b31a0e4fae0d0369e4cb4091f7055bf75fff882.webp, .context/reviews/evidence/blobs/74adbfefee59c443d71b367402a196502ac6fea9f7f3575f51c45d45194b3a61.webp, .context/reviews/evidence/blobs/f52eb1a1620c8761d811298823d4e7921f5340727cae9033a1111799d643c7b5.webp, .context/reviews/evidence/blobs/76952f05eff6648211ba0a7722447ff99eeb4afd773f08dfba29d7f64a5ee0ce.webp, .context/reviews/evidence/blobs/a0347f948bdad29ff02662e4c863c383be91eff21eca2fabc29768bfe981179c.webp, .context/reviews/evidence/blobs/5833baff0e8dcc0679dde61d3ba126e2369a0a6d6b035cf1799b53477504a129.webp; ledger .context/reviews/verdicts.jsonl

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| ask-status | "Searching knowledge base..." status line after Send | ok | ok | ok | producer's observation: status line under the thread, Send button busy |
| ask-answer | streamed assistant answer in the chat thread | ok | ok | ok | producer's observation: user and AI messages shown, Send button ready again, no error box. Not in scope: the model drop-down text is cut at its max-width |

## Verification

# Shell commands that MUST pass before work-completed. One per line.
# Lines starting with # are comments (skipped). Empty lines ignored.
# The completion gate runs each command — if any exits non-zero, completion is blocked.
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
#
# Vendored-path hint (T-3236, T-4419): if you edited bin/fw, lib/, agents/, policy/,
# web/, tools/ or .tasks/templates/, run `bin/fw vendor self` and add
#     bin/fw vendor self --check --task T-XXXX
# (your own task id). It checks only the files your commits changed, so another
# worker's uncommitted edit does not block your close; that drift is listed as
# "in flight, not this task". The whole-tree `--check` stays for audit/pre-push.
! grep -q "_db_built_at" web/blueprints/discovery.py
python3 -m pytest tests/unit/test_t4468_ask_stream_import.py -q > /tmp/.t4468.out 2>&1 && grep -q passed /tmp/.t4468.out && ! grep -q failed /tmp/.t4468.out
bin/fw vendor self --check --task T-4468
bin/fw watchtower current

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
**Symptom:** every /search Ask answer failed. The page loaded, then the SSE stream died with `ImportError: cannot import name '_db_built_at' from 'web.embeddings'`.

**Root cause:** T-3012 (0ed2f00f2) renamed `web.embeddings._db_built_at` to `_db_opened_at` (web/embeddings.py:133). It updated embeddings.py and its tests but missed the lazy import inside the `_chat_stream` generator at web/blueprints/discovery.py:401 (and its use at :408).

**Why structurally allowed:** the import is function-local and runs only when the streaming generator is iterated, so importing the blueprint, starting the app and `GET /search` all succeed. No test drove /search/ask through to the body, and test_index_freshness.py asserts the old name is *gone* from embeddings without checking for readers of it. Flask streams the error after the 200 has been sent, so the server never logs a 500.

**Prevention:** tests/unit/test_t4468_ask_stream_import.py iterates the /search/ask SSE body through the Flask test client, with a stub index and a stub LLM. A future rename of any name that generator imports now fails a unit test, not the page.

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

### 2026-12-10 — closing out (autonomous run 2)
- **What changed:** the fix was a one-line rename miss (T-3012), but proving it in the browser needed a scripted capture: the answer only appears after 10+ s of "Searching knowledge base...", longer than the capture tool's default wait.
- **Plan impact:** none for the arc. Independent reviewer green V-20261210-38f65f5f (rung 3).
- **Triggered:** none filed. Noted for the arc: Ask runs on `dengcao/Qwen3-Reranker-0.6B`, a reranker model, so answers read as visible reasoning.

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
**Rationale:** The one-name import fix landed in 9c039230b. The regression test fails when the old name is restored and passes with the fix. The restarted Watchtower serves the fixed code: a live /search/ask stream gets past the import and emits the `retrieval` status. That leaves the browser check, which confirms the streamed answer renders.
**Evidence:**
- `sed s/_db_opened_at/_db_built_at/` on discovery.py → test_t4468_ask_stream_import.py: 1 failed; restored → 12 passed (with test_index_freshness.py)
- `bin/fw watchtower current` → current (pid newer than every web/ file) after `bin/fw watchtower restart`
- live `curl $(bin/fw watchtower url)/search/ask?q=...` → `{"type": "status", "phase": "retrieval"}`, no ImportError (the first answer can take over 60 s on a cold vector index)

## Decisions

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

### 2026-10-20T12:32:51Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-4468-watchtower-ask-streaming-answer-fails-wi.md
- **Context:** Initial task creation

### 2026-10-20T12:33:26Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-23T17:36:12Z — status-update [task-update-agent]
- **Change:** tags: +arc:embeddings-strategy

### 2026-12-10T17:00:49Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-28b63a3b
- **Timestamp:** 2026-12-10T17:01:42Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
