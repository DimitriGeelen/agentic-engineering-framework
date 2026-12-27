---
id: T-6005
name: "Workflow maps: mark a Framework/Authority lane for framework-performed steps,
  or measure io across all activities instead"
description: >
  Inception: Workflow maps: mark a Framework/Authority lane for framework-performed
  steps, or measure io across all activities instead

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2027-01-03
created: 2026-12-27T18:31:33Z
last_update: 2026-12-27T19:24:34Z
date_finished: 2026-12-27T19:24:34Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
bvp_scores_proposed:
  - ts: '2026-12-27T18:31:51Z'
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
  - ts: '2026-12-27T18:45:35Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=134,acs=4)
    rubric_sha: e4a00f38e801
---

# T-6005: Workflow maps: mark a Framework/Authority lane for framework-performed steps, or measure io across all activities instead

## Problem Statement

832 (msg 3e0a42b9, 2026-12-27) measured our 7 stored workflow maps with `validate-workflow --coverage`: they carry rich v1.1 io (165 io, 700 fields, 88 expects), but the agreed io coverage figure (T-5914) counts only steps in a lane marked `authority="authority"`, and so does the W-XML-IO-MISSING warning. None of our lanes is marked that way, so on 6 of 7 maps io coverage reads "not measurable" and the warning never applies.

Example, aef-task-lifecycle v7: two lanes, "Agent · Initiative" (`authority="initiative"`, 14 steps: create, park, start, do the work, fix problems, completion checks, archive, ...) and "Human · Sovereignty" (`authority="sovereignty"`, 1 step: operator reviews and completes). The constitution's authority model has three actors (Human sovereignty, Framework authority, Agent initiative); the maps draw two. Steps the framework itself performs (the completion/verification gate, archiving with the episodic record) sit in the agent lane.

Choice (operator's): (a) add a Framework · Authority lane to our maps and move the framework-performed steps into it (validator and designer unchanged), or (b) keep the lanes and adopt 832's additive figure "io (all activities)" (performer steps with io / all performer steps), or both. Operator asked for examples and external consultation first.

## Assumptions

<!-- Key assumptions to test. Register with: fw assumption add "Statement" --task T-XXX -->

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

- **IW-1: Should our maps draw a Framework · Authority lane for framework-performed steps, adopt 832's "io (all activities)" figure, or both?**
  confidence: 2
  disposition: answered
  rationale: both independent seats (codex, claude-code, 2026-12-27) recommend (c) staged, with an outcome-based lane rule; examples across all 10 maps and the results are in docs/reports/T-6005-lane-authority.md; the decision is the operator's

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

**Recommendation:** GO — option (c), staged

**Rationale:** Our maps draw the agent passing its own gates (the completion checks and archive sit in "Agent · Initiative"), which contradicts the constitution's three actors; two of our maps (tier0-escalation, github-pr-intake) already draw an authority lane. Both independent seats (codex, claude-code, 2026-12-27) recommend (c) staged with the same outcome-based rule: a step belongs to the actor that determines its outcome, not the one that triggers it. Plan: (1) ask 832 for the additive "io (all activities)" figure, per lane; (2) adopt the rule; (3) pilot on aef-task-lifecycle, reason recorded per moved step, second reviewer classifies independently; (4) then the other seven maps and a re-check of github-pr-intake's ci and panel lanes; (5) propose to 832 a regression check for a step that loses its io between versions.

**Evidence:**
- docs/reports/T-6005-lane-authority.md: lanes and authority marks of all 10 maps; the task-lifecycle example; both seats' answers and the placement table for the three example steps
- Consultation logged in .context/costs/reviews.jsonl (internal, unmetered; logged by isolated-run and once more by hand, duplicate rows)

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

**Rationale**: Our maps draw the agent passing its own gates (the completion checks and archive sit in "Agent · Initiative"), which contradicts the constitution's three actors; two of our maps (tier0-escalation, github-pr-intake) already draw an authority lane. Both independent seats (codex, claude-code, 2026-12-27) recommend (c) staged with the same outcome-based rule: a step belongs to the actor that determines its outcome, not the one that triggers it. Plan: (1) ask 832 for the additive "io (all activities)" figure, per lane; (2) adopt the rule; (3) pilot on aef-task-lifecycle, reason recorded per moved step, second reviewer classifies independently; (4) then the other seven maps and a re-check of github-pr-intake's ci and panel lanes; (5) propose to 832 a regression check for a step that loses its io between versions.

**Date**: 2026-12-27T19:24:34Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-27T18:31:49Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-27T19:24:34Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** Our maps draw the agent passing its own gates (the completion checks and archive sit in "Agent · Initiative"), which contradicts the constitution's three actors; two of our maps (tier0-escalation, github-pr-intake) already draw an authority lane. Both independent seats (codex, claude-code, 2026-12-27) recommend (c) staged with the same outcome-based rule: a step belongs to the actor that determines its outcome, not the one that triggers it. Plan: (1) ask 832 for the additive "io (all activities)" figure, per lane; (2) adopt the rule; (3) pilot on aef-task-lifecycle, reason recorded per moved step, second reviewer classifies independently; (4) then the other seven maps and a re-check of github-pr-intake's ci and panel lanes; (5) propose to 832 a regression check for a step that loses its io between versions.

### 2026-12-27T19:24:34Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-9ee161a0
- **Timestamp:** 2026-12-27T19:24:37Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-4e5ebfe4
- **Timestamp:** 2026-12-27T19:24:37Z
- **Overall:** UNVERIFIED
- **Claims:** 0
- No verifiable claims found in ## Recommendation
