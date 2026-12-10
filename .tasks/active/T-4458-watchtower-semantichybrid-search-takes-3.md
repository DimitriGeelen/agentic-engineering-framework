---
id: T-4458
name: "Watchtower semantic/hybrid search takes 30-90+ s per query and returns HTTP
  500 under load: every query scans 747k chunks (2.3 GB of vectors); old handovers
  alone are ~500 chunks each"
description: >
  Found 2026-10-20 while routing T-4350 through fw reviewer judge. Measured (load
  avg ~18): /search?q=release%20decision (hybrid) -> HTTP 500 after 9-20 s with a
  normal-looking page and no error text; mode=semantic -> no answer within 90 s; mode=keyword
  -> 200 in 0.07 s; even / took 68 s while a semantic query was in flight (requests
  serialise behind it). The embedding call itself is fast (ollama nomic-embed-text-v2-moe:
  0.09 s). The index (.context/working/fw-vec-index.db) is 3.46 GB: 13,434 docs, 747,756
  chunks, 0 free pages, no duplicate paths, so it is not T-4350 bloat; it is corpus
  size. Handovers dominate (S-2026-0816-* ~500 chunks each). Localise: where the 500
  comes from (a timeout wrapper around _execute_search? render_page?), and why one
  slow request blocks others (threaded=False?). Options to evaluate: exclude or summarise
  old handovers/large generated files from the index, an ANN index instead of brute-force
  KNN, a hard per-query deadline that degrades to keyword results with a visible notice
  (never a blank 500). Measure before/after.

status: started-work
workflow_type: build
owner: agent
horizon: now
tags: [arc:embeddings-strategy]
components: []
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
created: 2026-10-20T11:24:25Z
last_update: 2026-12-10T16:08:20Z
date_finished:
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
  - ts: '2026-10-20T11:30:35Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? (no-components-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=294,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-11-23T15:00:50Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (7-fabric-paths, 727-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=366,acs=8)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-10-20T11:31:27Z'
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
  - ts: '2026-10-22T07:46:11Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 1
      D2: 0
      D3: 0
      D4: 2
      F-RECALL: 1
      F-AUTONOMY: 0
      F3: 0
      F1: 1
      F2: 0
    rationale: D1=1 (body:fix-without-learning); D2=0 (no-signal); D3=0 
      (no-signal); D4=2 (body:env-class-handled); F-RECALL=1 
      (body:episodic-only); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=1 
      (body/components:context-fabric-incidental); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-31T13:15:35Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 2
      D2: 0
      D3: 3
      D4: 2
      F-RECALL: 1
      F-AUTONOMY: 0
      F3: 0
      F1: 1
      F2: 0
    rationale: D1=2 (body:learning-ref); D2=0 (no-signal); D3=3 
      (body:component-discoverability); D4=2 (body:env-class-handled); 
      F-RECALL=1 (body:episodic-only); F-AUTONOMY=0 (no-signal); F3=0 
      (no-signal); F1=1 (body/components:context-fabric-incidental); F2=0 
      (no-signal)
    rubric_sha: e4a00f38e801
---

# T-4458: Watchtower semantic/hybrid search takes 30-90+ s per query and returns HTTP 500 under load: every query scans 747k chunks (2.3 GB of vectors); old handovers alone are ~500 chunks each

## Context

**Background / trigger:** 2026-10-20, Watchtower semantic/hybrid search on this host took 30–90+ s per query and often returned HTTP 500, and other pages stalled while a search ran (measurements below).
**Problem / hypothesis:** the keyword index was rebuilt without a lock in one host-wide directory, so concurrent rebuilds deleted each other's files (the 500s), and the vector leg ran with no deadline on the request thread (the stalls) — localisation below.
**Goal:** `/search` never answers 500 and never holds a request thread for the full length of a slow semantic leg.
**Expected outcome:** a per-project, locked keyword index; a 10 s deadline on the vector leg, after which the page shows keyword results with a visible "semantic search timed out" notice; other pages keep answering while a search runs.

### Localisation (2026-10-20, before any change)

Read from the live server's stderr (`/proc/<pid>/fd/2` — its log file is deleted, T-4459):

1. **The 500 is the keyword index, not the vector side.** Every `/search` 500 at
   13:18 has the same traceback: `web/search.py:82 writer.commit()` or
   `web/search.py:54 tantivy.Index(...)` raising `FileDoesNotExist(...fieldnorm|meta.json)`
   or `LockBusy`. `build_index()` (`web/search.py:41`) wipes and rebuilds ONE fixed
   on-disk directory, `/tmp/fw-search-index`, with no lock, whenever the singleton is
   older than 60 s. Two request threads (the server is `async_mode="threading"`,
   `web/app.py:270`) — or two processes: the path is host-wide, shared by every
   project's Watchtower and every test fixture — rebuild it at once and delete each
   other's segment files. `_execute_search` (`web/blueprints/discovery.py:221`) catches
   the vector failure and falls back to `bm25_search` — which hits the same broken
   directory, unguarded, so the exception reaches Flask's 500 handler.
2. **The server does not serialise requests by design** (threaded), but the vector
   leg runs on the request thread with no deadline, and it also calls
   `index_stats()` (`web/embeddings.py:1832`: `COUNT(*)` and `COUNT(DISTINCT path)`
   over 747k rows) on every search. Brute-force KNN over 2.3 GB of float vectors on
   a host at load ~18 with 31 GB in swap is IO/CPU bound; other pages contend for the
   same CPU/disk and the shared sqlite handle. Measurements below.
3. **The keyword index build itself is slow and sat on the request thread.** It reads
   13,444 files (238 MB) and takes 17 s at load ~21; any request arriving after the
   60 s singleton TTL paid it synchronously. The startup warm-up (T-4363) GETs
   `/search` with no query, so it never built this index either.

### Measurements (live index, read-only; `/search?q=release+decision`)

Before (load ~21, components timed directly): keyword build 17.0 s, keyword query
0.001 s, embed 0.31 s, KNN k=120 5.5–6.0 s, vec `index_stats` 2.5 s. Via HTTP
(description, load ~18): hybrid 500 after 9–20 s; semantic >90 s; `/` 68 s.

After (Watchtower restarted, warm-up done, load ~38): hybrid 200 3.8–6.7 s, semantic
200 3.6 s, keyword 200 0.16 s, no 500. Before the warm-up fix, a cold first hybrid at
load ~78 hit the 10 s deadline and rendered keyword results with the notice (200,
89 s total — the synchronous first keyword build, now done by the warm-up); a
concurrent semantic search ran 4.0 s while `/` answered (19 s at load ~78, 1.4 s
with nothing in flight).

### Index composition (proposal only, not implemented)

748,983 chunks: task files 358,767 (47.9 %, 4,455 files, ~80 chunks each), handovers
287,958 (38.4 %, 2,692 files, ~107 each), episodic 69,803 (9.3 %), docs 26,198 (3.5 %).
KNN is brute-force and linear in chunk count, so dropping handovers older than e.g.
30 days would cut the scan by up to ~38 % (≈6 s → ≈3.7 s at load ~20). That is a
recall trade (old handovers stop being semantically findable; still keyword-findable)
and needs a reindex, so it is a design decision for the operator, not part of this
fix. With the deadline in place the measured win is latency, not correctness.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] Keyword index no longer shares a host-wide on-disk directory and rebuilds under a lock: N concurrent `web.search.search()` calls across a forced rebuild raise nothing (test `tests/unit/test_t4458_search_degrade.py`)
- [x] `/search` never returns 500 when the keyword or vector leg raises: it renders 200 with keyword (or empty) results and a visible degraded notice (test)
- [x] Vector leg (search + vec stats) runs under a deadline (`VECTOR_DEADLINE_SECONDS`, 10 s); past it the page returns keyword results with a visible "semantic search timed out" notice and the request thread is freed (test with a slow stub)
- [x] Latency measured before/after on the live index, read-only, recorded in this task
- [x] Watchtower restarted and current; vendored copy in sync

### Human
- [ ] [REVIEW] Degraded-search notice reads clearly and the page stays usable
  **Steps:**
  1. Open http://192.168.10.107:3000/search and search for `release decision` (default hybrid mode)
  2. If the semantic leg is slow on the host, a notice above the results says semantic search timed out and shows keyword results; otherwise results appear as before
  3. While a semantic search is running, open http://192.168.10.107:3000/ in another tab
  **Expected:** no blank "500 Internal Server Error" page; the notice (when shown) is visible and understandable; the dashboard is not held for the full duration of the search
  **If not:** note the URL, mode and the time, and check `cat /proc/$(cat /opt/999-Agentic-Engineering-Framework/.context/working/watchtower.pid)/fd/2 | tail -50`
  **Evidence (producer, 2026-12-10 17:08, load ~7):** `/search?q=release+decision` (hybrid) → 200 in 3.7 s, 20 results, no timeout notice (the semantic leg finished inside the deadline, the criterion's "otherwise" branch); `/search?q=release+decision&mode=semantic` → 200 in 3.1 s while `/` requested 0.5 s later → 200 in 1.0 s (dashboard not held). Page shots at 1024/1440/1920 under ## Visual Verification. The timed-out-notice state could not be produced on demand on a fast host; it is pinned by the slow-stub test in tests/unit/test_t4458_search_degrade.py.
  **Evidence round 2 (after amber V-20261210-7cfaf01d):** (1) degraded state — a temporary second instance of the same code (127.0.0.1:3917, started from a scratch launcher that only sets `web.blueprints.discovery.VECTOR_DEADLINE_SECONDS = 1.0`, then `create_app()`; stopped after capture) rendered `/search?q=release+decision` as 200 with the notice "Semantic search timed out after 1 s; showing keyword results instead." above 30 keyword results; shots: Visual Verification state `search-degraded`. (2) server-side concurrency — the live Watchtower's own request log (`/proc/<pid>/fd/2`, werkzeug lines are written when a response completes): a semantic search was sent at 16:31:04.45Z and `/?probe=t4458-concurrency-probe-1796920264` at 16:31:04.75Z; the log shows `[10/Dec/2026 17:31:07] "GET /?probe=t4458-concurrency-probe-1796920264 HTTP/1.1" 200` before `[10/Dec/2026 17:31:09] "GET /search?q=[redacted]&mode=semantic HTTP/1.1" 200` (log times are local, UTC+1; query text redacted by T-4061). The dashboard finished while the search was still running.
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

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| search-results | hybrid results for "release decision" (header line, filter chips, result cards) | ok | ok | ok | producer's observation: 20 results, no 500, no timeout notice (fast path). Unrelated to this task: the second filter chip shows "(16)" with no category label |
| search-degraded | "Semantic search timed out after 1 s; showing keyword results instead." notice above keyword results | ok | ok | ok | producer's observation: notice shown in a bordered line under the search box, results and filter chips below it. Captured from a temporary instance with the deadline forced to 1 s (see the criterion's round-2 evidence) |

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
python3 -m pytest tests/unit/test_t4458_search_degrade.py -q > /tmp/.t4458.out 2>&1 && grep -q passed /tmp/.t4458.out && ! grep -q failed /tmp/.t4458.out
! grep -q 'Path("/tmp/fw-search-index")' web/search.py
bin/fw watchtower current
bin/fw vendor self --check --task T-4458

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

**Symptom:** Watchtower `/search` (hybrid, the default) returned a generic "500 Internal Server Error" page after 9–20 s; semantic mode took >90 s; other pages slowed while a search ran.

**Root cause:** `web/search.py:41 build_index()` wiped and rebuilt one fixed host-wide directory (`/tmp/fw-search-index`, `web/search.py:20`) with no lock, every 60 s, on the request thread. In the threaded server two requests (or two Watchtowers / test fixtures on the host) rebuilt it at once and deleted each other's segment files (`FileDoesNotExist ... .fieldnorm|meta.json`, `LockBusy` in the live stderr). `web/blueprints/discovery.py:_execute_search` caught the vector failure, but its keyword fallback hit the same broken directory unguarded, so the exception reached Flask's 500 handler. Separately, the vector leg (5–6 s KNN + 2.5 s `index_stats` COUNTs, far more under load) ran unbounded on the request thread.

**Why structurally allowed:** the keyword index dates from a single-instance server; nothing tested concurrent rebuilds, the fallback path had no test of its own failure, and the cause was invisible because Watchtower's log file had been deleted under the running process (T-4459), so the 500s left no readable trace.

**Prevention:** each build gets its own directory under a lock and a stale index is served while a background thread rebuilds (`web/search.py`); `_execute_search` never raises and puts the vector leg under a deadline with a visible notice; the warm-up builds the keyword index at start (`web/warmup.py`). `tests/unit/test_t4458_search_degrade.py` pins it (7 tests; 6 fail on the pre-fix code).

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

### 2026-10-20T11:24:25Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-4458-watchtower-semantichybrid-search-takes-3.md
- **Context:** Initial task creation

### 2026-10-20T11:32:25Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-23T17:36:11Z — status-update [task-update-agent]
- **Change:** tags: +arc:embeddings-strategy
