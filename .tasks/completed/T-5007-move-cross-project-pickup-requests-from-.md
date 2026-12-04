---
id: T-5007
name: "Move cross-project pickup requests from the sidecar to GitHub issues"
description: >
  Inception: Move cross-project pickup requests from the sidecar to GitHub issues

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
arc_id: github-contributions
components: []
related_tasks: []
step_entered_at: '2026-11-18T22:21:48Z'
revisit_at: 2026-11-25
waiting_on: operator
created: 2026-11-02T07:57:21Z
last_update: 2026-12-04T08:26:52Z
date_finished: 2026-12-04T08:26:52Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
bvp_scores_proposed:
  - ts: '2026-11-02T07:57:49Z'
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
  - ts: '2026-11-02T08:00:25Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=136,acs=4)
    rubric_sha: e4a00f38e801
---

# T-5007: Move cross-project pickup requests from the sidecar to GitHub issues

## Problem Statement

Peer projects send work requests to AEF over the sidecar (`fw pickup`, peer messages). Those requests are invisible to outside contributors and to anyone not on our hosts, and they live in two places (sidecar inbox, then our task). The operator raised (2026-11-02, with T-5006) whether pickup requests should move to GitHub issues, so peers and outside contributors use one public intake. Today: 82 pickups processed, 10 rejected, 4 auto-deferred; `fw issues` already syncs GitHub issues into tasks.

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

- **IW-1: Which cross-project traffic should move to GitHub issues, and which stays on the sidecar?**
  confidence: 3
  disposition: answered
  rationale: operator 2026-11-02 chose option 1: bug reports, enhancement requests and other structural items move; field reports, consults, notices and replies stay on the sidecar. PRs ride on their bug or enhancement issue. Further structural kinds can be added later without changing the route (report Dialogue Log).
- **IW-2: Can every peer project file and read GitHub issues (accounts, tokens, private projects, host detail in reports)?**
  confidence: 2
  disposition: answered
  rationale: operator 2026-11-02: the AEF relay is the path every agent has. AEF files on GitHub with the source project named, after cleaning host detail with one shared fw function, and tells the source project's agent when the issue is ready to check. Per-peer bot accounts (the operator's leaning, option 3) are a separate, later decision; their open points (who owns the accounts, where the tokens live) are not needed for the relay.
- **IW-3: How does a GitHub issue from a peer enter our task registry (existing `fw issues` intake, or a new route)?**
  confidence: 2
  disposition: answered
  rationale: through the existing intake. `fw issues sync` already turns GitHub issues into tasks, with lifecycle comments and closing on the submitter's confirmation (`.context/issues/intake.jsonl`). A relayed issue carries a "source project" line, so the intake can name it and the close loop (tell the source agent) can find it.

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

**Recommendation:** GO — the AEF relay first; per-peer GitHub accounts later as a separate decision

**Rationale:**

The operator's own answers from 2026-11-02 settle the questions (IW-1..IW-3). Structural requests (bugs, enhancements) move to GitHub issues; field reports, consults, notices and replies stay on the sidecar. Every peer can use the AEF relay: AEF files the issue under its own account, names the source project, and strips host detail with one shared fw cleaning function. The issue then enters through the existing `fw issues sync` intake, and AEF tells the source project's agent when it is ready to check. Per-peer bot accounts (the operator's leaning) need account ownership and token placement decided first, so they are a later, separate decision and not part of this GO. Revisited 2026-12-03 (revisit date 2026-11-25 had passed).

Earlier note (2026-11-02, kept for history):

Raised by the operator on 2026-11-02 alongside T-5006. Not yet discussed: which pickup traffic would move, what the sidecar keeps (live consults, notices), and whether peer projects can file GitHub issues. Needs the operator dialogue before GO or NO-GO.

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

**Rationale**: The operator's own answers from 2026-11-02 settle the questions (IW-1..IW-3). Structural requests (bugs, enhancements) move to GitHub issues; field reports, consults, notices and replies stay on the sidecar. Every peer can use the AEF relay: AEF files the issue under its own account, names the source project, and strips host detail with one shared fw cleaning function. The issue then enters through the existing `fw issues sync` intake, and AEF tells the source project's agent when it is ready to check. Per-peer bot accounts (the operator's leaning) need account ownership and token placement decided first, so they are a later, separate decision and not part of this GO. Revisited 2026-12-03 (revisit date 2026-11-25 had passed).

Earlier note (2026-11-02, kept for history):

Raised by the operator on 2026-11-02 alongside T-5006. Not yet discussed: which pickup traffic would move, what the sidecar keeps (live consults, notices), and whether peer projects can file GitHub issues. Needs the operator dialogue before GO or NO-GO.

**Date**: 2026-12-04T08:26:52Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-11-02T07:57:47Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-18T22:21:48Z — inception-wait [inception-lifecycle]
- **Change:** waiting_on: agent → operator
- **Revisit:** 2026-11-25

### 2026-12-04T08:26:52Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** The operator's own answers from 2026-11-02 settle the questions (IW-1..IW-3). Structural requests (bugs, enhancements) move to GitHub issues; field reports, consults, notices and replies stay on the sidecar. Every peer can use the AEF relay: AEF files the issue under its own account, names the source project, and strips host detail with one shared fw cleaning function. The issue then enters through the existing `fw issues sync` intake, and AEF tells the source project's agent when it is ready to check. Per-peer bot accounts (the operator's leaning) need account ownership and token placement decided first, so they are a later, separate decision and not part of this GO. Revisited 2026-12-03 (revisit date 2026-11-25 had passed).

Earlier note (2026-11-02, kept for history):

Raised by the operator on 2026-11-02 alongside T-5006. Not yet discussed: which pickup traffic would move, what the sidecar keeps (live consults, notices), and whether peer projects can file GitHub issues. Needs the operator dialogue before GO or NO-GO.

### 2026-12-04T08:26:52Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-bfc0b298
- **Timestamp:** 2026-12-04T08:26:54Z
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

- **Scan ID:** RC-ea05f8d7
- **Timestamp:** 2026-12-04T08:26:54Z
- **Overall:** CONFIRMED
- **Claims:** 1

| Claim | Type | Status |
|-------|------|--------|
| `T-5006` | task | ✓ pass |
