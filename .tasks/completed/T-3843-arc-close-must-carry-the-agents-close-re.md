---
id: T-3843
name: "Arc close must carry the agent's close recommendation (055 innovation T-454,
  operator-requested): arc YAML close_task names the close-out task whose ## Recommendation
  (CLOSE|KEEP-OPEN + Rationale + Evidence) feeds /arcs/<id>/close, anchor_task as
  fallback; fw arc review refuses without one (FW_ALLOW_EMPTY_RECOMMENDATION bypass);
  visible 'No close recommendation yet' card"
description: >
  055 pickup c21841e6 + addendum 01ee2716 (2026-10-04). Built and tested in 055's
  vendored copy: patch /opt/055-agentic-fleet-cockpit/patches/framework/T-454-arc-close-recommendation.patch
  (web/blueprints/arcs.py, web/templates/arc_close.html, web/templates/arc_review.html,
  lib/arc.sh); tests /opt/055-agentic-fleet-cockpit/tests/test_arc_close_recommendation.py
  (6 pass, 3 fail without patch); screenshots docs/reports/T-454-evidence/. Root cause
  per 055: _anchor_recommendation reads only the anchor task (usually the arc's first
  design task), the card is silently omitted, and fw arc review still emits the close
  URL. Also: arc_review 'ls <glob> | head' with no match aborts fw under set -euo
  pipefail. Follow-up T-3841 (pre-fill the close form's decision field) depends on
  this. Render surface: needs a [REVIEW] Human AC.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: []
components: [lib/arc.sh, tests/unit/arc_review_verb.bats, 
      web/blueprints/approvals.py, web/blueprints/arcs.py, 
      web/templates/arc_close.html, web/templates/arc_review.html]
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
created: 2026-10-04T17:42:40Z
last_update: 2026-12-04T16:19:02Z
date_finished: 2026-10-04T18:15:11Z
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
  - ts: '2026-10-04T17:45:26Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? (no-components-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=269,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-05T18:00:30Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 5
      tier: 2
      effort: 8
    rationale: blast_radius=5 (6-components-medium-blast); tier=2 
      (workflow:build); effort=8 (lines=328,acs=12)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-10-04T17:45:52Z'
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
date_finalised: 2026-12-04T16:19:02Z
---

# T-3843: Arc close must carry the agent's close recommendation (055 innovation T-454, operator-requested): arc YAML close_task names the close-out task whose ## Recommendation (CLOSE|KEEP-OPEN + Rationale + Evidence) feeds /arcs/<id>/close, anchor_task as fallback; fw arc review refuses without one (FW_ALLOW_EMPTY_RECOMMENDATION bypass); visible 'No close recommendation yet' card

## Context

055's written RCA with the operator dialogue: /opt/055-agentic-fleet-cockpit/docs/reports/T-454-arc-close-recommendation-rca.md (received 2026-10-04).

055 (agentic-fleet-cockpit) built and tested this in its vendored copy (T-454, patch +
pytest + screenshots — see description). This task ports it into the framework, reviewed
rather than applied. Today `_anchor_recommendation` (web/blueprints/arcs.py) reads only the
anchor task, which is usually the arc's first design task, so the close card is often
silently missing; and `fw arc review` emits the close URL with no recommendation at all —
unlike `fw task review` (T-2421), which refuses.

## Acceptance Criteria

### Agent
- [x] Arc YAML accepts an optional `close_task: T-XXX`; `_anchor_recommendation` reads its `## Recommendation` first, falls back to `anchor_task`, and reports which source it used (`source` = close_task|anchor_task) plus the task the agent is expected to write in (`expected_task`)
- [x] /arcs/<slug>/close and /arcs/<slug>/review label the card "from close-out task" or "from anchor task" accordingly
- [x] When neither task carries a substantive recommendation, both pages render a visible card (`data-testid="arc-rec-missing"`, "No close recommendation yet") naming the expected task and the format; the close form still renders and still submits
- [x] `fw arc review <slug>` exits 1 and emits no URL when there is no substantive recommendation, naming the task (or telling the agent to set `close_task:`) and the CLOSE|KEEP-OPEN/Rationale/Evidence format; it reuses `audit_inception_recommendation` (lib/task-audit.sh) rather than a new parser
- [x] `FW_ALLOW_EMPTY_RECOMMENDATION=1` lets `fw arc review` emit anyway, with a NOTE and a Tier-2 entry in `.context/working/.gate-bypass-log.yaml`, the same as the other legs of that bypass
- [x] The task-file lookup in arc_review is a glob loop, not `ls <glob> | head`, so a missing task cannot abort fw under `set -euo pipefail`
- [x] `close_task:` is documented where arc YAML fields are (arc create template comment / `fw arc help`)
- [x] New tests (`tests/unit/t3843_arc_close_recommendation.bats`, `tests/web/test_t3843_arc_close_recommendation.py`), ported from 055's test, run against a scratch project, fail before the change and pass after; `tests/unit/arc_review_verb.bats` updated for the new refusal and green
- [x] Watchtower restarted and `bin/fw watchtower current` passes; vendored copy synced

### Human
- [x] [REVIEW] Close-recommendation card reads right on the arc close page: with a recommendation, the Agent Recommendation card shows the verdict and a working link to its task above the §ACD prompt; without one, a bordered "No close recommendation yet" card names the task to write in, with "Not ready for your decision" and a collapsed override below it.
  **Restated:** 2026-12-04, accepting V-20261204-4d99d010; was: [REVIEW] Close-recommendation card wording and placement read right on the arc close page
  **Steps:**
  1. `cd /opt/999-Agentic-Engineering-Framework && bin/fw watchtower url` — note the URL it prints (call it WT).
  2. Open `WT/arcs` and pick an in-progress arc whose anchor (or `close_task:`) task has a `## Recommendation`; open `WT/arcs/<slug>/close`.
  3. Then open `WT/arcs/<slug>/close` for an in-progress arc whose anchor task has NO recommendation (most do — the anchor is usually the first design task).
  4. On both, also open `WT/arcs/<slug>/review`.
  **Expected:** With a recommendation: the "Agent Recommendation" card shows the verdict badge, says "from close-out task" or "from anchor task" with a working task link, and sits above the §ACD prompt. Without one: a clearly bordered "No close recommendation yet" card sits in the same place, names the task to write in and the format, and says you can still close; the form below is unchanged and usable.
  **If not:** Note which page and what reads wrong (wording, placement, colour, missing link) and add it to this task's Updates; I will adjust the template.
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
  **Reviewer verdict:** green V-20261204-2a2bd87f — reviewer-judge-t-3843-r5-antigravity-fix-391bad4490c1:antigravity (rung rung-5-panel:antigravity), digest c98568c6e951; dispatch judge-t-3843-r5-antigravity-fix-391bad4490c1; mention mark (MM-fecf1c18); evidence: .context/reviews/evidence/T-3843/AC1-judge-t-3843-r5-antigravity-fix-391bad4490c1.md, .context/reviews/evidence/T-3843/01-arcs-judge-t-3843-r5-antigravity-fix-391bad4490c1.png, .context/reviews/evidence/T-3843/02-approvals-judge-t-3843-r5-antigravity-fix-391bad4490c1.png, .context/reviews/evidence/T-3843/03-arcs-readme-first-run-close-judge-t-3843-r5-antigravity-fix-391bad4490c1.png, .context/reviews/evidence/T-3843/04-arcs-arc-020-close-judge-t-3843-r5-antigravity-fix-391bad4490c1.png, .context/reviews/evidence/T-3843/05-arcs-readme-first-run-review-judge-t-3843-r5-antigravity-fix-391bad4490c1.png, .context/reviews/evidence/T-3843/06-arcs-arc-020-review-judge-t-3843-r5-antigravity-fix-391bad4490c1.png; ledger .context/reviews/verdicts.jsonl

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
timeout 300 bats tests/unit/t3843_arc_close_recommendation.bats tests/unit/arc_review_verb.bats > /tmp/.t3843-bats.out 2>&1 && ! grep -q "^not ok" /tmp/.t3843-bats.out
test "$(grep -c '# skip' /tmp/.t3843-bats.out)" -eq 0
timeout 300 python3 -m pytest tests/web/test_t3843_arc_close_recommendation.py -q > /tmp/.t3843-py.out 2>&1 && grep -q passed /tmp/.t3843-py.out
bin/fw watchtower current
# Scoped to this task's files: a repo-wide `vendor self --check` reports another worker's in-flight lib/{init,upgrade}.sh.
bash -c 'set -e; for f in lib/arc.sh web/blueprints/arcs.py web/blueprints/approvals.py web/templates/arc_close.html web/templates/arc_review.html; do cmp -s "$f" ".agentic-framework/$f"; done'
# Enforcement-baseline hint (L-398, T-1886): if you edited `.claude/settings.json`
# (added/removed/reorganised hooks), add `bin/fw enforcement baseline` to your
# Verification block. Otherwise the canonical hash diverges and `fw doctor`
# reports a FAIL ("Enforcement baseline CHANGED") that accumulates silently.
# Origin: T-1849/T-1730/T-1731 each added a legitimate hook without refreshing
# the baseline — FAIL sat for multiple sessions until T-1886 cleaned up.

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

**Recommendation:** GO

**Rationale:** 055's T-454 is ported and reviewed, not applied verbatim. An arc close now reads the close-out task (`close_task:`) before the anchor. `fw arc review` refuses to hand out a close URL without a recommendation, as `fw task review` already does (T-2421). Both pages show a visible "No close recommendation yet" card instead of nothing, and the operator can still close. Everything the agent can check is green. What remains is your read of the card's wording and placement on the live pages, which is the [REVIEW] criterion.

**Evidence:**
- Code: d33fdbadd (lib/arc.sh arc_review gate + `close_task:` template comment; web/blueprints/arcs.py `_anchor_recommendation`; arc_close.html / arc_review.html cards; approvals.py blocked-reason names the close-out task). Vendor: 5b9c5c870.
- Changes from 055's patch:
  - The page uses the same substance test as the CLI gate (`_REC_LINE_RE` mirrors `audit_inception_recommendation`), so the page and `fw arc review` cannot disagree. 055 only checked for a non-empty section.
  - The bypass is logged Tier-2 through the existing `_log_empty_recommendation_bypass`.
  - The card is styled through a class with `--wt-danger` rather than inline Pico vars.
  - An anchor-only refusal suggests setting `close_task:`.
  - `close_task: null` is treated as unset.
- Tests: tests/unit/t3843_arc_close_recommendation.bats 6/6 and tests/unit/arc_review_verb.bats 10/10 (fixture given a recommendation); tests/web/test_t3843_arc_close_recommendation.py 8/8. Run against HEAD~ code, 5/6 bats and 7/8 pytest fail. The tests that pass both ways are the anchor-fallback behaviour that already existed.
- Live corpus: no arc's "recommendation present" state changed (0 diffs across .context/arcs/), so /approvals is unaffected.
- `bin/fw watchtower restart` then `bin/fw watchtower current`: current.
- Pre-existing reds seen in neighbouring files, not caused here: approvals_close_ready_arcs.bats 5 (baselined; missing policy fixture, same on HEAD~1); test_approvals_blocked_arcs.py::test_threshold_still_bounds_the_queue (live-corpus readiness drift, dispatch-safety at 0.58, rec state unchanged).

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

### 2026-10-04T17:42:40Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-3843-arc-close-must-carry-the-agents-close-re.md
- **Context:** Initial task creation

### 2026-10-04T18:06:18Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

## Reviewer Verdict (v1.5)

- **Scan ID:** R-c42bcfa4
- **Timestamp:** 2026-10-04T18:15:23Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Needs Human:** no
- **Findings:** none

### 2026-10-04T18:15:11Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
