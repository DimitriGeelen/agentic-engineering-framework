---
id: T-5601
name: "Designer 0.55.0-be.2 when cut: re-pin, and decide whether our corpus maps take
  832's new positions"
description: >
  832 (msg 34d7a610, 2026-12-06, for information; cut not made yet, their bleeding-edge
  f61252944): the next designer cut 0.55.0-be.2 brings (1) new positions in three
  of their rendered example maps of our processes (audit-process 5 numbers, error-escalation-ladder
  15, inception-lifecycle 13; only aef:position and aef:laneMeta height; reason: Clean
  layout stacked parallel steps 12 px apart and the id under a step needs about 15,
  their T-1556); (2) 18 flows in seven of our maps drawn differently (five ran through
  their own step with no visible arrowhead; drawing only, a save writes other di:waypoint
  lines; their T-1459); (3) known, not fixed: a flow end up to 8 px off a gateway's
  outline (their T-1561). When they announce the cut: re-pin as T-5538 did (verify
  hashes, regenerate policy/designer-published-shas.tsv), then check our own corpus
  copies (.context/designer/projects/aef-inception-lifecycle and the audit / error-escalation
  maps under their corpus names): do ids under parallel steps get cut by the box below
  in our versions too, and if so adopt the positions as a new map version through
  the designer, never by hand-editing. Operator policy: bleeding-edge follows every
  designer cut.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: []
components: [policy/designer-pin.yaml, policy/designer-published-shas.tsv]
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
created: 2026-12-06T13:23:15Z
last_update: 2026-12-10T19:02:13Z
date_finished: 2026-12-10T19:02:13Z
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
  - ts: '2026-12-06T13:30:25Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? 
      (no-components-no-fabric-paths-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=303,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-10T18:37:55Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (8-fabric-paths, 730-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=310,acs=7)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-06T13:30:49Z'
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

# T-5601: Designer 0.55.0-be.2 when cut: re-pin, and decide whether our corpus maps take 832's new positions

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** 832 announced the cut on 2026-12-10 (msg d61c65f0): tag designer-v0.55.0-be.2 (commit bef40310a), on origin and GitHub; artifact dist/aef-workflow-designer-0.55.0-be.2.html, sha256 f7ad52fe8cc1839fed401cf9757b9a56269da08b96491f812a506cb2a5e23661, 1,552,556 bytes; kit dist/aef-authoring-kit-0.55.0-be.2/. Operator policy: bleeding-edge follows every designer cut. The 2026-12-06 notice (description) said the cut re-draws positions in three of 832's example maps of our processes.
**Problem / hypothesis:** our pin is 0.55.0-be.1, so the pin check will read BEHIND. Our own corpus copies of the three maps may have the same defect 832 fixed: an id under a stacked parallel step is cut by the box below (Clean layout stacked them 12 px apart; an id needs about 15 px).
**Goal:** re-pin to 0.55.0-be.2 the way T-5538 did, with the announced hash verified, and find out whether our own maps need the new positions.
**Expected outcome:** policy/designer-pin.yaml names 0.55.0-be.2; the published-shas list includes it; the pin check is current; there is a recorded yes or no per map on whether our copies show the cut ids, and a follow-up task if any does (positions adopted through the designer, never by hand).

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] Artifact sha256 at tag designer-v0.55.0-be.2 is f7ad52fe8cc1839fed401cf9757b9a56269da08b96491f812a506cb2a5e23661 (1,552,556 B), as 832 announced (else STOP, record, no pin)
- [x] policy/designer-pin.yaml names 0.55.0-be.2 and `bin/fw designer sync --from-tag designer-v0.55.0-be.2` installs without a mismatch; vendored copies in sync
- [x] policy/designer-published-shas.tsv regenerated and lists 0.55.0-be.2 with sha f7ad52fe…
- [x] The pin check no longer reads BEHIND; the designer sync/pin/prune tests T-5538 ran pass
- [x] For each of our corpus copies of aef-inception-lifecycle, the audit process and the error-escalation ladder: recorded here whether an id under a stacked parallel step is overlapped by the box below (method and evidence stated); a follow-up task filed for each map that is, no map edited by hand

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
-->
grep -q '^version: "0.55.0-be.2"' policy/designer-pin.yaml && grep -q 'f7ad52fe8cc1839fed401cf9757b9a56269da08b96491f812a506cb2a5e23661' policy/designer-pin.yaml
test "$(sha256sum vendor/designer/aef-workflow-designer-0.55.0-be.2.html | cut -d' ' -f1)" = f7ad52fe8cc1839fed401cf9757b9a56269da08b96491f812a506cb2a5e23661
grep -qP '^designer\t0\.55\.0-be\.2\tf7ad52fe8cc1839fed401cf9757b9a56269da08b96491f812a506cb2a5e23661$' policy/designer-published-shas.tsv && tools/designer-published-shas.sh --check
timeout 900 bats tests/unit/designer_sync_from_tag.bats tests/unit/designer_sync_sha256.bats tests/unit/t4836_validator_delivery.bats tests/unit/doctor_designer_pin_drift.bats tests/unit/t5398_designer_status_refusal_map.bats tests/unit/t5454_designer_be_cuts.bats tests/unit/t5475_upgrade_prunes_published_designer.bats > /tmp/.t5601 2>&1 && ! grep -q "^not ok" /tmp/.t5601
bin/fw vendor self --check --task T-5601
<!--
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

## Visual Verification

832's released artifact, sha256-verified at the tag; AEF does not edit it. `fw ux shots T-5601 designer=http://192.168.10.107:3000/designer` wrote `.context/visual/T-5601/designer@{1024,1440,1920}.png`, read with the Read tool: the badge shows v0.55.0-be.2 and the Open project map picker lists the corpus maps. At 1024 the thumbnails had drawn when the shot was taken; at 1440 they had not drawn yet (cards blank, names and versions shown). aef-inception-lifecycle and aef-tier0-escalation show no thumbnail at 1024.

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| designer | toolbar and Open project map picker | ok | ok | ok | badge v0.55.0-be.2; thumbnails still loading at 1440 |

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

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-10 — hashes checked against the announce before pinning
- Tag designer-v0.55.0-be.2 resolves to bef40310abd96b96084c7d84810d38efa72478d4 (`git ls-remote` on the pin's source_origin). `fw designer sync --from-tag designer-v0.55.0-be.2 --dry-run` first, with the pin still on be.1: the artifact at the tag is sha256 f7ad52fe8cc1839fed401cf9757b9a56269da08b96491f812a506cb2a5e23661, 1552556 B, consistent with the MANIFEST at the tag and with 832's msg d61c65f0. The MANIFEST names kit SHA256SUMS cabe675417157e718e611e172bbfa8adb4024995ac06705fbdb3b1ceee2679d5.
- Pin updated (version, sha256, bytes, artifact, tag, kit paths, kit sha cabe6754). Then the real sync: the MANIFEST, pin and validator anchors all agree. The validator at the tag is still 68dad584… (140288 B), byte-identical to be.1. Installed read-only. The refusal mapping now names validator 0.55.0-be.2 (codes unchanged).
- A manual `git fetch <URL>` into a scratch repo was refused by the Tier 0 PR-code gate (T-5592). The request was withdrawn and the sync verb was used instead; nothing was approved.
- `fw designer check-currency`: OK, pin current with origin (newest released 0.55.0-be.2, be cut). Published-shas regenerated: it adds designer and validator 0.55.0-be.2, and `--check` reports it current.
- Tests: the 7 bats files in Verification gave 51 ok, 0 not ok, 0 skip.

### 2026-12-10 — AC5: do our corpus copies show ids cut by the box below?
- **Maps:** aef-inception-lifecycle (v2), aef-audit-cron (v2, "the audit process"), and draft-exception-handling (v3, the error-escalation ladder A–D). These are the newest versions on disk; their positions are the same as in v1 for the first two.
- **Method:** our copies hold no BPMN DI. Their only geometry is `aef:position` (top-left) per node, so a box is that point plus the pinned designer's NODE_DEFAULTS size (tasks 110×64, gateways 48×48, events 36×36). In 0.55.0-be.2 a task's id is drawn centred under its box with the baseline at bottom+12 in 9 px type, so it covers about bottom+3 to bottom+14.5 (designer source, the T-1556 comment by BRANCH_GAP). For events and gateways the id sits one line lower, under the name. The check: does another node's box intersect the id's rectangle (width = id length × 5.4 px)? For the record, the smallest vertical gap between two horizontally overlapping nodes was also measured. The check was read-only and no map was edited.
- **aef-inception-lifecycle:** 12 nodes. Smallest stacked gap 61.5 px (agt_3_building over agt_4_decided). **No** id is cut.
- **aef-audit-cron:** 10 nodes. Smallest stacked gap 144 px (agt_link_handoff over hum_1_operator). **No** id is cut.
- **draft-exception-handling:** 12 nodes. Smallest stacked gap 176 px (fw_4_emit over agt_2_apply). **No** id is cut.
- **Why ours differ from 832's:** 832's examples were laid out by Clean layout, which stacked parallel steps 12 px apart. Our copies carry positions written by hand or by the generator, and none of them stacks steps closely. So no follow-up task was filed. If one of these maps is later run through Clean layout in the designer, 0.55.0-be.2 already keeps at least 16 px between stacked steps.

### 2026-12-06T13:23:15Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5601-designer-0550-be2-when-cut-re-pin-and-de.md
- **Context:** Initial task creation

### 2026-12-10T18:52:47Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Change:** horizon: next → now (auto-sync)

### 2026-12-10T19:02:13Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-c25a3e0d
- **Timestamp:** 2026-12-10T19:04:19Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
