---
id: T-3932
name: "Cap on review rounds per task (ring20 T-2250 review F11)"
description: >
  ring20's orchestration concept (5C.6) caps review rounds; AEF has no such cap and
  the refusal ledger (T-3555) is unbuilt. Explore where a cap would live (verdict
  ledger vs fw reviewer judge) and whether it is wanted.

status: work-completed
workflow_type: inception
owner: agent
horizon: null
tags: []
components: []
related_tasks: []
step_entered_at: '2026-11-18T22:21:42Z'
revisit_at: 2026-11-25
waiting_on: operator
created: 2026-10-06T09:48:00Z
last_update: 2026-12-04T08:22:37Z
date_finished: 2026-12-04T08:22:37Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-10-06T10:00:28Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=112,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-10-06T10:01:04Z'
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

# T-3932: Cap on review rounds per task (ring20 T-2250 review F11)

## Problem Statement

AEF has no cap on how many review rounds one criterion gets. ring20's orchestration review (T-3930 F11) proposed one. Measured 2026-12-03 in .context/reviews/verdicts.jsonl: 63 criteria have verdict rows, and the most-reviewed have 13 (T-4475 AC1, T-5136 AC1) and 12 (T-5236 AC1). Each round costs judge dispatches (a rung-5 round is three seats), and a criterion that is still not green after many rounds needs a human look, not another round.

## Assumptions

- A-1: After N consecutive non-green rounds on the same criterion text, another round rarely changes the outcome.

## Open Questions

- **IW-1: Is a review-round cap needed, and where should it live?**
  confidence: 2
  disposition: answered
  rationale: needed (13 and 12 rounds measured on single criteria). It lives at the judge's planning step, read from the verdict ledger: rounds counted per criterion digest. It is enforced by `fw reviewer judge` refusing a new round past the cap and escalating to the operator with the round history. It does not depend on the unbuilt T-3555: the verdict ledger already holds every round.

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
- Root cause identified with bounded fix path
- Fix is scoped, testable, and reversible

**NO-GO if:**
- Problem requires fundamental redesign or unbounded scope
- Fix cost exceeds benefit given current evidence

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

**Recommendation:** GO — cap review rounds per criterion; past the cap, escalate to the operator with the history

**Rationale:** The ledger shows criteria reviewed 12–13 times (T-4475, T-5136, T-5236), and every rung-5 round costs three seat dispatches. Build: `fw reviewer judge` counts the rounds already recorded for the criterion's CURRENT digest; at the cap (config key, default 5 non-green rounds) it dispatches nothing new. It reports "round cap reached" and puts the criterion on the operator's list with the verdict history (who voted what, and the guidance each gave). Editing the criterion (a new digest) starts a new count, so a real restatement is never blocked. A green vote ends the count. The earlier dependency on T-3555 is gone: the verdict ledger already records every round. Revisited 2026-12-03 (revisit date 2026-11-25 had passed).

**Evidence:**
- .context/reviews/verdicts.jsonl, 2026-12-03: 63 criteria; maximum rows per criterion 13 (T-4475 AC1, T-5136 AC1), 12 (T-5236 AC1)
- Seat cost: rung 5 = 3 dispatches per round (T-3580, IW-7)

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

**Rationale**: The ledger shows criteria reviewed 12–13 times (T-4475, T-5136, T-5236), and every rung-5 round costs three seat dispatches. Build: `fw reviewer judge` counts the rounds already recorded for the criterion's CURRENT digest; at the cap (config key, default 5 non-green rounds) it dispatches nothing new. It reports "round cap reached" and puts the criterion on the operator's list with the verdict history (who voted what, and the guidance each gave). Editing the criterion (a new digest) starts a new count, so a real restatement is never blocked. A green vote ends the count. The earlier dependency on T-3555 is gone: the verdict ledger already records every round. Revisited 2026-12-03 (revisit date 2026-11-25 had passed).

**Date**: 2026-12-04T08:22:34Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-11-18T22:21:42Z — inception-wait [inception-lifecycle]
- **Change:** waiting_on: agent → operator
- **Revisit:** 2026-11-25

### 2026-12-04T08:22:34Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** The ledger shows criteria reviewed 12–13 times (T-4475, T-5136, T-5236), and every rung-5 round costs three seat dispatches. Build: `fw reviewer judge` counts the rounds already recorded for the criterion's CURRENT digest; at the cap (config key, default 5 non-green rounds) it dispatches nothing new. It reports "round cap reached" and puts the criterion on the operator's list with the verdict history (who voted what, and the guidance each gave). Editing the criterion (a new digest) starts a new count, so a real restatement is never blocked. A green vote ends the count. The earlier dependency on T-3555 is gone: the verdict ledger already records every round. Revisited 2026-12-03 (revisit date 2026-11-25 had passed).

### 2026-12-04T08:22:35Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Change:** horizon: later → now (auto-sync)
- **Reason:** Inception decision in progress

### 2026-12-04T08:22:37Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-a6ad2280
- **Timestamp:** 2026-12-04T08:22:39Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-847a4a51
- **Timestamp:** 2026-12-04T08:22:39Z
- **Overall:** CONFIRMED
- **Claims:** 5

| Claim | Type | Status |
|-------|------|--------|
| `T-4475` | task | ✓ pass |
| `T-5136` | task | ✓ pass |
| `T-5236` | task | ✓ pass |
| `T-3555` | task | ✓ pass |
| `T-3580` | task | ✓ pass |
