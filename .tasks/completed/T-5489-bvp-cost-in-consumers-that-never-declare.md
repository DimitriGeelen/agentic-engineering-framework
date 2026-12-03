---
id: T-5489
name: "BVP cost in consumers that never declare components: (blast radius unknown,
  so the quadrant view is empty)"
description: >
  Inception: BVP cost in consumers that never declare components: (blast radius unknown,
  so the quadrant view is empty)

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-10
created: 2026-12-03T18:42:17Z
last_update: 2026-12-03T19:11:18Z
date_finished: 2026-12-03T19:11:18Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-12-03T18:45:25Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-03T18:45:50Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 2
      D2: 2
      D3: 2
      D4: 2
      F-RECALL: 2
      F-AUTONOMY: 2
      F3: 2
      F1: 2
      F2: 2
    rationale: D1=2 (no-signal); D2=2 (no-signal); D3=2 (no-signal); D4=2 
      (no-signal); F-RECALL=2 (no-signal); F-AUTONOMY=2 (no-signal); F3=2 
      (no-signal); F1=2 (no-signal); F2=2 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-5489: BVP cost in consumers that never declare components: (blast radius unknown, so the quadrant view is empty)

## Problem Statement

At Ring20 (msg 904e9a20, 2026-12-03), 120 of 128 ranked tasks have no cost, so the BVP quadrant view is nearly empty: blast_radius stays unmeasured without `components:` (T-3068: unknown, never zero). Ring20 asked for (1) an estimator proposal from the task text and the fabric, (2) a partial quadrant on tier/effort, and (3) a visible warning. Research: docs/reports/T-5489-bvp-cost-without-components.md.

## Assumptions

- A-1: The T-3513 fabric-paths leg (2026-11-23) would give many Ring20 tasks a measured blast radius if the nightly sweep actually scored them.
- A-2: Ring20's task bodies name repo paths that their fabric knows (unverified: an infrastructure project may mostly name host paths such as /etc or /opt).

## Open Questions

- **IW-1: Does Ring20's ask 1 (estimator proposes from task text + fabric) already exist?**
  confidence: 3
  disposition: answered
  rationale: yes. T-3513 (commit f420b5977, 2026-11-23) added a third blast-radius leg: repo paths named in the body, resolved through .fabric/components plus transitive depended_by (agents/termlink/bvp-estimator/estimator.py _fabric_blast_radius). An unresolved body stays unknown.
- **IW-2: Why does Ring20 still see no cost?**
  confidence: 2
  disposition: answered
  rationale: their nightly sweep has scored 0 since T-3513 landed (msg 904e9a20: "scored 0, skipped 301, skipped-dirty 115"), so the new leg never ran. Whether it would resolve their task paths is A-2, and is being measured by Ring20 (asked 2026-12-03, msg 0fe5288a).
- **IW-3: Should an unknown blast radius be placed in a quadrant on tier/effort alone (Ring20 ask 2)?**
  confidence: 2
  disposition: answered
  rationale: no. blast_radius carries 60% of the cost (F8 composite), and placing a task without it would show a cost as if measured. That is what T-3068 forbids (93 pre-T-3068 fabricated zeros). A separate "unmeasured" lane, shown as such, is honest; a quadrant position is not.

<!-- T-2190 (T-2186 Slice 4): every IW-N question must be disposed before
     --status work-completed. Disposition gate (agents/task-create/update-task.sh
     check_disposition_gate) refuses on under-disposed inceptions.

     Per-question shape:

       - **IW-1: <question text>**
         confidence: 0-3      (your confidence in your current answer; 0=guess, 3=verified)
         disposition: answered | deferred | dissolved
         rationale: <one-line evidence — file:line, decision id, dialogue ref>

     Never bare yes/no — the gate refuses bare checkboxes. See 050-Inceptions.md
     §Disposition Gate. Bypass: --skip-disposition-gate "rationale" (direct) or
     FW_SKIP_DISPOSITION_GATE=1 (env-var, T-1890 producer/consumer parity).
-->

## Exploration Plan

<!-- How will we validate assumptions? Spikes, prototypes, research? Time-box each. -->

## Technical Constraints

<!-- What platform, browser, network, or hardware constraints apply?
     For web apps: HTTPS requirements, browser API restrictions, CORS, device support.
     For hardware APIs (mic, camera, GPS, Bluetooth): access requirements, permissions model.
     For infrastructure: network topology, firewall rules, latency bounds.
     Fill this BEFORE building. Discovering constraints after implementation wastes sessions. -->

## Scope Fence

<!-- What's IN scope for this exploration? What's explicitly OUT? -->

## Acceptance Criteria

### Agent
<!-- @auto-tick-on-decide -->
- [x] Problem statement validated
<!-- @auto-tick-on-decide -->
- [x] Assumptions tested
<!-- @auto-tick-on-decide -->
- [x] Recommendation written with rationale

### Human
<!-- @auto-tick-on-decide -->
- [x] [REVIEW] Review exploration findings and approve go/no-go decision
  **Steps:**
  1. Run: `fw task review T-XXX` (opens Watchtower with recommendation, assumptions, research artifacts)
  2. Review the Agent Recommendation section and go/no-go criteria evaluation
  3. Record decision via the Watchtower form or the command shown alongside the QR code
  **Expected:** Decision recorded, task completed
  **If not:** Ask agent for clarification on specific findings

## Go/No-Go Criteria

<!-- Fill these BEFORE writing the recommendation. The placeholder detector will block review/decide if left empty. -->
**GO if:**
- The change keeps T-3068: no unknown blast radius is ever scored, positioned or shown as a measured cost
- The consumer sees how many ranked tasks have no cost, and why

**NO-GO if:**
- The only way to fill the quadrant view is to place unmeasured tasks as if measured

## Verification

# Shell commands that MUST pass before work-completed. One per line.
# Lines starting with # are comments (skipped). Empty lines ignored.
# For inception tasks, verification is often not needed (decisions, not code).
#
# Toolchain hint (L-291): if a GO decision will mean editing *.vbproj/*.csproj/*.xaml,
# *.go, Cargo.toml, tsconfig.json, or pom.xml in the build task, plan to add the
# matching build command (dotnet build / go build / cargo check / tsc --noEmit /
# mvn compile) to that build task's ## Verification — P-011 only runs what you write.

## Recommendation

**Recommendation:** GO — option A (visibility of uncosted tasks, with the reason); NO-GO on the partial quadrant; wider path resolution waits for Ring20's measurement

**Rationale:**

Ring20's first ask already exists: since T-3513 (2026-11-23) the estimator derives blast_radius from repo paths named in the task body, resolved through the fabric. At Ring20 it has never run, because the nightly sweep skips every task file with uncommitted changes (scored 0, skipped-dirty 115). T-5490 makes that visible, and Ring20 is cleaning their side. Build A: `fw doctor`/audit count the ranked tasks that have no cost, split by reason (never scored because the sweep skipped it, no resolvable path, or no signal), and the BVP view lists them in an explicit "unmeasured" lane without a quadrant position. Rejected B (a quadrant on tier/effort alone): blast_radius is 60% of the cost, so a position would show a cost as if measured, which is T-3068's false zero in another form. Option C (resolving host paths such as /etc through a project root map) is built only if Ring20's measurement on about 5 tasks (asked, msg 0fe5288a) shows their task texts name host paths the fabric cannot resolve.

**Evidence:**
- estimator.py `_fabric_blast_radius`, the T-3513 third leg (commit f420b5977, 2026-11-23)
- Ring20 msg 904e9a20: 120/128 without cost; sweep "scored 0, skipped 301, skipped-dirty 115"
- T-3068: an unknown blast radius is never zero (93 pre-T-3068 fabricated zeros rejected)
- Research: docs/reports/T-5489-bvp-cost-without-components.md

<!-- Add evidence bullets as exploration progresses (file paths,
     commit hashes, test results). The filing-time recommendation
     can be revised before fw inception decide. -->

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

**Decision**: GO

**Rationale**: Ring20's first ask already exists: since T-3513 (2026-11-23) the estimator derives blast_radius from repo paths named in the task body, resolved through the fabric. At Ring20 it has never run, because the nightly sweep skips every task file with uncommitted changes (scored 0, skipped-dirty 115). T-5490 makes that visible, and Ring20 is cleaning their side. Build A: `fw doctor`/audit count the ranked tasks that have no cost, split by reason (never scored because the sweep skipped it, no resolvable path, or no signal), and the BVP view lists them in an explicit "unmeasured" lane without a quadrant position. Rejected B (a quadrant on tier/effort alone): blast_radius is 60% of the cost, so a position would show a cost as if measured, which is T-3068's false zero in another form. Option C (resolving host paths such as /etc through a project root map) is built only if Ring20's measurement on about 5 tasks (asked, msg 0fe5288a) shows their task texts name host paths the fabric cannot resolve.

**Date**: 2026-12-03T19:11:17Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-03T19:09:00Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-03T19:11:17Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** Ring20's first ask already exists: since T-3513 (2026-11-23) the estimator derives blast_radius from repo paths named in the task body, resolved through the fabric. At Ring20 it has never run, because the nightly sweep skips every task file with uncommitted changes (scored 0, skipped-dirty 115). T-5490 makes that visible, and Ring20 is cleaning their side. Build A: `fw doctor`/audit count the ranked tasks that have no cost, split by reason (never scored because the sweep skipped it, no resolvable path, or no signal), and the BVP view lists them in an explicit "unmeasured" lane without a quadrant position. Rejected B (a quadrant on tier/effort alone): blast_radius is 60% of the cost, so a position would show a cost as if measured, which is T-3068's false zero in another form. Option C (resolving host paths such as /etc through a project root map) is built only if Ring20's measurement on about 5 tasks (asked, msg 0fe5288a) shows their task texts name host paths the fabric cannot resolve.

### 2026-12-03T19:11:18Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-5778df05
- **Timestamp:** 2026-12-03T19:11:19Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-64bf79c0
- **Timestamp:** 2026-12-03T19:11:19Z
- **Overall:** CONFIRMED
- **Claims:** 3

| Claim | Type | Status |
|-------|------|--------|
| `T-3513` | task | ✓ pass |
| `T-5490` | task | ✓ pass |
| `T-3068` | task | ✓ pass |
