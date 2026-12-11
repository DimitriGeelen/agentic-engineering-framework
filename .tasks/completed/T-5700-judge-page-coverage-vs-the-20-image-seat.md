---
id: T-5700
name: "Judge page coverage vs the 20-image seat cap: must every route of a changed
  blueprint stay a ledger-required page?"
description: >
  Inception: Judge page coverage vs the 20-image seat cap: must every route of a changed
  blueprint stay a ledger-required page?

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-17
created: 2026-12-10T21:06:21Z
last_update: 2026-12-11T00:23:48Z
date_finished: 2026-12-11T00:23:48Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-12-10T21:15:31Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-10T21:16:08Z'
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

# T-5700: Judge page coverage vs the 20-image seat cap: must every route of a changed blueprint stay a ledger-required page?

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

- **IW-1: Must every GET route of a changed blueprint stay a ledger-required page, when that makes a criterion's evidence exceed the 20-image seat cap?**
  confidence: 3
  disposition: answered
  rationale: operator 2026-12-11, verbatim "9 and 10 yes, accept your recommendations" — item 9 was option (a): pages the criterion names stay required; routes derived only from changed blueprints become context (captured, attached if room, not ledger-required).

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

**Recommendation:** GO — option (a)

**Rationale:** operator ruling 2026-12-11 (IW-1). Build: in `_pages_for` (lib/reviewer/judge_cli.py:561) keep pages the criterion names (and, for a render criterion with no named page, the derived routes as today) as ledger-required; when a criterion names pages, routes derived only from changed blueprints become context pages: captured, attached after required evidence while room remains under the seat cap, never required by the ledger and never counted by the T-5694 refusal. The brief says which pages are context. T-4458 (criterion names the search page http://192.168.10.107:3000/search and the dashboard http://192.168.10.107:3000/) should then fit and be judged.

Filing rationale:

T-4458 (2026-12-10): its criterion names the search page and the dashboard, but _pages_for (lib/reviewer/judge_cli.py:561) also requires every GET route of each changed blueprint (discovery.py: the decisions, learnings, gaps, patterns, graduation and search-feedback-analytics pages), 11 pages = 37 stored screenshots. With T-5694 the judge now refuses (47 images > 20), so T-4458 has no route to a verdict. Every-route coverage is deliberate (T-4943). Options: (a) pages the criterion names stay required; routes derived from changed blueprints become context (captured, attached if room, not ledger-required); (b) keep all required but split pages across seats or rounds; (c) keep as is: such tasks need the criterion reworded or the operator. Trade-off: coverage of collateral pages vs a reachable verdict. Operator's call. EXPLORING.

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

**Rationale**: operator ruling 2026-12-11 (IW-1). Build: in `_pages_for` (lib/reviewer/judge_cli.py:561) keep pages the criterion names (and, for a render criterion with no named page, the derived routes as today) as ledger-required; when a criterion names pages, routes derived only from changed blueprints become context pages: captured, attached after required evidence while room remains under the seat cap, never required by the ledger and never counted by the T-5694 refusal. The brief says which pages are context. T-4458 (criterion names the search page http://192.168.10.107:3000/search and the dashboard http://192.168.10.107:3000/) should then fit and be judged.

Filing rationale:

T-4458 (2026-12-10): its criterion names the search page and the dashboard, but _pages_for (lib/reviewer/judge_cli.py:561) also requires every GET route of each changed blueprint (discovery.py: the decisions, learnings, gaps, patterns, graduation and search-feedback-analytics pages), 11 pages = 37 stored screenshots. With T-5694 the judge now refuses (47 images > 20), so T-4458 has no route to a verdict. Every-route coverage is deliberate (T-4943). Options: (a) pages the criterion names stay required; routes derived from changed blueprints become context (captured, attached if room, not ledger-required); (b) keep all required but split pages across seats or rounds; (c) keep as is: such tasks need the criterion reworded or the operator. Trade-off: coverage of collateral pages vs a reachable verdict. Operator's call. EXPLORING.

**Date**: 2026-12-11T00:23:37Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-11T00:23:37Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** operator ruling 2026-12-11 (IW-1). Build: in `_pages_for` (lib/reviewer/judge_cli.py:561) keep pages the criterion names (and, for a render criterion with no named page, the derived routes as today) as ledger-required; when a criterion names pages, routes derived only from changed blueprints become context pages: captured, attached after required evidence while room remains under the seat cap, never required by the ledger and never counted by the T-5694 refusal. The brief says which pages are context. T-4458 (criterion names the search page http://192.168.10.107:3000/search and the dashboard http://192.168.10.107:3000/) should then fit and be judged.

Filing rationale:

T-4458 (2026-12-10): its criterion names the search page and the dashboard, but _pages_for (lib/reviewer/judge_cli.py:561) also requires every GET route of each changed blueprint (discovery.py: the decisions, learnings, gaps, patterns, graduation and search-feedback-analytics pages), 11 pages = 37 stored screenshots. With T-5694 the judge now refuses (47 images > 20), so T-4458 has no route to a verdict. Every-route coverage is deliberate (T-4943). Options: (a) pages the criterion names stay required; routes derived from changed blueprints become context (captured, attached if room, not ledger-required); (b) keep all required but split pages across seats or rounds; (c) keep as is: such tasks need the criterion reworded or the operator. Trade-off: coverage of collateral pages vs a reachable verdict. Operator's call. EXPLORING.

### 2026-12-11T00:23:38Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Reason:** Inception decision in progress

### 2026-12-11T00:23:48Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-8f7586b3
- **Timestamp:** 2026-12-11T00:23:50Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-1
     - evidence: `IW-1 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-3ece9e25
- **Timestamp:** 2026-12-11T00:23:50Z
- **Overall:** CONFIRMED
- **Claims:** 3

| Claim | Type | Status |
|-------|------|--------|
| `T-5694` | task | ✓ pass |
| `T-4458` | task | ✓ pass |
| `T-4943` | task | ✓ pass |
