---
id: T-5796
name: "Estate MCP policy: which MCP protocol era and SDK major should every engine
  we build (AEF fw, TermLink, workflow designer, ontology) serve, and on what trigger
  does each move?"
description: >
  Inception: Estate MCP policy: which MCP protocol era and SDK major should every
  engine we build (AEF fw, TermLink, workflow designer, ontology) serve, and on what
  trigger does each move?

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-20
created: 2026-12-13T14:59:56Z
last_update: 2026-12-13T15:27:14Z
date_finished: 2026-12-13T15:27:14Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
bvp_scores_proposed:
  - ts: '2026-12-13T15:00:07Z'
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
  - ts: '2026-12-13T15:15:33Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=137,acs=4)
    rubric_sha: e4a00f38e801
---

# T-5796: Estate MCP policy: which MCP protocol era and SDK major should every engine we build (AEF fw, TermLink, workflow designer, ontology) serve, and on what trigger does each move?

## Problem Statement

GitHub #117: AEF's `fw` MCP server (agents/mcp/framework_mcp_server.py, Python, low-level Server, 22 tools over stdio) crashes at startup on the Python `mcp` 2.x SDK, which `pip install mcp` installs by default since 2026-07-28. mcp 2.0 rebuilt the low-level Server (constructor handlers, typed params, full result objects), dropped the built-in schema check on tool arguments, added the 2026-07-28 protocol revision while still serving 2025-era clients, raised dependency floors and requires Python 3.11+. 1.x is maintenance-only (critical and security fixes), no end date published. Operator, 2026-12-13, asked as a question for reflection, not a ruling: whether "MCP v2" is about every MCP engine we build (the AEF engine, the TermLink engine, the workflow engine (832), probably the ontology engine). The agent wrongly took it as a direction and opened this inception; whether it should exist at all is open. For whom: every consumer project and agent that starts those servers. Why now: fresh installs of the AEF server are broken today.

## Assumptions

- A1: The engines do not all use the Python SDK (TermLink is Rust), so the shared decision is the protocol era each serves, and the SDK move is per engine.
- A2: None of our engines relies on server-initiated requests (sampling, elicitation, roots), which the 2026-07-28 revision drops; so moving eras costs no features.
- A3: A 2.x server keeps working with every client we use today (2.x serves 2025-era `initialize` automatically), so engines can move one at a time, with no flag day.
- A4: Each engine's own project owns its migration; AEF sets the estate policy and ships its own engine.

## Open Questions

- **IW-1: Per engine: language, MCP SDK and version, protocol revision served, transport, and whether it uses server-initiated requests or relies on the SDK's argument checking?** (inventory, asked of each project)
  confidence: 3
  disposition: answered
  rationale: all three projects answered over TermLink 2026-12-13 (msgs 81e0c0e4, 0e69be54, 82b9ab27); table in docs/reports/T-5796-estate-mcp-policy.md. Only AEF's fw server is on the Python mcp SDK; 832 and the ontology agent run no server of their own and use AEF's; TermLink is Rust rmcp 1.3.
- **IW-2: Estate policy: one target era by a date, or each engine moves on its own trigger (1.x end-of-support announced, a consumer needs SDK 2 in the same environment, a needed 2.x feature)?**
  confidence: 3
  disposition: dissolved
  rationale: no estate policy is needed: one engine is affected, and the operator approved its plan directly (T-5797 stopgap, T-5798 port "soon, not on a trigger", T-5799 monitoring). TermLink's protocol revision is its own project's concern.
- **IW-3: Argument checking: 2.x no longer validates tool arguments; do we standardise one validation approach across engines whose tools run commands?**
  confidence: 2
  disposition: dissolved
  rationale: only AEF's server loses the SDK check; it is built first in T-5798, modelled on TermLink's typed parameters (msg 0e69be54). No cross-engine standard needed.
- **IW-4: Pinning: what range does each engine declare, and how does `fw doctor` / the consumer upgrade surface an incompatible installed SDK (the #117 failure was silent until startup)?**
  confidence: 2
  disposition: answered
  rationale: AEF declares `mcp>=1.0` unbounded today; T-5797 caps it `<2` and makes the startup error name the installed version and the supported range; T-5799 checkpoint 3 verifies a clean fresh install. Other engines declare nothing for the Python SDK.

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

1. Inventory (IW-1): ask TermLink, 832 (workflow designer) and the ontology agent the same six questions over sidecar; answer them for AEF's own server from its code. Record in docs/reports/T-5796-estate-mcp-policy.md.
2. Version evaluation (done in chat 2026-12-13, to be copied into the artefact): 1.x vs 2.x benefits and costs, from the SDK's migration and what's-new docs.
3. Dialogue with the operator on IW-2 and IW-3 once the inventory is in.
4. Recommendation: estate policy plus one follow-up task per engine, filed in each owner's project.

Independent of this inception: the #117 stopgap (cap `mcp>=1.0,<2` plus a clear startup error) proceeds as the outside contributor's PR if the operator approves it.

## Technical Constraints

<!-- What platform, browser, network, or hardware constraints apply?
     For web apps: HTTPS requirements, browser API restrictions, CORS, device support.
     For hardware APIs (mic, camera, GPS, Bluetooth): access requirements, permissions model.
     For infrastructure: network topology, firewall rules, latency bounds.
     Fill this BEFORE building. Discovering constraints after implementation wastes sessions. -->

## Scope Fence

IN: the inventory, the estate policy (era, triggers, pinning, argument checking), the follow-up tasks per engine.
OUT: porting any engine (each a build task in its owner's project after GO); the #117 stopgap (separate host task); MCP clients other than as compatibility constraints.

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
- Two or more engines we build are on the Python mcp SDK, or share a protocol-era constraint that forces them to move together, so an estate policy saves real coordination work.

**NO-GO if:**
- At most one engine is affected and its fix is already planned on its own, or nothing forces engines to move together (a 2.x server still serves older clients).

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

**Recommendation:** NO-GO

**Rationale:**

There is no estate-wide MCP migration to do, and nobody asked for one: this inception was opened on the agent's misreading of an operator question asked for reflection (recorded in the Problem Statement and the dialogue log). The inventory then settled the question. Only one engine, AEF's own `fw` MCP server, is on the Python mcp SDK that 2.0 broke (GitHub #117). The workflow designer (832) and the ontology agent run no MCP server of their own; they use AEF's, so AEF's fix covers them. TermLink is Rust on rmcp 1.3 and is not affected by the Python SDK. 2.x servers still serve older clients, so nothing forces engines to move together. The work that remains is AEF's own and is already filed and approved by the operator: T-5797 (cap <2 plus a clear startup error, the outside contributor's PR), T-5798 (port to 2.x, argument validation first, then lift the cap), T-5799 (monitoring to resolution, high priority). NO-GO here means: close this inception without an estate policy; it does not decline any of that work.

**Evidence:**

- Inventory, all three projects answered over TermLink 2026-12-13: ontology agent msg 81e0c0e4 (no server), TermLink msg 0e69be54 (Rust rmcp ~1.3, protocol 2025-06-18, stdio, typed params), 832 msg 82b9ab27 (no server); table in docs/reports/T-5796-estate-mcp-policy.md (commit 81c14d1f5).
- mcp 1.x vs 2.x evaluation from the SDK's own docs (migration, what's new, protocol versions): same report.
- Operator approval of the two-step plan and the monitoring step, 2026-12-13: T-5797, T-5798, T-5799 (commit 3e07c0358); replies posted on GitHub #58 and #117 (issuecomment-7674705278, issuecomment-7674705555).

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

**Decision**: NO-GO

**Rationale**: There is no estate-wide MCP migration to do, and nobody asked for one: this inception was opened on the agent's misreading of an operator question asked for reflection (recorded in the Problem Statement and the dialogue log). The inventory then settled the question. Only one engine, AEF's own `fw` MCP server, is on the Python mcp SDK that 2.0 broke (GitHub #117). The workflow designer (832) and the ontology agent run no MCP server of their own; they use AEF's, so AEF's fix covers them. TermLink is Rust on rmcp 1.3 and is not affected by the Python SDK. 2.x servers still serve older clients, so nothing forces engines to move together. The work that remains is AEF's own and is already filed and approved by the operator: T-5797 (cap <2 plus a clear startup error, the outside contributor's PR), T-5798 (port to 2.x, argument validation first, then lift the cap), T-5799 (monitoring to resolution, high priority). NO-GO here means: close this inception without an estate policy; it does not decline any of that work.

**Date**: 2026-12-13T15:27:13Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-13T15:00:04Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-13T15:27:13Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** NO-GO
- **Rationale:** There is no estate-wide MCP migration to do, and nobody asked for one: this inception was opened on the agent's misreading of an operator question asked for reflection (recorded in the Problem Statement and the dialogue log). The inventory then settled the question. Only one engine, AEF's own `fw` MCP server, is on the Python mcp SDK that 2.0 broke (GitHub #117). The workflow designer (832) and the ontology agent run no MCP server of their own; they use AEF's, so AEF's fix covers them. TermLink is Rust on rmcp 1.3 and is not affected by the Python SDK. 2.x servers still serve older clients, so nothing forces engines to move together. The work that remains is AEF's own and is already filed and approved by the operator: T-5797 (cap <2 plus a clear startup error, the outside contributor's PR), T-5798 (port to 2.x, argument validation first, then lift the cap), T-5799 (monitoring to resolution, high priority). NO-GO here means: close this inception without an estate policy; it does not decline any of that work.

### 2026-12-13T15:27:14Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: NO-GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-c09a5703
- **Timestamp:** 2026-12-13T15:27:16Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-664657e1
- **Timestamp:** 2026-12-13T15:27:16Z
- **Overall:** CONFIRMED
- **Claims:** 3

| Claim | Type | Status |
|-------|------|--------|
| `T-5797` | task | ✓ pass |
| `T-5798` | task | ✓ pass |
| `T-5799` | task | ✓ pass |
