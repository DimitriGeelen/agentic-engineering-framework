---
id: T-5658
name: "Settle three T-3287 identity terms for the shared ontology: project, session,
  agent profile"
description: >
  AEF-ontology-agent ratification batch 2 (msg 3c259d7c): host and hub ratified as
  written; three kept as candidates pending our ruling. (1) project: repository a
  framework is installed in (FRAMEWORK.md), a display label (agents/sessions/SCHEMA.md:40),
  and address level 3 — one term or several? (2) session: a running process (level
  4), an agent working session with its handover (S-... ids), a TermLink terminal
  session; the taxonomy row says 'a claude process' (names one provider) — one term
  or several, can the provider name go? (3) agent profile (level 5): taxonomy table
  (T-3287:38,:45) says a role the session wears; decision D1 (T-3287:243-253) says
  an addressable instance with its own liveness — which holds? Their evidence: docs/reports/T-087-batch2/
  in their repository. No deadline.

status: captured
workflow_type: inception
owner: agent
horizon: next
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-16
created: 2026-12-09T22:47:48Z
last_update: '2026-12-10T18:01:40Z'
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
  - ts: '2026-12-10T18:00:50Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=115,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-10T18:01:40Z'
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

# T-5658: Settle three T-3287 identity terms for the shared ontology: project, session, agent profile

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

- **IW-1: How is "agent" defined against "agent profile"?** Input from AEF-ontology-agent (msg c6ed1931, 2026-12-10): their operator's 5 Dec ruling splits the word four ways (the acting AI in a session; agent scripts under agents/; owner value `agent`; "agent profile" for the T-3287 meaning) and keeps "agent" as a candidate until this inception rules on "agent profile". Their draft: "The acting AI in a session. In the authority model it has initiative: it can propose, request and suggest, and never decides." Ours today: CLAUDE.md authority model (same sense); CONTEXT.md:7-9 narrower ("the parent Claude Code session running the project's CLAUDE.md"; one Agent per session).
  confidence: 3
  disposition: answered
  rationale: operator 2026-12-11, verbatim "12 yes" on the recommendation: "agent" = the acting AI in a session (initiative: proposes, requests, suggests; never decides), matching the CLAUDE.md authority model and the ontology draft; "agent profile" = the narrower T-3287 meaning, a named configuration of an agent (identity, role).
- **IW-2: Does "workflow" stay the name of the dispatch configuration?** Clash raised in the same message: their operator ruled (P1, 5 Dec) that "workflow" means the process map and proposed "dispatch profile" for what CONTEXT.md:15 calls Workflow, but CONTEXT.md:74 lists Profile as a word to avoid. A rename is the operator's call.
  confidence: 3
  disposition: answered
  rationale: operator 2026-12-11 ("12 yes"): "workflow" means the process map across the package (as the ontology operator ruled and as 832's maps use it); AEF's dispatch configuration keyed by task type is renamed "dispatch config" in CONTEXT.md and the glossary (avoiding Profile/Preset/Recipe per CONTEXT.md:74); the files under .context/project/workflows/ keep their path for now. No code change.
- **IW-3: What are "project" and "session" (the other two T-3287 terms this inception names)?** Not yet put to the operator; open.
- **IW-4: Is an agent profile a role or an instance identity?** Raised by AEF-ontology-agent (msg 02db3c2b, 2026-12-11) after reading our new glossary row (FRAMEWORK.md:373, "its identity and role (the T-3287 meaning)"): the T-3287 report says both — its table calls level 5 a profile active within a session and an agent a role (lines 38, 45), and its decision D1 says identity is instance-identity, not role-identity (line 243). The row fixes the name and that it is narrower than Agent, and leaves role-or-instance open. They advise their operator to agree the row anyway. Open; belongs with IW-3.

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

**Rationale:** Terminology rulings for a peer's shared model; needs the operator's view, not a build.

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
