---
id: T-5879
name: "Remaining review writes left uncommitted: escalate note in the task file, verdict
  release / resolve-escalation, vision-probes and cost logs, a seat that dies before
  complete"
description: >
  Found by T-5852 (docs/reports/T-5852-build-report.md 'Not done'): after T-5852 the
  completion row and verdict apply are committed, but these still leave files dirty:
  (1) an escalate verdict's note in the task file (committing it with the verdict
  would make the reviewer a producer); (2) operator verdict release and resolve-escalation
  edit the task file and applied.jsonl without a commit; (3) .context/reviews/vision-probes.jsonl
  and .context/costs/reviews.jsonl; (4) a seat whose runtime dies before complete
  leaves its start row uncommitted. Need: each is committed by its writer or documented
  as intentionally left, keeping T-3581 provenance.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [review-ledger, field-832]
components: [lib/review_cost.py, lib/verdict_ledger.py, tests/unit/test_t3853_producer_text.py, tests/unit/test_t5486_vote_reuse.py, tests/unit/test_t5879_run_end_and_operator_commits.py]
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
created: 2026-12-24T20:25:32Z
last_update: 2026-12-25T18:54:10Z
date_finished: 2026-12-25T18:54:10Z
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
  - ts: '2026-12-24T20:30:53Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? 
      (no-components-no-fabric-paths-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=303,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-24T20:31:43Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 0
      D2: 0
      D3: 0
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=0 (no-signal); D2=0 (no-signal); D3=0 (no-signal); D4=0 
      (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 (no-signal); F3=0 
      (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-5879: Remaining review writes left uncommitted: escalate note in the task file, verdict release / resolve-escalation, vision-probes and cost logs, a seat that dies before complete

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** T-5852 (closed 2026-12-24) made the framework commit a review's completion row and what `verdict apply` writes. Its build report (docs/reports/T-5852-build-report.md, "Not done") names four writers that still leave files dirty in a consumer's checkout, the same class 832 reported on be.115.

**Problem / hypothesis:** (1) an `escalate` verdict writes a note into the task file, and the verdict commit cannot include it (that would make the reviewer a producer of the task); (2) the operator verbs `verdict release` and `verdict resolve-escalation` (lib/verdict_ledger.py ~5666, ~5694) edit the task file and applied.jsonl with no commit; (3) `.context/reviews/vision-probes.jsonl` and `.context/costs/reviews.jsonl` are appended by the judge and never committed; (4) a seat whose runtime dies before `complete` leaves its start row uncommitted until the next review commit.

**Goal:** Each of these is committed by its writer, under the ledger lock, with an identity that keeps T-3581 provenance (no row introduced by a producer's commit), or is documented in the code as intentionally left with the reason.

**Expected outcome:** After a judge run, and after release / resolve-escalation, `git status` is clean for the files those steps wrote, except an escalation's note in the task file, which is left and named (round 3, `## Decisions`); the cost and probe logs do not pile up uncommitted.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
<!-- Rewritten for round 3 (scope reduced, see ## Decisions). J1 (note exemption by reconstruction) and J3 (the judge's note commit) are withdrawn together with the code they described. -->
- [x] The custom commit routine is gone: every framework commit goes through `_commit_rows`, explicit paths, under the ledger lock
- [x] The escalation note stays uncommitted and is named on stderr at the end of the judge run; a commit touching the task file is producer work, whoever makes it
- [x] `verdict release` / `resolve-escalation` refuse a rewritten or torn applied.jsonl, and commit it (with the task file they changed; one that was already dirty is left and named) only when it is its committed content plus the exact row the verb wrote; otherwise the verb stands, nothing is committed, and the reason is printed and journalled
- [x] The cost, probe and register logs are committed at the end of the judge run only when each is its committed content plus whole rows of the kind its writer appends; a dead seat's start row is among them; any other file is left and named
- [x] A commit counts as a review record only when it adds whole rows to an allow-listed register or adds new plain evidence files; anything else under .context/reviews/, a merge and a git error are producer work and end vote reuse
- [x] Only a resolution row introduced by the operator verb's own commit changes vote reuse, and it seats a new panel; a malformed row is reported by the ledger audit and never crashes a reader
- [x] On this repository's history the ledger audit reports the same rows and results as before round 3
- [x] Round 3 regression: every test file touching verdict_ledger / judge_cli / review_cost green with and without PROJECT_ROOT, the related bats, `bin/fw test invariants`
- [x] N1: the operator verbs' and the run-end commit is read back and compared with the checked paths and bytes; a commit that differs is journalled, returned as an error, and never counts as a review record or a valid resolution
- [x] N2: an operator verb refuses before writing anything while applied.jsonl holds pending rows, and names them; the ledger audit WARNs, with the reason, on a well-formed resolution row that does not count
- [x] N3: a malformed nested entry in applied.jsonl is skipped with a WARN by `green_degraded_lines` and `widened_lines`, never a crash
- [x] N4: log rows end at a newline byte only; an added line that is not one JSON object is a fault and is never skipped
- [x] N5: a commit list and its path lists of different length is an error in `_producer_commits_between`, not a dropped commit
- [x] N6: in a project below the top of its repository, review records and operator resolutions are recognised, and a path outside the project is work
- [x] Round 4 regression: every test file touching verdict_ledger / judge_cli / review_cost green with and without PROJECT_ROOT, the related bats, `bin/fw test invariants`
- [x] P1 (replaces N1's local mark): whether a run-end commit is a review record, and whether a resolution counts, is decided from the commit's own content; a fresh clone gives the same answer as the checkout that made it
- [x] P2: a commit that cannot be read back is reported as "commit state unknown; do not re-run", never as "NOT COMMITTED"
- [x] P3: whole valid rows another writer appends between the check and the commit do not make the framework identity a producer
- [x] P4: `resolve-escalation` issues again a resolution that does not count, also when the note is gone; the refusal and the audit WARN name the command
- [x] P5: `_read` splits at a newline byte only, an unfinished last line is rejected where rows are validated, a pending copy of a counted row is named, and a history failure in the audit is a WARN
- [x] P6: a content filter that would change the committed bytes is refused before anything is written; without a repository the pending-row refusal does not apply; each commit's paths are asked for by its id
- [x] Round 5 regression: every test file touching verdict_ledger / judge_cli / review_cost / commit_records green with and without PROJECT_ROOT, the related bats, `bin/fw test invariants`
- [x] Q1: after its commit, `resolve-escalation` applies the counting rule to that commit; a rejection is returned as `commit_error` with the re-issue command and journalled, and every operator test asserts that the reported result agrees with `operator_resolutions`
- [x] Q2: only a run-end commit may hold further whole rows, an operator commit holds exactly its own row; before writing, the task file's mode and every other committed copy of it are checked
- [x] Q3: undecodable text or a missing criterion number refuses; the note is searched by verdict id in the whole committed file, and the row names every note its commit removed
- [x] Q4: the content-filter check before writing reads the complete row that is then written
- [x] Q5: unverifiable history is one WARN, distinct from a rewritten history, each with fitting advice; the audit and the re-issue path use readers that raise; rows of merged histories keep their own commit
- [x] Q6: without a repository nothing pending in applied.jsonl refuses an operator verb, and the new row is a line of its own
- [x] Ledger, history check and acknowledgements split lines at a newline byte only; no caller of `_read_strict` is left
- [x] Round 6 regression: every test file touching verdict_ledger / judge_cli / review_cost / commit_records green with and without PROJECT_ROOT, the related bats, `bin/fw test invariants`; ledger audit output and producer sets on this repository identical before and after
- [x] R1: after its commit, `resolve-escalation` asks the full reader rule, history included, whether the row it wrote counts, and reports exactly that: counts, counts with other content, does not count (with the way out that fits), or unknown
- [x] R2: a resolution issued again names its verdict ids (`--verdict-id`, printed in every re-issue command); with none named the open ones are listed and nothing is written, and an id that is no open escalation of the criterion is refused
- [x] R3: a note in the way is reported with its line and the advice for that place; the same id under another criterion does not block when the file itself shows that it is another criterion
- [x] R4: every reader in `lib/verdict_ledger.py` and `lib/review_cost.py` splits these logs with one function; task text and bytes come from one reading, so CRLF task files work for both verbs; the mode check tests for a regular file first
- [x] R5: without a repository no history check refuses a re-issue, and the audit says "no repository" without history-repair advice
- [x] R6: the tests compare the verb's report with the counting result by commit and row, and cover a hook that rewrites only a row's text, the log changed after the commit, re-issue after a foreign row, an id under two criteria, CRLF, and the audit without a repository
- [x] Round 7 regression: every test file touching verdict_ledger / judge_cli / review_cost / commit_records green with and without PROJECT_ROOT, the related bats, `bin/fw test invariants`; ledger audit output and producer sets on this repository identical before and after
- [x] T1: a resolution counts only when its digest is that of the criterion it names in its own commit's task file, and none of its escalations was raised on another criterion there; the verb refuses such a mismatch and names the criterion that matches now; an escalation with no recorded digest is blocked by a note of it anywhere; vote reuse goes by the digest
- [x] T2: a verdict id that no note and no review shows to be an escalation is refused, and the audit, the pending-rows message and the re-issue advice say so without a command
- [x] T3: a printed re-issue command names only escalations still open, for the criterion they belong to now, and works as printed
- [x] T4: a verdict id has the form V- plus letters, digits, - and _; anything else is refused at the verb and malformed in a row, and is never printed raw
- [x] T5: a failing repository check is one audit WARN; committed log blobs are read as bytes
- [x] T6: tests for each case, asserting the readers' answer and the verb's report, in the checkout and in a clone
- [x] Round 8 regression: every test file touching verdict_ledger / judge_cli / review_cost / commit_records green with and without PROJECT_ROOT (two single failures from test order and seat timing, explained in the report, green on re-run), the related bats, `bin/fw test invariants`; ledger audit output and producer sets on this repository identical before and after
- [x] V1: an escalation's criterion comes from the task file in the commit that brought its verdict row in, never from a resolution row; one id on verdicts that disagree is an integrity fault
- [x] V2: "no criterion has the text" and "more than one may be it" are told apart; both refuse, the second naming the candidates
- [x] V3: the verb, the readers and the printed advice ask one rule; a command is printed only when the verb would take it, otherwise the step to do by hand
- [x] V4: a resolution counts only when a committed verdict row raised each escalation it names; any other row settles nothing in any reader or the audit
- [x] V5: a note proves nothing about whose it is; notes of one id under several criteria refuse until the copy is removed
- [x] V6: tests for each case, in the checkout and in a clone, with every printed command run as printed
- [x] Round 9 regression: every test file touching verdict_ledger / judge_cli / review_cost / commit_records green with and without PROJECT_ROOT, the related bats, `bin/fw test invariants`; ledger audit output and producer sets on this repository identical before and after
- [x] X1: the check the verb and the printed advice share includes "resolved already"; such an id is in no printed command and is said to be that
- [x] X2: a verdict is neither recorded nor committed while the committed task file does not show the criterion as judged; an escalation that was committed so names its step by hand (reword, commit, judge again)
- [x] X3: advice for an uncommitted resolution row is only to commit the log and run the ledger audit again
- [x] X4: one check of a verdict row's shape, before it is used as a verdict or as a conflict
- [x] X5: tests for each case, in the checkout and in a clone, with every printed command run as printed
- [x] Round 10 regression: every test file touching verdict_ledger / judge_cli / review_cost / commit_records green with and without PROJECT_ROOT, the related bats, `bin/fw test invariants`; ledger audit output and producer sets on this repository identical before and after
- [x] Z1: the step for an escalation recorded beside another text ends once no criterion has that text; the test follows the step and asserts the audit output
- [x] Z2: a verdict row refused at commit goes with no later verdict commit, and neither does its receipt; it stays uncommitted on disk until the operator discards it (tested: refuse, judge again, commit, discard)
- [x] Z3: the valid rows of a batch are committed when another is refused; the refused ones are named and journalled each for itself
- [x] Z4: no answer from git at recording is a named refusal (`history-unreadable`), distinct from `not-as-committed`
- [x] Z5: the refusal for a mix of resolved and open ids names every open one, with a command that works
- [x] Round 10b regression: every test file touching verdict_ledger / judge_cli / review_cost / commit_records green with and without PROJECT_ROOT, the related bats, `bin/fw test invariants`; ledger audit output and producer sets on this repository identical before and after
- [x] AA1: a failure while rows are held back is a named, journalled refusal, and git is not asked for the rows a second time
- [x] AA2: the advice for an uncommitted row follows from what a commit of it would do now ("its worker commits it, or an operator discards it"; only the discard when the text differs or git does not answer)
- [x] AA3: the audit and `discard` see held rows; the start of a verdict commit and every new holder of the ledger lock restore them; no moment leaves a receipt without its row
- [x] AA4: tests for each, including a run killed at its commit and before and after every change of a file, in the checkout and in a clone
- [x] Round 10c regression: every test file touching verdict_ledger / judge_cli / review_cost / commit_records green with and without PROJECT_ROOT, the related bats, `bin/fw test invariants`; ledger audit output and producer sets on this repository identical before and after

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
python3 -m pytest tests/unit/test_t5879_run_end_and_operator_commits.py tests/unit/test_t5879_round5_derived_from_git.py tests/unit/test_t5879_round6_reported_as_counted.py tests/unit/test_t5879_round7_reported_by_the_reader.py tests/unit/test_t5852_completion_and_apply_commit.py tests/unit/test_t5486_vote_reuse.py -q > /tmp/.t5879 2>&1 && grep -q passed /tmp/.t5879
bin/fw vendor self --check --task T-5879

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

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

### 2026-12-24 — who commits an escalation's note in the task file
- **Chose:** the judge's end-of-run commit, as the framework identity `review-judge`, and only when the file differs from HEAD by nothing but escalation notes that applied.jsonl records (plus the owner hand-over that goes with them). Otherwise the file is left and named.
- **Why:** a commit that names the task and touches its file makes its author a producer (T-3581), so it can never be the reviewer. `review-judge` is no reviewer, so the escalate row still verifies and the ledger audit stays clean.
- **Rejected:** moving the note out of the task file. /review renders the criterion body and `resolve-escalation` edits the note there; a move would change web code outside this task.

### 2026-12-24 — the new commits must not void vote reuse (T-5486)
- **Chose:** `_producer_commits_between` skips a commit that, by its content, holds only review records and reviewer annotations in the task's own file. The review cost ledger counts as a review record, as the commit-msg hook already treats it (T-4469).
- **Why:** otherwise committing the note would read as producer work, and the next judge run would seat a fresh panel although the escalation still stands.
- **Rejected:** skipping by author name (anyone can commit under it); leaving the task id out of the message (the commit-msg hook wants one, and the trail would be lost).

### 2026-12-24 — independent review round 1 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details in `.context/private/security/T-5879/results/` (T-5578). Both: the normal escalation path works, verdict rows are not swept, refused commits are reported. Round 2 → FIX (property level):
- J1: the annotation-only exemption must not be decidable by line-matching. A commit is skipped only when the task file it produces equals, byte for byte, the parent's file plus exactly the notes and owner hand-over that verified, committed escalation records render; anything else (extra text, a carriage return or other line separator, a forged or edited note, a deleted genuine note, an owner change not recorded) is producer work.
- J2: `verdict release` / `resolve-escalation` validate APPLIED as append-only under the lock before writing and again before committing, and commit only their own new rows.
- J3: the judge's note commit is built from HEAD plus verified escalation rows (not the working APPLIED), commits from the validated bytes, and is skipped when APPLIED itself is faulted.
- J4: the cost-ledger exemption applies only to validated append-only additions to that ledger.
- J5: git errors refuse (no "absent" on error), renames and merges are producer work, a torn HEAD blob is refused, the cost lock is derived from the resolved ledger path and released before hooks run; resolve-escalation then re-judge frees the criterion (test).
- J6: adversarial tests for each.
- Until round 2 lands and is reviewed, T-5879 stays open and is a be-tag blocker.

### 2026-12-24 — independent review round 2 (codex UNSAFE, claude-code UNSAFE; both independent; uses logged) → scope reduced
Details in `.context/private/security/T-5879/round2/results/`. Holds: the byte-for-byte note reconstruction rejects forged/altered notes; merges and git errors count as producer work; the expected-HEAD update protects concurrent commits. Fails: location-based exemption for review files; unverified resolution records (working-tree rows can end vote reuse); the custom commit routine (`_commit_exact`) diverges from git commit in hook, index-lock, branch-identity and post-update handling. Separately, a PRE-EXISTING producer-set parsing weakness (since T-4133) → filed as T-5892 (horizon now).
- **Chose:** reduce T-5879 to what can be made safe simply. Round 3 removes `_commit_exact`, the annotation/escalation-note exemption from `_producer_commits_between`/producer attribution, and the judge's note commit: the escalation note stays uncommitted and is named (its round-0 behaviour, listed under Not done). Kept: operator verbs and the cost/probe/register logs committed through the normal commit path, each only when its file is committed history plus whole added rows of the kind its writer appends (exact-suffix check for the operator verb's own row); review-file exemption, if any remains, only for an allow-list of registers whose change is append-only; resolution rows count for vote reuse only when committed by the operator verb's own commit.
- **Why:** the exemption and the custom commit routine became most of the change's risk for the smallest benefit (one note line in the task file). Two rounds of review kept finding new ways around them.
- **Rejected:** a round 3 hardening `_commit_exact` and the exemption (more surface, more review rounds); moving the note out of the task file (web rendering, out of scope).

### 2026-12-25 — independent review round 3 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details in `.context/private/security/T-5879/round3/results/`. Both: round-2 classes closed (rewrites, deletions, modes, links, merges, git errors are work; unverified resolutions no longer change reuse; a later commit of the same bytes by another identity does not count). Both: evidence files exempt by location, register rows exempt by syntax, checked bytes not bound to committed bytes.
- **Split by origin.** Checked at the pre-T-5879 code (df60e1564): the producer set and vote reuse already skipped any commit wholly under `.context/reviews/` by location. Round 3 narrowed that; the remaining evidence/register looseness is a pre-existing class → filed as **T-5897** (content-bound review records; own review). Not a v1.8.16 regression.
- **Round 4 (what T-5879 itself introduced, narrow):** N1 after each framework commit, compare the commit's paths and blobs with the checked bytes; on mismatch journal it, return the commit error, and treat that commit as producer work; N2 the operator verb refuses before writing when applied.jsonl already holds pending rows, and the audit WARNs on well-formed resolution rows that do not count; N3 audit never crashes on malformed nested rows (`green_degraded_lines`, `widened_lines`); N4 rows split on `\n` only, and an added line that does not parse to an object is a fault; N5 strict pairing in `_producer_commits_between`; N6 projects below the repository top handled (strip the prefix; paths outside it are work).

### 2026-12-25 — independent review round 4 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details in `.context/private/security/T-5879/round4/results/`. Both: N2, N3, N6 largely hold. Both: N1's guarantee depends on an uncommitted local mark, so another clone (or a failed read-back) treats a differing commit as valid. Round 5 → FIX:
- P1: validity derived from git, the mark kept as diagnostic only. A resolution counts only when the commit's task-file blob equals the operator edit applied to the parent blob; a judge-identity run-end commit counts as a review record only when each changed file is its parent blob plus whole added rows that pass the row checks (`_added_fault`, `_foreign_row`) and only `_RUN_END_ROWS` paths change. Same answer in every clone.
- P2: read-back failures (any run error, not only HistoryUnreadable) report "commit state unknown", never "NOT COMMITTED".
- P3: a benign concurrent append of whole valid rows does not make the framework identity a producer (P1's rule accepts it).
- P4: a resolution that does not count can be re-issued (the verb accepts a verdict id with no effective resolution even if the note is gone); the refusal and the audit WARN name that step.
- P5: `_read` splits on `\n` only; unterminated final fragments are rejected at validation boundaries; duplicate-row warnings track occurrence (commit + position), not dict equality; the audit's reason generation is inside its error handling.
- P6: content filters (autocrlf, clean, ident) detected before writing (hash-object --path vs raw) and refused with a reason; the pending-row refusal applies only when a repository exists; equal-length commit/path pairing checked by commit id.

### 2026-12-25 — independent review round 5 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5879/round5/results/`. Both: deriving the answer from the commit closes the clone disagreement; no path found that lets a non-genuine commit count, apart from one low case where "cannot tell" is read as "no note". The main defect runs the other way: the verb can report success for a resolution its own counting rule rejects. Round 6 → FIX (property level):
- Q1: after an operator commit, the verb applies the counting rule to the commit it made; any rejection is reported as an error with the re-issue command. Tests assert the verb's reported result agrees with the counting rule in every operator test.
- Q2: the "more whole rows" tolerance applies to the run-end writer's identity only; an operator commit must add exactly the verb's row. Before writing, the verb checks file mode and every other copy of the task file, not only the bytes.
- Q3: "cannot tell whether the note is still there" (undecodable file, renumbered criterion) refuses; the note is searched for by verdict id across the whole committed file, and the ids removed from the parent are a subset of the row's ids.
- Q4: the filter check before writing uses the complete row the verb will write.
- Q5: in the audit, unverifiable history is one WARN distinct from a verified violation, with recovery advice that fits it; the readers it uses raise on read failure rather than returning empty; line origins are matched by content and occurrence across merges.
- Q6: without a repository, nothing pending refuses the verb (or the narrower contract is stated and tested).
- Not chosen: freezing row formats as versioned schemas with golden commits (claude-code 4) — real but a separate concern; recorded as a residual.

### 2026-12-25 — independent review round 6 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5879/round6/results/`. Both: no commit newly counts outside the stated identity limit; Q2-Q4 hold. Remaining: reporting disagreements, one way a re-issue resolves an id the operator did not choose, and over-refusals. Round 7 → FIX (property level):
- R1: after its commit, the verb asks the full reader rule (history included) whether the row it wrote counts, by commit and row identity, and reports exactly that: counts, counts with other content (no re-issue advice), does not count (re-issue advice), or unknown.
- R2: a re-issue resolves only the verdict ids the operator named; the re-issue command names them, and ids from rows the operator did not write are refused or listed for explicit confirmation.
- R3: the note search reports where it found a note (line) and does not deadlock when a verdict id legitimately appears under another identifiable criterion; advice names the right place.
- R4: one line splitter for every reader of these logs; task-file checks read text and bytes from the same source (CRLF task files work for both verbs); the file-mode check tests for a regular file first.
- R5: without a repository, re-issue with no note left is not refused by history checks, and the audit says "no repository" instead of history-repair advice.
- R6: tests compare the verb's report with the counting result by row identity, not by count; cases for a hook that rewrites only a row's text, the log changed after the commit, re-issue after a foreign row, an id under two criteria, CRLF, and the audit without a repository.

### 2026-12-25 — independent review round 7 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5879/round7/results/`. Both: R1, R4, R5, R6 hold; no commit outside the identity limit newly counts by itself. Both found the same two gaps, one introduced by round 7: the criterion digest on a resolution row is trusted without being bound to the criterion the row names, so after renumbering a resolution can count while the escalation's note still stands; and ids known only from a row the operator did not write are still accepted by `--verdict-id` (the audit even prints that command). Round 8 → FIX (property level):
- T1: a resolution's digest must equal the digest of the criterion it names, in its own commit's task file; each verdict id is bound to the criterion it was raised on (from the escalating verdict or an earlier row); on a mismatch the verb refuses and names the criterion that now matches; with no recorded digest, a note of that id anywhere blocks.
- T2: an id supported only by a resolution row (no note, no escalation record) is refused, and the audit, pending-rows message and re-issue advice say so instead of printing a ready command.
- T3: printed re-issue commands name only the ids still unsettled.
- T4: verdict ids must match the verdict-id form (no control characters, no leading dash).
- T5: the audit's repository check runs inside its error handling; committed log blobs are read as bytes (no decode/encode round trip).
- T6: tests for each case above, asserting both reader rejection and the verb's report, in the checkout and in a clone.

### 2026-12-25 — independent review round 8 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5879/round8/results/`. Both: binding the row's digest to its criterion closes round 7's renumbering hole in the ordinary case; T4 and T5 hold. Both find the same remaining weakness: which criterion an escalation belongs to is inferred from evidence that can be planted or is ambiguous (earlier resolution rows that never counted, a verdict without a digest, a second escalation row with the same id, identical criterion texts after renumbering), and "ambiguous" is treated like "text gone". Readers and verb also still disagree in places, and some printed commands are refused. Round 9 → FIX (property level):
- V1: an escalation's criterion is derived from verified history only: the task file in the commit that introduced the escalating verdict row (its number and text there), mapped to the current file; never from resolution rows. Duplicate verdict ids with conflicting criteria are an integrity fault.
- V2: the mapping distinguishes "no surviving match" from "more than one possible match"; any outcome other than exactly one criterion refuses, naming the candidates.
- V3: one eligibility function decides for the verb, the readers (`_not_the_verbs_commit`, `operator_resolutions`, `_open_ids`) and the printed advice (`_way_out`); a printed command is one that function accepts, otherwise the advice names the manual step.
- V4: a resolution counts only when its escalation is backed by a valid escalating verdict row; a row naming an id with no such verdict does not settle anything in any reader or audit.
- V5: removing a note is not proof that it belonged to the named criterion; notes of one id under several criteria refuse.
- V6: tests: duplicate texts with movement, a planted second escalation row, a planted earlier resolution row, a digestless verdict, notes of one id under two criteria, every printed command executed as printed.

### 2026-12-25 — independent review round 9 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5879/round9/results/`. Both: V2 and V5 hold; binding from the introducing commit closes round 8's planted-resolution routes. Two groups. (A) Rows appended to the ledger by a process on this host: a later duplicate verdict id lets an old resolution settle a different escalation or end its vote reuse; a malformed row with the same id blocks a genuine escalation; an escalation recorded by an ineligible reviewer backs a resolution. (B) Real defects: printed advice still names commands the verb refuses (an already-resolved id is not part of the shared check, so V3 does not fully hold); a genuine escalation becomes permanently unresolvable when the task file changed between judging and committing the verdict, with no manual step named; the advice for a pending row defeats itself.

### 2026-12-25 — scope: on-host manipulation is the T-3581 limit; final round fixes real defects (operator)
- **Chose (operator, 2026-12-25, option "1", same ruling as T-5892):** findings that need rows appended to the ledger or logs by a process on this host (duplicate verdict ids, junk rows, rows naming ineligible reviewers) are accepted under T-3581. Only real defects are fixed; if the final round's review finds only that class, the task closes.
- **Rejected:** fixing every planted-row variant.
- Round 10 (final) → FIX (property level): X1 the shared eligibility check includes "already resolved", so printed advice never names a command the verb refuses (drop resolved ids, or say "resolved already"); X2 a verdict whose digest does not match the task file it is committed with is refused at record/commit time, and an existing such escalation gets a named manual step (reword and judge again) instead of becoming silently unresolvable; X3 advice for a pending row says only "commit it, then re-run the audit"; X4 structural validation is applied consistently before a row is used either as a verdict or as a conflict (cheap, removes an accidental block); X5 tests run every printed command as printed.

### 2026-12-25 — independent review round 10 (codex SAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5879/round10/results/`. Both: no path by which a criterion closes or a verdict counts when it should not; X3 holds; X1, X2, X4 hold with wording qualifications. Remaining items are advice and recovery → round 10b (short), then a narrow confirmation review of that diff:
- Z1 once the operator has reworded and re-judged, the old escalation's manual step is no longer repeated (no present criterion with that text means "text gone", not "reword again"); the test asserts the audit output after the step is followed.
- Z2 a verdict row refused at commit is never committed by a later run beside a text it was not judged on: every pending verdict row a commit would introduce is checked, and what happens to a refused one is defined and tested (refuse, re-judge, commit).
- Z3 a mismatch on one verdict does not hold back valid verdicts in the same batch without saying so; refusals are journalled per id.
- Z4 a git failure in the record-time check is a named refusal, distinct from "not as committed", never an uncaught exception.
- Z5 the refusal for a mix of resolved and open ids lists the open ones correctly.
- Wording: the build report states X1 and X2 with the qualifications codex gave (a resolved id whose note remains may be named to remove the note; record refuses an observed mismatch, commit refuses one detected afterwards).

### 2026-12-25 — confirmation review of round 10b (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5879/round10b/results/`. Both: Z1-Z5 hold; no path by which a criterion closes or a verdict counts when it should not. Round 10b's new holding of refused and foreign pending rows has edges of its own (property level):
- a history read that fails while rows are held back escapes as an exception instead of a named, journalled refusal (a caller could record the verdict again);
- advice for a held row is derived from the journal, so it can still say "commit it" for a row that can no longer count;
- a run killed while rows are held leaves them out of the ledger, unseen by the audit and by discard, and in one window leaves a receipt without its row.

### 2026-12-25 — finish: one last round 10c, then close without a further review (operator)
- **Chose (operator, 2026-12-25, option "1"):** round 10c fixes the three edges with tests, and T-5879 closes on the round-10b confirmation review already done; no further two-vendor round.
- **Rejected:** 10c plus another confirmation review (option 2); removing the row holding (option 3).
- Round 10c → FIX (property level): AA1 a history read that fails while rows are held back is caught with the other run errors and returned as a named, journalled refusal (best: reuse the pending lines already computed instead of reading again); AA2 advice for a held row is derived from its current eligibility at print time ("its worker commits it" / "discard it"; only "discard" when git cannot answer), not from the journal; AA3 held rows are restored at the start of every verdict commit and whenever the ledger lock is taken, the audit and `discard` see held rows, and the row and its receipt are held and restored together (no window with a receipt and no row); AA4 tests for each, including a run killed while rows are held.

### 2026-12-25 — round 3: places where the spec could not be taken literally
- **Chose:** (c) the operator's ruling and mention-mark ledgers are on the register list, added rows only, because recording a ruling would otherwise end vote reuse; (a) new evidence files stay review records when they are plain, not executable, and under `.context/reviews/evidence/T-…/` or the image store under a content-hash name; (b) an operator commit that touches applied.jsonl alone also counts as the verb's own commit, not only one that touches the task file too.
- **Why:** (a) every verdict commit adds its evidence, so counting that as work makes each reviewer a producer and voids its own verdict (measured on this repository: 32 existing verdicts failed the audit when only the image store was missing from the list). (b) The escalation note is no longer committed, so resolving it usually returns the task file to its committed content and leaves nothing in it to commit.
- **Rejected:** the literal reading (registers only; exactly two files), for those reasons.

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-24T20:25:32Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5879-remaining-review-writes-left-uncommitted.md
- **Context:** Initial task creation

### 2026-12-24T20:49:00Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Change:** horizon: next → now (auto-sync)

### 2026-12-25T18:54:10Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-340c3379
- **Timestamp:** 2026-12-25T18:58:48Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
