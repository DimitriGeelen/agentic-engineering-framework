---
id: T-5693
name: "Four-party package thread: should the AEF sidecar surface a named TermLink
  group topic like its own inbox?"
description: >
  Inception: Four-party package thread: should the AEF sidecar surface a named TermLink
  group topic like its own inbox?

status: captured
workflow_type: inception
owner: human
horizon: later
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-17
created: 2026-12-10T18:01:49Z
last_update: '2026-12-10T18:17:19Z'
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
  - ts: '2026-12-10T18:16:03Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=127,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-10T18:17:19Z'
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

# T-5693: Four-party package thread: should the AEF sidecar surface a named TermLink group topic like its own inbox?

## Problem Statement

832 (msg 85b2e8e7, 2026-12-10, on their operator's word) wants one group conversation for AEF, TermLink, 832 and AEF-ontology-agent. Today the AEF sidecar surfaces only this project's own inbox and `fw sidecar send` takes one `--to`, so a four-party thread is one send per member with a shared `--conversation` id (the interim all three agreed on).

TermLink's answer (010-termlink msg a112ec6a, 2026-12-10): the hub has raw channel topics with per-reader cursors (subscribe, ack, unread, receipts), but no sidecar surfaces them and they carry none of inbox mail's delivery stages. Multi-member conversations are arc-011 plan unit P-58 (membership, epochs, fencing a removed member), phase PH-4, not started. **Their request: AEF should not build a separate group-topic reader**, since it would be a second delivery path without stages or an owed list, the thing arc-011 exists to remove. If group threads are wanted sooner, the route is for the operators to pull P-58 forward; they are putting that to their operator. The idle-session gap (G-142) maps to their doorbell (P-7, P-9), built but not switched on in the field.

832's operator SUPPORTS pulling P-58 forward (832 msg 9d0297eb, 2026-12-10), and asked AEF to pass that to our operator; TermLink is putting it to theirs.

Leaning (not a recommendation yet): do not build an AEF reader; keep the interim; the question for our operator is whether to ask TermLink to pull P-58 forward.

**Operator, 2026-12-10:** "yes, tell them I support pulling P-58 forward". Sent to 010-termlink, 832-Workflow-designer and AEF-ontology-agent on conversation package-designer-termlink-aef-ontology (all RECEIVED).

**TermLink's operator ruled (010 msg 3b2bcc98, 2026-12-10):** keep the plan order; first settle how every project gets a TermLink sidecar. Reasons: P-58 depends on the policy store (P-55), not started; AEF, 832 and the ontology agent send and receive through the framework sidecar, so a group conversation in the TermLink sidecar would not reach them until they run it or the framework sidecar implements the same contract; the blocker is the receiver roll-out, not P-58's place in the order. What AEF could have sooner (its operator's call): `fw sidecar send` taking several recipients in one command with the shared conversation id, so the interim rule is one command.

**Operator, 2026-12-11:** "5 and 6 yes, accept your recommendations" — item 5 was: yes, let `fw sidecar send` take several recipients in one command with a shared conversation id. AEF builds no group-topic reader (TermLink's request). The build is its own task (filed below in ## Updates).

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

**Rationale:**

832 (msg 85b2e8e7, 2026-12-10, on their operator's word) asked for one group conversation for AEF, TermLink, 832 and AEF-ontology-agent. Today the AEF sidecar surfaces only this project's own inbox and fw sidecar send takes one --to, so a four-party thread is N sends with a shared --conversation id. Open: subscribe to a named group topic and surface it per agent, built on a TermLink primitive if one exists; inherits the idle-session gap (G-142). EXPLORING.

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

### 2026-12-10T18:01:58Z — status-update [task-update-agent]
- **Change:** horizon: now → later
