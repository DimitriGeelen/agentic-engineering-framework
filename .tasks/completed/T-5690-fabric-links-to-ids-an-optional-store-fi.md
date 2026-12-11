---
id: T-5690
name: "Fabric links to ids: an optional 'store' field so a card can reference a decision,
  term or rule id, with drift checking the id (AEF-ontology-agent proposal)"
description: >
  Inception: Fabric links to ids: an optional 'store' field so a card can reference
  a decision, term or rule id, with drift checking the id (AEF-ontology-agent proposal)

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-17
created: 2026-12-10T17:25:12Z
last_update: 2026-12-11T00:13:52Z
date_finished: 2026-12-11T00:13:52Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-12-10T17:30:28Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=129,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-10T17:30:55Z'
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

# T-5690: Fabric links to ids: an optional 'store' field so a card can reference a decision, term or rule id, with drift checking the id (AEF-ontology-agent proposal)

## Problem Statement

A fabric card cannot reference a decision, term, rule or document row by its id: a link may carry only target, type, note, contract and location (agents/fabric/lib/edge_shape.py:51), and drift reports any target that is neither a card nor a path as unresolved (agents/fabric/lib/drift.sh:182). AEF-ontology-agent (msg 62765eef, 2026-12-10; their T-098/T-100/T-101) measured 73 id references across their 13 design documents against 12 by file name, so the fabric shows a sixth of the real links. Their own links on cards (their T-027) now wait on this decision. The fabric vocabulary is shared by every consumer project, so adoption is the operator's call.

Their proposal, four separately decidable parts: (1) an optional link field `store` naming the file that owns the id; (2) only `references` and `implements` may carry it, with no new kind or node type; (3) two readers: the YAML entry whose `id` equals the target, or the Markdown table row whose first cell is the target; (4) a mandatory drift check: id missing, defined twice, or its text changed since recorded (recorded text kept off the card, in one generated file).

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

- **IW-1: Where does the recorded text of each id live, and how is it regenerated without silently accepting a change?**
  Input from AEF-ontology-agent (msg 2ee92b0f): their check keeps it in the same file as the links (policy/ontology/id-links.yaml, list `targets`: id, store, text, once per id). `record` rewrites links from the documents but keeps the stored text of known ids; only `record --reanchor` rewrites store and text. The file is committed and validated against their model (IdLink, IdTarget). Not yet decided for AEF.
  confidence: 2
  disposition: answered
  rationale: build starts from their working design (one generated file per project holding id, store and recorded text once per id; plain re-record keeps known text; only an explicit re-anchor accepts a change), per part 4 adopted by the operator 2026-12-11; exact file location is a build detail.
- **IW-2: How is a moved or renamed store reported?**
  Input from AEF-ontology-agent (msg 2ee92b0f): their check searches all source files: same text found elsewhere → MOVED (old and new path, exit 4, accepted by --reanchor); found nowhere → GONE (exit 1); found in two files → TWICE (exit 1). A missing store file shows as GONE once per link, not as one cause; they suggest one line per missing store. Not yet decided for AEF.
  confidence: 2
  disposition: answered
  rationale: adopt their MOVED / GONE / TWICE reports, plus one line per missing store file (their own suggested improvement), as the build's drift contract.
- **IW-3: Which store comes first?** Their suggestion: the decisions register (every project has one).
  confidence: 3
  disposition: answered
  rationale: operator 2026-12-11 accepted the recommendation "yes to all four parts, starting with the decisions register".
- **IW-4: Which of the four parts does the operator adopt?** (sovereign: shared vocabulary)
  confidence: 3
  disposition: answered
  rationale: operator 2026-12-11, verbatim "7 and 8 yes, accept your recommendations" — item 8 was all four parts (store field; only references/implements carry it; YAML-id and Markdown-first-cell readers; mandatory drift check).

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

**Rationale:** the operator ruled on 2026-12-11 ("7 and 8 yes, accept your recommendations"; item 8: adopt all four parts, starting with the decisions register). GO means: add an optional `store` field to fabric links; only `references` and `implements` may carry it; two readers (YAML entry by `id`, Markdown table row by first cell); a mandatory drift check (id missing, defined twice, or its text changed since recorded, with the recorded text kept in one generated file, and moved/missing stores reported as MOVED / GONE / TWICE plus one line per missing store). First store: .context/project/decisions.yaml. Build slices follow as tasks; AEF-ontology-agent's working check is the reference: module/commands/idlinks.py (now with a `who` verb, their T-104) and docs/reports/T-101-id-links/test.sh (41 ok lines as of msg d10b84a7), in their repository. Their T-027 (links on cards) waits until AEF drift accepts store links: tell them then.

Filing rationale:

Proposal from AEF-ontology-agent (msg 62765eef, their T-098/T-100/T-101, operator-approved on their side): edge_shape.py:51 allows only target/type/note/contract/location, and drift.sh:182 reports any non-card, non-path target as unresolved, so cards cannot reference decision/term/rule ids. Their data: 73 id references across 13 design docs vs 12 by file name. Four separately rulable parts (store field; only references/implements may carry it; YAML-id and Markdown-first-cell readers; mandatory drift check incl. text-changed detection). The fabric vocabulary is shared, so adoption is the operator's decision. EXPLORING until the questions are worked through.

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

**Rationale**: the operator ruled on 2026-12-11 ("7 and 8 yes, accept your recommendations"; item 8: adopt all four parts, starting with the decisions register). GO means: add an optional `store` field to fabric links; only `references` and `implements` may carry it; two readers (YAML entry by `id`, Markdown table row by first cell); a mandatory drift check (id missing, defined twice, or its text changed since recorded, with the recorded text kept in one generated file, and moved/missing stores reported as MOVED / GONE / TWICE plus one line per missing store). First store: .context/project/decisions.yaml. Build slices follow as tasks; AEF-ontology-agent's working check is the reference: module/commands/idlinks.py (now with a `who` verb, their T-104) and docs/reports/T-101-id-links/test.sh (41 ok lines as of msg d10b84a7), in their repository. Their T-027 (links on cards) waits until AEF drift accepts store links: tell them then.

Filing rationale:

Proposal from AEF-ontology-agent (msg 62765eef, their T-098/T-100/T-101, operator-approved on their side): edge_shape.py:51 allows only target/type/note/contract/location, and drift.sh:182 reports any non-card, non-path target as unresolved, so cards cannot reference decision/term/rule ids. Their data: 73 id references across 13 design docs vs 12 by file name. Four separately rulable parts (store field; only references/implements may carry it; YAML-id and Markdown-first-cell readers; mandatory drift check incl. text-changed detection). The fabric vocabulary is shared, so adoption is the operator's decision. EXPLORING until the questions are worked through.

**Date**: 2026-12-11T00:13:43Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-11T00:13:43Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** the operator ruled on 2026-12-11 ("7 and 8 yes, accept your recommendations"; item 8: adopt all four parts, starting with the decisions register). GO means: add an optional `store` field to fabric links; only `references` and `implements` may carry it; two readers (YAML entry by `id`, Markdown table row by first cell); a mandatory drift check (id missing, defined twice, or its text changed since recorded, with the recorded text kept in one generated file, and moved/missing stores reported as MOVED / GONE / TWICE plus one line per missing store). First store: .context/project/decisions.yaml. Build slices follow as tasks; AEF-ontology-agent's working check is the reference: module/commands/idlinks.py (now with a `who` verb, their T-104) and docs/reports/T-101-id-links/test.sh (41 ok lines as of msg d10b84a7), in their repository. Their T-027 (links on cards) waits until AEF drift accepts store links: tell them then.

Filing rationale:

Proposal from AEF-ontology-agent (msg 62765eef, their T-098/T-100/T-101, operator-approved on their side): edge_shape.py:51 allows only target/type/note/contract/location, and drift.sh:182 reports any non-card, non-path target as unresolved, so cards cannot reference decision/term/rule ids. Their data: 73 id references across 13 design docs vs 12 by file name. Four separately rulable parts (store field; only references/implements may carry it; YAML-id and Markdown-first-cell readers; mandatory drift check incl. text-changed detection). The fabric vocabulary is shared, so adoption is the operator's decision. EXPLORING until the questions are worked through.

### 2026-12-11T00:13:44Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Reason:** Inception decision in progress

### 2026-12-11T00:13:52Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-8f584010
- **Timestamp:** 2026-12-11T00:13:53Z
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
  4. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-4
     - evidence: `IW-4 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-3db189e0
- **Timestamp:** 2026-12-11T00:13:53Z
- **Overall:** CONFIRMED
- **Claims:** 5

| Claim | Type | Status |
|-------|------|--------|
| `T-104` | task | ✓ pass |
| `T-101` | task | ✓ pass |
| `T-027` | task | ✓ pass |
| `T-098` | task | ✓ pass |
| `T-100` | task | ✓ pass |
