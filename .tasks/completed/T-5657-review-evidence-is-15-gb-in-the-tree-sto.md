---
id: T-5657
name: "Review evidence is 1.5 GB in the tree: store it small and keep it small"
description: >
  Inception: Review evidence is 1.5 GB in the tree: store it small and keep it small

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-16
created: 2026-12-09T22:29:55Z
last_update: 2026-12-09T23:17:25Z
date_finished: 2026-12-09T23:17:25Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
bvp_scores_proposed:
  - ts: '2026-12-09T22:30:44Z'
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
  - ts: '2026-12-09T22:45:36Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=140,acs=4)
    rubric_sha: e4a00f38e801
---

# T-5657: Review evidence is 1.5 GB in the tree: store it small and keep it small

## Problem Statement

`.context/reviews` holds 1.5 GB of review evidence in the tree (3,567 PNG screenshots, 1,519 MB), 80 % of every
checkout's bytes (T-5648 measurement). Operator, 2026-12-09: "1.5 gig way to much, really can we not optimize
compression and make this structural?" Evidence is provenance: the verdict ledger records each evidence file's
sha256 and refuses a row whose evidence changed, so stored files cannot simply be rewritten in place.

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

- **IW-1: What is the evidence made of (types, duplicates, image dimensions), and how much would storing it smarter save (dedupe, re-encoding, size caps)?**
  confidence: 3
  disposition: answered
  rationale: measured 2026-12-09: 3,567 PNGs = 1,519 MB of 1,528; 1,282 byte-identical copies; WebP lossless = 24 % of PNG with identical pixels (60-shot sample); 856 MB added in the last 7 days. docs/reports/T-5657-review-evidence-size.md §IW-1.
- **IW-2: How can new evidence be kept small by structure (at capture and at commit), without breaking the verdict ledger's sha256 provenance of existing rows?**
  confidence: 2
  disposition: answered
  rationale: content-addressed store (one file per sha256, references per seat), WebP lossless written at capture by one encoder, tall pages segmented, a commit/audit gate on format and size; seat WebP support is the one risk, checked in slice 1 with a PNG-on-export fallback. Report §IW-2.
- **IW-3: What happens to the 1.5 GB already in the tree and in history?**
  confidence: 2
  disposition: answered
  rationale: option B recommended — lossless re-encode + dedupe into the store with an append-only old-sha → new-file mapping the verifier follows; tree to ~0.25 GB, all rows still verify; history untouched (Tier 0 to rewrite; consumers skip it since T-5655). Options A/C in report §IW-3.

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

**Rationale:** The 1.5 GB is three fixable wastes, none of which a reviewer needs: poor encoding (WebP lossless is 24 % of the PNG size with identical pixels), copies (1,282 byte-identical files, one per seat and run) and unreadably tall full-page shots. It is also urgent: 856 MB arrived in the last 7 days. Build, in order: (1) one evidence encoder and a content-addressed store (WebP lossless, one file per sha256), first checking that every reviewer seat reads WebP, with PNG-on-export as the fallback; (2) captures write through it and segment tall pages; (3) a commit/audit gate on format, per-file size and weekly volume; (4) option B for what exists: lossless re-encode + dedupe into the store with an append-only old-sha → new-file mapping the verifier follows, so every existing verdict still verifies and the tree drops to about 0.25 GB. History is left alone (rewriting it is Tier 0 and breaks bound revisions; consumers skip it since T-5655).

**Evidence:**
- docs/reports/T-5657-review-evidence-size.md — measurements (IW-1), structure (IW-2), options A/B/C for existing evidence (IW-3)
- 3,567 PNGs = 1,519 MB; 1,282 duplicate copies; sample: WebP lossless 24 %, WebP q80 64 %, JPEG q80 107 %
- Growth: 856 MB in 7 days, 1,379 MB in 30 days, first evidence 2026-10-01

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

**Rationale**: The 1.5 GB is three fixable wastes, none of which a reviewer needs: poor encoding (WebP lossless is 24 % of the PNG size with identical pixels), copies (1,282 byte-identical files, one per seat and run) and unreadably tall full-page shots. It is also urgent: 856 MB arrived in the last 7 days. Build, in order: (1) one evidence encoder and a content-addressed store (WebP lossless, one file per sha256), first checking that every reviewer seat reads WebP, with PNG-on-export as the fallback; (2) captures write through it and segment tall pages; (3) a commit/audit gate on format, per-file size and weekly volume; (4) option B for what exists: lossless re-encode + dedupe into the store with an append-only old-sha → new-file mapping the verifier follows, so every existing verdict still verifies and the tree drops to about 0.25 GB. History is left alone (rewriting it is Tier 0 and breaks bound revisions; consumers skip it since T-5655).

**Date**: 2026-12-09T23:17:24Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-09T22:30:40Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-09T23:17:24Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** The 1.5 GB is three fixable wastes, none of which a reviewer needs: poor encoding (WebP lossless is 24 % of the PNG size with identical pixels), copies (1,282 byte-identical files, one per seat and run) and unreadably tall full-page shots. It is also urgent: 856 MB arrived in the last 7 days. Build, in order: (1) one evidence encoder and a content-addressed store (WebP lossless, one file per sha256), first checking that every reviewer seat reads WebP, with PNG-on-export as the fallback; (2) captures write through it and segment tall pages; (3) a commit/audit gate on format, per-file size and weekly volume; (4) option B for what exists: lossless re-encode + dedupe into the store with an append-only old-sha → new-file mapping the verifier follows, so every existing verdict still verifies and the tree drops to about 0.25 GB. History is left alone (rewriting it is Tier 0 and breaks bound revisions; consumers skip it since T-5655).

### 2026-12-09T23:17:25Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-fa9e2ab1
- **Timestamp:** 2026-12-09T23:17:27Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-2
     - evidence: `IW-2 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-3af37ffe
- **Timestamp:** 2026-12-09T23:17:27Z
- **Overall:** CONFIRMED
- **Claims:** 1

| Claim | Type | Status |
|-------|------|--------|
| `T-5655` | task | ✓ pass |
