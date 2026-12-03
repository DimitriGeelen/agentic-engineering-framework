---
id: T-5479
name: "Operator-only routing fires on a single keyword: should 'Tier 0' or 'sovereign'
  as a mere mention still make a Human criterion operator-only?"
description: >
  Inception: Operator-only routing fires on a single keyword: should 'Tier 0' or 'sovereign'
  as a mere mention still make a Human criterion operator-only?

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-10
created: 2026-12-03T10:54:51Z
last_update: 2026-12-03T11:25:16Z
date_finished: 2026-12-03T11:25:16Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-12-03T11:00:28Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-03T11:00:56Z'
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

# T-5479: Operator-only routing fires on a single keyword: should 'Tier 0' or 'sovereign' as a mere mention still make a Human criterion operator-only?

## Problem Statement

The T-5476 triage found that all 54 open Human checks are classed operator-only (lib/delegation.py `classify`), and that 21 of them land there on one keyword that is only mentioned, not acted on. The breakdown: 6 tier0-or-bypass (e.g. 'Tier 0', '--no-verify', an FW_SKIP_* name mentioned in a description), 11 sovereignty-field (9 of them on the bare word 'sovereignty'), and 4 act-in-the-world. Over-routing is the safe direction, but it keeps the operator queue long and keeps reviewer-judgeable checks from ever reaching the reviewer. Research: docs/reports/T-5479-keyword-over-routing.md.

## Assumptions

- A-1: Most of the 21 are mentions (a page section name, a flag mentioned in a description, "operator-sovereign" in boilerplate), not requests for the operator to perform or approve that act.
- A-2: Any narrowing of the regexes risks under-routing a real Tier 0 or sovereignty act; under-routing is the dangerous direction.

## Open Questions

- **IW-1: What do the 21 keyword-routed criteria actually ask, and how many are true mentions?**
  confidence: 2
  disposition: answered
  rationale: a sample of six was read: five are render or diagram checks where the word is a mention, and one (T-2054) is a real governance judgement. The class split is tabled in docs/reports/T-5479-keyword-over-routing.md. Most are mentions, but not all, so the operator must decide per case.
- **IW-2: Which existing paths can lift a criterion today, for which classes?**
  confidence: 3
  disposition: answered
  rationale: a recorded operator ruling (T-5235, lib/delegation_widening.py LIFTABLE_CLASSES) lifts only act-in-the-world and operator-marked. tier0-or-bypass and sovereignty-field stay operator-only whatever is recorded.
- **IW-3: Which change reduces over-routing without any risk of under-routing a real act?**
  confidence: 2
  disposition: answered
  rationale: option C (an operator-recorded, digest-bound "mention only" mark, per criterion) never changes a criterion without a record, so it cannot under-route. Options A, B and D are weighed in the research artifact. Final choice: the operator, at fw inception decide.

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
- The operator keeps the decision on every case (no agent decides that a risk word is a mention)
- A criterion without an operator record classifies exactly as today (no under-routing)
- The record is digest-bound, append-only and operator-only, like recorded rulings (T-5235)

**NO-GO if:**
- The only workable route narrows the regexes themselves (risk of under-routing a real act)
- Marking a mention costs the operator as much as doing the check by hand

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

**Recommendation:** GO — option C (operator marks a keyword hit as "mention only")

**Rationale:**

A new operator-only verb records, per criterion, that its risk-keyword hit is a mention. The record is digest-bound (editing the criterion voids it), append-only, and agents may only `--dry-run` it. With that record, the criterion classifies on its other words, so the reviewer judges it (usually a render or taste check). The operator still decides every case, but as a classification click on a list, not by doing the check. The reviewer then does the actual check. Rejected: B (narrowing the regexes) can under-route a real act, and T-2054 shows that a mention-shaped hit can still be a real operator judgement. D (the reviewer decides mention or act) would delegate the risk classification itself. A (status quo) stays the fallback for anything the operator does not mark.

**Evidence:**
- T-5476: 54 open Human checks, all operator-only; 21 on a single keyword (6 tier0-or-bypass, 11 sovereignty, 9 of those on the bare word "sovereignty", 4 act-in-the-world)
- Sample of six read: five render or diagram checks where the word is a mention; T-2054 a real governance judgement
- Today only act-in-the-world can be lifted (recorded ruling, T-5235, LIFTABLE_CLASSES); tier0 and sovereignty cannot
- Research: docs/reports/T-5479-keyword-over-routing.md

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

**Rationale**: A new operator-only verb records, per criterion, that its risk-keyword hit is a mention. The record is digest-bound (editing the criterion voids it), append-only, and agents may only `--dry-run` it. With that record, the criterion classifies on its other words, so the reviewer judges it (usually a render or taste check). The operator still decides every case, but as a classification click on a list, not by doing the check. The reviewer then does the actual check. Rejected: B (narrowing the regexes) can under-route a real act, and T-2054 shows that a mention-shaped hit can still be a real operator judgement. D (the reviewer decides mention or act) would delegate the risk classification itself. A (status quo) stays the fallback for anything the operator does not mark.

**Date**: 2026-12-03T11:25:15Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-03T11:19:27Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-03T11:25:15Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** A new operator-only verb records, per criterion, that its risk-keyword hit is a mention. The record is digest-bound (editing the criterion voids it), append-only, and agents may only `--dry-run` it. With that record, the criterion classifies on its other words, so the reviewer judges it (usually a render or taste check). The operator still decides every case, but as a classification click on a list, not by doing the check. The reviewer then does the actual check. Rejected: B (narrowing the regexes) can under-route a real act, and T-2054 shows that a mention-shaped hit can still be a real operator judgement. D (the reviewer decides mention or act) would delegate the risk classification itself. A (status quo) stays the fallback for anything the operator does not mark.

### 2026-12-03T11:25:16Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-36aa7548
- **Timestamp:** 2026-12-03T11:25:18Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-3
     - evidence: `IW-3 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-33220ea8
- **Timestamp:** 2026-12-03T11:25:18Z
- **Overall:** CONFIRMED
- **Claims:** 3

| Claim | Type | Status |
|-------|------|--------|
| `T-2054` | task | ✓ pass |
| `T-5476` | task | ✓ pass |
| `T-5235` | task | ✓ pass |
