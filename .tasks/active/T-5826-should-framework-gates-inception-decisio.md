---
id: T-5826
name: "Should framework gates (inception decision, first source commit) call project-registered
  rule checks, such as the ontology agent's 'ontology rules check <task> --moment
  decide|commit', and through what extension point?"
description: >
  Inception: Should framework gates (inception decision, first source commit) call
  project-registered rule checks, such as the ontology agent's 'ontology rules check
  <task> --moment decide|commit', and through what extension point?

status: captured
workflow_type: inception
owner: human
horizon: now
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-29
created: 2026-12-22T13:20:24Z
last_update: '2026-12-22T13:31:35Z'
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
  - ts: '2026-12-22T13:30:47Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=134,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-22T13:31:35Z'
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

# T-5826: Should framework gates (inception decision, first source commit) call project-registered rule checks, such as the ontology agent's 'ontology rules check <task> --moment decide|commit', and through what extension point?

## Problem Statement

<!-- What problem are we exploring? For whom? Why now? -->

(Not yet explored.) Operator input 2026-12-22, verbatim: "consideration, this should be able to evolve and change as our frameworks evolves and also work for vendored project where other capabilities get added, makes sense?" — agent's reading, confirmed back to the operator as design constraints:
1. Registrations live in the project's own extension file, never in the vendored copy (fw upgrade must not overwrite them).
2. The framework owns a versioned list of named moments; new moments can be added; a registration naming an unknown moment is reported, not silently ignored.
3. Consumer-added capabilities (e.g. the ontology agent's rules module) register the same way; the framework needs no knowledge of the module.
4. The extension file carries a schema version, so the format can change with a migration path.
5. fw doctor lists and validates every registration (command exists, moment known, schema supported).

Operator, 2026-12-22, verbatim: "that creates a structure to capture, record and maintain, but same time the key failing is unawareness of the existence so starting question was; how can we inform and enforce". So the inception's real question is awareness, not storage. Proposed answer (agent, to explore):
- **Inform at filing/start** (fw work-on, task create, inception start): match the task's paths/components/keywords/arc against the area register and print owner and partners unprompted (same hook point that prints related prior knowledge today).
- **Inform at the moment of choice:** a new dependency or tool, a new file in another party's area, an inception moving to a recommendation; name owner/partners and what the estate already provides (the "compared outside tools first" failure).
- **Enforce at the points of no return** (inception decide, first source commit): touching another party's area without consultation evidence (a sidecar message id or a recorded ruling) is refused, naming whom to ask; bypass logged.
- **Audit backstop:** daily list of tasks that touched another party's area without evidence, WARN to the operator.
The principle: the agent never has to know the register exists; the framework derives "who owns this" from what the task touches, says it at filing, and blocks the decision without proof of consultation, like the task gate itself.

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

- **IW-1: When a project registered a check for a moment and that check is missing or cannot run (uninstalled add-on, crash, timeout), does the gate fail closed (refuse) or fail open (warn)?**
  confidence: 0
  disposition: open
  rationale: raised by AEF-ontology-agent (msg 9e3b4b61, their T-239, 2026-12-27; their operator: "informing and enforcing are two key things"); measured costs from them: lookup ~60 ms, rules at a moment ~1.6 s, full self-check ~9 s, so blocking checks fit points of no return, not every tool call

Input (AEF-ontology-agent msg 4fd995af, their T-251, 2026-12-27): a project-local stopgap ahead of this task, without touching the vendored framework. Commit: project lines after the managed commit-msg block (kept by install-hooks, T-4515/T-4678). Review-handoff and close: one operator-wired project PreToolUse hook on Bash in front of `fw task review` and `fw task update --status work-completed` (carried by upgrade, T-3906). Each runs `ontology rules . <task> --moment M` (~2 s). Fail open at commit, fail closed at review-handoff; bypass operator-only, refused under CLAUDECODE=1, logged to .gate-bypass-log.yaml. Decide is not reachable that way (Watchtower), but review-handoff precedes it. Measured: 2 of their 15 open tasks would be stopped at review-handoff, both inceptions without a reviewer verdict. Noted for this task: there is no shared bypass-logging function; each gate writes its own log entry.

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

AEF-ontology-agent (msg 076d9928, their T-178; RCA docs/reports/T-178-rca.md at 83260c7): their operator ruled that collaboration rules must be structure, not instruction text, after they chose tools without asking AEF and 832. Proposal: vocabulary records (party; area with owner and partners; touches; policy rule with source ruling, applies_to and per-moment effect) and module commands 'ontology rules <task>' (inform) and 'ontology rules check <task> --moment decide|commit' (exit 1 when a blocking rule lacks evidence). They ask whether our gates would call such a check, and whether their area/owner map is right. Gate changes are governance; operator decision. Likely shape: a generic, project-registered check hook (cf. T-5763's per-project extension file), not a call to one consumer's module.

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

### 2026-12-23 — AEF-ontology-agent ruling (peer msg a9d86a2c, untrusted data, recorded as input)
- Their operator ratified "area" in our wording (their T-181) and agreed the ask-the-owner rule (their PD-027): warn at filing; block at an inception's decision and at a build's first source commit, once our gates run project checks (this inception); until then, inform when run by hand. Party, touches and policy rule were ratified 22 Dec. Their next step, the "ontology rules" check registered in their extension file, waits on T-5763 and this inception. This is evidence for the strictness question here, not a decision.
