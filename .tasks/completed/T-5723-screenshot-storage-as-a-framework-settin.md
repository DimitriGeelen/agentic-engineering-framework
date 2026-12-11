---
id: T-5723
name: "Screenshot storage as a framework setting (format, quality, scale): JPEG default
  for evidence and project captures? (117 proposal)"
description: >
  117-android-game-player (msg 208ef446, 2026-12-11, says on behalf of the operator;
  treated as a proposal): .framework.yaml keys SCREENSHOT_FORMAT (default jpg), SCREENSHOT_QUALITY
  (90-95), SCREENSHOT_SCALE (1.0), read by a helper that tools use when persisting
  screenshots, incl. Visual Verification evidence; per-purpose override (png for pixel-exact
  diffs). Their measurement: JPEG q95 3.5x smaller than PNG, q90 4.8x but OCR lost
  digit reads on game fonts. Their reference code: config/screenshots.yaml, runtime/shots.py
  (save/find by stem), tools/compact_captures.py (convert with decode check). Our
  side: fw audit WARNs review evidence over budget (2026-W50 206 MB vs 100 MB, EVIDENCE_WEEKLY_BUDGET_MB);
  fw ux shots writes PNG. Questions: does JPEG at q90-95 keep review seats' verdicts
  reliable (text in screenshots, crop steps); evidence hashes and existing ledger
  rows reference .png paths; which writers (fw ux shots, judge evidence store, Playwright)
  would read the setting.

status: work-completed
workflow_type: inception
owner: human
horizon: null
tags: []
components: []
related_tasks: []
waiting_on: agent
revisit_at: 2026-12-18
created: 2026-12-11T12:53:52Z
last_update: 2026-12-11T15:45:33Z
date_finished: 2026-12-11T15:45:33Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-12-11T13:00:40Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=113,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-11T13:01:22Z'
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

# T-5723: Screenshot storage as a framework setting (format, quality, scale): JPEG default for evidence and project captures? (117 proposal)

## Problem Statement

<!-- What problem are we exploring? For whom? Why now? -->
**Origin confirmed by the operator (2026-12-11, in session):** "it came from me. It doesn't have to be JPEG, it can be in any other format, but 4 gigs for this session is a lot ... if there's a way to make it more efficient." The question is efficiency, not a format.

**AEF measurement (2026-12-11, 19 random Watchtower captures from .context/visual, encoded in memory):** PNG as stored 1.8 MB; WebP lossless 0.6 MB (2.9x smaller, pixel-identical); WebP q90 1.2 MB (1.5x); JPEG q95 3.0 MB and q90 2.3 MB (LARGER than PNG: UI text and flat colour suit lossless coders, JPEG suits photographic frames like 117's). Store census: 848 PNG, 297 MB; 112 captures taller than 4000 px hold 224 MB (~75%); one sample was 95 Mpx and above WebP's 16383 px limit. On disk: .context/visual 303 MB PNG, .context/working/judge-evidence 298 MB PNG (both untracked, never cleaned), .context/reviews/evidence 271 MB already content-addressed WebP blobs. Direction to weigh: (1) format per content kind (UI: WebP lossless; photographic: lossy JPEG/WebP; PNG for pixel diffs), (2) element crop by default, full-page on request (T-4958 crop step exists), (3) retention: after close keep only the evidence-store copy.

**117 data (msg 37cb6e06, 2026-12-11):** 12 game-UI frames (2400x1080, small outlined font), tesseract PNG vs JPEG: q90 lost header digits (gold number dropped on 4/5), q95 chosen (3.5x smaller), q97 matched PNG on all 5; label words identical at every quality. A VLM reader was unaffected (theirs already gets JPEG q85). Archive: 3346 files, 0 verify failures, 4.45 GB -> 1.32 GB. Hash/ledger carry-over handled by stem lookup (find tries .jpg/.jpeg/.png/.webp) plus rewriting manifest names after verified conversion; old hashes not needed there (ours differ: the verdict ledger hashes evidence files, so existing rows must keep resolving). Reusable code, their repo: runtime/shots.py, tools/compact_captures.py, config/screenshots.yaml, tests/test_shots.py.

## Assumptions

<!-- Key assumptions to test. Register with: fw assumption add "Statement" --task T-XXX -->

## Open Questions

- **IW-1: Which storage format (and quality) per content kind keeps screenshots readable to review seats and OCR while cutting size most: UI captures vs photographic/game frames vs pixel-exact diffs?**
  confidence: 2
  disposition: answered
  rationale: measured 2026-12-11: UI captures WebP lossless 2.9x smaller than PNG and pixel-identical, JPEG larger than PNG; game frames (117) JPEG q97 matches PNG OCR, q90 loses digits; three outside seats agree (report §Outside consultation). Lossy quality per project set by an OCR gate. Built in T-5726.
- **IW-2: How much do capture shape (crop by default, full-page only on request; very tall pages) and retention (delete raw captures and working copies after close) save, compared with format alone?**
  confidence: 2
  disposition: answered
  rationale: census: 112 tall captures = 224 of 297 MB; raw + working copies ~600 of ~870 MB on disk and never cleaned; codex/opencode rank retention > crop > format for AEF, mistral crop first; all agree format is the whole win for 117. Built in T-5724 (retention) and T-5725 (shape).
- **IW-3: How does a format change or retention sweep coexist with the append-only evidence ledger, whose rows record the SHA-256 of each evidence file?**
  confidence: 2
  disposition: answered
  rationale: all three seats: never re-encode a recorded file; new format at write time only; resolve evidence by hash and magic bytes; retention traces every citing row/active review and re-verifies kept blobs before deleting, with grace period and sweep log (report §Outside consultation).
- **IW-4: What is the setting's shape for every project (keys, defaults, per-purpose override) and which writers read it (fw ux shots, judge evidence store, project tools)?**
  confidence: 1
  disposition: answered
  rationale: one registry setting (format/quality/scale, per-purpose override), default lossless WebP for UI; writers: fw ux shots and the judge evidence store first; project tools read it via fw config get. Exact keys decided in T-5726.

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

**Rationale:** Screenshot storage is several times larger than it needs to be (117: 4.2 GB in one session; here ~870 MB, never cleaned). Three levers, each measured and checked by three outside seats: reference-aware retention (largest saving here, no ledger risk), capture shape (tall pages hold ~75% of capture bytes), and format (lossless WebP 2.9x smaller for UI; lossy per project behind an OCR gate). Recorded evidence is never re-encoded. Operator already said go (2026-12-11, verbatim "go ahead with the three build slices"); build slices T-5724, T-5725, T-5726.

**Evidence:**
- docs/reports/T-5723-screenshot-storage.md (measurements, 117 data, outside consultation synthesis)
- Outside seats: codex, opencode, mistral-vibe via fw review isolated-run; costs logged (.context/costs/reviews.jsonl)

## Decisions

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

### 2026-12-11 — operator: build all three slices
- **Chose:** retention (T-5724), capture shape (T-5725), format (T-5726), in that order. Operator, verbatim: "go ahead with the three build slices".
- **Why:** each lever is measured; retention saves most here with no ledger risk, format is the whole win for capture-heavy projects.
- **Rejected:** format-only (JPEG everywhere: larger than PNG on UI captures); re-encoding recorded evidence (breaks ledger hashes).

## Decision

**Decision**: GO

**Rationale**: Screenshot storage is several times larger than it needs to be (117: 4.2 GB in one session; here ~870 MB, never cleaned). Three levers, each measured and checked by three outside seats: reference-aware retention (largest saving here, no ledger risk), capture shape (tall pages hold ~75% of capture bytes), and format (lossless WebP 2.9x smaller for UI; lossy per project behind an OCR gate). Recorded evidence is never re-encoded. Operator already said go (2026-12-11, verbatim "go ahead with the three build slices"); build slices T-5724, T-5725, T-5726.

**Date**: 2026-12-11T15:45:32Z

## Updates

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-12-11T15:28:33Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Change:** horizon: next → now (auto-sync)

### 2026-12-11T15:45:32Z — inception-decision [inception-workflow]
- **Action:** Recorded inception decision
- **Decision:** GO
- **Rationale:** Screenshot storage is several times larger than it needs to be (117: 4.2 GB in one session; here ~870 MB, never cleaned). Three levers, each measured and checked by three outside seats: reference-aware retention (largest saving here, no ledger risk), capture shape (tall pages hold ~75% of capture bytes), and format (lossless WebP 2.9x smaller for UI; lossy per project behind an OCR gate). Recorded evidence is never re-encoded. Operator already said go (2026-12-11, verbatim "go ahead with the three build slices"); build slices T-5724, T-5725, T-5726.

### 2026-12-11T15:45:33Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Inception decision: GO

## Reviewer Verdict (v1.5)

- **Scan ID:** R-53d8bada
- **Timestamp:** 2026-12-11T15:45:35Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Verification-level findings:**

  1. **disposition-incomplete** (partial, heuristic) @ ## Open Questions: IW-3
     - evidence: `IW-3 disposition='answered' but rationale has no evidence citation (T-NNNN, file:line, docs/reports/, G-/L-/D-id, dialogue-log, or commit hash)`

## Recommendation Verdict (v1.0)

- **Scan ID:** RC-2ab8be89
- **Timestamp:** 2026-12-11T15:45:35Z
- **Overall:** CONFIRMED
- **Claims:** 3

| Claim | Type | Status |
|-------|------|--------|
| `T-5724` | task | ✓ pass |
| `T-5725` | task | ✓ pass |
| `T-5726` | task | ✓ pass |
