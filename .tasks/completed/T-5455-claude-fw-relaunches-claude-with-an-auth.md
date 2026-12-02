---
id: T-5455
name: "claude-fw relaunches claude with an auth selector frozen at wrapper start,
  overriding a newer operator /login"
description: >
  Inception: claude-fw relaunches claude with an auth selector frozen at wrapper start,
  overriding a newer operator /login

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-06
created: 2026-11-29T16:24:30Z
last_update: 2026-12-02T21:18:07Z
date_finished: 2026-12-02T21:18:07Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-11-29T16:30:27Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-11-29T16:30:55Z'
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

# T-5455: claude-fw relaunches claude with an auth selector frozen at wrapper start, overriding a newer operator /login

## Problem Statement

When `claude-fw` relaunches `claude`, it passes on any login-choosing variable (CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN) that it inherited at start, for its whole life. An operator `/login` made later loses at the next restart. At Ring20 (msg ae84fa8b, 2026-11-29) this gave 9 restarts in 12 h onto an exhausted login, fixed only by a full wrapper exit. Settings cannot undo it; only the wrapper can. Research: docs/reports/T-5455-claude-fw-frozen-auth-selector.md.

## Assumptions

- A-1: A stored `/login` updates the modification time of `~/.claude/.credentials.json` (Ring20 measured this; we read only the mtime, never the content).
- A-2: While an env token is in use, the stored login is not refreshed, so a newer mtime means an interactive login happened rather than a refresh.

## Open Questions

- **IW-1: Where does the frozen selector live, in both relaunch paths?**
  confidence: 3
  disposition: answered
  rationale: plain mode, the child inherits the wrapper env; TermLink mode, `command claude` is injected into the PTY shell, whose env is equally frozen (bin/claude-fw ~1616). T-4638/T-4659 already clean other inherited env at relaunch (`_tl_project_env_prefix`).
- **IW-2: Can a newer interactive login be detected without reading any secret?**
  confidence: 2
  disposition: answered
  rationale: mtime of ~/.claude/.credentials.json versus the wrapper start or last relaunch (A-1, A-2); content is never read.
- **IW-3: Who is hurt by dropping an inherited selector?**
  confidence: 2
  disposition: answered
  rationale: only sessions that deliberately run on an env token AND have a newer stored login; headless/setup-token sessions never /login. Opt-out FW_CFW_KEEP_AUTH_ENV=1 covers the rest.
- **IW-4: Which default should the wrapper use (visibility only, drop when newer login, always drop, refresh hook)?**
  confidence: 2
  disposition: answered
  rationale: recommendation B+A in the research artifact; the default is the operator's decision at fw inception decide.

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
- The selector can be dropped at relaunch in both paths without reading, printing or hashing a secret value
- Deliberate env-token sessions keep working (no /login means no drop; plus an opt-out)
- Testable with stub claude and dummy values

**NO-GO if:**
- Detecting a newer login would require reading credential content
- The drop would break unattended or setup-token sessions with no opt-out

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

**Recommendation:** GO — option B with A (one build task)

**Rationale:**

At each relaunch, `claude-fw` drops an inherited login-choosing variable (CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN) when the stored `/login` is newer than the wrapper's start or last relaunch, and prints one line naming the variable. `FW_CFW_KEEP_AUTH_ENV=1` keeps it. `fw doctor` names an inherited selector (A). This fixes Ring20's failure: the operator's `/login` wins at the next restart. Deliberate env-token sessions are untouched, because they never /login. It follows the wrapper's existing environment cleanup (T-4638, T-4659), and no secret value is ever read, printed or hashed. Rejected: C (always drop) breaks setup-token sessions; D (refresh hook) is more general than the reported case needs, so it is deferred.

**Evidence:**
- Ring20 report msg ae84fa8b: 9 restarts in 12 h onto an exhausted login; settings cannot mask a process-env token
- Both relaunch paths inherit the selector: the plain-mode child, and the TermLink-mode injected `command claude` (bin/claude-fw ~1616)
- Precedent for relaunch env cleanup: `_tl_project_env_prefix` (T-4638, T-4659)
- Research: docs/reports/T-5455-claude-fw-frozen-auth-selector.md (options A–D, safeguards, test plan)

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

**Rationale**: At each relaunch, `claude-fw` drops an inherited login-choosing variable (CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN) when the stored `/login` is newer than the wrapper's start or last relaunch, and prints one line naming the variable. `FW_CFW_KEEP_AUTH_ENV=1` keeps it. `fw doctor` names an inherited selector (A). This fixes Ring20's failure: the operator's `/login` wins at the next restart. Deliberate env-token sessions are untouched, because they never /login. It follows the wrapper's existing environment cleanup (T-4638, T-4659), and no secret value is ever read, printed or hashed. Rejected: C (always drop) breaks setup-token sessions; D (refresh hook) is more general than the reported case needs, so it is deferred.

**Date**: 2026-12-02T21:18:06Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-02T20:22:52Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-02T21:18:06Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** At each relaunch, `claude-fw` drops an inherited login-choosing variable (CLAUDE_CODE_OAUTH_TOKEN, ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN) when the stored `/login` is newer than the wrapper's start or last relaunch, and prints one line naming the variable. `FW_CFW_KEEP_AUTH_ENV=1` keeps it. `fw doctor` names an inherited selector (A). This fixes Ring20's failure: the operator's `/login` wins at the next restart. Deliberate env-token sessions are untouched, because they never /login. It follows the wrapper's existing environment cleanup (T-4638, T-4659), and no secret value is ever read, printed or hashed. Rejected: C (always drop) breaks setup-token sessions; D (refresh hook) is more general than the reported case needs, so it is deferred.

### 2026-12-02T21:18:07Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-5dc25a22
- **Timestamp:** 2026-12-02T21:18:09Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 3

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-2
     - evidence: `IW-2 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  2. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-3
     - evidence: `IW-3 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  3. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-4
     - evidence: `IW-4 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-278b4d78
- **Timestamp:** 2026-12-02T21:18:09Z
- **Overall:** CONFIRMED
- **Claims:** 2

| Claim | Type | Status |
|-------|------|--------|
| `T-4638` | task | ✓ pass |
| `T-4659` | task | ✓ pass |
