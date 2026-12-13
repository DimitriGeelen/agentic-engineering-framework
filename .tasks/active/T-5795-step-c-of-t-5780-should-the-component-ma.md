---
id: T-5795
name: "Step c of T-5780: should the component map get 'serves' links from components
  to features and process steps, and how are the feature groups found and named?"
description: >
  Inception: Step c of T-5780: should the component map get 'serves' links from components
  to features and process steps, and how are the feature groups found and named?

status: started-work
workflow_type: inception
owner: human
horizon: now
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-20
created: 2026-12-13T14:49:44Z
last_update: '2026-12-13T15:00:39Z'
date_finished:
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
bvp_scores_proposed:
  - ts: '2026-12-13T14:50:33Z'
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
  - ts: '2026-12-13T15:00:39Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=134,acs=4)
    rubric_sha: e4a00f38e801
---

# T-5795: Step c of T-5780: should the component map get 'serves' links from components to features and process steps, and how are the feature groups found and named?

## Problem Statement

The component map predicts poorly what a task will change (T-5758, O-1: recall 0.33, precision 0.05 on 143 tasks). Steps a and b of T-5780 repair links between files. The ontology agent found that 84% of the files the map misses are scripts that serve one feature with no link between them (audit.sh with handover.sh, init.sh with upgrade.sh). Their estimate (msg 983f7280), with co-change as a stand-in for "serves the same feature": recall 0.33 → 0.54 at precision 0.05 → 0.06. The question is whether the map should say which feature or process step each component serves, and if so how those groups are found, named and kept true. For whom: anyone using `fw fabric impact`, the reviewer's impact rung, and the shared ontology (step c needs a link kind both sides agree on).

## Assumptions

- A1: Most missed co-changes are explained by a shared feature, not by chance or by bulk edits (renames, sweeps).
- A2: Change history can propose feature groups good enough for a person to confirm and name quickly.
- A3: Declared groups stay accurate without a recurring cost that outweighs the recall gain.

## Open Questions

- **IW-1: What is a "feature" or "process step" here: an existing concept (corpus map steps, arcs, CLI commands, T-5763 consumer node types) or a new one?**
- **IW-2: Who confirms and names each proposed group, and what does that cost per group?**
- **IW-3: Which link kind, in which direction, and is it followed by impact (vocabulary.py IMPACT_KINDS)? Needs the ontology agent's ratification, as `dispatches` did.**
- **IW-4: How are bulk-edit tasks kept out of the co-change evidence, so a sweep across 40 files does not make them one "feature"?**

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

1. Dialogue with the operator on IW-1 and IW-2 (what a feature is; who names groups). Recorded in docs/reports/T-5795-serves-links.md.
2. Spike, 1 h, read-only: from tasks before T-5000, list the top co-change groups at K≥3 with bulk-edit tasks (more than N files) excluded; check by hand whether the top 10 read as one feature each (A1, A2).
3. Ask the ontology agent for the link kind and impact rule (IW-3), once IW-1 is settled.
4. Write the recommendation with the cost per group (A3).

## Technical Constraints

<!-- What platform, browser, network, or hardware constraints apply?
     For web apps: HTTPS requirements, browser API restrictions, CORS, device support.
     For hardware APIs (mic, camera, GPS, Bluetooth): access requirements, permissions model.
     For infrastructure: network topology, firewall rules, latency bounds.
     Fill this BEFORE building. Discovering constraints after implementation wastes sessions. -->

## Scope Fence

IN: the definition of a feature/process step for the map, how groups are proposed and confirmed, the link kind and its impact rule, the cost estimate.
OUT: building the links (a separate build task after GO); changing which existing kinds impact follows (imports, tests, etc.: separate step); the T-5763 per-project vocabulary build itself.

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

**Rationale:**

Ontology agent's estimate (msg 983f7280): co-change siblings as a stand-in for serves links lift recall 0.329 -> 0.537 at K>=3 with precision 0.051 -> 0.058. Needs operator dialogue on the link kind, the vocabulary of features/process steps (T-5763), and who confirms each group.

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

<!-- Filled at completion via: fw inception decide T-XXX go|no-go --rationale "..." -->

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-13T14:50:29Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
