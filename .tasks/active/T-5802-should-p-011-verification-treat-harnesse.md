---
id: T-5802
name: "Should P-011 verification treat harnesses that touch session-global state (audio
  default, input injection, display, clipboard, system daemons) as a separate safety
  class, with a self-audit (check-isolation) the gate runs first?"
description: >
  Inception: Should P-011 verification treat harnesses that touch session-global state
  (audio default, input injection, display, clipboard, system daemons) as a separate
  safety class, with a self-audit (check-isolation) the gate runs first?

status: started-work
workflow_type: inception
owner: human
horizon: now
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-20
created: 2026-12-13T15:44:29Z
last_update: 2026-12-13T16:21:34Z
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
  - ts: '2026-12-13T15:45:38Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-13T15:46:20Z'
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

# T-5802: Should P-011 verification treat harnesses that touch session-global state (audio default, input injection, display, clipboard, system daemons) as a separate safety class, with a self-audit (check-isolation) the gate runs first?

## Problem Statement

Verification lines run without a person watching: at task close (the P-011 gate runs every line) and again later in the audit's unattended re-runs (CTL-013, verify-queue). A line that drives the operator's live session (switching the default microphone, injecting keystrokes into the real display, replacing the clipboard, driving a production daemon) hijacks the operator while they work, and its results are false because the operator's activity collides with it. It happened in 0506-Voxtype-extention on 2026-08-31 (m6-audio.sh, run twice by the close gate). The proposal (forwarded by 010-termlink, msg a6c3e0f0) asks AEF for an operator-safety class for such lines. For whom: the operator of any consumer project with desktop- or audio-facing tools. Why now: the proposal sat misrouted for 3.5 months; the same project already caused T-5268 (unattended re-runs killing live services).

What exists already (T-5268, lib/unattended_verification.py): the audit's unattended re-runs skip destructive, outward-facing and process-control lines (rm -rf, git push, curl writes, kill/pkill) and any line an author marks `# needs: fixture`. Not covered: (1) the close gate runs every line, marked or not, which is when the incident happened; (2) no pattern recognises session-global state (pactl set-default-*, xdotool/ydotool/uinput, the real DISPLAY, xclip/xsel/wl-copy, pgrep/systemctl --user of the operator's daemons).

## Assumptions

- A1: Session-global commands are rare in verification lines here and in consumers, so a new class costs authors little.
- A2: A text check can see such commands only when the line names them; inside a called script it is blind (the Tier 0 boundary, T-2742), so the author's declaration and the harness's own self-audit carry the weight.
- A3: The operator prefers being asked at close ("run this harness now?") to having it skipped silently or run silently.

## Open Questions

- **IW-1: Should verification lines gain an operator-safety class, declared by the author (e.g. `# needs: operator-idle`), that unattended re-runs skip and the close gate does not run silently?** (proposal question 1)
- **IW-2: What should the close gate do with such a line: ask the operator, defer to a queue the operator runs when idle, or run it only when a session-idle signal says so?**
- **IW-3: Should the unattended skip list and doctor/audit learn session-global patterns (audio default, input injection, display, clipboard, the operator's daemons), and flag a line that names them without the declaration or a self-audit?** (proposal question 2)
- **IW-4: Should the handbook state that harnesses touching session-global state are a different safety class from unit-test runners, with the self-audit (`--check-isolation` first) as the recommended pattern?** (proposal question 3)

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

1. Spike, 30 min, read-only: scan every task's `## Verification` (active and completed) here for session-global patterns, to size A1. Ask 0506-Voxtype-extention (where it happened) for the same count on their side.
2. Read how the close gate runs lines (agents/task-create/update-task.sh) and the T-5268 predicate, to see where a declaration would plug in with the least new machinery.
3. Dialogue with the operator on IW-2 (ask, defer or idle-detect) — the only question that is genuinely a preference.
4. Recommendation with the smallest design that closes the close-gate gap.

## Technical Constraints

<!-- What platform, browser, network, or hardware constraints apply?
     For web apps: HTTPS requirements, browser API restrictions, CORS, device support.
     For hardware APIs (mic, camera, GPS, Bluetooth): access requirements, permissions model.
     For infrastructure: network topology, firewall rules, latency bounds.
     Fill this BEFORE building. Discovering constraints after implementation wastes sessions. -->

## Scope Fence

IN: the declaration, the close gate's and unattended runners' behaviour for declared lines, session-global detection patterns, the handbook rule.
OUT: building it (a build task after GO); isolating any particular harness (the owning project's work, done in 0506 already); inspecting called scripts' contents (the text-gate boundary stays).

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
- A small declaration plus a close-gate rule closes the gap the incident went through, and fits the existing T-5268 predicate.

**NO-GO if:**
- Session-global lines are so rare that the handbook rule alone (IW-4) suffices, or the only workable design needs to inspect called scripts.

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

Proposal from an opencode agent in 0506-Voxtype-extention (2026-08-31), misrouted to 010-termlink (their P-054), forwarded 2026-12-13 (msg a6c3e0f0). A verification command (m6-audio.sh) hijacked the operator's live desktop: switched the default microphone, drove the production daemon, injected keystrokes, replaced the clipboard; the gate ran it twice. Their fix: an isolated harness plus --check-isolation self-audit run as the first verification line. Asks AEF: (1) an operator-safety dimension in verification-line classification; (2) doctor/audit flag blocks invoking such scripts without an audit; (3) a handbook rule that these harnesses are a different safety class from unit-test runners.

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

### 2026-12-13T16:21:34Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
