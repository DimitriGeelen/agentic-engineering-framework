---
id: T-3731
name: "Revise the configuration engine: auto-discover new config keys (framework +
  external modules TermLink, Workflow Designer, LiteLLM) onto the Watchtower config
  surface, with version monitoring and currency per external module"
description: >
  Inception: Revise the configuration engine: auto-discover new config keys (framework
  + external modules TermLink, Workflow Designer, LiteLLM) onto the Watchtower config
  surface, with version monitoring and currency per external module

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: [config, high-value, arc-candidate, termlink, designer, litellm, 
      version-monitoring, arc:project-shape-resilience]
components: []
related_tasks: []
arc_id: project-shape-resilience
step_entered_at: '2026-11-18T22:21:41Z'
revisit_at: 2026-11-25
waiting_on: agent
origin: {kind: "operator", source: "", ref: "operator request 2026-10-02"}
created: 2026-10-02T14:55:03Z
last_update: 2026-12-11T22:02:04Z
date_finished: 2026-12-11T22:02:04Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-10-02T15:00:23Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=129,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-11T10:15:26Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 7
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=7 (lines=160,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-11T10:04:23Z'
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
bvp_scores:
  D1: 3
  D2: 4
  D3: 5
  D4: 4
  F-RECALL: 2
  F-AUTONOMY: 2
  F3: 2
  F1: 2
  F2: 2
confirmed_by: root
confirmed_at: '2026-10-02T15:08:35Z'
confirmed_via: agent
bvp_scores_stamp:
  digest: ab8904a467f74ae7
  by: agent
---

# T-3731: Revise the configuration engine: auto-discover new config keys (framework + external modules TermLink, Workflow Designer, LiteLLM) onto the Watchtower config surface, with version monitoring and currency per external module

## Problem Statement

For the operator (origin: operator request 2026-10-02): a setting that code reads should show up on the Watchtower config page without anyone remembering to add it, and each external module the framework depends on (TermLink, Workflow Designer, LiteLLM, review CLIs) should say whether the installed version is current, below its floor, or behind the latest release. Today framework keys are held in two hand-kept lists kept equal by a lint, three live keys are read by code but missing from both (PROTECT_MASTER among them), and only the Designer has a currency check. Research artifact: docs/reports/T-3731-config-engine-inventory.md.

## Assumptions

- A1: keys read in code but missing from the registry exist today. **Validated**: PROTECT_MASTER (agents/git/lib/master-guard.sh:49), TERMLINK_VANISHED_MINUTES (agents/termlink/termlink.sh:621), WATCHTOWER_URL (lib/arc.sh:944).
- A2: the config page and the registry can drift. **Refuted**: tests/lint/config-registry-parity.bats:10 holds them equal; both have 119 keys, 0 differences.
- A3: no external module has a currency check. **Refuted for Designer** (agents/designer/designer.sh:488 checks the pin against origin's newest release); **validated for TermLink** (floor only in lib/sidecar/termlink_transport.py:52, not in doctor), **LiteLLM** and the review CLIs (no version read at all).

## Open Questions

- **IW-1: Inventory: where does configuration live today (FW_CONFIG_REGISTRY, .framework.yaml, policy/*.yaml pins, env-only FW_* keys, hard-coded floors like termlink_transport VERSION_FLOOR, LiteLLM base URL/model routes, Workflow Designer pin), and which keys exist in code but not in the registry?**
  confidence: 2
  disposition: answered
  rationale: lib/config.sh:280 registry (119 keys) mirrored by web/blueprints/config.py SETTINGS, parity held by tests/lint/config-registry-parity.bats:10; 60 keys read via fw_config*, 3 not registered (PROTECT_MASTER, TERMLINK_VANISHED_MINUTES, WATCHTOWER_URL); pins in policy/designer-pin.yaml, TermLink floor in lib/sidecar/termlink_transport.py:52; report §1.
- **IW-2: Discovery: how are new config keys found automatically (static scan of fw_config/FW_* reads, a module manifest each external module publishes, or both) and surfaced on the Watchtower config page with owner, default, source and validation?**
  confidence: 2
  disposition: answered
  rationale: static lint, not a runtime scan: add a code-to-registry leg beside the existing registry-to-page parity test, so an unregistered read fails fw test lint and the parity leg then puts the key on the page; runtime scan rejected (slow, no default/description, moves an author error to the operator); report §3.
- **IW-3: External modules (TermLink, Workflow Designer, LiteLLM, plus future ones): one module registry with installed version, required floor, latest available, currency status and upgrade advice, consumed by fw doctor, audit and the config page?**
  confidence: 2
  disposition: answered
  rationale: yes: policy/modules.yaml generalising the Designer's existing check (agents/designer/designer.sh:488); TermLink floor moves from code into it; LiteLLM and review CLIs start as installed-version-only; doctor and the config page (http://192.168.10.107:3000/config) read the one file; report §2 and §4 slice B.
- **IW-4: Scope: one inception plus build slices, or a separate arc (operator: "maybe even a separate arc later"); and what is the headline mechanic an operator would observe?**
  confidence: 1
  disposition: answered
  rationale: agent recommendation only, the scope choice is the operator's at the decision: two slices under project-shape-resilience (slice A small, slice B medium, below arc size); headline: the operator opens http://192.168.10.107:3000/config and sees every live setting plus one row per external module saying current / below floor / behind latest with the upgrade command; report §4.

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

**Recommendation:** GO

**Rationale:** The bounded fix path exists and is small. Framework keys already reach the config page through a lint-held registry; what is missing is a lint that every key read in code is registered (three live keys, PROTECT_MASTER among them, are invisible today). External modules have no common record; the Designer's pin check is a working pattern to generalise into one policy file read by doctor and the config page (http://192.168.10.107:3000/config). Two slices under project-shape-resilience (O-4); the arc question (IW-4) is yours: keep it as slices (recommended) or make slice B the anchor of a new arc.

**Evidence:**
- docs/reports/T-3731-config-engine-inventory.md (inventory, options, slices, headline mechanic)
- Unregistered reads: agents/git/lib/master-guard.sh:49, agents/termlink/termlink.sh:621, lib/arc.sh:944
- Parity already enforced: tests/lint/config-registry-parity.bats:10 (119 = 119 keys)
- Only currency check today: agents/designer/designer.sh:488; TermLink floor only in lib/sidecar/termlink_transport.py:52

Earlier filing-time recommendation (before T-5226): GO — rationale kept below.

**Rationale:**

Operator request 2026-10-02, high value. Today: a hand-maintained registry (lib/config.sh FW_CONFIG_REGISTRY, ~47 keys, Watchtower http://192.168.10.107:3000/config); external-module settings and versions are scattered and ad hoc: designer pin + fw designer check-currency (whose advice is wrong, T-3729), a hard-coded TermLink VERSION_FLOOR in lib/sidecar/termlink_transport.py, LiteLLM referenced only as an ANTHROPIC_BASE_URL override with no config entry or version check. New settings appear without being registered (config-registry parity lint only checks one direction). GO on exploration: inventory every config and version surface, design discovery + a module registry, decide whether it becomes its own arc.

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

**Rationale**: The bounded fix path exists and is small. Framework keys already reach the config page through a lint-held registry; what is missing is a lint that every key read in code is registered (three live keys, PROTECT_MASTER among them, are invisible today). External modules have no common record; the Designer's pin check is a working pattern to generalise into one policy file read by doctor and the config page (http://192.168.10.107:3000/config). Two slices under project-shape-resilience (O-4); the arc question (IW-4) is yours: keep it as slices (recommended) or make slice B the anchor of a new arc.

Operator request 2026-10-02, high value. Today: a hand-maintained registry (lib/config.sh FW_CONFIG_REGISTRY, ~47 keys, Watchtower http://192.168.10.107:3000/config); external-module settings and versions are scattered and ad hoc: designer pin + fw designer check-currency (whose advice is wrong, T-3729), a hard-coded TermLink VERSION_FLOOR in lib/sidecar/termlink_transport.py, LiteLLM referenced only as an ANTHROPIC_BASE_URL override with no config entry or version check. New settings appear without being registered (config-registry parity lint only checks one direction). GO on exploration: inventory every config and version surface, design discovery + a module registry, decide whether it becomes its own arc.

**Date**: 2026-12-11T22:02:02Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-11-18T22:21:41Z — inception-wait [inception-lifecycle]
- **Change:** waiting_on: agent → agent
- **Revisit:** 2026-11-25

### 2026-11-23T17:35:06Z — status-update [task-update-agent]
- **Change:** tags: +arc:project-shape-resilience

### 2026-12-11T10:04:19Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Change:** horizon: next → now (auto-sync)

### 2026-12-11T22:02:02Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** The bounded fix path exists and is small. Framework keys already reach the config page through a lint-held registry; what is missing is a lint that every key read in code is registered (three live keys, PROTECT_MASTER among them, are invisible today). External modules have no common record; the Designer's pin check is a working pattern to generalise into one policy file read by doctor and the config page (http://192.168.10.107:3000/config). Two slices under project-shape-resilience (O-4); the arc question (IW-4) is yours: keep it as slices (recommended) or make slice B the anchor of a new arc.

Operator request 2026-10-02, high value. Today: a hand-maintained registry (lib/config.sh FW_CONFIG_REGISTRY, ~47 keys, Watchtower http://192.168.10.107:3000/config); external-module settings and versions are scattered and ad hoc: designer pin + fw designer check-currency (whose advice is wrong, T-3729), a hard-coded TermLink VERSION_FLOOR in lib/sidecar/termlink_transport.py, LiteLLM referenced only as an ANTHROPIC_BASE_URL override with no config entry or version check. New settings appear without being registered (config-registry parity lint only checks one direction). GO on exploration: inventory every config and version surface, design discovery + a module registry, decide whether it becomes its own arc.

### 2026-12-11T22:02:04Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-03d44458
- **Timestamp:** 2026-12-11T22:02:05Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-2
     - evidence: `IW-2 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-01d115f7
- **Timestamp:** 2026-12-11T22:02:05Z
- **Overall:** CONFIRMED
- **Claims:** 2

| Claim | Type | Status |
|-------|------|--------|
| `T-5226` | task | ✓ pass |
| `T-3729` | task | ✓ pass |
