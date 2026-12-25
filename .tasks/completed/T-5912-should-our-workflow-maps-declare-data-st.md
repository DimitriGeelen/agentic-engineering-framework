---
id: T-5912
name: "Should our workflow maps declare data (step inputs/outputs, expected values)
  and gateway conditions, and be checked against the code?"
description: >
  Inception: Should our workflow maps declare data (step inputs/outputs, expected
  values) and gateway conditions, and be checked against the code?

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2027-01-01
created: 2026-12-25T19:22:55Z
last_update: 2026-12-25T19:42:58Z
date_finished: 2026-12-25T19:42:58Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
bvp_scores_proposed:
  - ts: '2026-12-25T19:23:51Z'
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
cost_estimate_proposed:
  - ts: '2026-12-25T19:30:37Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=139,acs=4)
    rubric_sha: e4a00f38e801
---

# T-5912: Should our workflow maps declare data (step inputs/outputs, expected values) and gateway conditions, and be checked against the code?

## Problem Statement

Operator observation, 2026-12-25: our workflow maps do not use step inputs and outputs, nor state-change or flow validation. Measured the same day over the latest version of all 18 maps in `.context/designer/projects/` (10 `aef-*`, 8 `draft-*`): 0 `aef:io` / `aef:input` / `aef:output`, 0 `aef:expect`, 0 `conditionExpression` on any sequence flow (decision branches are labels only). The support exists: the field catalog is served at `/api/field-catalog` (T-4832, attributes such as `Task.id`, `Task.status`), the pinned validator (`vendor/designer/validate-workflow-0.55.0.py`) checks io fields and `aef:expect` against it with `--field-catalog` (T-5058), and the only map-to-code check (T-2621) compares the task-lifecycle map's edges with `update-task.sh` transitions — edges only, one map. Nothing asks for data or conditions, and their absence passes silently (nothing declared = nothing to fail). So maps cannot be checked against what the code does, branches carry no rule, and the executable-workflow contracts (docs/research/executable-workflow/contracts/v1, v2) have nothing to read. Research artifact: `docs/reports/T-5912-workflow-map-data-and-checks.md`.

## Assumptions

- A1: most maps were drawn after the code, to explain it; the data features (designer 0.30 field catalog, T-4795) arrived after most maps existed and nothing went back.
- A2: a pilot on `aef-task-lifecycle` (already edge-checked) can declare io from the existing catalog without new catalog attributes.
- A3: an expected-value check per step can be compared mechanically with `update-task.sh`'s allowed transitions and preconditions.
- A4: some maps are explanatory pictures and will never need data; coverage should be reported, not demanded everywhere.

## Open Questions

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

- **IW-1: Which maps should declare data and conditions: all, the ones the code enacts (task, inception, session lifecycle, tier0 escalation, dispatch loop), or one pilot first?**
  confidence: 3
  disposition: dissolved
  rationale: operator 2026-12-25: wrong question — it is driven by functionality, not by map category. Every map declares data in/out, conditions on yes/no branches and state transitions wherever the workflow it describes has them.
- **IW-2: What should be checked, and where: validator with the field catalog in `fw audit`, a coverage figure (steps with io, gateways with conditions), and/or an extended map-to-code comparison (expected state changes vs update-task.sh)?**
  confidence: 2
  disposition: answered
  rationale: operator 2026-12-25 did not follow the question (it was too technical); agent default, open to the operator's override: (a) the existing validator checks declared data names against the field catalog, run automatically; (b) the map's declared state changes are compared with what the code allows (today only the task-lifecycle arrows are); (c) a per-map count shows what is declared, so missing data is visible.
- **IW-3: Should missing data be a warning, a failure, or only a reported number?**
  confidence: 3
  disposition: answered
  rationale: operator 2026-12-25: "let's just start working it and work together with 832 ... give feedback" — start the work now, together with 832 (the designer's owners), feeding back what we find; strictness follows from that work, not decided up front.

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

**Recommendation:** GO

**Rationale:**

None of our 18 maps declares data, expected values or flow conditions, although the designer and our field catalog support them; nothing asks for them, so absence passes silently. The operator settled scope by function (every map declares them wherever its workflow has data in/out, yes/no conditions or state transitions) and asked to start now, working with 832 and feeding back. Build slices: per map, derive data, conditions and state changes from the code it describes; run the validator with the field catalog automatically; extend the map-to-code comparison from arrows to state changes; report per-map coverage.

**Evidence:**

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

**Rationale**: None of our 18 maps declares data, expected values or flow conditions, although the designer and our field catalog support them; nothing asks for them, so absence passes silently. The operator settled scope by function (every map declares them wherever its workflow has data in/out, yes/no conditions or state transitions) and asked to start now, working with 832 and feeding back. Build slices: per map, derive data, conditions and state changes from the code it describes; run the validator with the field catalog automatically; extend the map-to-code comparison from arrows to state changes; report per-map coverage.

**Date**: 2026-12-25T19:42:56Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-25T19:23:48Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-25T19:42:56Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** None of our 18 maps declares data, expected values or flow conditions, although the designer and our field catalog support them; nothing asks for them, so absence passes silently. The operator settled scope by function (every map declares them wherever its workflow has data in/out, yes/no conditions or state transitions) and asked to start now, working with 832 and feeding back. Build slices: per map, derive data, conditions and state changes from the code it describes; run the validator with the field catalog automatically; extend the map-to-code comparison from arrows to state changes; report per-map coverage.

### 2026-12-25T19:42:58Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-b2b9cc22
- **Timestamp:** 2026-12-25T19:43:01Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 2

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-2
     - evidence: `IW-2 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  2. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-3
     - evidence: `IW-3 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-aef05c33
- **Timestamp:** 2026-12-25T19:43:01Z
- **Overall:** UNVERIFIED
- **Claims:** 0
- No verifiable claims found in ## Recommendation
