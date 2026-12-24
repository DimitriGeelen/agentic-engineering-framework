---
id: T-5858
name: "Per-dispatch worker profiles for TermLink workers from ring20's admitted worker-type
  registry (env, MCP, tools, plugins, subscription route), review seats first"
description: >
  Inception: Per-dispatch worker profiles for TermLink workers from ring20's admitted
  worker-type registry (env, MCP, tools, plugins, subscription route), review seats
  first

status: started-work
workflow_type: inception
owner: human
horizon: now
tags: [arc:worker-profiles]
components: []
related_tasks: []
arc_id: worker-profiles
waiting_on: agent
revisit_at: 2026-12-31
created: 2026-12-24T18:41:55Z
last_update: 2026-12-24T18:51:14Z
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
  - ts: '2026-12-24T18:42:33Z'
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
  - ts: '2026-12-24T18:45:27Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=136,acs=4)
    rubric_sha: e4a00f38e801
---

# T-5858: Per-dispatch worker profiles for TermLink workers from ring20's admitted worker-type registry (env, MCP, tools, plugins, subscription route), review seats first

## Problem Statement

<!-- What problem are we exploring? For whom? Why now? -->
A TermLink worker today gets its configuration from two places: the flags `fw termlink dispatch` passes, and whatever the operator's user-level Claude settings hold. Review seats (T-3580) take no caller flags and load only the user settings plus one signed settings file. T-5854 round 2 found this host's user settings allow `Bash(*)`, so a seat's narrow allow list restricts nothing here; but dropping user settings would also drop what a worker legitimately needs (environment, subscription, MCP servers, plugins). The operator wants that configuration passed per dispatch, through pre-configured worker types that the operator admits, as ring20's orchestration registry does (worker types with tools, MCP/skills/plugins, credentials, routes to subscriptions; candidates proposed, admission operator-only; entry files pinned by sha). AEF already decided to take ring20's orchestration as a separate module (T-5406 GO, 2026-11-24; pickup T-5409), but the pickup waited on ring20's first release and was not followed up. Why now: it is the clean way to close the T-5819/T-5854 residual without losing the context reviewers need, and the operator has asked for it repeatedly.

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
- **IW-1: What must a worker profile carry, and which of it can be passed per dispatch without letting the dispatcher steer a review (env, MCP servers, tools/permissions, plugins/skills, subscription route, model)?**
  confidence: 1
  disposition: open
  rationale: ring20 registry fields seen on its /orchestration page (tools, mcp/skills/plugins, credentials none/never, routes rt-claude-sub/rt-codex-sub); T-3580 forbids caller --env/--tools for review seats
- **IW-2: Take ring20's registry/admission as the pinned module (T-5406 GO) or build the AEF dispatch adapter against its schema now, with the module later?**
  confidence: 3
  disposition: answered
  rationale: operator decision 2026-12-24 recorded on ring20's side (ring20 T-2874, commit cf5a37819; msg 7368fc96), verbatim: "The current orchestration should move to AF orchestration, but until it's good enough, we will keep our one, until an AF has published it, we still keep ours." So AEF builds it in arc-030 (no ring20 module release; T-2874 parked); ring20's code at c63901260 is the reference; ring20 keeps its own running until AEF publishes and its operator judges it good enough; cutover is a ring20 task. This supersedes T-5406's separate-module GO for this capability.
- **IW-3: How does a seat stop inheriting the operator's user permissions while keeping what it needs: launch with no user settings source and the profile supplying env/MCP/plugins, or keep the user source and refuse broad rules?**
  confidence: 1
  disposition: open
  rationale: T-5854 round 2 refusal blocks every Claude seat on this host; private residuals .context/private/security/T-5854/round2-residuals.md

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

Operator 2026-12-24: pass the configuration a worker needs (env vars, MCPs, tools, plugins, subscription) per dispatch through pre-configured, admitted worker types as ring20's orchestration registry does, rather than inheriting the operator's user settings (T-5854 round 2 found user settings allow everything, so a seat's own allow list restricts nothing). Builds on T-5406 GO (separate module) and T-5409.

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

### 2026-12-24T18:42:31Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-24T18:51:14Z — status-update [task-update-agent]
- **Change:** tags: +arc:worker-profiles
