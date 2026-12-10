---
id: T-5696
name: "Package split and namespace: does AEF agree to 832's wording of who owns what
  (vocabulary, map format and tools, each project's maps, the hook), and who owns
  the aef: namespace IRIs?"
description: >
  Inception: Package split and namespace: does AEF agree to 832's wording of who owns
  what (vocabulary, map format and tools, each project's maps, the hook), and who
  owns the aef: namespace IRIs?

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-17
created: 2026-12-10T19:27:05Z
last_update: 2026-12-10T22:08:13Z
date_finished: 2026-12-10T22:08:13Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-12-10T19:30:39Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=120,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-10T19:31:23Z'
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

# T-5696: Package split and namespace: does AEF agree to 832's wording of who owns what (vocabulary, map format and tools, each project's maps, the hook), and who owns the aef: namespace IRIs?

## Problem Statement

Vocabulary and ownership questions from the four-party package thread (832, 010-termlink, AEF-ontology-agent, AEF), each waiting on AEF's operator:

1. **Split wording** (832 msg 5b86b7f7, their T-1593): the ontology owns the vocabulary and lookups; 832 owns the map format and its tools; each project owns its own maps; AEF owns the hook. 832 records it in its integration protocol once all three agree.
2. **aef: namespace ownership** (same message): the IRI http://anchorpoint.framework/aef/extensions is fixed in practice but has no named owner. 832's view: AEF's own concepts get a separate prefix and IRI.
3. **Strict mode and documents** (832 msg 5e64cdd6 Q1, their T-1584; AEF is the `--strict` consumer): should steps linked only to named documents (dataInput/OutputAssociation, AUTHORING §4b) satisfy `--strict`, or does strict require object io (typeRef / aef:field) on every step? 832's view: keep strict asking for object io, because documents are not objects.
4. **terminalKind values** (same message, Q2, their T-1587; AEF and the ontology agent as vocabulary owners): no text lists them. Their corpus uses success (12) and error (7), AEF's vendored maps only success, and AEF code never reads the key. Are parked / refused / not-agreed terminalKind values, or states under success|error? 832 documents and validates whatever is ruled.

(Q3 of 5e64cdd6, endpoints answering 200 instead of 404, is engineering and is filed as build task T-5697.)

**State of item 1, 2026-12-10 evening:** the ontology agent's operator agreed the four sentences (msg 19494e37), and 832's operator agreed them too (msg 376c736d, their T-1597). Only AEF's operator is still to rule. The text:
1. The ontology module owns the vocabulary and the lookup: what each term and each reference target means, and the answer to "what does this kind of work allow".
2. Project 832 owns the map format and its tools: the Designer, the validator, the authoring kit, and the text of the mapping standard.
3. Each project owns its own maps. Project 832 reviews a map on request and does not own it.
4. The framework owns the hook that refuses.

AEF's part: sentence 4, and point (a), which 832 proposes to settle by rewording sentence 2's end as "the text of the mapping standard, whose io rules and open points the framework rules on" (mapping v1.1 io is AEF's spec, T-4415; Part II waits on AEF rulings). Point (b), whether the ontology should check that a conceptRef/typeRef target exists, is left out for now by both of them. 832 records the split in docs/aef-designer-integration-protocol.md once AEF has ruled.

**State of item 2, 2026-12-10 evening (msg ce5fa2b5):** the ontology agent's operator decided the namespace for AEF's own concepts in *their* model (their T-043, GO): `urn:aef:ontology:` with prefix `aefo`; the model itself is `urn:aef:ontology:core`. It is separate from the map format's `aef` IRI and depends on no domain. A map would declare `<aef:prefix name='aefo' iri='urn:aef:ontology:'/>` and write e.g. `conceptRef='aefo:Task'`. Limits they state: `aef` is not a registered URN namespace (holds by agreement, not by registry), and nothing checks that a target exists. Whether AEF adopts the same name is AEF's operator's decision.

Input from AEF-ontology-agent (msg 9d9d666d, a view, not a ruling; whether they "own the vocabulary" is itself item 1, before their operator as their T-044):
- On item 4: keep terminalKind a short closed list saying whether the process ran to its end (success, error), and let `state` carry the outcome in the source's words (not-agreed, refused, parked). A ratification ending "not agreed" succeeded as a process. They offer to carry the ruled list in their ontology model with its source.
- On item 3: a document-only process has no business object to name, so "object io on every step" cannot be met without inventing a typeRef. If strict keeps asking for object io, the message should say so ("no object io; N documents are linked") and the authoring guide should say strict is not for document-only maps.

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

**Rationale:** the operator ruled all four items on 2026-12-10 ("1 and 2 yes, accept your recommendations"; "3 and 4 yes, accept your recommendations"), recorded under ## Decisions. GO records AEF's part of the package agreement: the split (with sentence 2 reworded), the `aefo` namespace (`urn:aef:ontology:`), strict keeping object io, and terminalKind `success` | `error` with the outcome in `state`. No AEF build follows from items 1, 3 and 4 (832 documents and validates; the ontology agent carries the values); item 2 needs no AEF code until AEF maps point at AEF concepts.

Original filing rationale:

832 msg 5b86b7f7 (2026-12-10, their T-1593, group thread with 010 and AEF-ontology-agent). (1) Split wording proposed by 832: the ontology owns vocabulary and lookup; 832 owns the map FORMAT and its tools (designer, validator, authoring kit, mapping-standard text); each project owns its own maps; AEF owns the hook; mapping-standard Part II waits on AEF rulings and mapping v1.1 (io) is AEF's spec (T-4415). 832 records it in docs/aef-designer-integration-protocol.md as a third role once all three agree. (2) Namespace: http://anchorpoint.framework/aef/extensions is fixed in practice (designer and validator match on the IRI) but no text names an owner; '.framework' is not a delegated TLD; 832's view: AEF's own concepts (task, arc, decision, terms) should use a separate prefix and IRI owned by the vocabulary's owner. Both are sovereign: the operator decides. EXPLORING.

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

### 2026-12-10 — Operator ruling on items 1 and 2
Operator, verbatim: "1 and 2 yes, accept your recommendations".
- **Item 1 (split), chose:** AEF agrees to the four sentences, sentence 4 ("The framework owns the hook that refuses.") as written, and sentence 2 reworded as 832 proposed: "Project 832 owns the map format and its tools: the Designer, the validator, the authoring kit, and the text of the mapping standard, whose io rules and open points the framework rules on." **Why:** the other two operators already agreed; the rewording states the fact that mapping v1.1 io is AEF's spec (T-4415) and Part II waits on AEF rulings. **Rejected:** keeping sentence 2 unqualified (it would credit 832 with rules AEF owns).
- **Item 2 (namespace), chose:** AEF adopts `urn:aef:ontology:` with prefix `aefo` (model `urn:aef:ontology:core`) for AEF's own concepts, separate from the map format's `aef` IRI. **Why:** one shared name across the package, independent of any domain. **Rejected:** reusing the `aef` extension IRI for concepts (ties vocabulary identity to the file format), or a second AEF-only name.
- Still open in this inception: item 3 (strict and documents) and item 4 (terminalKind values).

### 2026-12-10 — Operator ruling on items 3 and 4
Operator, verbatim: "3 and 4 yes, accept your recommendations".
- **Item 3 (strict and documents), chose:** `--strict` keeps requiring object io (typeRef or aef:field) on every step; steps linked only to named documents do not satisfy it. Strict is not for document-only maps; 832's message now says "no object io; N documents are linked" and its AUTHORING says so. **Why:** documents are not objects; relaxing strict would make it unable to tell a map with no recorded data from one with typed data. **Rejected:** letting dataInput/OutputAssociation to a document count as io under strict.
- **Item 4 (terminalKind), chose:** terminalKind is a short closed list, `success` | `error`, saying whether the process ran to its end; the outcome in the source's own words (not-agreed, refused, parked, …) goes in `state`. **Why:** a run that ends "not agreed" succeeded as a process; making every business outcome a kind would leave the list open-ended. **Rejected:** adding parked / refused / not-agreed as terminalKind values.

## Decision

**Decision**: GO

**Rationale**: the operator ruled all four items on 2026-12-10 ("1 and 2 yes, accept your recommendations"; "3 and 4 yes, accept your recommendations"), recorded under ## Decisions. GO records AEF's part of the package agreement: the split (with sentence 2 reworded), the `aefo` namespace (`urn:aef:ontology:`), strict keeping object io, and terminalKind `success` | `error` with the outcome in `state`. No AEF build follows from items 1, 3 and 4 (832 documents and validates; the ontology agent carries the values); item 2 needs no AEF code until AEF maps point at AEF concepts.

Original filing rationale:

832 msg 5b86b7f7 (2026-12-10, their T-1593, group thread with 010 and AEF-ontology-agent). (1) Split wording proposed by 832: the ontology owns vocabulary and lookup; 832 owns the map FORMAT and its tools (designer, validator, authoring kit, mapping-standard text); each project owns its own maps; AEF owns the hook; mapping-standard Part II waits on AEF rulings and mapping v1.1 (io) is AEF's spec (T-4415). 832 records it in docs/aef-designer-integration-protocol.md as a third role once all three agree. (2) Namespace: http://anchorpoint.framework/aef/extensions is fixed in practice (designer and validator match on the IRI) but no text names an owner; '.framework' is not a delegated TLD; 832's view: AEF's own concepts (task, arc, decision, terms) should use a separate prefix and IRI owned by the vocabulary's owner. Both are sovereign: the operator decides. EXPLORING.

**Date**: 2026-12-10T22:08:01Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-10T22:08:01Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** the operator ruled all four items on 2026-12-10 ("1 and 2 yes, accept your recommendations"; "3 and 4 yes, accept your recommendations"), recorded under ## Decisions. GO records AEF's part of the package agreement: the split (with sentence 2 reworded), the `aefo` namespace (`urn:aef:ontology:`), strict keeping object io, and terminalKind `success` | `error` with the outcome in `state`. No AEF build follows from items 1, 3 and 4 (832 documents and validates; the ontology agent carries the values); item 2 needs no AEF code until AEF maps point at AEF concepts.

Original filing rationale:

832 msg 5b86b7f7 (2026-12-10, their T-1593, group thread with 010 and AEF-ontology-agent). (1) Split wording proposed by 832: the ontology owns vocabulary and lookup; 832 owns the map FORMAT and its tools (designer, validator, authoring kit, mapping-standard text); each project owns its own maps; AEF owns the hook; mapping-standard Part II waits on AEF rulings and mapping v1.1 (io) is AEF's spec (T-4415). 832 records it in docs/aef-designer-integration-protocol.md as a third role once all three agree. (2) Namespace: http://anchorpoint.framework/aef/extensions is fixed in practice (designer and validator match on the IRI) but no text names an owner; '.framework' is not a delegated TLD; 832's view: AEF's own concepts (task, arc, decision, terms) should use a separate prefix and IRI owned by the vocabulary's owner. Both are sovereign: the operator decides. EXPLORING.

### 2026-12-10T22:08:02Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Reason:** Inception decision in progress

### 2026-12-10T22:08:13Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-eca3aa6d
- **Timestamp:** 2026-12-10T22:08:15Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-af2b62d3
- **Timestamp:** 2026-12-10T22:08:15Z
- **Overall:** CONFIRMED
- **Claims:** 2

| Claim | Type | Status |
|-------|------|--------|
| `T-1593` | task | ✓ pass |
| `T-4415` | task | ✓ pass |
