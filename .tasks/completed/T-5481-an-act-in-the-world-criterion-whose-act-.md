---
id: T-5481
name: "An act-in-the-world criterion whose act has already happened and is visible
  to a read-only check still goes to the operator as a confirm-click"
description: >
  Inception: An act-in-the-world criterion whose act has already happened and is visible
  to a read-only check still goes to the operator as a confirm-click

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-10
created: 2026-12-03T11:57:43Z
last_update: 2026-12-03T12:04:26Z
date_finished: 2026-12-03T12:04:26Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
bvp_scores_proposed:
  - ts: '2026-12-03T11:57:51Z'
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
  - ts: '2026-12-03T12:00:37Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=142,acs=4)
    rubric_sha: e4a00f38e801
---

# T-5481: An act-in-the-world criterion whose act has already happened and is visible to a read-only check still goes to the operator as a confirm-click

## Problem Statement

The act-in-the-world class (lib/delegation.py, T-3457/T-4901) keeps a criterion with the operator when it names an act the agent cannot perform and a static scan cannot see. When the act has ALREADY happened and its outcome is visible to a read-only check, the operator is still asked to tick: a rubber stamp, which the operator ruled out on 2026-12-03 ("We don't do rubber stamping anymore"). Case: T-4706 (install the Watchtower keep-alive cron job). The job is in /etc/cron.d and runs every 5 min, and `fw doctor` says the cron registry is in sync. Research: docs/reports/T-5481-outcome-evidence.md.

## Assumptions

- A-1: For some act-in-the-world criteria, the outcome is visible to a read-only, non-secret command on this host (a file or cron entry exists, a page answers, a tag is on a remote).
- A-2: For others (a login, a credential, a payment, an external account), the outcome cannot be observed without reading a secret or acting externally; those must stay with the operator.

## Open Questions

- **IW-1: Which act-in-the-world criteria have an outcome a read-only, non-secret check can observe?**
  confidence: 2
  disposition: answered
  rationale: installs, files and cron entries on this host, pages that answer, and tags or releases on a remote (read-only API) are observable. Logins, credentials, 2FA, payments and accounts at other services are not, or only by reading a secret (lib/delegation.py:242-277 families).
- **IW-2: Can the reviewer judge an outcome without ever being able to perform the act?**
  confidence: 2
  disposition: answered
  rationale: the reviewer worker runs read-only (T-5442 brief, review-worker settings), and its vote cites command evidence (`Location: command:`, T-5447). It observes and does not act.
- **IW-3: Does this loosen the safety class, and how far?**
  confidence: 2
  disposition: answered
  rationale: only the outcome check moves to the reviewer; the act itself stays the operator's. The secret-bound families stay operator-only. Tier0-or-bypass and sovereignty are untouched (keyword mentions there go through the T-5480 mark).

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
- The reviewer judges only an observed outcome (read-only command evidence) and never performs the act
- Secret- and external-account-bound acts (login, credentials, 2FA, payment, external accounts) stay operator-only
- Tier0-or-bypass and sovereignty are untouched

**NO-GO if:**
- Observing the outcome would require reading a secret or acting on an external system
- It would let an absent outcome close green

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

**Recommendation:** GO — option B (outcome evidence, judged by the reviewer)

**Rationale:**

act-in-the-world is split in two. Secret- or external-account-bound acts (log in, keys, tokens, passwords, 2FA, payment, and accounts, users, peers or certificates at another service) stay operator-only, as today. Every other act-in-the-world criterion becomes reviewer-judged: a green vote needs read-only command evidence that the outcome exists, and an absent outcome gives amber with what is missing. Neither the agent nor the reviewer performs the act. This removes the confirm-click the operator ruled out ("We don't do rubber stamping anymore", 2026-12-03) and keeps the T-3456 danger (a false green on a login) out. Rejected: A (status quo) is the rubber stamp; C (a recorded ruling per criterion) is the same click in another form; D (the agent closes it itself) breaks producer independence.

**Evidence:**
- T-4706: the cron job is in /etc/cron.d and runs every 5 min; `fw doctor` reports "Cron registry in sync". It is still classed act-in-the-world, so operator-only.
- The class origin (T-3456, lib/delegation.py:223-256) is a login a scanner cannot observe; that family stays excluded.
- The reviewer already runs read-only (T-5442) and can cite command evidence (`Location: command:`, T-5447).
- Research: docs/reports/T-5481-outcome-evidence.md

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

**Rationale**: act-in-the-world is split in two. Secret- or external-account-bound acts (log in, keys, tokens, passwords, 2FA, payment, and accounts, users, peers or certificates at another service) stay operator-only, as today. Every other act-in-the-world criterion becomes reviewer-judged: a green vote needs read-only command evidence that the outcome exists, and an absent outcome gives amber with what is missing. Neither the agent nor the reviewer performs the act. This removes the confirm-click the operator ruled out ("We don't do rubber stamping anymore", 2026-12-03) and keeps the T-3456 danger (a false green on a login) out. Rejected: A (status quo) is the rubber stamp; C (a recorded ruling per criterion) is the same click in another form; D (the agent closes it itself) breaks producer independence.

**Date**: 2026-12-03T12:04:25Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-03T11:57:49Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-03T12:04:25Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** act-in-the-world is split in two. Secret- or external-account-bound acts (log in, keys, tokens, passwords, 2FA, payment, and accounts, users, peers or certificates at another service) stay operator-only, as today. Every other act-in-the-world criterion becomes reviewer-judged: a green vote needs read-only command evidence that the outcome exists, and an absent outcome gives amber with what is missing. Neither the agent nor the reviewer performs the act. This removes the confirm-click the operator ruled out ("We don't do rubber stamping anymore", 2026-12-03) and keeps the T-3456 danger (a false green on a login) out. Rejected: A (status quo) is the rubber stamp; C (a recorded ruling per criterion) is the same click in another form; D (the agent closes it itself) breaks producer independence.

### 2026-12-03T12:04:26Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-c9d5e021
- **Timestamp:** 2026-12-03T12:04:28Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-8414d2d0
- **Timestamp:** 2026-12-03T12:04:28Z
- **Overall:** CONFIRMED
- **Claims:** 4

| Claim | Type | Status |
|-------|------|--------|
| `T-3456` | task | ✓ pass |
| `T-4706` | task | ✓ pass |
| `T-5442` | task | ✓ pass |
| `T-5447` | task | ✓ pass |
