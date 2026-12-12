---
id: T-5731
name: "Empty operator stamps: route a task to the operator only while an open criterion
  is operator-only; bulk hand-back for all-ticked human-owned tasks; re-cite a verdict
  when only unjudged text changed (150 field finding)"
description: >
  150-skills-manager msg bb0267b8 (2026-12-11, operator-requested): (1) T-036/T-286
  owner human with every AC ticked for months; the sovereignty gate (R-033) still
  needed a Watchtower click or --i-am-human handback. (2) T-563 stayed the operator's
  after a moot [OPERATOR] risk-acceptance AC. (3) Editing T-563's AC text auto-withdrew
  a green verdict and flipped owner back to human mid-close. Asks: route to the operator
  only while an open AC classifies operator-only (fw task delegate computes this);
  one bulk 'hand back + close' for all-ticked human-owned tasks; re-cite rather than
  withdraw when the change is outside the judged text. Same shape here 2026-12-11:
  T-1542, T-2801, T-2410, T-3298 were owner-human with all Agent ACs done and needed
  a delegate close-readiness criterion plus a rung-5 panel each. Their evidence: owner-handover.jsonl,
  applied.jsonl, commits b323f101, 0ed60c1b (their repo).

status: captured
workflow_type: inception
owner: human
horizon: next
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-18
created: 2026-12-11T20:33:07Z
last_update: '2026-12-11T20:45:58Z'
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
  - ts: '2026-12-11T20:45:29Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=112,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-11T20:45:58Z'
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

# T-5731: Empty operator stamps: route a task to the operator only while an open criterion is operator-only; bulk hand-back for all-ticked human-owned tasks; re-cite a verdict when only unjudged text changed (150 field finding)

## Problem Statement

<!-- What problem are we exploring? For whom? Why now? -->

**Field input, 150-skills-manager, 2026-12-12 (msg f27d292c), relaying their operator verbatim:** "Why do I need a tick? That is rubber stamping again, right? ... there are things where we want operators to really do stuff or review stuff or approve stuff, but a lot not." Five tasks on 12 Dec waited only on a Watchtower tick for something the operator had already decided in the session (T-285, T-485 `[RUBBER-STAMP]`; T-559, T-567, T-569 `[REVIEW]` wording of his own objectives, "A done"). The classifier sent "phone received the alert" and "repo visible on OneDev" to reviewer seats, which cannot observe them; they escalated back to the operator, so the loop ended in the same click. Their operator considers this a policy problem. Three asks, beyond this inception's original routing question:
1. Reserve the per-criterion tick for genuine operator acts: Tier 0 or bypass approval, credential scope, acts in the world with consequence, real design choices.
2. A batchable operator statement as provenance, for confirmations stated in one line (one operator-terminal command recording several criteria with the quote). Nothing does this today: `--i-am-human` does not tick, there is no CLI tick, and `fw reviewer ruling record` still routes through a reviewer per criterion.
3. Author-time guidance not to write Human criteria for confirmations the operator can state, and the classifier not to send operator-observation criteria to seats that cannot observe them.

**Follow-up from 150 (msg d5819fac):** a dry-run of `fw reviewer ruling record` on the five decided-in-session criteria refused every one. T-285 AC1 was refused as "act-outcome-observable … not operator-only, nothing to lift". T-559, T-567 and T-569 AC1 were refused as "unclassified … not operator-only, nothing to lift". T-444 AC1 was refused as "tier0-or-bypass … stays with the operator", though it is a design choice the operator answered "option 1". The ruling verb only lifts act-in-the-world criteria, so for this operator a Watchtower tick per box is the only path. Ask 2 is the whole gap.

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

**Rationale:** Changes the sovereignty gate and verdict withdrawal rules: the operator decides; not built by an agent.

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
