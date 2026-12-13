---
id: T-5795
name: "Step c of T-5780: should the component map get 'serves' links from components
  to features and process steps, and how are the feature groups found and named?"
description: >
  Inception: Step c of T-5780: should the component map get 'serves' links from components
  to features and process steps, and how are the feature groups found and named?

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-20
created: 2026-12-13T14:49:44Z
last_update: 2026-12-13T16:32:17Z
date_finished: 2026-12-13T16:32:17Z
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
  confidence: 2
  disposition: deferred
  rationale: CLI-command groups ruled out by data (replay recall 0.026, docs/reports/T-5795-serves-links.md); arcs ruled out by both consultation seats (work history, not product); process steps cannot be tested until steps are mapped to files. Not needed for the two builds recommended; revisit only if declared links are reconsidered after them.
- **IW-2: Who confirms and names each proposed group, and what does that cost per group?**
  confidence: 2
  disposition: deferred
  rationale: no declared groups are recommended now. If they come back: reviewer agent against a drift report, operator names the top-level list once (both seats; the operator's no-rubber-stamping direction).
- **IW-3: Which link kind, in which direction, and is it followed by impact (vocabulary.py IMPACT_KINDS)? Needs the ontology agent's ratification, as `dispatches` did.**
  confidence: 2
  disposition: deferred
  rationale: no new link kind is needed for the two builds (enrich uses existing kinds; history prediction is computed, not stored as links). Revisit with IW-1.
- **IW-4: How are bulk-edit tasks kept out of the co-change evidence, so a sweep across 40 files does not make them one "feature"?**
  confidence: 3
  disposition: answered
  rationale: tasks over 20 carded files skipped, each pair weighted 1/(n-1), support of at least 3 distinct tasks, ranked by confidence (docs/reports/T-5795-replay.py); the hand check found 7 of 30 misses are sweeps (T-5373, T-5067) that history must down-weight and no feature model should predict.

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
- A bounded change measurably improves prediction (recall up at equal or better top-5 precision) on the replay, with no recurring curation cost.

**NO-GO if:**
- Every candidate needs declared, hand-maintained groupings to beat the map, or none beats it on the replay.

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

GO on the two cheaper steps the evidence points to, not on declared "serves" links, which stay deferred. (1) Keep the component map enriched automatically: 6 of the 7 sampled misses that have a real code link are added by a plain enrich run today; the cards are stale because nothing re-runs enrich after code changes. (2) A ranked, cleaned change-history recommender beside the map's impact: in the offline replay it beats the map on recall (0.25 vs 0.16) and top-5 precision (0.21 vs 0.11) while predicting fewer files, and needs no upkeep. Declared "serves" links are not justified yet: grouping by `fw` command fails outright (recall 0.026), process-step groups need a step-to-file mapping first, and history plus package directories already catch part of the shared-feature misses. Each build is measured before and after with the ontology agent's fixed-map method, as for steps a and b; declared links are reconsidered only for what still misses after both. Operator 2026-12-13: "proceed as suggestion" (to: turn the findings into these two build tasks, declared links parked).

**Evidence:**

- Offline replay (docs/reports/T-5795-replay.py, commit 9589b80a5): 223 test tasks, 792 starts; map impact 0.157 / 0.112 / 26.9 files; history k≥3 0.250 / 0.212 / 15.0; history top 10 0.198 / 0.212 / 5.0; fw-command groups 0.026 / 0.076.
- Hand check, 30 seeded missed pairs: 13 same feature, 7 real code link (6 added by a plain enrich today), 7 sweeps, 3 register bookkeeping.
- External consultation (research, product-management practice, codex and Claude seats, isolated): history first, declared links only where history leaves gaps; stop if precision stays near 0.05.
- Ontology agent's estimate (msg 983f7280): co-change stand-in lifts recall 0.33 → 0.54 at K≥3 on their measure.
- All in docs/reports/T-5795-serves-links.md.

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

**Rationale**: GO on the two cheaper steps the evidence points to, not on declared "serves" links, which stay deferred. (1) Keep the component map enriched automatically: 6 of the 7 sampled misses that have a real code link are added by a plain enrich run today; the cards are stale because nothing re-runs enrich after code changes. (2) A ranked, cleaned change-history recommender beside the map's impact: in the offline replay it beats the map on recall (0.25 vs 0.16) and top-5 precision (0.21 vs 0.11) while predicting fewer files, and needs no upkeep. Declared "serves" links are not justified yet: grouping by `fw` command fails outright (recall 0.026), process-step groups need a step-to-file mapping first, and history plus package directories already catch part of the shared-feature misses. Each build is measured before and after with the ontology agent's fixed-map method, as for steps a and b; declared links are reconsidered only for what still misses after both. Operator 2026-12-13: "proceed as suggestion" (to: turn the findings into these two build tasks, declared links parked).

**Date**: 2026-12-13T16:32:16Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-13T14:50:29Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-13T16:32:16Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** GO on the two cheaper steps the evidence points to, not on declared "serves" links, which stay deferred. (1) Keep the component map enriched automatically: 6 of the 7 sampled misses that have a real code link are added by a plain enrich run today; the cards are stale because nothing re-runs enrich after code changes. (2) A ranked, cleaned change-history recommender beside the map's impact: in the offline replay it beats the map on recall (0.25 vs 0.16) and top-5 precision (0.21 vs 0.11) while predicting fewer files, and needs no upkeep. Declared "serves" links are not justified yet: grouping by `fw` command fails outright (recall 0.026), process-step groups need a step-to-file mapping first, and history plus package directories already catch part of the shared-feature misses. Each build is measured before and after with the ontology agent's fixed-map method, as for steps a and b; declared links are reconsidered only for what still misses after both. Operator 2026-12-13: "proceed as suggestion" (to: turn the findings into these two build tasks, declared links parked).

### 2026-12-13T16:32:17Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-cbaca3dd
- **Timestamp:** 2026-12-13T16:32:19Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-30a31d0a
- **Timestamp:** 2026-12-13T16:32:19Z
- **Overall:** UNVERIFIED
- **Claims:** 0
- No verifiable claims found in ## Recommendation
