---
id: T-5930
name: "A Tier 0 approval given in Watchtower must be single-use, and every approved
  run must leave a bypass-log entry"
description: >
  Found and reproduced by T-5917 on 2026-12-25 while mapping the Tier 0 escalation.
  Property that fails: a Tier 0 approval given on the Watchtower approvals page is
  not reliably single-use within the grant time. Also: an approved run can leave no
  bypass-log entry without anyone being told. Details and reproduction are private
  until fixed (T-5578): .context/private/security/T-5917/watchtower-approval-single-use.md
  and single_use.py. Fix, test with the real endpoint and the hook, and a two-vendor
  review before close. Target: before be.122.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: []
components: [agents/context/check-tier0.sh, agents/context/checkpoint.sh, bin/fw, lib/config.sh, lib/tier0_action.py, lib/tier0_request.py, tests/governance/test_pretooluse_gates.bats, tests/tier0_seed.bash, tests/unit/test_pre_push_monotonic_ancestor.bats, tests/unit/tier0_grant_ttl.bats, tests/unit/tier0_hash_normalization.bats, tools/field_catalog.py, web/blueprints/approvals.py, web/templates/_approvals_content.html, web/templates/review.html]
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
created: 2026-12-25T21:50:02Z
last_update: 2026-12-26T12:08:58Z
date_finished: 2026-12-26T12:08:58Z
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
  - ts: '2026-12-25T21:52:06Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 0
      D2: 0
      D3: 3
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=0 (no-signal); D2=0 (no-signal); D3=3 
      (body:component-discoverability); D4=0 (no-signal); F-RECALL=0 
      (no-signal); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal);
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
cost_estimate_proposed:
  - ts: '2026-12-26T00:45:26Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (1-fabric-paths, 734-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=321,acs=12)
    rubric_sha: e4a00f38e801
---

# T-5930: A Tier 0 approval given in Watchtower must be single-use, and every approved run must leave a bypass-log entry

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** T-5917 (2026-12-25), while declaring the Tier 0 escalation map's state changes from the code, reproduced in a scratch project that an approval given on the Watchtower approvals page can admit the same command more than once within the grant time. Details and reproduction stay private until fixed (T-5578): `.context/private/security/T-5917/watchtower-approval-single-use.md` and `single_use.py`.

**Problem / hypothesis:** Tier 0 approvals are meant to be single-use (CLAUDE.md §Enforcement Tiers). The Watchtower approval path records the approval in a way the hook can consume more than once. Separately, the bypass-log entry for an approved run is written so that a failure goes unreported.

**Goal:** Every Tier 0 approval, from the terminal or from Watchtower, admits exactly one run, and every admitted run leaves a bypass-log entry or a visible error.

**Expected outcome:** The private reproduction shows: blocked before approval, one run allowed after one approval, the next blocked; the bypass log records the admitted run or the failure is reported.

## Acceptance Criteria

### Agent
- [x] One approval from the Watchtower page admits exactly one run of the approved command; a test drives the real endpoint and then the hook three times (blocked, allowed, blocked)
- [x] Terminal approvals and action-mapped approvals keep their single-use behaviour (tests for each path)
- [x] An admitted run whose bypass-log entry cannot be written is reported (not swallowed); test with the log unwritable
- [x] Public text (commits, task, report) states the property only; the private analysis is updated with the fix and stays under `.context/private/` until the operator releases it
- [x] S1: a decision names one request by its immutable id; an old form, a replayed POST or a missing id is refused (409) and changes nothing (tests: two tabs, replay, terminal answer)
- [x] S2: pending, approved and used are one record; a decision stopped at either write leaves one record and no approval (test with injected failures)
- [x] S3: a run done by Watchtower updates only its own, unchanged record; an unknown outcome stays used, with no retry (tests: overlapping runs, timeout, unrecordable outcome)
- [x] S4: a run done by Watchtower leaves a bypass-log entry before it starts, or the missing entry is reported (tests: success, failure, unknown, three log failures)
- [x] S5: a log writer that cannot load, lock or write is reported, a failed event write is said too, and an unexpected error in the hook ends with the blocking status 2 (tests with injected errors at five points)
- [x] U1: every approval carries the id of the request it answers; one whose request was used or rejected is refused and removed, a rejection on the page revokes terminal and action approvals, and the terminal gives its approval under the same lock (tests: terminal then page run, terminal then reject, late terminal answer, pre-push)
- [x] U2: a run Watchtower started leaves the approval used, whatever its exit status; only a run that never started gives it back (tests with real processes: exit 1, 124, 137, 143, and one that cannot start)
- [x] U3: the action path closes the page's request before the run is admitted; a busy lock or a request that cannot be closed blocks with a reason (tests for each)
- [x] U4: all lock waits of the hook share one deadline (10 s, at most 20 s); contention ends in a block with a reason (tests: either lock held, both held)
- [x] U5: withdraw, expiry and card clean-up read and write under the approval lock (tests: each racing a used, rejected and approved request)
- [x] V1: the terminal grants exactly the request it showed (id and content, from one read); a request that changed meanwhile is refused, stays open, and nothing is granted (tests: the request replaced, altered or withdrawn while the granting step waits for the lock)
- [x] V2: expiry and clean-up count from the grant time on the card, keep a request whose grant can still be used, and never replace an unused approval; the message says "expired or removed" (tests: old request granted just now, unused approval beside a newer request)
- [x] V3: the bypass-log entry, or the event that says it is missing, is written before the approval is used, and taken back when the run is blocked (tests: hook killed once the approval is used, on all three paths, with the log working and failing)
- [x] V4: after a partial failure the message says the approval may be used up and a new one may be needed; "nothing was changed" only when nothing was (tests: four partial failures, one busy store)
- [x] A two-vendor independent review of the change before close; existing Tier 0 and approvals tests green; `bin/fw test invariants` passes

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
python3 -m pytest -q -p no:cacheprovider tests/unit/test_t5930_approval_single_use.py tests/unit/test_t5195_approvals_single_flight.py tests/unit/test_t5621_approval_withdraw.py tests/unit/test_t5630_approvals_withdraw_help.py tests/unit/test_approvals_content_tokens.py tests/unit/test_operator_facing_stderr.py > /tmp/t5930-verify.out 2>&1 && grep -q passed /tmp/t5930-verify.out && ! grep -q failed /tmp/t5930-verify.out
bats tests/unit/t3593_round7_no_normalisation.bats tests/unit/t3594_prepush_forced_update_guard.bats tests/unit/check_tier0_comment_stripping.bats
bin/fw vendor self --check --task T-5930
bin/fw watchtower current
curl -sf "$(bin/fw watchtower url)/approvals" -o /tmp/t5930-approvals.html
curl -sf "$(bin/fw watchtower url)/review/T-5930" -o /tmp/t5930-review.html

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

### 2026-12-26 — independent review round 1 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5930/round1/results/`. Both: the original two-record defect is fixed; ordinary web and terminal approvals admit one run, and hook calls serialise on the lock. Gaps → round 2 (property level):
- S1: every pending request carries an immutable request id; a decision names that id and is refused when it does not match the current request or the id was already decided (an old tab or a replayed form can never approve a newer request).
- S2: the request moves pending → approved → used as ONE record transition (no window in which a crash leaves both a pending and an approved record); test with a failure injected between the steps.
- S3: when Watchtower runs an approved command itself, its later update is bound to that request id and checked under the lock against the current state, so it can never restore an approval that was used or undo a rejection; a timed-out run is "outcome unknown" and stays used (no retry allowance).
- S4: a command Watchtower runs itself leaves a bypass-log entry (or a reported failure), like a hook-admitted run.
- S5: reporting a log failure cannot itself fail silently (writer import or lock failure is reported too); the hook's crash path exits with the blocking status (verify the crash trap; `set -e` is not used, so the reviewers' exit-1 case is checked rather than assumed).

### 2026-12-26 — independent review round 2 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5930/round2/results/`. Both: S1, S2 and S4 hold on the web and hook paths (two tabs, replayed forms, crash points in the web decision are safe). Remaining, reachable by ordinary use where the terminal path meets the page → round 3 (property level):
- U1: terminal approvals and action approvals are bound to a request id; under the approval lock, a token or action approval whose request is already used or rejected is refused and removed; a rejection on the page revokes matching terminal and action approvals; the terminal approve itself publishes under the lock.
- U2: when Watchtower runs an approved command itself, the approval is restored only if the process provably never started; any started run (whatever its exit status) leaves it used.
- U3: on the action path, the approval lock is taken and the page's card for that request closed (by id) before the run is admitted; if either fails, the command is blocked with a reason.
- U4: all lock waits in the hook share one deadline well below the hook's configured timeout; contention ends in a block with a reason, never a timeout that lets the command through.
- U5: withdraw, expiry and card clean-up do their read-modify-write under the approval lock (so a stale write can never restore an approval).
- Kept as specified (not changed): a run whose approval is already used is allowed even if its bypass-log entry fails, with the failure reported (blocking would not restore the record); recorded as the accepted design.

### 2026-12-26 — independent review round 3 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5930/round3/results/`. claude-code traced every terminal/action/page interleaving and found none where one approval gives two runs; U1-U5 hold for run counting. Round 4 → FIX (property level):
- V1: the terminal approves exactly the request it showed: `bin/fw tier0 approve` captures the request id and content it displays in one read and passes the id to both granting paths; under the lock, a request whose id changed is refused (a regression introduced in round 3).
- V2: clean-up and expiry never remove a request that holds an unexpired grant (age measured from the grant), and never overwrite a still-valid approved card; their message says "expired or removed" where that is the case.
- V3: the remaining path on which an admitted run could go unlogged and unreported is closed (logged, or the failure reported through the same channels).
- V4: after a partial failure, refusal messages say that consumption may have taken effect and a new approval may be needed (never "nothing was changed" when something was).
- **By design, not a defect (codex 1):** one pre-push request listing two refs, approved once, can be used by two separate pushes of one ref each. CLAUDE.md §Enforcement Tiers: approvals name an ACTION and `fw tier0 approve` approves each action once; each action is still used once.
- Accepted (as in round 2): a lost approval after an ambiguous failure (at most one admission, never two) is the safe direction.

### 2026-12-26 — confirmation review of round 4 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5930/round4/results/`. Both: no interleaving gives two runs from one approval; V1-V4 hold as worded. The property this task was filed for (single use) holds. Remaining items are a different property and smaller edges, each filed with an owner:
- The operator approves exactly what they saw (approve by request id or confirm after display; full command shown, not truncated) → T-5940.
- Bypass-log edges (double logging failure at the consumption boundary unreported, rollback could drop an earlier identical entry, log rewriting under the lock unbounded on a large log, stale warning) → T-5941.
- Pre-push hook wording (V4 text not printed by the per-repo hook template) → T-5941.
- **Chose:** close T-5930 on this review (single use holds; remaining items have owners). **Rejected:** a fifth round inside this task.

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-25T21:50:02Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5930-a-tier-0-approval-given-in-watchtower-mu.md
- **Context:** Initial task creation

### 2026-12-25T21:52:03Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-26T12:08:58Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Operator approved the render-review bypass; verification passed; two-vendor review rounds 1-4 recorded

## Reviewer Verdict (v1.5)

- **Scan ID:** R-415ebc6c
- **Timestamp:** 2026-12-26T12:41:45Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
