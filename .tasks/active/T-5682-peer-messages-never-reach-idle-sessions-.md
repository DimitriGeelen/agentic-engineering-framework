---
id: T-5682
name: "Peer messages never reach idle sessions: send reports success, 8 of 10 projects
  on .107 never saw an operator broadcast"
description: >
  2026-12-10, operator asked to broadcast a .107 reboot notice; 10 sends accepted
  (client_msg_id), receivers alive for 8, but only 2 sessions saw it (832, ontology
  agent): mail surfaces only on the recipient session's next turn, and an idle session
  takes none (1023 idle since 2026-11-22, 0506 since Friday, 055 since yesterday 21:35,
  050 since 06:53, 1409 and termlink since ~11:00). The sender cannot tell 'in inbox,
  not seen'. No safe wake: termlink inject types into the prompt and would be appended
  to an operator's unsent draft (055 has one). Questions: delivery states the sender
  can see (accepted / in inbox / seen by session / replied); a safe wake for idle
  sessions (not typing into a draft); an operator-broadcast path that reports per-recipient
  reach; projects without a receiver (117, CashWeb). Fix lives in AEF lib/sidecar
  and TermLink (inject / idle-aware delivery).

status: started-work
workflow_type: inception
owner: agent
horizon: now
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-17
created: 2026-12-10T10:29:09Z
last_update: '2026-12-10T11:15:25Z'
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
  - ts: '2026-12-10T10:29:49Z'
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
  - ts: '2026-12-10T11:15:25Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
---

# T-5682: Peer messages never reach idle sessions: send reports success, 8 of 10 projects on .107 never saw an operator broadcast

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

- **IW-1: What delivery states must a sender see per recipient (accepted / in inbox / seen by the session / replied), and where does each come from?**
- **IW-2: How can an idle session be woken safely, without typing into an operator's unsent draft (TermLink's side)?**
- **IW-3: What does an operator broadcast report back (per-recipient reach), and who owns it: AEF over TermLink primitives, or TermLink?**
- **IW-4: What about projects with no receiver (117, the CashWeb service agent)?**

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

## Evidence from TermLink (010-termlink, msg 93a6accf, 2026-12-10; their view, nothing promised)

- Confirmed: our notice reached their session ~10 min after the host came back, at the first operator prompt.
- (a) Unsent text: the arc-011 sidecar meters PTY input and holds its doorbell while typing happened in the last 30 s,
  but cannot see an OLDER draft in the prompt box; a ring would be appended to it. A wake that starts a turn without
  touching the input needs a harness event, not a terminal one. The doorbell only runs for sessions bound to an
  arc-011 sidecar (on .107: TermLink's pair and our aef-meter).
- (b) Per-message state exists for mail sent through an arc-011 sidecar: `termlink sidecar status --msg-id <id>` shows
  SENT, RECEIVED, STORED, HANDED_OVER, REPLIED; HANDED_OVER is written only when the frame is found in the session
  transcript (= seen by the session). Our `fw sidecar send` stops at accepted/RECEIVED.
- (c) Proposal (not yet ruled by their operator): TermLink owns a per-recipient query over those stage records; AEF
  builds the broadcast reach report over it. Related on their side: T-3928, T-3930.

## Recommendation

**Recommendation:** EXPLORING

**Rationale:** Operator: 'it sounds like we've got a structural issue here'; measured on this broadcast, needs design with the operator and TermLink.

## Decisions

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

### 2026-12-11 — Operator ruling: wake idle sessions with TermLink's doorbell
Operator, verbatim: "11 and 12 yes, accept your recommendations" (item 11).
- **Chose:** ask TermLink to switch on in the field the doorbell it has already built (arc-011 plan units P-7, P-9; 010 msg a112ec6a: "built but not switched on in the field"), as the safe wake for idle sessions (IW-2), and pair it with T-5695 (TermLink P-45: main.mail_waiting in Watchtower plus one out-of-band notice to the operator after 30 minutes), which makes unseen mail visible to a person when no session wakes.
- **Why:** the wake must not type into an operator's unsent draft (the reason the reboot notice was not force-delivered); the doorbell is TermLink's designed answer and exists; P-45 covers the case where nobody is running.
- **Rejected:** a `termlink inject` wake from AEF (merges with drafts); an AEF-built wake path (a second delivery path, which TermLink asked us not to build).
- **Still open in this inception:** IW-1 (sender-visible states), IW-3 (broadcast reach report), IW-4 (projects with no receiver).

## Decision

<!-- Filled at completion via: fw inception decide T-XXX go|no-go --rationale "..." -->

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-10T10:29:47Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
