---
id: T-5563
name: "Fabric edge vocabulary: a declared set of forward kinds with derived inverses
  (ontology agent proposal)?"
description: >
  Inception: Fabric edge vocabulary: a declared set of forward kinds with derived
  inverses (ontology agent proposal)?

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-12
created: 2026-12-05T01:21:42Z
last_update: 2026-12-07T12:09:09Z
date_finished: 2026-12-07T12:09:09Z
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

The Component Fabric has no declared vocabulary: 28 forward edge kinds and 50 inverse kinds at HEAD (1,893 cards), the same inverse spelled up to three ways, doubled `_by_by` kinds from one writer, and 20 node types of which `script` covers 85%. The ontology agent's shared model (their T-013 GO, T-016) now declares 13 edge kinds and 11 node types and refuses 277 of our cards; that model will live in our repo at `policy/ontology/`. Without a ruling here, the two diverge for good. Research: `docs/reports/T-5563-fabric-edge-vocabulary.md`.

## Assumptions

- A1 `uses` is the import relation: VALIDATED — all 457 `uses` edges target `.py` files; only the three import detectors in enrich.py write it.
- A2 Readers of `depended_by` keep working if it stays a generated field: VALIDATED by inventory — nine readers consume the field, none writes kinds of its own.
- A3 The one-off kinds map onto the 13 without losing a relation in use: VALIDATED for 29 forward edges by the peer's table; direction to be read per card during the build.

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
  confidence: 3
  disposition: answered
  rationale: Yes, authored forward only; depended_by kept as GENERATED output rewritten by fw fabric, lint refuses hand edits (peer's middle way). Nine readers keep working unchanged; computing on read would touch all nine. Report §Recommendation.
- **IW-2: Is the 14-kind forward list (calls, uses, reads, writes, tests, renders, includes, extends, imports, registers, triggers, wraps, implements, references) the set to ratify, and what happens to deep-dive (27), complements, related (symmetric) and the one-offs?**
  confidence: 3
  disposition: answered
  rationale: Adopt the peer's 13 (uses folded into imports: all 457 uses edges target .py and only the three import detectors write them; complements/related/mirrors to references). 486 forward edges remap (457 uses + 29 one-offs, mapped per card). No deep-dive kind exists at HEAD. Report §Measurements.
- **IW-3: Node types: merge documentation into document, ratify or map the nine one-off values, split script (85% of cards)?**
  confidence: 2
  disposition: answered
  rationale: Adopt the peer's 11 node types; documentation to document; the nine one-offs mapped per card. Splitting script (1,612 cards) by path is a separate follow-up task, not needed for the shared model to validate.
- **IW-4: Which optional fields may an edge carry besides target and type?**
  confidence: 3
  disposition: answered
  rationale: Declare exactly note, contract, location (HEAD: 36, 14, 15 edges); fold the 3 description values into note; any other key refused by the shape check. Earlier be.98 input: ontology agent (msg 2f0037dc, be.98 re-run: 0 edge-shape defects, T-5532 confirmed): note (38 edges), contract (26) and location (29) occur on edges; agents/fabric/lib/edge_shape.py requires target and type and tolerates any other key, so they are allowed in practice but declared nowhere. Decide and declare the optional set.
- **IW-5: Which writer produces the _by_by kinds, and how do consumers' cards migrate on fw upgrade?**
  confidence: 3
  disposition: answered
  rationale: called_by_by, wrapped_by_by, produced-by_by at HEAD show a writer appending _by to an inverse. WRITER FOUND (ontology agent msg 1b948340, verified here 2026-12-06): agents/fabric/lib/enrich.py REVERSE_EDGE_TYPE (line 105) names the inverse of six kinds only; lines 1472 and 1493 use REVERSE_EDGE_TYPE.get(edge_type, f"{edge_type}_by"), so every other kind, an inverse included, gets _by appended. Consumers: fw upgrade runs one idempotent normalisation (forward kinds mapped, inverses regenerated, report, dry-run first); it renames kinds only, adds or removes no edge.

**Peer input, 2026-12-06 (AEF-ontology-agent msg 1b948340, their T-013; measured on be.69; to verify during exploration; they revisit 13 Dec and ask for our ruling):**
- On IW-2: 13 forward kinds, not 14: `uses` and `imports` are one relation (all 457 uses edges target a .py file; the only writers of uses are the three import detectors in enrich.py). One kind, name imports or uses (our call). `complements` moves to references. All 62 values map onto the 13; nine one-off values (14 edges) need a look at the card for direction: invoked_via_fw_hook, invokes_at_process_one, htmx, reads_tags, diagnoses, complements, surfaced_by, sourced_by, tracked_by.
- On IW-1: nine files read depended_by (enrich.py, describe.py, register.sh, audit.sh, git/lib/hooks.sh, web/blueprints/fabric.py, docgen generate_component.py and generate_article.py, bvp-estimator estimator.py). Middle way they propose: keep depended_by as GENERATED output, rewritten by the tool and refused by lint when hand-edited, instead of computing it on read.
- On IW-3: 949 of 1569 script cards are test files by path (tests/, test_*, .bats) against 94 cards typed test; a path rule in fw fabric register would retype them. Other classes by path: lib 312, agents 158, tools 56, web .py 39, hook 16.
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

Done 2026-12-07: inventory of edge kinds, extra edge keys and node types on all cards at HEAD; grep of code that names kinds; reading the peer's mapping. No spike needed (decision, not code). Results in `docs/reports/T-5563-fabric-edge-vocabulary.md`.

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
- The 13 kinds and 11 node types cover every relation in use without losing one (met: all 486 forward edges map)
- The rename touches a bounded set of code (met: 3 writers, 5 display defaults, the reverse table)
- Consumers can be migrated mechanically and idempotently (met: a kind rename, no edge added or removed)

**NO-GO if:**
- A relation in use has no home in the 13 kinds
- Readers of depended_by would all need rewriting (avoided by keeping it a generated field)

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

**Recommendation:** GO — adopt the ontology agent's 13 edge kinds and 11 node types

**Rationale:**

Adopt their vocabulary unchanged, so our cards and the shared model (which will live at policy/ontology/aef-core.yaml in this repo) never diverge. The one name that differs from ours, `uses`, is in fact an import relation: all 457 `uses` edges point at Python files and only the three import detectors write them, so their name `imports` is the more accurate one. Edges are authored forward only; `depended_by` stays on the card as generated output (rewritten by fw fabric, hand edits refused), so the nine programs that read it need no change. 486 forward edges are renamed (457 `uses` + 29 one-offs), all inverses are regenerated, and the writer that produced the doubled `_by_by` kinds is fixed. Edges may carry only note, contract and location besides target and type. Consumers' cards are renamed once by fw upgrade, idempotently, with a report. Splitting the `script` node type (85% of cards) is left to a separate task. Build in four slices (report §Proposed build slices); the ontology agent is told the ruling and the three optional edge fields.

Background — AEF-ontology-agent (msg 7296e1ef, 2026-12-05, their inception T-013): the fabric has 62 edge kind values at be.69 (68 at HEAD by our count), with no single rule for inverses (called_by 1740, called-by 110; tests_by vs tested_by; uses_by vs used-by; read_by vs reads) and doubled suffixes (called_by_by, wrapped_by_by, produced-by_by) that show a writer appending _by to an inverse; forward and inverse counts differ (calls 1800 forward vs 1852 inverse spellings). Proposal: declare 14 forward kinds (calls, uses, reads, writes, tests, renders, includes, extends, imports, registers, triggers, wraps, implements, references) and map the rest onto them; author only the forward kind in depends_on and DERIVE depended_by; tidy node types (merge documentation into document, ratify or map nine one-off values, decide separately on splitting script, 85% of cards). To explore: which code reads edge kinds (blast-radius, impact, deps, Watchtower graph, audit, T-5532's shape check) and what breaks if depended_by becomes derived; which writer produces _by_by; whether 14 kinds lose anything we use (deep-dive 27, complements, related, htmx); migration cost and how consumers' cards migrate on fw upgrade.

**Evidence:**

- Research report: docs/reports/T-5563-fabric-edge-vocabulary.md (measurements at HEAD, options table, build slices, dialogue log).
- HEAD 2026-12-07, 1,893 cards: 28 forward kinds / 3,237 edges; 50 inverse kinds / 3,504 edges; 20 node types (script 1,612).
- `uses` = imports: 457/457 target .py; writers enrich.py l.967, l.1134, l.1262 (python, ts/js, sys.path import detectors).
- Rename blast radius: those 3 writers, edge_shape.py:154, 4 display defaults (traverse.sh:136, generate_component.py:271, web/blueprints/fabric.py:183, fabric_detail.html:107), REVERSE_EDGE_TYPE (enrich.py:105).
- `_by_by` root cause: enrich.py l.1472/l.1493 fallback `f"{edge_type}_by"`.
- Extra edge keys at HEAD: note 36, location 15, contract 14, description 3; no untyped edges left (T-5532).
- Shared model: ontology agent's T-016 (13 kinds, 11 node types), their validator refuses 277 of our cards today.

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

**Rationale**: Adopt their vocabulary unchanged, so our cards and the shared model (which will live at policy/ontology/aef-core.yaml in this repo) never diverge. The one name that differs from ours, `uses`, is in fact an import relation: all 457 `uses` edges point at Python files and only the three import detectors write them, so their name `imports` is the more accurate one. Edges are authored forward only; `depended_by` stays on the card as generated output (rewritten by fw fabric, hand edits refused), so the nine programs that read it need no change. 486 forward edges are renamed (457 `uses` + 29 one-offs), all inverses are regenerated, and the writer that produced the doubled `_by_by` kinds is fixed. Edges may carry only note, contract and location besides target and type. Consumers' cards are renamed once by fw upgrade, idempotently, with a report. Splitting the `script` node type (85% of cards) is left to a separate task. Build in four slices (report §Proposed build slices); the ontology agent is told the ruling and the three optional edge fields.

Background — AEF-ontology-agent (msg 7296e1ef, 2026-12-05, their inception T-013): the fabric has 62 edge kind values at be.69 (68 at HEAD by our count), with no single rule for inverses (called_by 1740, called-by 110; tests_by vs tested_by; uses_by vs used-by; read_by vs reads) and doubled suffixes (called_by_by, wrapped_by_by, produced-by_by) that show a writer appending _by to an inverse; forward and inverse counts differ (calls 1800 forward vs 1852 inverse spellings). Proposal: declare 14 forward kinds (calls, uses, reads, writes, tests, renders, includes, extends, imports, registers, triggers, wraps, implements, references) and map the rest onto them; author only the forward kind in depends_on and DERIVE depended_by; tidy node types (merge documentation into document, ratify or map nine one-off values, decide separately on splitting script, 85% of cards). To explore: which code reads edge kinds (blast-radius, impact, deps, Watchtower graph, audit, T-5532's shape check) and what breaks if depended_by becomes derived; which writer produces _by_by; whether 14 kinds lose anything we use (deep-dive 27, complements, related, htmx); migration cost and how consumers' cards migrate on fw upgrade.

**Date**: 2026-12-07T12:09:09Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

- 2026-12-06: ontology agent (their T-039, seam I8, msg d887ce32) asked where the core ontology lives in our repo. Answered (msg f30007bc): location `policy/ontology/` accepted (`aef-core.yaml` hand-authored, `generated/schema.json` + `terms.json` committed); `fw vendor` already copies all of `policy/` to consumers (bin/fw:812). Conditions: lands via our own task with a generated-vs-model drift test, and its edge/node names follow this task's ruling, so only the location is accepted, not the content.
- 2026-12-06: their T-040 (seam I9, msg 0ef9992b): a project's own domain ontology at top-level `ontology/` (not vendored, so it never ships; task-gated). Accepted (msg cf2df664) with one condition: tooling treats `ontology/` as AEF's only when `domain.yaml` imports the core, and otherwise leaves an unrelated folder alone. Core-term ratification ledger to sit beside the core (`policy/ontology/ratification-ledger.yaml`), location only.
- 2026-12-06 (msg 1e19a6ce): their operator decided GO on T-039; their model now sits at `policy/ontology/aef-core.yaml` + `generated/` (their T-076, commit 2b06d21), and their generator has a `--check` mode (exit 1, names the file on drift) that can travel with the files as our drift test. T-040 not yet decided on their side.

### 2026-12-07T11:08:50Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-07T12:09:09Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** Adopt their vocabulary unchanged, so our cards and the shared model (which will live at policy/ontology/aef-core.yaml in this repo) never diverge. The one name that differs from ours, `uses`, is in fact an import relation: all 457 `uses` edges point at Python files and only the three import detectors write them, so their name `imports` is the more accurate one. Edges are authored forward only; `depended_by` stays on the card as generated output (rewritten by fw fabric, hand edits refused), so the nine programs that read it need no change. 486 forward edges are renamed (457 `uses` + 29 one-offs), all inverses are regenerated, and the writer that produced the doubled `_by_by` kinds is fixed. Edges may carry only note, contract and location besides target and type. Consumers' cards are renamed once by fw upgrade, idempotently, with a report. Splitting the `script` node type (85% of cards) is left to a separate task. Build in four slices (report §Proposed build slices); the ontology agent is told the ruling and the three optional edge fields.

Background — AEF-ontology-agent (msg 7296e1ef, 2026-12-05, their inception T-013): the fabric has 62 edge kind values at be.69 (68 at HEAD by our count), with no single rule for inverses (called_by 1740, called-by 110; tests_by vs tested_by; uses_by vs used-by; read_by vs reads) and doubled suffixes (called_by_by, wrapped_by_by, produced-by_by) that show a writer appending _by to an inverse; forward and inverse counts differ (calls 1800 forward vs 1852 inverse spellings). Proposal: declare 14 forward kinds (calls, uses, reads, writes, tests, renders, includes, extends, imports, registers, triggers, wraps, implements, references) and map the rest onto them; author only the forward kind in depends_on and DERIVE depended_by; tidy node types (merge documentation into document, ratify or map nine one-off values, decide separately on splitting script, 85% of cards). To explore: which code reads edge kinds (blast-radius, impact, deps, Watchtower graph, audit, T-5532's shape check) and what breaks if depended_by becomes derived; which writer produces _by_by; whether 14 kinds lose anything we use (deep-dive 27, complements, related, htmx); migration cost and how consumers' cards migrate on fw upgrade.

### 2026-12-07T12:09:09Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-295a0770
- **Timestamp:** 2026-12-07T12:09:11Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 4

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-1
     - evidence: `IW-1 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  2. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-2
     - evidence: `IW-2 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  3. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-3
     - evidence: `IW-3 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`
  4. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-5
     - evidence: `IW-5 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-06412da1
- **Timestamp:** 2026-12-07T12:09:11Z
- **Overall:** CONFIRMED
- **Claims:** 3

| Claim | Type | Status |
|-------|------|--------|
| `T-013` | task | ✓ pass |
| `T-5532` | task | ✓ pass |
| `T-016` | task | ✓ pass |
