---
id: T-5809
name: "Should fw upgrade offer a verify step that runs the release tag's own fast
  unit tier against the installed vendored copy AND a pristine copy, and reports only
  the tests that fail on the installed one?"
description: >
  Inception: Should fw upgrade offer a verify step that runs the release tag's own
  fast unit tier against the installed vendored copy AND a pristine copy, and reports
  only the tests that fail on the installed one?

status: started-work
workflow_type: inception
owner: human
horizon: now
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-20
created: 2026-12-13T17:47:00Z
last_update: 2026-12-13T18:03:23Z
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
  - ts: '2026-12-13T18:00:33Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=126,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-13T18:01:08Z'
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

# T-5809: Should fw upgrade offer a verify step that runs the release tag's own fast unit tier against the installed vendored copy AND a pristine copy, and reports only the tests that fail on the installed one?

## Problem Statement

<!-- What problem are we exploring? For whom? Why now? -->

Consumer projects carry declared local changes to their vendored `.agentic-framework/` (832 carries 43). `fw upgrade` re-applies them, but nothing tells the consumer whether a change now breaks framework behaviour the release's own tests cover; they find out later, in the field. Running the release's tests directly on a consumer copy is unreadable (832: 270 failures), because most failures are environment noise. A pristine control tree turns it into the failures that are the consumer's own (832: 42, in 7 local changes, 15 already fixed). For whom: every consumer with local changes (832, ring20 with its enrich patch, 150, 010-termlink…). Why now: the proposer measured it end to end on be.120, and our fast tier and FW_UNIT_SUITE_DIR (T-5775) made it possible.

Facts checked 2026-12-13: `fw upgrade` already makes a `--filter=blob:none --no-checkout` clone with a sparse checkout of exactly what it vendors (lib/upgrade.sh `_upgrade_sparse_checkout`, T-5655), so adding `/tests/` is one path; the fast tier is selectable (`FW_UNIT_SUITE_TIER=fast`, membership in tests/unit/tiers.yaml) and its folder settable (`FW_UNIT_SUITE_DIR`).

Filed 2026-12-13 from 832's proposal (msg 4fe78788). Proposer's own measurements, 832, 2026-12-13 (msg 273ba85e), as input for exploration:
1. **Where the tests come from:** the same partial clone `fw upgrade` already makes, with `/tests/` added to a sparse checkout at the tag: about 20 MB, a few seconds, same upstream; nothing vendored, scratch dir removed afterwards. The pristine control is the tag's own vendor tree, which upgrade writes anyway.
2. **Cost:** about 5 minutes per fast-tier run on their host (12 parallel jobs, 4,908 bats + 3,990 pytest), so about 10 minutes for both trees; the same 23 files hit the 120 s per-file cap in both. Running the trees in parallel halves wall time at the cost of load.
3. **Opt-in, report-only at first:** the first run is a baseline to sort (theirs: 42 installed-only failures, 1 deliberate); blocking would teach people to skip it. Later perhaps refuse only on NEW installed-only failures against the consumer's recorded baseline, like our ratchets.
4. **Name the result per local change:** mapping each failing test to the vendored file it drives is what made theirs actionable (7 changes, 7 tasks).

## Assumptions

<!-- Key assumptions to test. Register with: fw assumption add "Statement" --task T-XXX -->

- A1: The pristine control removes environment noise well enough that installed-only failures are almost all real (832: 41 of 42 traced to a local change, 1 deliberate).
- A2: The fast tier runs on a consumer host in a time people accept for an opt-in step (832: ~5 min per tree with 12 jobs; a smaller host is slower).
- A3: Mapping a failing test to the vendored file it exercises can be automated well enough (test names, or the files the test sources/imports) to name the local change.
- A4: Consumers will run it if it is opt-in and report-only; a baseline ratchet later does not drive them to skip it.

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

- **IW-1: Surface: a flag on `fw upgrade` (`--verify`), a separate verb run after upgrade (e.g. `fw upgrade verify` / `fw vendor verify`), or both?**
- **IW-2: Where do the pristine tree and the tests live during the run, and what is cleaned up (scratch dir, disk, a consumer with little space)?**
- **IW-3: How is each installed-only failure named by local change: from the consumer's declared changes (832 and ring20 keep in-file markers), from the files a test sources or imports, or from a diff of installed vs pristine?**
- **IW-4: Report-only now; is a later ratchet (refuse only NEW installed-only failures against a recorded baseline) wanted, and where would that baseline live?**
- **IW-5: Does it ever run unattended (cron, CI), or only when a person asks? Load and time on a shared host argue for asked-only.**

## Exploration Plan

<!-- How will we validate assumptions? Spikes, prototypes, research? Time-box each. -->

1. Read 832's report (docs/reports/T-1893-aef-unit-suite-on-832.md in their repo) as text over TermLink; ask them for it, not their code.
2. Spike, read-only, ~30 min on this host: reproduce the method on one consumer layout we can build here (a scratch `fw init` project with two deliberate local changes to its vendored copy), installed vs pristine, fast tier, and measure time, installed-only failures, and whether each maps back to its change (A1-A3).
3. Dialogue with the operator on IW-1 (surface) and IW-4/IW-5 (ratchet, unattended).
4. Recommendation with the smallest first slice.

## Technical Constraints

<!-- What platform, browser, network, or hardware constraints apply?
     For web apps: HTTPS requirements, browser API restrictions, CORS, device support.
     For hardware APIs (mic, camera, GPS, Bluetooth): access requirements, permissions model.
     For infrastructure: network topology, firewall rules, latency bounds.
     Fill this BEFORE building. Discovering constraints after implementation wastes sessions. -->

## Scope Fence

<!-- What's IN scope for this exploration? What's explicitly OUT? -->

IN: the verify step's surface, where its trees and tests come from, the installed-vs-pristine comparison, naming failures by local change, report format, opt-in and a possible later ratchet.
OUT: building it (a build task after GO); fixing any consumer's local changes (theirs); vendoring tests/ into consumers (the tests come in a scratch dir and leave again); the slow and perf tiers.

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
- The spike reproduces 832's result on a scratch consumer: installed-only failures are few, real, and each maps back to a local change; and a first slice fits the existing sparse clone and unit-suite runner without new machinery beyond the comparison and the report.

**NO-GO if:**
- Installed-only failures are dominated by noise the pristine control does not remove, or the run cannot be made to fit an opt-in step's time on an ordinary host.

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

832-Workflow-designer proposal (msg 4fe78788, their T-1893 / docs/reports/T-1893-aef-unit-suite-on-832.md): running our be.120 fast tier on their vendored copy (43 declared local changes) gave 270 failures; with a pristine control tree, 228 failed in both (environment) and 42 only on theirs, in 7 local changes they could then fix or settle. A consumer carrying local fixes would see at upgrade time what its changes break. Touches fw upgrade (consumer-facing, T-1633 simulation must stay green), the tag's tests (not vendored today), cost per upgrade; dialogue needed.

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

### 2026-12-13T18:03:23Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
