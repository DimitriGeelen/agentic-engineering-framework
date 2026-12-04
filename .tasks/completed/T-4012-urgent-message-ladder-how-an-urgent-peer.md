---
id: T-4012
name: "Urgent message ladder: how an urgent peer message is retried, escalated and
  surfaced (the D-600 compression T-3434 left out)"
description: >
  Inception: Urgent message ladder: how an urgent peer message is retried, escalated
  and surfaced (the D-600 compression T-3434 left out)

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
step_entered_at: '2026-11-18T22:21:43Z'
revisit_at: 2026-11-25
waiting_on: operator
created: 2026-10-09T07:30:43Z
last_update: 2026-12-04T08:25:43Z
date_finished: 2026-12-04T08:25:43Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
bvp_scores_proposed:
  - ts: '2026-10-09T07:31:40Z'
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
  - ts: '2026-10-09T07:45:23Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=138,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-03T12:30:25Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 7
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=7 (lines=156,acs=4)
    rubric_sha: e4a00f38e801
---

# T-4012: Urgent message ladder: how an urgent peer message is retried, escalated and surfaced (the D-600 compression T-3434 left out)

## Problem Statement

<!-- What problem are we exploring? For whom? Why now? -->

## Assumptions

<!-- Key assumptions to test. Register with: fw assumption add "Statement" --task T-XXX -->

## Open Questions

- **IW-1: How fast are the urgent rungs, and where does urgent rejoin the normal ladder?**
  confidence: 3
  disposition: answered
  rationale: the operator dictated both ladders verbatim on 2026-10-09 (docs/reports/T-4012-urgent-ladder.md, Dialogue Log). Normal: 2×1 min, 2×5 min, 2×15 min, 2×1 h, 2×4 h, 2×1 d, 2×1 w, 2×1 mo, 2×1 quarter, 2×1 year. Urgent: 1, 2, 3, 4, 5, 10, 15, 30, 45 min, then 1–4 h, 8, 12, 16 and 20 h, 1–7 d, 2–4 weeks, 2–3 months, 2–4 quarters, then the second year. Today's ladder (lib/sidecar/retry.py) stops after 2×1 mo and has no urgent schedule.
- **IW-2: May an urgent message go straight to the recipient's live session (TermLink PTY inject), immediately or only after N minutes unread, and what if someone is typing there?**
  confidence: 3
  disposition: answered
  rationale: built since. Urgent mail is injected immediately into a busy session (R5 hard bypass, lib/sidecar/inject.py choose_target); non-urgent waits for ready. For a vacant main, the T-5459 rule still requires idle, also for urgent.
- **IW-3: Does urgent escalate to our own operator early (e.g. after 15 min unread), and through which channel (ntfy, Watchtower, the session)?**
  confidence: 2
  disposition: answered
  rationale: PROPOSED (the operator decides at GO): yes, after 15 min unread, one ntfy push (fw_notify) and a line in `fw operator pending` and Watchtower /approvals; no repeat pushes for the same message.
- **IW-4: Who may mark a message urgent — only operator-requested, or may an agent decide (alarms, security, blocked work), and what guards against noise?**
  confidence: 2
  disposition: answered
  rationale: PROPOSED: an agent may mark urgent only for an outage or alarm, a security issue, or work the operator is waiting on, and must name which in the message. Noise guard: at most 3 urgent per sender per day (more are sent as normal, with a warning). Every urgent message is listed in the audit.
- **IW-5: On the receiving side, does urgent interrupt the agent's current work (answer within N min) or only sort first?**
  confidence: 2
  disposition: answered
  rationale: PROPOSED: it is injected even when busy (as built), surfaces at the end of the current tool call, and the agent answers it before starting new work. It does not abort a running command.
- **IW-6: Does an urgent message dead-letter sooner, or keep escalating until a human acknowledges it?**
  confidence: 2
  disposition: answered
  rationale: PROPOSED: it never dead-letters silently. When its ladder ends unacknowledged, it goes to the operator's list and stays there until acknowledged or dropped by the operator.
- **IW-7: Do the same rules apply to urgent mail coming IN to AEF (surface to the operator immediately)?**
  confidence: 2
  disposition: answered
  rationale: PROPOSED: yes. Incoming urgent mail is surfaced in the session at once, as built, and pushed to the operator after 15 min if no reply has been sent, the same rule as IW-3.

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

**Recommendation:** GO — build both dictated ladders, plus the proposed answers to IW-3..IW-7 (a GO accepts them; say which to change)

**Rationale:**

The rung timing is the operator's own, dictated verbatim on 2026-10-09 (IW-1). Direct inject for urgent mail is already built (IW-2). What remains is one build: retry ladders exactly as dictated (normal extended to quarters and a year; a new urgent schedule) in lib/sidecar/retry.py. On top of that, the proposed rules for escalation to the operator after 15 min (IW-3), who may mark urgent plus a noise cap (IW-4), how an urgent message is handled when the agent is busy (IW-5), no silent dead-letter (IW-6) and the same rules for incoming mail (IW-7). Each proposal is written under its question; a GO accepts them, and any the operator wants different is changed before the build starts. Revisited 2026-12-03 (revisit date 2026-11-25 had passed).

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

**Rationale**: The rung timing is the operator's own, dictated verbatim on 2026-10-09 (IW-1). Direct inject for urgent mail is already built (IW-2). What remains is one build: retry ladders exactly as dictated (normal extended to quarters and a year; a new urgent schedule) in lib/sidecar/retry.py. On top of that, the proposed rules for escalation to the operator after 15 min (IW-3), who may mark urgent plus a noise cap (IW-4), how an urgent message is handled when the agent is busy (IW-5), no silent dead-letter (IW-6) and the same rules for incoming mail (IW-7). Each proposal is written under its question; a GO accepts them, and any the operator wants different is changed before the build starts. Revisited 2026-12-03 (revisit date 2026-11-25 had passed).

**Date**: 2026-12-04T08:25:42Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-10-09T07:31:39Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-18T22:21:43Z — inception-wait [inception-lifecycle]
- **Change:** waiting_on: agent → operator
- **Revisit:** 2026-11-25

### 2026-12-04T08:25:42Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** The rung timing is the operator's own, dictated verbatim on 2026-10-09 (IW-1). Direct inject for urgent mail is already built (IW-2). What remains is one build: retry ladders exactly as dictated (normal extended to quarters and a year; a new urgent schedule) in lib/sidecar/retry.py. On top of that, the proposed rules for escalation to the operator after 15 min (IW-3), who may mark urgent plus a noise cap (IW-4), how an urgent message is handled when the agent is busy (IW-5), no silent dead-letter (IW-6) and the same rules for incoming mail (IW-7). Each proposal is written under its question; a GO accepts them, and any the operator wants different is changed before the build starts. Revisited 2026-12-03 (revisit date 2026-11-25 had passed).

### 2026-12-04T08:25:43Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-740bf9d6
- **Timestamp:** 2026-12-04T08:25:44Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 5

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-3
     - evidence: `IW-3 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  2. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-4
     - evidence: `IW-4 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  3. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-5
     - evidence: `IW-5 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  4. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-6
     - evidence: `IW-6 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  5. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-7
     - evidence: `IW-7 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-0edf4ae5
- **Timestamp:** 2026-12-04T08:25:44Z
- **Overall:** UNVERIFIED
- **Claims:** 0
- No verifiable claims found in ## Recommendation
