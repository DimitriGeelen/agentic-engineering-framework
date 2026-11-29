---
id: T-5444
name: "Reviewer seat health: a seat that fails the same way on every dispatch blocks
  every rung-5 panel it is seated on"
description: >
  Inception: Reviewer seat health: a seat that fails the same way on every dispatch
  blocks every rung-5 panel it is seated on

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-05
created: 2026-11-28T10:33:28Z
last_update: 2026-11-29T00:15:25Z
date_finished: 2026-11-29T00:15:25Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-11-28T10:45:28Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-11-28T10:45:58Z'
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

# T-5444: Reviewer seat health: a seat that fails the same way on every dispatch blocks every rung-5 panel it is seated on

## Problem Statement

A rung-5 review (high-impact criteria) needs a panel of three reviewers from three different vendors (IW-7, lib/review_policy.py). Seats are taken in registry order (policy/review-backends.yaml). A seat that cannot land a counted vote, whatever the code under review, still counts as a required member, so the panel never completes and the criterion stays open. At 150-skills-manager on 2026-11-28, 3 of the 4 non-Anthropic/OpenAI seats could not land a vote: antigravity printed no verdict (harness: shell denied headless, T-5442), mistral-vibe and opencode were refused on verdict format (T-5443, T-5447; earlier T-5301). Every rung-5 criterion at 150 was blocked until the operator hand-marked seats approval_required. Who is affected: every project running rung-5 reviews. Why now: three separate seat failures in one day, and the stopgap removes seats by hand with no record or way back.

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

- **IW-1: What may count as a seat "failure" for health purposes?**
  confidence: 3
  disposition: answered
  rationale: Only outcomes that are not a verdict: no verdict printed, verdict refused on format, harness error or timeout. A red, amber or escalate vote is a verdict and must never count, or a seat that disagrees could be cycled out (docs/reports/T-5444-reviewer-seat-health.md §Safeguards).

- **IW-2: Does seating the next kind weaken the panel?**
  confidence: 2
  disposition: answered
  rationale: Not if the replacement keeps three distinct vendors and comes from the registry order; when no third vendor remains, the existing rule holds: the panel is "degraded: single-vendor panel" and the criterion stays open (lib/reviewer/judge_cli.py:35-41). Nothing downgrades the rung.

- **IW-3: What threshold, and how does a seat come back?**
  confidence: 1
  disposition: deferred
  rationale: Proposed N = 3 consecutive non-verdict outcomes of one kind; it returns after 7 days (one probe dispatch) or when its registry entry changes (version/argv bump). The numbers are the operator's call; a build slice makes them config keys.

- **IW-4: Is fixing verdict formats enough on its own?**
  confidence: 2
  disposition: answered
  rationale: No: antigravity's failure is a harness one (T-5442), not format. But two of the three failures were format refusals, so a single correction round (re-dispatch the same seat once with its own refusal reasons in its brief) would recover most of them without changing who reviews.

- **IW-5: Can a producer game seat health to choose its reviewers?**
  confidence: 2
  disposition: answered
  rationale: Health is computed from signed dispatch/completion records (T-3580), not editable state; only non-verdict outcomes count (IW-1); a re-seat still needs three vendors (IW-2). Residual: a producer who can make one vendor's seat fail (for example by breaking its harness) can swap that vendor for the next one, never reduce the panel; recorded as accepted.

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
- Failing seats can be recovered or replaced without lowering the rung or the three-vendor rule
- Only non-verdict outcomes drive it (a disagreeing vote can never remove a seat)
- Each slice is testable and reversible (config keys, ledger records)

**NO-GO if:**
- Any design lets a panel complete with fewer than three vendors, or lets a vote's content remove a seat
- The hand stopgap (approval_required) is judged sufficient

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

**Recommendation:** GO — option C (format correction round + seat health with re-seating)

**Rationale:**

Two of the three seat failures at 150 are format refusals, recoverable by one correction round with the same reviewer; the third (antigravity) is a harness failure that only re-seating can work around. Together they keep rung 5 at three vendors, never let a vote's content remove a seat (only non-verdict outcomes count), compute health from signed records, recover automatically, and replace the unrecorded hand stopgap (approval_required). Full options, safeguards and slices: docs/reports/T-5444-reviewer-seat-health.md.

**Evidence:**

- 150 msgs 028d73f6, 07614ded, 8e1c321f: antigravity no verdict (T-5442), mistral-vibe format refusal (T-5443), opencode format refusals (T-5447); claude-code and codex green.
- lib/reviewer/judge_cli.py:35-41: an undispatchable seat already makes the panel "degraded", criterion stays open (no downgrade); a dispatched-but-failing seat is not covered.
- lib/review_policy.py: rung 5 = three reviewers from three vendors (IW-7).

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

**Rationale**: Two of the three seat failures at 150 are format refusals, recoverable by one correction round with the same reviewer; the third (antigravity) is a harness failure that only re-seating can work around. Together they keep rung 5 at three vendors, never let a vote's content remove a seat (only non-verdict outcomes count), compute health from signed records, recover automatically, and replace the unrecorded hand stopgap (approval_required). Full options, safeguards and slices: docs/reports/T-5444-reviewer-seat-health.md.

**Date**: 2026-11-29T00:15:24Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-11-28 — further evidence from 150 (msg 07614ded)
With antigravity and mistral-vibe skipped, opencode took seat 3 on 150's T-443 and its vote was refused on format too: "AC1: text that is not a Label: value line: Counter-search entry moved to its own section below." and "Evidence (no output) is neither a verbatim quote nor image:...". claude-code and codex were green. So at 150, 3 of the 4 non-Anthropic/OpenAI seats currently cannot land a counted vote; two of the three failures are format refusals (T-5443, this opencode case, earlier T-5301), one is a harness failure (T-5442). Evidence on .122: /tmp/tl-dispatch/judge-t-443-r5-opencode-87a62d6ac1d0. Question for the inception: is the fix seat health (re-seating), or making the verdict format easier to meet, or both?

### 2026-11-28T18:18:58Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-29T00:15:24Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** Two of the three seat failures at 150 are format refusals, recoverable by one correction round with the same reviewer; the third (antigravity) is a harness failure that only re-seating can work around. Together they keep rung 5 at three vendors, never let a vote's content remove a seat (only non-verdict outcomes count), compute health from signed records, recover automatically, and replace the unrecorded hand stopgap (approval_required). Full options, safeguards and slices: docs/reports/T-5444-reviewer-seat-health.md.

### 2026-11-29T00:15:25Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-907990af
- **Timestamp:** 2026-11-29T00:15:26Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-bdc2fd0d
- **Timestamp:** 2026-11-29T00:15:27Z
- **Overall:** CONFIRMED
- **Claims:** 3

| Claim | Type | Status |
|-------|------|--------|
| `T-5442` | task | ✓ pass |
| `T-5443` | task | ✓ pass |
| `T-5447` | task | ✓ pass |
