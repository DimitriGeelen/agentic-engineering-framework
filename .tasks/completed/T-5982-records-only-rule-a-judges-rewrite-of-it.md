---
id: T-5982
name: "Records-only rule: a judge's rewrite of its own evidence files, in the commit
  that records the verdicts citing them, is a review record, not work"
description: >
  Operator ruling 2026-12-27: 'narrow the rule' (option 1). ring20 T-764 rows V-20261001-ec650595,
  -87b6ced9, -8eea456b FAIL as reviewer-is-producer because judge commit 14734e388
  rewrote evidence files named for its own worker id while recording the verdicts
  citing them. Two-vendor review before shipping (be.124).

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [verdict-ledger, be122-field]
components: [lib/verdict_ledger.py]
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
created: 2026-12-27T13:27:48Z
last_update: 2026-12-27T19:48:07Z
date_finished: 2026-12-27T19:48:07Z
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
  - ts: '2026-12-27T13:30:42Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 1
      tier: 2
      effort: 8
    rationale: blast_radius=1 (1-fabric-paths, 0-dependents); tier=2 
      (workflow:build); effort=8 (lines=305,acs=6)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-27T13:31:34Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 4
      D3: 0
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=4 (body:fw-audit-or-doctor); D3=0
      (no-signal); D4=0 (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 
      (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-5982: Records-only rule: a judge's rewrite of its own evidence files, in the commit that records the verdicts citing them, is a review record, not work

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** proxmox-ring20-management, be.122 field follow-up (msgs 171fa290, fe107c82, 2026-12-27). Their audit FAILs three T-764 rows (V-20261001-ec650595, -87b6ced9, -8eea456b) "reviewer is producer — worker 'reviewer-judge-t-764-r1-284cf7ee0756' matches producer". The judge's own verdict commit 14734e388 (author reviewer-judge-t-764-r1-284cf7ee0756 <reviewer@aef.local>, 2026-10-01) changed only: applied.jsonl +1, recorded.jsonl +3, refusals-interim.jsonl +3, verdicts.jsonl +3, and four evidence files `.context/reviews/evidence/T-764/AC{1..4}-judge-t-764-r1-284cf7ee0756.md` (one emptied, two rewritten, one added). Nothing outside that judge's records. No completed fix covers it, so acknowledging is not honest. Operator ruling 2026-12-27, choosing among narrowing the rule, an operator disposition for historic rows, or no change: "narrow the rule, and cut be.123 now".

**Problem / hypothesis:** `lib/verdict_ledger.py` `_records_only` (T-5879 round 3) treats any rewrite of an existing evidence report as work, so a judge that rewrites its OWN evidence files while recording the verdicts citing them becomes a producer of the task it only reviewed. The rule's purpose is that evidence cannot change after a verdict cites it; here the verdicts are recorded in the same commit, citing the rewritten bytes (the evidence hash check binds them).

**Goal:** a commit is still a review record when, besides what `_records_only` already admits, it rewrites (or empties/deletes) evidence files whose name carries the committing judge's own worker id, and every verdict row in that commit citing those files is added in the same commit. Anything else stays work: another worker's evidence, a rewrite with no verdict row in the commit, a rewrite after a verdict in an earlier commit cited the file, task files, source.

**Expected outcome:** ring20's three T-764 rows pass the audit without an acknowledgement; every T-5879/T-5892/T-5904/T-5972 protection still holds; our own ledger still reports 0 failures.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] `_records_only` admits a commit whose evidence changes are rewrites, emptyings or deletions of files named for the commit's own judge worker id (taken from the commit author or the rows' recorded worker, whichever the ledger already trusts for producer checks), only when the same commit adds the verdict rows that cite them; the decision point is one function with a docstring naming this task and the operator ruling
- [x] Still work: another worker's evidence file; an own-file rewrite with no verdict row in the commit; an own-file rewrite after an EARLIER commit's verdict cited that file; any non-records path; a merge
- [x] Tests reproduce ring20's 14734e388 shape (passes) and each "still work" case (fails); they fail on the code before the fix where the case is new; all T-5879, T-5892, T-5904 and T-5972 tests stay green; our ledger audit 0 failures; vendored copy in sync
- [x] Operator ruling "1" (see Decisions): in the same kind of commit, the judge may also empty or delete its own report (`AC<n>-<its dispatch id>.md`) that no verdict row in any commit (earlier, later, or on a parallel branch) cites; emptied or deleted only, never new content. Tests: ring20's full 14734e388 shape (AC1 emptied and uncited; AC2, AC3 rewritten and cited; AC4 added; three rows) passes; an uncited own report given new content is work; an uncited own report emptied by a commit that adds no verdict row is work; a report emptied that a LATER row cites is work
- [x] Two-vendor isolated review (codex + claude-code) of the change finds no unresolved HIGH or MEDIUM issue; bundle and findings under `.context/private/security/T-5982/`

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
env -u FW_DISPATCHED_WORKER python3 -m pytest -q tests/unit/test_t5982_judge_rewrites_own_evidence.py > /tmp/.t5982a 2>&1 && grep -q passed /tmp/.t5982a
env -u FW_DISPATCHED_WORKER python3 -m pytest -q tests/unit/test_t5972_declared_review_files.py tests/unit/test_t5879_run_end_and_operator_commits.py tests/unit/test_t5879_round5_derived_from_git.py > /tmp/.t5982b 2>&1 && grep -q passed /tmp/.t5982b
python3 lib/verdict_ledger.py audit > /tmp/.t5982c 2>&1; grep -qE "row\(s\), 0 failure\(s\)" /tmp/.t5982c
bin/fw vendor self --check --task T-5982

## RCA

**Symptom:** ring20's audit fails three T-764 verdict rows as "reviewer is producer". The only commit that made the judge a producer is the one that recorded its own verdicts.
**Root cause:** `_records_only` admitted an evidence file only when the commit created it. It did not ask whose report was rewritten, or whether any verdict relied on the old text. The rule protects evidence that a verdict already cites, and no verdict cited these reports before that commit.
**Why structurally allowed:** the T-5879 rule was tested with rewrites after a verdict and rewrites by others, never with a judge rewriting its own uncited draft. Our own ledger has no commit of that shape, so our audit stayed at 0 failures.
**Prevention:** `tests/unit/test_t5982_judge_rewrites_own_evidence.py` rebuilds ring20's commit and one case for each condition of the rule. Removing any single condition from the code makes at least one test fail.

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

### 2026-12-27 — who the judge of a commit is
- **Chose:** the commit's only author and committer must equal the worker of every verdict row it adds, and that worker must follow from a signed review dispatch for the row's task.
- **Why:** this is how `_worker_fault` already binds a row to its worker and commit. The author name and the row's `worker` are each text anyone can write; the signed dispatch is not.
- **Rejected:** the author alone, or the row alone. A clone without the signing key treats such a commit as work; every row fails there for lack of a verifiable dispatch anyway.

### 2026-12-27 — which file names count
- **Chose:** exactly `AC<n>-<dispatch id>.md` in the folder of the row's task.
- **Why:** with a free stem (`<stem>-<dispatch id>.<ext>`, as screenshots had before the image store) one dispatch id can be the tail of another's file name.

### 2026-12-27 — what "earlier" means
- **Chose:** a verdict row cites the file earlier when it is in the ledger the commit started from, or was added in HEAD's history by a commit that does not come after this one. A row that cites a directory holding the file counts, and so does a line that cannot be read.
- **Why:** the first part covers commits on refs that HEAD does not reach. The second covers a parallel branch.

### 2026-12-27 — the content hash is not part of this rule
- **Chose:** the rule asks that a row of the commit cites the file, not that the row's hash matches the new bytes.
- **Why:** a deletion has no bytes to match, and `_row_fault` already refuses a green row whose evidence is not what it hashed. A non-green row can only keep a criterion open.

### 2026-12-27 — open: ring20's emptied report
- The rule needs every rewritten or emptied report to be cited by a row of the same commit. ring20's commit has three such reports and three rows, which fits, but its rows were not seen here. If no row cites the emptied report, that commit stays work. ring20 can check with `git show 14734e388 -- .context/reviews/verdicts.jsonl`.
- **Answered (ring20 msg 69fecde6):** the three rows cite AC2, AC3 and AC4 only, each with a sha256. No row in any commit, earlier or later, cites the AC1 file that 14734e388 emptied. So the rule as built leaves that commit work.
- **Operator ruling 2026-12-27**, choosing between also allowing a judge to empty or delete its own report that no verdict row ever cites, and keeping the rule as built: "1" (allow it). Scope as put to the operator: the file is named for that judge's own dispatch; no verdict row in any commit, earlier, later or on a parallel branch, cites it; it is only emptied or deleted, never given new content; the commit still meets every other condition (one judge, signed dispatch, rows it adds).

### 2026-12-27 — what "no row cites it" means (ruling "1")
- **Chose:** no row the commit started from, adds itself, or that any commit in HEAD's history added, before, after or beside it. A row that cites a directory holding the file, and a line that cannot be read, count as citing it.
- **Why:** the answer is worked out again on every read, so a row recorded later that cites the dropped report makes the commit work from then on.
- **Limit:** a later row on a ref that HEAD does not reach is not seen until it is merged. The parallel-branch check of round 1 has the same limit.

### 2026-12-27 — round 3: the findings of the two-vendor review of round 2
- **1, run-end identity (codex HIGH, claude-code LOW):** `_records_only` now asks `_by_the_judge` first, so a commit with that identity in any name or email keeps the stricter rule and never reaches the new exception.
- **2, malformed evidence fields (codex MEDIUM):** `_may_cite` looks at the raw values. `evidence` must be a list of texts and `evidence_sha256` an object; anything else may cite any file, null included. Only a missing `evidence_sha256` is let pass, because rows recorded before T-3581 round 4 have none. A missing `evidence` is not: the recorder has always written it.
- **3, emptiness check (both):** every blob asked for must be in the answer and be exactly `b""`. `_blobs` already raised for a missing object, never leaving it out or giving None; the rule no longer relies on that. `KeyError` was not caught; `_records_only` now treats it as work.
- **4, history walk (claude-code 1):** no change. `_versions` already walks with `--full-history` and refuses a merge that loses a parent's rows. Pinned with two `merge -s ours` shapes; all four cases fail when `--full-history` is taken out.
- **5, provenance (claude-code 4):** asked for every added row, not only the first. It reads only the dispatch and the task, which the rows share, so no real commit is judged differently.
- **6, the commit's own lines (claude-code 5):** the rule parses each one and refuses any that is no row. `_added_rows` already refused such a commit before the rule was asked, so again no real commit is judged differently.
- **7, spelling of paths (claude-code 6):** the recorder does NOT store canonical paths. It keeps the text it was given; only a green row's paths must be relative, inside the project and existing, and even those may be spelled `./x`. So an absolute path, one from `~` and one that leads out of the project may cite any report; letter case and surrounding blanks are ignored; and a file of the report's own name counts from any folder, which covers a linked folder. **Limit:** a link of another name that leads to the report, or a linked folder cited as a folder, is not recognised; a green row that did so fails its own hash check once the report changes.
- **8, test gaps:** added: rows of one dispatch on two tasks, a project below the top of its repository, and a report cited only through `evidence_sha256`. The code already held for all three.
- **Seen beside it, not changed here:** `record` cannot be used in a project below the top of its repository when a green row's required strength is read: `_task_text_at` asks `git show <rev>:<path>` with a path from the project, not from the repository. It refuses, so nothing is let through. The tests for such a project write their rows by hand.

### 2026-12-27 — round 4: the findings of the confirmation review
Operator rule for all of it: when it is not certain whether a row cites a report, it does, and the commit is work.
- **1, citations with something around the path (claude-code MEDIUM):** the report's name without `.md` (`ac<n>-<dispatch id>`, letter case ignored) anywhere in the text cites it. So does any text with a pattern character (`*`, `?`, `[`), and, added beside what was asked, `{`, `$`, `%`, a backslash or `..`. A directory the report is in counts with a line number or a sentence after it, but not when a name in that directory follows: rows on AC2 must not cite AC1. All 3,783 evidence texts in our own ledger are plain paths.
- **2, symbolic links (codex HIGH):** **Chose:** a text that holds a path which was a symbolic link in any commit of HEAD's history or the judged commit's, or that names a directory such a link is in, may cite every report. The history is read once for each state (about 4 s for our 19,000 commits), and only when a judge's commit rewrites a report. Submodules count as links, since their content is not here to read. No answer from git is work. **Rejected:** looking only at HEAD and the commit's parent, because a link that existed only while it was cited is missed; and switching the rule off when a project has any link, because every project of this framework has `.context/handovers/LATEST.md`, so the ruling would never apply. This replaces the limit stated under round 3, item 7. The new reader of history, `_links_ever`, asks for a complete history first; it is entered in the T-5892 list of such readers (`test_t5892_round4_completeness.py`), which also tests that it refuses a shallow clone.
- **3, no input may crash it (both):** `_structural_fault` asks whether `structured.criterion` is an object; `_parse` reads a line nested too deep as no row; `_records_only` treats every class in `_UNDECIDED` as work: `OSError`, `SubprocessError`, `ValueError`, `KeyError`, `AttributeError`, `TypeError`, `RecursionError`. **Confirmed:** `HistoryRecordError` is a `SubprocessError`, so it was already in `RUN_ERRORS`; `UndecodableOutput` is both that and `HistoryUnreadable`. Both were caught before round 4, and are now tested. An unhashable `outcome` did not crash: `OUTCOMES` is a tuple.
- **4, co-authors (claude-code LOW 3):** the producer check does count `Co-Authored-By`: `_commit_identities` adds the whole trailer, its name and its address. So the exception is refused when a trailer names anyone but the worker, alone or with the commit's own author address. The one place for this is `_names_a_co_author`; a tool's trailer counts too, and would be let pass there if the field commit turns out to carry one. None of the 484 commits by review workers in our history has a trailer.
- **5, delete, then add again (claude-code LOW 4):** not changed, because the older rule needs a ruling. The present behaviour is pinned by `test_known_limit_a_deleted_report_may_be_added_again_by_anyone`.

### 2026-12-27 — round 5: the findings of the third review
- **The inversion (codex HIGH; claude-code 5):** **Chose:** `_may_cite` no longer lists ways to cite a report. It says what does not cite it, and everything else may: a plain relative path that the commit which added the row holds as a regular file or a directory (`_held_at`, asked of `git ls-tree`, which follows no link), that is not a directory the report is in, not a path that ever was a link, nor below or above one, and that does not hold the report's name. **Why:** each of three reviews found one more spelling the list did not have. The last was a link at the top of the project with a blank at the end of its name; that and three like it are now tested for rewriting, emptying, deletion and a later citation.
- **What it costs (measured on our own ledger, 463 rows, 3,783 texts):** all are plain paths; 77 of them (53 different paths, in 8 rows) are not in the commit that added the row. 76 are `.png` screenshots, under `.context/visual/`, `.context/working/judge-evidence/` and `.context/reviews/evidence/`; one is a reviewer's report of T-5663. No row of ours changes: `verdict_ledger.py audit` stays at 0 failures, since we have no commit of this shape. But one such row that was recorded before, or beside, a judge's rewrite makes that rewrite work, and one recorded at any time does so for a dropped report. **So the exception would not apply in our ledger today, and whether it still applies to ring20's 14734e388 depends on their other rows, which were not seen here.** The operator accepts refusing too much; ring20 has to run the audit with this version before we say their three rows pass.
- **The report's name elsewhere in the row (claude-code 1):** every text of the row is searched, names of fields included, at any depth.
- **A commit missing from the answer about links (claude-code 2):** `_links_ever` asks about each commit and parent by name and wants exactly one record for each, in order. **Confirmed:** `diff-tree --stdin` says nothing about an id it does not have and exits 0. The whole case did not come about here: `rev-list` of git 2.43 refuses to list a commit that only the commit graph still has, so on this host the old code was safe too; the new check does not lean on that. **Rejected:** `-m`, because git leaves out the side of a merge that changed nothing, so its records cannot be counted (seen on our own commit 803a798d5). The links found in our history are the same as before.
- **Addresses (claude-code 3):** **Found:** the framework fixes them, but in three forms. `record --commit` gives `reviewer+<dispatch id>@aef.local`, `_commit_rows_once` by default `reviewer+<worker>@aef.local`, and before T-3655 every reviewer had one shared address, as ring20's commit does. Our history has 234, 248 and 2 commits of these, always the same address for author and committer. **Chose:** both must be equal and one of these three (`_worker_emails`). **Rejected:** equal and not a producer's, because the producers are what this rule is asked for, and a builder with no other commit would pass. The shared address can still be a producer's when another reviewer's commit was work; that is for the check of the commit that added a row, as before.
- **Rows withdrawn on a branch HEAD does not reach (claude-code 4):** the ledger's history is also walked from the judged commit when HEAD does not reach it. This replaces reading the register the commit started from, whose rows are all in that walk. The two test cases about that read (`the-ledger-before`) went with it.
- **No commits to ask about (claude-code 6):** `_links_ever` returns an empty set and does not run `diff-tree`.
- **Tests changed because of the stricter rule:** reviewers in this test file commit with the launcher's address; what an unrelated row cites has to be there; three texts that were let pass (a path with `:12` or `#finding` after it, and a missing file) now count as citing.

### 2026-12-27 — known limits after round 5
- A judge may delete a report in the commit whose row cites it, and anyone may later add a file of that name: both commits are review records. A green row then fails its hash check when the content differs; a row that is not green only keeps its criterion open. To change this, the T-5879 rule for new reports has to change, which is the operator's to decide.
- One earlier row that cites a file git does not hold (an ignored screenshot, for example) makes a judge's rewrite of its own reports work, whatever that file was.
- A link in a commit that neither HEAD nor the judged commit reaches is not seen until it is merged, like a row there.

### 2026-12-27 — round 6: the findings of the fourth review
- **1, citations outside the evidence fields (codex HIGH; claude-code 1):** **Chose:** every other text of the row, names of fields included and at any depth, is asked too. It may cite the report when it holds the report's name, a folder of the report, a link, or a word with a pattern, variable, escape or `..` in it that also has a `/`, `.md`, the dispatch id or a `%` escape. It is let pass when the whole text is the plain path of another file the row's commit holds, as in the evidence: without that, `judgement.evidence`, which repeats the evidence of every row, would refuse ring20's own shape. Wider than was asked: any two folder names in a row count (`evidence/T-9`, `reviews/evidence`), and so do the last name of a link and its top folder. Separators written `//`, `/./` or as a backslash are read as one `/`.
- **Fields that are not searched (`_NO_CITATION`):** `id`, `ts`, `task`, `ac_digest`, `revision`, `outcome`, `verdict` and the values of `evidence_sha256`, each only while the value has the exact form the recorder gives it, so a path written into `id` is still seen. **Why:** they are ids, a time, digests and words of a fixed list; none can name a path, but a link with a short name could match inside one. Numbers and booleans are no texts. **Not left out:** `dispatch_id`, `reviewer`, `worker`, `run_id`, `rung`, `ac_text` and `ruling` (a caller or a person wrote them), and `check` and `judgement` (they repeat the reviewer's text, and `check.seat_record` is a path).
- **2, a field named twice (claude-code 2):** `_parse_exact` refuses such a line anywhere in the object, also when both values are equal. An earlier or later line like that may cite; in the judge's own commit it makes the commit work.
- **3, directories (claude-code 3):** **Chose:** a cited directory never counts as something else; `_held_at` accepts regular files only. **Why:** any directory could have held an ignored link to the report when it was read, so asking only about those above the report's folder is not enough. **Measured cost: none here.** No text of our 3,783 names a directory.
- **4, test gaps (claude-code 4):** the odd texts are now also asked as names in `evidence_sha256` alone; the withdrawn register is tested with the register's own check taken out of the way, so only the citation can refuse; a plain citation of another file is accepted in a project below the top of its repository. The code already held for these, except a directory as a name in the hashes.
- **What it costs (measured on our own ledger, 463 rows, asked about a report no row names, on the row's own task):** 8 rows might cite it under round 5; 307 do now, so **299 more**. Of these, 259 are rows in the verdict/1 format, which quote their evidence locations in `structured` and `check`; the other 40 name a path in their guidance. No row has a field named twice. `verdict_ledger.py audit` stays at 463 rows, 0 failures. **In effect the exception no longer applies on a task ledger with verdict/1 rows recorded before the judge's commit, whatever task they are on.** For a dropped report, a row recorded at any later time ends it too. ring20's 14734e388 is from before that format, but verdict/1 rows recorded since will block its emptied AC1. (Round 7 narrows this: see there.)
- **Limit:** prose that names no path ("the report on the first criterion", "the folder of this task") is not seen, nor is a directory named by one plain word that is no link's folder.

### 2026-12-27 — round 7: outside the evidence, a path as such says nothing
- **Cause:** a verdict/1 row writes the paths it looked at into many fields (`location`, `image`, `crop`, `criterion.evidence`), often with ` region 0,0,10,10` after them. Round 6 took any text with a folder above the report in it, `.context` included, as a citation. So nearly every such row matched every report, and one later vote on any task ended operator ruling "1" for the field case.
- **Chose:** a text outside `evidence` and `evidence_sha256` may cite the report only when, letter case ignored, it holds
  (a) the report's name, with or without `.md`;
  (b) the report's own task folder, unless the text is just the location of another file: a plain path the row's commit holds, with at most a word like `image:` before it and up to three places (`:12`, `#part`, ` region ...`, ` (...)`) after it;
  (c) a folder above that as a whole path, one that does not go on to a name in it;
  (d) the last name of a link, or a word that goes into a folder of the report and has a pattern, variable, escape or `..` in it.
  A path to another task's folder is never a citation. The evidence fields and all else of round 6 are as they were.
- **Read a little more strictly than asked, where the request left it open:** a folder in (c) may be spelled from further up (`/srv/project/.context/reviews`) and end in `/`, `:3` or the full stop of a sentence; a folder that a link is in counts like one above the report (3 of our rows); what stands around the path in (b) is itself asked for a citation; "another file" is a regular file only, because round 6 found that a directory can hold an ignored link; a pattern in another task's folder does count when a link is or was in that folder, or when it holds `..`.
- **What it costs (463 rows, a report no row names):** 32 rows might cite it, on the row's own task and on another alike (round 5: 8; round 6: 307). 8 are the rows of round 5, whose evidence is not in git. The other 24 name `.context` or a folder below it as a whole, or have a pattern such as `.context/visual/T-4475/config@{1024,1440}.png` in their guidance. Audit: 463 rows, 0 failures.
- **Limits, pinned by `test_known_limit_what_is_not_seen_outside_the_evidence`:** round 6 saw these outside the evidence and round 7 does not: a folder by its last names only (`evidence/T-9`), and a pattern or variable that does not begin with a folder of the report (`*/evidence/T-9`, `$REVIEWS/x`, `AC*.md`, `AC?-<dispatch id>`). To count them as well would add about 7 rows for the last names and none for a pattern around the dispatch id.

### 2026-12-27 — round 8: one blunt rule for text outside the evidence
- **Operator ruling 2026-12-27**, choosing among (1) a blunt rule plus one more review, (2) accepting free text as a stated limit, and (3) continuing round by round: option 1, "let's do that first".
- **Why:** each of the reviews of rounds 4 to 7 found one more spelling or punctuation mark that the rule for free text did not know. The last were an em dash right after a folder, a pattern to a link in another task's folder, and a link whose name ends like a location.
- **Chose (`_mentions`, which replaces `_leads_to`, `_LOCATION_RE` and points (a) to (d) of round 7):** letter case and the way separators are written do not matter, and a text outside `evidence` and `evidence_sha256` may cite the report when ANY of these holds:
  1. it has the report's name in it, with or without `.md`;
  2. it has the report's task id in it: no letter or digit (a-z, 0-9) before it, no digit after it;
  3. it has `.context/reviews/evidence` in it, not followed at once by the folder of another task;
  4. it has the last name of a link in it (of any link in the history);
  5. a word in it has a `/` and one of `* ? [ ] { } $ % ~`, or a `/` and `..`.
  Nothing else is asked about what stands around a name. The evidence fields, `_NO_CITATION`, fields named twice and all other conditions are as they were. A text that repeats a text of the evidence word for word is still not asked again, since it was asked there.
- **One exception to 2, not in the request (`_OWN_IDS`):** `dispatch_id`, `worker`, `reviewer`, `run_id` and the judge and judged of `judgement` hold the row's own ids, and each has the task id in it (`judge-t-764-r1-...`). Under rule 2 to the letter all 463 of our rows would cite every report of their task, ring20's own three rows included, so its emptied AC1 would be cited and ruling "1" could never apply. Rule 2 is therefore not asked of these fields while the value has exactly the form the framework writes; the other four rules are. Any other value there, or an id anywhere else, is asked rule 2.
- **What it costs (463 rows, a report no row names):** on the row's own task **354** rows might cite it, on another task **143** (round 5: 8; round 6: 307; round 7: 32, both on either task). Audit: 463 rows, 0 failures.
  - Own task: all 262 rows in the verdict/1 format, which write their task into `structured.header.task` and `check.seat_record`, and 92 of the 201 older ones.
  - Another task: 110 have a word that meets 5 (mostly quoted code such as `"$tmpdir/run"`, and `../tmp/review-evidence/...`), 35 name the image store `.context/reviews/evidence/blobs/`, which meets 3 (some meet both), and 8 are the rows of round 5.
- **What that means:** a judge whose own rows are verdict/1 can no longer drop an uncited report of its task, because those rows name the task. ring20's 14734e388 is from before that format, so its own rows pass, but any row that meets one of the five, on any task, blocks its emptied AC1 when recorded at any time, and the two rewritten reports when recorded before or beside the commit. About a third of our rows would do so. **The command below has to be run there before we say their rows pass.**
- **Limits, pinned by `test_known_limit_what_is_not_seen_outside_the_evidence`:** a text with none of the five in it is not seen: prose ("the folder of this task"), a folder above `.context/reviews/evidence`, a folder a link is in, `reviews/evidence` alone, and a pattern or variable in a word without a `/` (`AC*.md`).

### 2026-12-27 — round 9: the findings of the sixth review
The one rule of round 8 stays. Its exception for a row's own ids is narrower, and look-alike characters no longer hide a name.
- **1, the exception covered all of `judgement` (codex HIGH, claude-code LOW 1):** **Chose:** `_texts` gives the full path of every value (field names, and the place in each list). Rule 2 is left out only at exactly `dispatch_id`, `worker`, `reviewer`, `run_id`, `judgement.judge` and `judgement.judged`. The name of a field, at any depth, has no path and so is never exempt. **The same for `_NO_CITATION`, not in the request:** it had the same gap, so `{"task": {"T-9": 1}}` was not searched. Now only the field's own value is let pass, and for `evidence_sha256` each value directly in it.
- **2, any id of the right form was exempt (claude-code LOW 2, codex's second part):** **Chose:** the exception holds only for a report of the task in the row's own `task`. For any other task, or when `task` is missing or malformed, rule 2 is asked. So `judged: "T-9#AC1"` on a T-10 row, or an extra `t-9` in a T-10 dispatch id or reviewer suffix, cites the T-9 report. **Limit:** a second mention of the row's own task inside its own id is let pass, as asked.
- **3, look-alike characters (claude-code LOW 3):** before comparing, the listed Unicode dashes become `-` and the listed characters without a width go, in the text and in the names of links (`_comparable`, was `_one_slash`). Other look-alikes (a soft hyphen, letters of another script) are not covered.
- **4, a written-out `\n`, `\r` or `\t` before a name (claude-code LOW 4):** each text is also read with a blank in its place (`_readings`). **Added, not in the request:** it is also read with a blank for each character without a width. Dropping them alone would have hidden `x<no width>T-9`, which round 8 found.
- **5, test gap (claude-code LOW 5):** `test_an_earlier_row_that_names_only_a_link_beside_its_own_ids_cites_the_report` goes through `_records_only`. Round 8 already behaved so, so it does not fail there; it does fail when rule 4 is taken out.
- **Tests:** 190 of the new or changed cases fail on the round 8 code.
- **What it costs (463 rows, a report no row names):** unchanged, **354** on the row's own task and **143** on another. Audit: 463 rows, 0 failures.

### 2026-12-27 — the command a field project runs (updated in round 9)
Read-only (it runs git and prints), needs Python 3.9 and git, and nothing of this version. Run it in the project's folder; the commit is the first argument. It covers the rows before the commit, and also those beside and after it; a row after it matters only for a report that none of the commit's own rows cites. `0 citation(s)` means no row blocks the exception under the round 9 rule. It does not check the rule's other conditions (author, address, signed dispatch, trailers): the audit with this version does. It gave the same answer as `_may_cite` for all 463 rows of our ledger, each asked about four reports (1,852 answers, no difference), for 342 made-up rows with the shapes of rounds 8 and 9, and the expected count on small histories of ring20's shape. One difference: a link whose name is not text is not treated as able to match everything.

```
python3 - 14734e388 <<'PY'
import functools, json, re, subprocess, sys, unicodedata
V, D = ".context/reviews/verdicts.jsonl", ".context/reviews/evidence"
def git(*a):
    r = subprocess.run(["git", "--literal-pathspecs", *a], capture_output=True)
    if r.returncode: sys.exit("git could not answer: " + r.stderr.decode("utf-8", "replace"))
    return r.stdout.decode("utf-8", "surrogateescape")
def fold(t): return unicodedata.normalize("NFC", t).casefold()
NW, DASH = "[\u200b-\u200d\u2060\ufeff]", "[\u2010-\u2015\u2212\ufe58\ufe63\uff0d]"      # no width; written for a -
def plain(t): return re.sub(r"[/\\]+(?:\.[/\\]+)*", "/", fold(re.sub(DASH, "-", re.sub(NW, "", t))))
def readings(t): return {plain(x) for u in (t, re.sub(r"\\[nrt]", " ", t)) for x in (u, re.sub(NW, " ", u))}
def once(p):
    if len(dict(p)) != len(p): raise ValueError("a field is named twice")
    return dict(p)
def texts(v, at=()):                                                  # a field's name is at (), no value is
    if isinstance(v, str): yield at, v
    elif isinstance(v, dict):
        for k, x in v.items(): yield (), k; yield from texts(x, (*at, k))
    elif isinstance(v, list):
        for i, x in enumerate(v): yield from texts(x, (*at, i))
@functools.lru_cache(8)
def body(oid): return git("cat-file", "blob", oid).split("\n")[:-1]
def lines(rev): return body(row.split()[2]) if (row := git("ls-tree", "--full-tree", rev, "--", top + V)) else []
@functools.lru_cache(None)
def mode(sha, e): return git("ls-tree", "--full-tree", sha, "--", top + e)[:6]
top = git("rev-parse", "--show-prefix").strip()
if git("rev-parse", "--is-shallow-repository").strip() != "false": sys.exit("the history is cut short: fetch all of it first")
judged = git("rev-parse", "--verify", sys.argv[1] + "^{commit}").strip()
raw = git("diff-tree", "-r", "-z", "--no-renames", "--no-commit-id", "--name-status", judged).split("\0")
reports = [p[len(top):] for s, p in zip(raw[::2], raw[1::2]) if s != "A" and p.startswith(top + D + "/")]
print("reports it rewrote, emptied or deleted:", *reports, sep="\n  ")
links = {fold(m[1][len(top):]) for m in re.finditer(r":(?:1[26]0000 \d{6}|\d{6} 1[26]0000) [0-9a-f]+ [0-9a-f]+ [A-Z]\d*\0([^\0]+)\0",
         git("log", "-m", "--root", "--format=", "--raw", "-r", "-z", "--no-renames", "--no-abbrev", "HEAD", judged)) if m[1].startswith(top)}
J = r"judge-t-\d+-r\d+(?:-[a-z0-9]+)*-[0-9a-f]{12}"
RV = rf"reviewer-{J}(:[a-z0-9-]+)?"
IDS = {("dispatch_id",): J, ("worker",): "reviewer-" + J, ("reviewer",): RV, ("run_id",): r"run-t-\d+-[0-9a-f]+",
       ("judgement", "judge"): RV, ("judgement", "judged"): r"T-\d+#AC\d+"}        # the row's own ids: they name its task
SKIP = {"id": r"V-\d{8}-[0-9a-f]{8}", "ts": r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", "task": r"T-\d+", "ac_digest": "[0-9a-f]{12}",
        "revision": "[0-9a-f]{40}|[0-9a-f]{64}", "evidence_sha256": "[0-9a-f]{64}"}
def why(sha, line, rep):
    try: row = json.loads(line, object_pairs_hook=once)
    except (ValueError, RecursionError) as e: return f"cannot be read as one row ({e})"
    ev, hs = (row.get("evidence"), row.get("evidence_sha256", {})) if isinstance(row, dict) else (0, 0)
    if not isinstance(ev, list) or not isinstance(hs, dict) or not all(isinstance(e, str) for e in ev): return "evidence fields of another shape"
    want = fold(rep); stem = want.rsplit("/", 1)[-1].removesuffix(".md"); task = want.split("/")[-2]
    def other_file(e):
        n = fold(e)
        if e != e.strip() or re.search(r"[*?\[\]{}$%\\~:#\x00-\x1f\x7f]|\.\.", e) or {"", "."} & {*e.split("/")} or want.startswith(n + "/"): return False
        if any(not x or (n + "/").startswith(x + "/") or x.startswith(n + "/") for x in links): return False
        return mode(sha, e) in ("100644", "100755")
    for e in {*ev, *hs}:
        if stem in fold(e) or not other_file(e): return f"evidence {e!r} is the report, or no file of commit {sha[:9]}"
    mine = isinstance(row.get("task"), str) and re.fullmatch(r"T-\d+", row["task"], re.A) and fold(row["task"]) == task
    for at, t in texts(row):
        skip = SKIP.get(at[0], "(?!)") if at and len(at) == 1 + (at[0] == "evidence_sha256") else "(?!)"
        if t in {*ev, *hs} or re.fullmatch(skip, t, re.A): continue
        own = mine and re.fullmatch(IDS.get(at, "(?!)"), t, re.A)
        for s in readings(t):
            hit = (re.search(re.escape(stem), s) or not own and re.search(rf"(?<![a-z0-9]){task}(?![0-9])", s)
                   or re.search(rf"{re.escape(D)}(?!/(?!{task}(?![0-9]))t-[0-9])", s)
                   or next((m for x in links if (m := re.search(re.escape(plain(x).rsplit("/", 1)[-1].strip()), s))), None)
                   or next((m for m in re.finditer(r"\S+", s) if "/" in m[0] and re.search(r"[*?\[\]{}$%~]|\.\.", m[0])), None))
            if hit: return f"{'.'.join(map(str, at)) or 'a field name'}: {s[max(0, hit.start() - 30):hit.start() + 60]!r}"
found, own = 0, set()
for rec in git("rev-list", "--full-history", "--topo-order", "--reverse", "--parents", "HEAD", judged, "--", top + V).splitlines():
    sha, *_ = rec.split(); old = {x for p in git("rev-parse", sha + "^@").split() for x in lines(p)}
    def leads_on(a, b): return not subprocess.run(["git", "merge-base", "--is-ancestor", a, b]).returncode
    when = "ITS OWN ROW" if sha == judged else "before it" if leads_on(sha, judged) else "after it" if leads_on(judged, sha) else "beside it"
    new = [x for x in lines(sha) if x not in old]
    if sha == judged: own = {rep for rep in reports if any(f'"{rep}"' in x for x in new)}   # what its own rows cite
    for line in new:
        for rep in [x for x in reports if when in ("before it", "beside it") or x not in own]:
            w = why(sha, line, rep)
            if w: found += 1; m = re.search(r'"id": ?"([^"]+)"', line); print(f"{when}: {m[1] if m else line[:40]} -> {rep.rsplit('/', 1)[-1]}: {w}")
print(f"{found} citation(s) that block it")
PY
```

### 2026-12-27 — the two-vendor review, seven rounds
- Review rounds 1-6 found defects each time (rounds 1-3: identity order, malformed rows, partial blobs, symlink aliases, suffixes and globs, crashes, co-author trailers; rounds 4-6: citations outside the evidence fields and the own-id exemption). Each was fixed in build rounds 3-9; the operator ruled in between (ruling "1"; then the blunt free-text rule, option 1).
- **Round 7 (confirmation, on round 9 at 0e69a70a3): codex SAFE ("no new actionable findings"); claude-code SAFE (no HIGH or MEDIUM; three LOW hardening points that "need not block").** The LOWs are filed as T-6009 and listed under known limits. Results: .context/private/security/T-5982/results/ (earlier rounds in round1..round6/).
- **Field case:** the consumer's check under round 5 gave 222 citation texts, 0 not found. Under the blunt rule (rounds 8-9) they have been asked to run the updated read-only check; their be.124 field report confirms whether their three rows pass.

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-27T13:27:48Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5982-records-only-rule-a-judges-rewrite-of-it.md
- **Context:** Initial task creation

### 2026-12-27T13:50:56Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-27T19:48:07Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-d34f5d32
- **Timestamp:** 2026-12-27T20:04:38Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
