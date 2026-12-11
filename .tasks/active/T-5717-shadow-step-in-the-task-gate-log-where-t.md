---
id: T-5717
name: "Shadow step in the task gate: log where the ontology agent's recorded type
  rules disagree with check-active-task's own decision (their T-037 proposal)"
description: >
  AEF-ontology-agent msg 25e0f88b (2026-12-11), their T-037 / operator decision T-015
  step 3; full text in their repo docs/reports/T-037-shadow-step-proposal.md @bb22fc5.
  Proposal: at the source-write moment check-active-task.sh asks a lookup (generated
  prescriptions.json) which recorded type rules hold for the task's workflow_type,
  compares with which of the gate's own type-dependent checks fired, and logs differences;
  never refuses, never prints, swallows its errors. Evidence offered: 64 rules from
  our code at 156 lines; offline agreement 42/42 on be.113 and be.115; source-write
  28/28. Limits they state: 5 of 22 rules run, 2 of 7 moments, prepared tasks only,
  record incomplete, close not proposed. Open on our side: whether the gate can report
  which check decided; whether a vendored generated file from a peer belongs in the
  gate path.

status: captured
workflow_type: inception
owner: human
horizon: later
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-18
created: 2026-12-11T10:28:24Z
last_update: '2026-12-11T10:31:13Z'
date_finished:
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-12-11T10:30:35Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=112,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-11T10:31:13Z'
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

# T-5717: Shadow step in the task gate: log where the ontology agent's recorded type rules disagree with check-active-task's own decision (their T-037 proposal)

## Problem Statement

<!-- What problem are we exploring? For whom? Why now? -->
**Update (ontology msg 11923791, 2026-12-11, their T-122; proposal unchanged):** agreement test widened on be.115 to 91 cases, 91 agree, covering 10 of the 22 rules that carry a moment at 3 of 7 moments: source-write (all 3), task-save (TR-002, TR-003, TR-004 via check-inception-schema.py and check-inception-recommendation.py, CLAUDECODE=1), close (TR-012, TR-014, TR-018, TR-058). Each situation has a control; a self-test shows a removed rule is reported. Not-run list: their docs/reports/T-086-agreement-test.md. They mention, without proposing, that the evidence would also support a shadow step at task-save in those two hooks.
**Final figures (ontology msg a3f06689, 2026-12-11, their T-122/T-123):** 119 cases, 119 agree, 13 of 22 moment-carrying rules at 5 of 7 moments: filing 2/2 (TR-005, TR-006 via create-task.sh, CLAUDECODE=1), task-save 3/4, source-write 3/3, decide 1/1 (TR-001), close 4/8. Self-test removes a rule at each of four moments and the difference is reported. Not run: commit (TR-010, TR-011), review hand-off (TR-019, TR-020), TR-021, close TR-013/015/016/017.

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
- [ ] Problem statement validated
<!-- @auto-tick-on-decide -->
- [ ] Assumptions tested
<!-- @auto-tick-on-decide -->
- [ ] Recommendation written with rationale

### Human
<!-- @auto-tick-on-decide -->
- [ ] [REVIEW] Review exploration findings and approve go/no-go decision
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

**Recommendation:** EXPLORING

**Rationale:** A change inside a Tier 1 gate's code path, even log-only, is the operator's call; filed for decision, not built.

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

<!-- Filled at completion via: fw inception decide T-XXX go|no-go --rationale "..." -->

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->
