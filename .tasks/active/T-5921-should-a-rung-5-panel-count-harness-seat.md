---
id: T-5921
name: "Should a rung-5 panel count harness seats that judge the executing seat's signed
  command transcript, so runtime-evidence criteria can close?"
description: >
  Inception: Should a rung-5 panel count harness seats that judge the executing seat's
  signed command transcript, so runtime-evidence criteria can close?

status: captured
workflow_type: inception
owner: human
horizon: later
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2027-01-01
created: 2026-12-25T19:53:57Z
last_update: 2026-12-26T09:05:42Z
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
  - ts: '2026-12-25T19:54:49Z'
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
  - ts: '2026-12-25T20:00:52Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=140,acs=4)
    rubric_sha: e4a00f38e801
---

# T-5921: Should a rung-5 panel count harness seats that judge the executing seat's signed command transcript, so runtime-evidence criteria can close?

## Problem Statement

010-termlink, 2026-12-25 (msg c016a767; their T-1426, operator ruling A there): a criterion whose evidence is command output can never close at rung 5. `verdict_ledger.MIN_EVALUATING_SEATS = 2` evaluating seats of distinct vendors, but only the claude-code seat can execute; codex (`--sandbox read-only`), opencode (all tools off) and antigravity are isolated (T-4437) and can only vote not-evaluated on such criteria. Their measurement: 7 not-evaluated rows, 5 of them "cannot build/run" (T-1426 x3: claude-code green after running all 7 verbs; T-2819 x2). Such criteria fall to the operator every time.

Their proposal (keeps the sandbox): the executing seat writes a transcript of the exact commands it ran and their output into `.context/working/judge-evidence/<task>/`, signed or fingerprinted by the runtime (like the export check, T-3986); the brief cites it; `review_seat_evidence.py` (T-4933) already copies cited judge-evidence files into the harness seats' export; the harness seats judge the transcript plus their own static reading, and that vote counts as evaluating. Explicitly not proposed: giving harness seats exec (a criterion's Steps once posted real messages and changed a shared topic description), or a local runner.

## Assumptions

- A1: the runtime, not the executing seat, can attest that the transcript is what ran (commands and output), so the seat cannot write a convenient transcript.
- A2: a harness seat judging another seat's transcript is a meaningfully independent second judgement (it checks whether the output shows the criterion holds), even though it did not run anything itself.
- A3: the rung-5 rule's intent (two vendors agree) is met if the second vendor judges the same evidence, provided the evidence itself is trustworthy.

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

- **IW-1: Does a vote that judges another seat's transcript count as an independent evaluating vote for the two-vendor rule, or does it reduce the panel to one vendor's evidence?**
  confidence: 0
  disposition: open
  rationale: the core security question; to explore with the operator.
- **IW-2: Can the runtime attest the transcript (exact commands, their output, unaltered) without trusting the executing seat, and what does a forged or partial transcript look like to the harness seats?**
  confidence: 0
  disposition: open
  rationale: depends on how the runtime captures the seat's tool calls (T-3986 export check is the model).
- **IW-3: Which criteria qualify (runtime-evidence only), and how is that class decided without the producer choosing it?**
  confidence: 0
  disposition: open
  rationale: a broad class would let a single executing seat carry criteria that the rule meant two vendors to see.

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

**Rationale:**

010-termlink proposal 2026-12-25 (msg c016a767, their T-1426, operator ruling A there): only the claude-code seat can execute; codex, opencode and antigravity are sandboxed (T-4437) and vote not-evaluated on command-output criteria, so such criteria never reach MIN_EVALUATING_SEATS=2 distinct vendors. Proposal keeps the sandbox: the executing seat writes a runtime-signed transcript into judge-evidence, the brief cites it, harness seats judge it. Open question: independence of votes that rest on one seat's evidence.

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

### 2026-12-25T19:54:45Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-26T09:05:42Z — status-update [task-update-agent]
- **Change:** horizon: now → later
- **Change:** status: started-work → captured (auto-sync)
