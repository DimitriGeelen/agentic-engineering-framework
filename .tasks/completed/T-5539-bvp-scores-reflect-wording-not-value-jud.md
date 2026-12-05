---
id: T-5539
name: "BVP scores reflect wording, not value: judged scores with rubrics and independent
  seats?"
description: >
  Inception: BVP scores reflect wording, not value: judged scores with rubrics and
  independent seats?

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-11
created: 2026-12-04T18:09:32Z
last_update: 2026-12-05T00:02:33Z
date_finished: 2026-12-05T00:02:33Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-12-04T18:15:27Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-04T18:15:48Z'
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

# T-5539: BVP scores reflect wording, not value: judged scores with rubrics and independent seats?

## Problem Statement

<!-- What problem are we exploring? For whom? Why now? -->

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

- **IW-1: How much of today's BVP ranking follows task wording rather than value?**
  confidence: 2
  disposition: answered
  rationale: measured 2026-12-05 on 950 active tasks (grep over frontmatter): 949 carry a heuristic estimate and exactly 1 a confirmed score, so there is NO ground truth to say how wrong the ranking is. 14% of estimates have no signal on any of 9 drivers, 6% one, 6% two, 74% three or more: the "all score the same" shape holds for about a fifth; for the rest the spread is keyword hits whose meaning is unverified. Docs: docs/reports/T-5539-bvp-judged-estimation.md §Measurement.
- **IW-2: Should scores come from a judgement layer (written rubric per driver, scores with reasons, independent seats, only agreement counts, disagreement to the operator, only fw bvp confirm writes)?**
  confidence: 2
  disposition: answered
  rationale: yes, in principle: operator direction 2026-12-05 (judged, not deterministic; a skill refined over time; telemetry from the start; research doc Dialogue Log). Shape: value judged against a written rubric, cost stays measured; three independent estimates per task, agreement counts, disagreement to the operator; fw bvp confirm stays the only writer. Whether it beats the heuristic is proven in the first build slice (pilot with operator ground truth), not assumed.
- **IW-3: Does a project-driver layer belong between the project headline (objectives) and arcs, or are drivers arc-level only?**
  confidence: 1
  disposition: deferred
  rationale: not needed to fix the estimator; 72% of our tasks have no arc, so the global drivers (D1-D4 + free drivers) already act as the project layer. Revisit after the pilot shows whether the global rubric separates tasks well enough. Origin: ontology agent's value chain (msg 71fe3ea9): headline -> project drivers -> arc headline_mechanic/supports -> arc scoped_drivers -> task scored against its arc's drivers. No project-driver layer is recorded today (only global D1-D4 + free drivers, and arc-scoped). Operator's call.
- **IW-4: Is "a task scored against its arc's drivers" the place where independent seats judge with a rubric, and what happens to tasks with no arc?**
  confidence: 2
  disposition: answered
  rationale: measured 2026-12-05: 263 of 950 active tasks have an arc (arc_id or arc: tag); 687 (72%) have none. So arcs are not required: every task is judged against the global drivers, and a task that has an arc is additionally judged against that arc's scoped drivers. No rule forcing an arc on a task. Origin: ontology agent's question (msg 71fe3ea9). Their count (msg 85b0e0a4, their repo): open tasks 23 with arc_id / 15 without (40% without); completed 2 with / 27 without (93% without). They ask the framework to decide: arc required (with a rule for when), or a route for arc-less tasks and where their value is scored. Our own corpus count still to do.
- **IW-5: Which BVP verbs are exposed over MCP, and where is the line?**
  confidence: 2
  disposition: answered
  rationale: operator 2026-12-05 ("we can also then start exposing this through our MCP"). Today bvp_rank is exposed and bvp_confirm is excluded (policy/capability-overlay/tool-set.yaml:64,154). Proposal: add bvp_estimate (proposal only), bvp_explain, bvp_telemetry; keep bvp_confirm excluded. Research doc: docs/reports/T-5539-bvp-judged-estimation.md (Dialogue Log).

Operator direction 2026-12-05 (IW-2): the estimate should in the end be judged ("stochastic"), not deterministic, built as a skill that is refined over time, with telemetry from the start. Recorded verbatim in the research doc.

## Exploration Plan

<!-- How will we validate assumptions? Spikes, prototypes, research? Time-box each. -->
Done in this inception: measure the corpus (estimates vs confirmed scores, signal counts, arc coverage) and record the operator's direction. Deliberately left to build slice 1: the pilot (rubric, three judged estimates on about 30 tasks, operator ground truth on about 10), because it needs the estimator to exist; slice 1 is the stop point.

## Technical Constraints

<!-- What platform, browser, network, or hardware constraints apply?
     For web apps: HTTPS requirements, browser API restrictions, CORS, device support.
     For hardware APIs (mic, camera, GPS, Bluetooth): access requirements, permissions model.
     For infrastructure: network topology, firewall rules, latency bounds.
     Fill this BEFORE building. Discovering constraints after implementation wastes sessions. -->

## Scope Fence

<!-- What's IN scope for this exploration? What's explicitly OUT? -->
IN: the value side of BVP (how a task's driver scores are produced), its telemetry, and its exposure over MCP. OUT: the cost side (stays measured), who may confirm a score, a project-driver layer (deferred), and any rule forcing tasks into arcs.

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
  1. Open http://192.168.10.107:3000/inception/T-5539
  2. Review the Agent Recommendation section and go/no-go criteria evaluation
  3. Record decision via the Watchtower form on that page
  **Expected:** Decision recorded, task completed
  **If not:** Ask agent for clarification on specific findings

## Go/No-Go Criteria

<!-- Fill these BEFORE writing the recommendation. The placeholder detector will block review/decide if left empty. -->
**GO if:**
- The heuristic's ranking is unverified or wording-driven (met: 949 estimates, 1 confirmed score; a fifth of tasks have at most one signal)
- A judged estimator can be built without touching who may confirm (met: proposals only; fw bvp confirm unchanged)
- The first slice can prove or disprove the benefit cheaply before any rollout (met: a pilot on a sample with operator ground truth)

**NO-GO if:**
- The judged estimates do not agree with each other on the pilot (three runs disagree on most tasks), or agree no better with the operator's ordering than the heuristic does: then stop after slice 1 and keep the heuristic
- Scoring cost per task cannot be kept to internal backends with scoring only on text change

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

Build a judged BVP value estimator in three slices, with a stop point after the first. The ranking that decides what we work on rests on 949 keyword estimates that nobody has ever checked (1 confirmed score in 950 active tasks), so today it is unverified whatever its quality. The operator's direction (2026-12-05) is a judged estimate, refined over time as a skill, with telemetry and MCP exposure. The risk in that direction is refining with nothing to refine against, so slice 1 creates the ground truth and is also the test of whether to continue.

- **Slice 1 (pilot, the stop point):** a rubric per global driver with worked examples, as a versioned prompt bundle in policy/prompts/; a judged estimator that returns scores with reasons and writes proposals only; run on a sample of about 30 active tasks, three independent estimates each. The operator orders or corrects about 10 of them once (the only operator time asked). Report: agreement between runs, and agreement with the operator against the heuristic's. If it does not beat the heuristic, stop.
- **Slice 2:** roll out: score on text change and near the top of the ranking only, internal backends, costs logged; disagreement between runs goes to the operator; arc-scoped drivers added for tasks that have an arc. Telemetry (T-5555, already building) tracks corrections per rubric version.
- **Slice 3:** MCP tools bvp_estimate (proposal only), bvp_explain and bvp_telemetry; bvp_confirm stays excluded. The skill as a thin loader of the prompt bundle.

Not in scope: a project-driver layer (IW-3, deferred), forcing tasks into arcs (72% have none; they are judged against the global drivers), any change to who may confirm a score, and the cost side (stays measured).

**Evidence:**

- 950 active tasks: 949 with `estimator: bvp-estimator-v1-heuristic`, 1 with confirmed `bvp_scores` (grep, 2026-12-05).
- Signal counts per estimate (9 drivers): 0 signals 14%, 1 signal 6%, 2 signals 6%, 3 or more 74%.
- Arc coverage: 263 of 950 active tasks have an arc_id or arc: tag; 687 (72%) have none.
- MCP today: bvp_rank exposed, bvp_confirm excluded (policy/capability-overlay/tool-set.yaml:64,154).
- Operator direction and the full dialogue: docs/reports/T-5539-bvp-judged-estimation.md (Dialogue Log).
- Peer input: AEF-ontology-agent msgs 6debc941, 71fe3ea9, 85b0e0a4 (finding, value chain, arc coverage in their corpus).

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

**Rationale**: Build a judged BVP value estimator in three slices, with a stop point after the first. The ranking that decides what we work on rests on 949 keyword estimates that nobody has ever checked (1 confirmed score in 950 active tasks), so today it is unverified whatever its quality. The operator's direction (2026-12-05) is a judged estimate, refined over time as a skill, with telemetry and MCP exposure. The risk in that direction is refining with nothing to refine against, so slice 1 creates the ground truth and is also the test of whether to continue.

**Date**: 2026-12-05T00:02:32Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-04T23:33:09Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-05T00:02:32Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** Build a judged BVP value estimator in three slices, with a stop point after the first. The ranking that decides what we work on rests on 949 keyword estimates that nobody has ever checked (1 confirmed score in 950 active tasks), so today it is unverified whatever its quality. The operator's direction (2026-12-05) is a judged estimate, refined over time as a skill, with telemetry and MCP exposure. The risk in that direction is refining with nothing to refine against, so slice 1 creates the ground truth and is also the test of whether to continue.

### 2026-12-05T00:02:33Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-e350daf5
- **Timestamp:** 2026-12-05T00:02:35Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-4
     - evidence: `IW-4 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-57a63abd
- **Timestamp:** 2026-12-05T00:02:35Z
- **Overall:** CONFIRMED
- **Claims:** 1

| Claim | Type | Status |
|-------|------|--------|
| `T-5555` | task | ✓ pass |
