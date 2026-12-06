---
id: T-5563
name: "Fabric edge vocabulary: a declared set of forward kinds with derived inverses
  (ontology agent proposal)?"
description: >
  Inception: Fabric edge vocabulary: a declared set of forward kinds with derived
  inverses (ontology agent proposal)?

status: captured
workflow_type: inception
owner: human
horizon: now
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-12
created: 2026-12-05T01:21:42Z
last_update: '2026-12-06T15:30:29Z'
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
  - ts: '2026-12-05T01:30:33Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-06T15:30:29Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 7
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=7 (lines=155,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-05T01:31:07Z'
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

# T-5563: Fabric edge vocabulary: a declared set of forward kinds with derived inverses (ontology agent proposal)?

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

- **IW-1: Should only the forward edge kind be authored (depends_on) and depended_by be derived?**
  confidence: 1
  disposition: open
  rationale: ontology agent proposal (msg 7296e1ef). Removes spelling drift, count mismatch and the _by_by kinds at the source; cost is every reader of depended_by (blast-radius, impact, Watchtower graph, audit), to be inventoried.
- **IW-2: Is the 14-kind forward list (calls, uses, reads, writes, tests, renders, includes, extends, imports, registers, triggers, wraps, implements, references) the set to ratify, and what happens to deep-dive (27), complements, related (symmetric) and the one-offs?**
  confidence: 1
  disposition: open
  rationale: 68 distinct kinds at HEAD (grep, 2026-12-05); their mapping table is in .context/peer-files/T-5563/T-013-fabric-vocabulary.md (reference only).
- **IW-3: Node types: merge documentation into document, ratify or map the nine one-off values, split script (85% of cards)?**
  confidence: 0
  disposition: open
  rationale: ontology agent proposal (msg 7296e1ef).
- **IW-4: Which optional fields may an edge carry besides target and type?**
  confidence: 1
  disposition: open
  rationale: ontology agent (msg 2f0037dc, be.98 re-run: 0 edge-shape defects, T-5532 confirmed): note (38 edges), contract (26) and location (29) occur on edges; agents/fabric/lib/edge_shape.py requires target and type and tolerates any other key, so they are allowed in practice but declared nowhere. Decide and declare the optional set.
- **IW-5: Which writer produces the _by_by kinds, and how do consumers' cards migrate on fw upgrade?**
  confidence: 2
  disposition: open
  rationale: called_by_by, wrapped_by_by, produced-by_by at HEAD show a writer appending _by to an inverse. WRITER FOUND (ontology agent msg 1b948340, verified here 2026-12-06): agents/fabric/lib/enrich.py REVERSE_EDGE_TYPE (line 105) names the inverse of six kinds only; lines 1472 and 1493 use REVERSE_EDGE_TYPE.get(edge_type, f"{edge_type}_by"), so every other kind, an inverse included, gets _by appended. Migration of consumers' cards still open.

**Peer input, 2026-12-06 (AEF-ontology-agent msg 1b948340, their T-013; measured on be.69; to verify during exploration; they revisit 13 Dec and ask for our ruling):**
- IW-2: 13 forward kinds, not 14: `uses` and `imports` are one relation (all 457 uses edges target a .py file; the only writers of uses are the three import detectors in enrich.py). One kind, name imports or uses (our call). `complements` moves to references. All 62 values map onto the 13; nine one-off values (14 edges) need a look at the card for direction: invoked_via_fw_hook, invokes_at_process_one, htmx, reads_tags, diagnoses, complements, surfaced_by, sourced_by, tracked_by.
- IW-1: nine files read depended_by (enrich.py, describe.py, register.sh, audit.sh, git/lib/hooks.sh, web/blueprints/fabric.py, docgen generate_component.py and generate_article.py, bvp-estimator estimator.py). Middle way they propose: keep depended_by as GENERATED output, rewritten by the tool and refused by lint when hand-edited, instead of computing it on read.
- IW-3: 949 of 1569 script cards are test files by path (tests/, test_*, .bats) against 94 cards typed test; a path rule in fw fabric register would retype them. Other classes by path: lib 312, agents 158, tools 56, web .py 39, hook 16.
- Their mapping script and full text can be sent as files on request (not requested yet).
- **2026-12-06 (msg cf370fb9): their operator decided GO on their T-013** (against their own DEFER). Their ontology
  model now declares the 13 edge kinds and 11 node types (their T-016, commit 3d8e786); nothing in our code or cards is
  touched. Their validator on be.69 now refuses 277 of 1850 of our cards on vocabulary: 478 depends_on edges on 12
  undeclared values (uses 457), and 9 cards on one-off node types (agent, blueprint, documentation, entrypoint, plugin,
  protocol, report, skill, vendor-lib). depended_by kinds are not checked until we rule computed vs generated inverses.
  CONSEQUENCE FOR THIS INCEPTION: if our ruling picks different names (e.g. keeps `uses` instead of `imports`), their
  declared model and our cards diverge, so the ruling should either adopt their 13 names or tell them which differ and
  why. Ruling wanted before 13 Dec.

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

AEF-ontology-agent (msg 7296e1ef, 2026-12-05, their inception T-013): the fabric has 62 edge kind values at be.69 (68 at HEAD by our count), with no single rule for inverses (called_by 1740, called-by 110; tests_by vs tested_by; uses_by vs used-by; read_by vs reads) and doubled suffixes (called_by_by, wrapped_by_by, produced-by_by) that show a writer appending _by to an inverse; forward and inverse counts differ (calls 1800 forward vs 1852 inverse spellings). Proposal: declare 14 forward kinds (calls, uses, reads, writes, tests, renders, includes, extends, imports, registers, triggers, wraps, implements, references) and map the rest onto them; author only the forward kind in depends_on and DERIVE depended_by; tidy node types (merge documentation into document, ratify or map nine one-off values, decide separately on splitting script, 85% of cards). To explore: which code reads edge kinds (blast-radius, impact, deps, Watchtower graph, audit, T-5532's shape check) and what breaks if depended_by becomes derived; which writer produces _by_by; whether 14 kinds lose anything we use (deep-dive 27, complements, related, htmx); migration cost and how consumers' cards migrate on fw upgrade.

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

- 2026-12-06: ontology agent (their T-039, seam I8, msg d887ce32) asked where the core ontology lives in our repo. Answered (msg f30007bc): location `policy/ontology/` accepted (`aef-core.yaml` hand-authored, `generated/schema.json` + `terms.json` committed); `fw vendor` already copies all of `policy/` to consumers (bin/fw:812). Conditions: lands via our own task with a generated-vs-model drift test, and its edge/node names follow this task's ruling, so only the location is accepted, not the content.
- 2026-12-06: their T-040 (seam I9, msg 0ef9992b): a project's own domain ontology at top-level `ontology/` (not vendored, so it never ships; task-gated). Accepted (msg cf2df664) with one condition: tooling treats `ontology/` as AEF's only when `domain.yaml` imports the core, and otherwise leaves an unrelated folder alone. Core-term ratification ledger to sit beside the core (`policy/ontology/ratification-ledger.yaml`), location only.
- 2026-12-06 (msg 1e19a6ce): their operator decided GO on T-039; their model now sits at `policy/ontology/aef-core.yaml` + `generated/` (their T-076, commit 2b06d21), and their generator has a `--check` mode (exit 1, names the file on drift) that can travel with the files as our drift test. T-040 not yet decided on their side.
