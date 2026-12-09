---
id: T-5629
name: "Publishing a map with an off-page link to a missing workflow silently creates
  a human-owned task"
description: >
  aef-greenfield-test be.105 report (msg 2bd08aaa): publishing a corpus map whose
  off-page link names a workflow id that no longer exists created a human-owned task
  file (their T-2571, a 'ghost') during the save, with nothing in the save response;
  they only saw it via fw doctor's 'Untracked task files' line. Find the save path
  that materialises a task from an off-page link, then either refuse the save naming
  the dangling link, or at least print the created task id and why in the save response
  (no silent side effect, D2). Tests: a dangling off-page link is reported at save
  time; no task file appears without a printed line.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: []
components: [tools/corpus_spec.py, web/blueprints/designer_api.py]
related_tasks: []
# write_set:                      # T-3512: optional — globs (relative to PROJECT_ROOT)
#                                 # naming the files this task intends to write. Declared
#                                 # at CAPTURE, unlike components: which the framework
#                                 # resolves from git history at close. Feeds TWO things:
#                                 #   1. `fw write-set check T-A T-B` — without it the
#                                 #      comparison has nothing to compare and every real
#                                 #      pair exits 2 (undecidable). 0 of 3032 tasks
#                                 #      declared it, so that gate has never had an input.
#                                 #   2. BVP blast_radius before close — the 0.6-weighted
#                                 #      cost term, unavailable for 85% of rankable tasks
#                                 #      because components: only exists once the task is
#                                 #      finished (T-3471).
#                                 # Example: write_set: ["lib/bvp.sh", "tests/unit/t*_bvp*"]
#                                 # An EMPTY list is a real declaration ("writes nothing"),
#                                 # which is not the same as omitting the field. Omitted
#                                 # means unknown, and unknown must never score as cheap.
# arc_id:                         # T-1849: optional — slug (e.g. "arc-grooming") OR arc-NNN (e.g. "arc-005")
#                                 # When set, must resolve to .context/arcs/<id>.yaml; PreToolUse hook
#                                 # (check-arc-id) blocks save under agent control if it doesn't resolve.
#                                 # Empty/missing → unassigned (allowed). See CLAUDE.md §Task System.
# demo_target: true               # T-2286: optional — marks task as reserved for an orchestrated demo
#                                 # worker (e.g. arc-010 HM-A dispatches via mcp__fw__work_on). When set,
#                                 # `fw work-on T-XXX` refuses unless --i-am-demo-orchestrator (CLI) or
#                                 # FW_I_AM_DEMO_ORCHESTRATOR=1 (env) is passed. Prevents the parent
#                                 # session from consuming the captured→started-work transition the demo
#                                 # worker expects to drive. Origin OBS-057.
created: 2026-12-07T22:27:03Z
last_update: 2026-12-09T14:13:23Z
date_finished: 2026-12-09T14:13:23Z
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── BVP scoring fields (T-1918, arc-006). See docs/reports/T-1915-bvp-inception.md for semantics. ──
# bvp_scores:                     # confirmed per-driver scores 0-5, set by `fw bvp confirm` (T-1924).
#                                 # Sovereignty boundary — only set after human or agent confirmation.
#                                 # Shape: {D1: <int 0-5>, D2: <int 0-5>, D3: <int 0-5>, D4: <int 0-5>, [<free-driver-id>: <int>]...}
# bvp_scores_proposed:            # estimator-proposed scores (T-1922 worker). Persists when ≥2 delta
#                                 # from bvp_scores: on any driver (M3 v2-delta). Shape: list of timestamped entries.
# cost_estimate:                  # F8 composite: 0.6×blast_radius + 0.3×tier + 0.1×effort.
#                                 # Q2 fallback: T-shirt S/M/L/XL mapped to 2/4/6/8 when blast_radius is not yet computable.
cost_estimate_proposed:
  - ts: '2026-12-07T22:45:28Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? 
      (no-components-no-fabric-paths-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=303,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-08T23:00:26Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (6-fabric-paths, 727-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=348,acs=8)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-07T22:46:02Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 0
      D2: 0
      D3: 0
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=0 (no-signal); D2=0 (no-signal); D3=0 (no-signal); D4=0 
      (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 (no-signal); F3=0 
      (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-08T23:00:51Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 1
      D2: 0
      D3: 0
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=1 (body:fix-without-learning); D2=0 (no-signal); D3=0 
      (no-signal); D4=0 (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 
      (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-5629: Publishing a map with an off-page link to a missing workflow silently creates a human-owned task

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** aef-greenfield-test, be.105 (msg 2bd08aaa): saving a corpus map whose off-page link names a workflow id that no longer exists created a human-owned task file (their T-2571 "ghost") during the save. The save response said nothing; they found it only through `fw doctor`'s "Untracked task files" line.

**Problem / hypothesis:** The task is created on purpose. `POST /api/save` (`web/blueprints/designer_api.py:save`) calls `sync_project_refs`, which records every off-page link to a workflow that does not exist as a "ghost" in the pending-ref registry (T-2574), and then `mint_ghost_tasks` (`web/designer_registry.py`, T-2577, operator sketch "in parallel create a task to document the workflow"), which runs `fw task create --owner human --horizon later` with `FW_TASK_ORIGIN=designer-ghost` for every ghost without a task. The behaviour is intended; the defect is that it is silent: `mint_ghost_tasks` builds a `minted` list but the save discards it and returns only `{ok, v}`, and the dangling links are not named either.

**Goal:** No silent side effect (D2): keep the placeholder task, but make the save say what it did.

**Expected outcome:** The save JSON carries `dangling_links` (each ghost this map references: workflow name/uuid, node, task id) and `created_tasks` (task ids minted by this save, with the link that caused each) and a one-line `message` naming both, so the caller learns of the new task at save time. A clean save keeps its `{ok, v}` shape. `fw corpus prove` prints the message. The designer page itself is the vendored 832 bundle (read-only here, `web/blueprints/designer.py` header): it shows only "Saved vN", so surfacing `message` in the editor UI is an upstream change in 832-Workflow-designer.

## Acceptance Criteria

### Agent
- [x] Root cause found by reading code and written in Context (deliberate ghost minting, response discarded the result)
- [x] `mint_ghost_tasks` already returns the minted list; the save now uses it (it discarded it)
- [x] `POST /api/save` with a fixture map holding a dangling off-page link returns `created_tasks` naming the minted task id, `dangling_links` naming the link, and a `message` naming both; a clean map keeps `{ok, v}` exactly
- [x] New tests (4, `tests/web/test_t5629_save_reports_ghosts.py`) fail on the old code and pass on the new; existing designer web tests stay green (105 passed)
- [x] Watchtower restarted and current; vendor sync clean for this task

### Human
- [x] [REVIEW] The designer editor still renders and saves after the change (the save reply gained fields only): editor and Save controls render unchanged at 1024, 1440 and 1920, with no layout break and no console error that the change introduced
  **Restated:** 2026-12-09, accepting V-20261207-a398be59; was: [REVIEW] The designer editor still renders and saves after the change (the save reply gained fields only)
  **Steps:**
  1. Open http://192.168.10.107:3000/designer and load any map in the editor
  2. Check the editor canvas and the "Save" / "Save to project" controls render as before, at 1024, 1440 and 1920 wide
  3. Compare with the shots in `.context/visual/T-5629/designer-editor@{1024,1440,1920}.png`
  **Expected:** Editor and Save controls render unchanged; no layout break or console error
  **If not:** Note the width and control that differs; the change is in web/blueprints/designer_api.py (reply fields only)
  **Evidence (2026-12-09, answers codex amber V-20261209-e801257a):** two throwaway servers, each a plain
  `git archive` extract run as its own project (BEFORE = `bb23583f5^` on localhost:3611, AFTER = `HEAD` on
  localhost:3612), headless Playwright at 1440 wide, every console message and every HTTP >= 400 / failed request
  recorded. Full log: `.context/working/judge-evidence/T-5629/05-console-before-after.json`.

  | route | before 404s | after 404s | new errors |
  |-------|-------------|------------|------------|
  | /designer (redirects to /designer/app?browse=1) | `/api/instances?template=investigate`, `/api/field-profile` | same two | none |
  | /designer/app | `/api/instances?template=investigate`, `/api/field-profile` | same two | none |
  | /designer/app with a map loaded (aef-task-lifecycle v4) | `/api/field-profile` | same | none |
  | same, after selecting a step | `/api/field-profile`, `/api/field-suggestions` | same two | none |

  The only console messages on either server are those 404s ("Failed to load resource ... 404"); no page error.
  So both 404s on each editor route predate bb23583f5 and are unchanged by it.
  Save + reload on AFTER: opened aef-task-lifecycle v4, renamed step `tl_create` "create the task" to
  "create the task EDITED" in Properties (`.context/working/judge-evidence/T-5629/05-after-edited-before-save.png`),
  clicked "Save to project", entered a note (`.context/working/judge-evidence/T-5629/05b-after-save-note-modal.png`);
  `/api/save` replied HTTP 200 `{"ok": true, "v": 5}` (clean map: exactly `{ok, v}`). A fresh page on v5 shows the
  renamed step on the canvas and in the Name field, with the toolbar badge at v5
  (`.context/working/judge-evidence/T-5629/06-after-reloaded-saved-version.png`). Note: an unencoded
  `?load=/api/version?id=X&v=N` link drops `&v=N` (it becomes a parameter of /designer/app) and opens the latest
  version; these runs URL-encode the load value.

<!-- Criteria requiring human verification (UI/UX, subjective quality). Not blocking.
     Remove this section if all criteria are agent-verifiable.
     Each criterion MUST include Steps/Expected/If-not so the human can act without guessing.

     ── Prefix routing (T-1811, T-1878): default to [REVIEWER] if Expected is grep-able ──
     If your Expected clause is grep-able / file-exists / structural (a deterministic
     shell check), prefer [REVIEWER] — that AC should be an Agent AC with the reviewer
     command in `## Verification` instead of a Human AC here. Only keep [REVIEW] if
     verification genuinely needs human taste (tone, feel, layout rhythm).
     See CLAUDE.md §AC Classification Guidance for the conversion rule.

     [REVIEW] example (genuine human judgment):
       - [ ] [REVIEW] Dashboard renders correctly
         **Steps:**
         1. Open https://example.com/dashboard in browser
         2. Verify all panels load within 2 seconds
         3. Check browser console for errors
         **Expected:** All panels visible, no console errors
         **If not:** Screenshot the broken panel and note the console error

     [REVIEWER] example (static-scan-verifiable — convert to Agent AC + Verification):
       - [ ] [REVIEWER] Block message names both bypass mechanisms
         **Steps:**
         1. Run `bin/fw reviewer T-XXX`
         **Expected:** Verdict: PASS; no findings on `block-message-completeness`
         **If not:** Inspect hook block-message string and add missing mechanism
       Conversion: this AC should be moved to ### Agent and
       `bin/fw reviewer T-XXX 2>&1 | grep -q "Overall:.*PASS"` added to ## Verification.
-->

<!--
  Render-touching build tasks (web/templates, web/static, web/blueprints, web/shared.py,
  web/app.py …) add a section headed "Visual Verification" (level-2 heading) after
  Verification, with one checklist table — the check-visual-verification gate reads it
  at commit time (T-4213; T-4202 GO):

    | state | control | 1024 | 1440 | 1920 | note |
    |-------|---------|------|------|------|------|
    | toolbar | Load | ok | ok | ok | |

  Cells: ok / clipped / hidden / overlap / unreachable (non-ok needs a note). Each
  listed state needs screenshots at every UX_SHOT_WIDTHS width:
  fw ux shots <T-ID> <state>=<URL>. This comment is inert: the gate ignores it.
-->
  **Reviewer verdict:** green V-20261209-791697db — reviewer-judge-t-5629-r5-antigravity-fix-b1a45e587458:antigravity (rung rung-5-panel:antigravity), digest f7efd0f07226; dispatch judge-t-5629-r5-antigravity-fix-b1a45e587458; evidence: .context/reviews/evidence/T-5629/AC1-judge-t-5629-r5-antigravity-fix-b1a45e587458.md, .context/reviews/evidence/T-5629/01-designer-judge-t-5629-r5-antigravity-fix-b1a45e587458.png, .context/reviews/evidence/T-5629/02-designer-app-judge-t-5629-r5-antigravity-fix-b1a45e587458.png, .context/reviews/evidence/T-5629/03-designer-ghosts-judge-t-5629-r5-antigravity-fix-b1a45e587458.png, .context/reviews/evidence/T-5629/04-designer-corpus-judge-t-5629-r5-antigravity-fix-b1a45e587458.png, .context/reviews/evidence/T-5629/designer-editor@1024-judge-t-5629-r5-antigravity-fix-b1a45e587458.png, .context/reviews/evidence/T-5629/designer-editor@1440-judge-t-5629-r5-antigravity-fix-b1a45e587458.png, .context/reviews/evidence/T-5629/designer-editor@1920-judge-t-5629-r5-antigravity-fix-b1a45e587458.png; ledger .context/reviews/verdicts.jsonl

## Verification

<!-- T-4906: guidance is an HTML comment so GitHub does not render its `#` lines as
     headings; the completion gate strips HTML comments before running anything.
     Write your commands BELOW this comment, one per line.
# Shell commands that MUST pass before work-completed. One per line.
# Lines starting with # are comments (skipped). Empty lines ignored.
# The completion gate runs each command — if any exits non-zero, completion is blocked.
# End a line with `# needs: fixture` if it must not be re-run unattended later by the audit (CTL-013, verify-queue); the gate still runs it (T-5268).
# Build/refactor/decommission tasks with NO command here are refused. If nothing can be
# run, add the line `# verification: none — <why nothing can be run>`; it is serviced
# (queued for review: add a check / other evidence / accept). See docs/reports/T-4024-servicing-loop.md.
#
# Toolchain hint (L-291): if you edited *.vbproj/*.csproj/*.xaml add `dotnet build`;
# *.go → `go build ./...`; Cargo.toml → `cargo check`; tsconfig.json → `tsc --noEmit`;
# pom.xml → `mvn -q compile`. P-011 runs only what you write — broken builds slip
# past otherwise (origin: 003-NTB-ATC-Plugin T-077, broken WPF DLL on master 5 days).
#
# ── Mutable-corpus anchor (T-3326) ────────────────────────────────────────────
# Do NOT anchor a verification line (or a unit test it runs) to MUTABLE corpus
# state — an exact live count, or a grep of live `fw audit`/`fw doctor` output
# for a specific corpus entity (a named arc, a task count, a census number).
# The corpus moves under the check, and the line rots: it goes red (or vanishes
# its pattern) for reasons unrelated to the code under test, blocking closes.
# Pin the INVARIANT (categories sum, count > 0, property holds) or run the code
# against a COMMITTED FIXTURE — never the live count or a live-audit line.
# Origin: T-2969 line grepping live audit for one arc's status; T-2871's census
# test pinning exact live counts (56→74 files) — both blocked closes (OBS-377).
#
# ── Pipefail/SIGPIPE: grepping a command's output (L-387, T-2090, T-2743, T-2738) ──
#
# THE DEFAULT — redirect to a file, then grep the file:
#     cmd > /tmp/.out 2>&1 && grep -q "PATTERN" /tmp/.out
#     curl -sf "$(bin/fw watchtower url)/page" -o /tmp/.out && grep -q "PAT" /tmp/.out
# Correct at any output size, and `&&` keeps the PRODUCING command's exit code in
# the verdict. Reach for this first; the alternative below is the special case.
#
# Why not `cmd | grep -q PAT` (L-387): P-011 runs each line with PIPEFAIL LIVE
# (errexit is not — see below). When grep matches it exits and closes stdin while cmd is still
# writing, cmd takes SIGPIPE, the pipeline exits 141 — verification "fails" with
# the pattern present. Captured 4× (T-1716, T-1838, T-1862, T-1863).
#
# THE EXCEPTION — capture first, grep the capture with a HERE-STRING:
#     out=$(cmd 2>&1); grep -q "PATTERN" <<<"$out"
# No pipe, so no SIGPIPE at any size. Do NOT write `echo "$out" | grep -q PAT`:
# it is not safe "below 64 KB" as this file used to say (T-4921, 832 T-1340). The
# builtin writes a multi-line value line by line, so grep -q can exit before the
# last write at ANY size (measured 4 in 3,000 for a 40-line value), and above the
# pipe buffer it fails every time (T-2743: 146,366-byte page, 3/3). In a gate that
# allows on "no match" that is a fail-OPEN (T-4920: the Tier 0 pre-filter).
# The capture still discards cmd's exit code, so a 404 yields an empty capture that
# grep merely fails to match rather than a failed line — prefer THE DEFAULT above.
#
# TEST RUNNERS need a guard either way (T-2738). `set -e` is suppressed inside the
# `if` condition the gate runs each line in, so in `cmd1; cmd2` only cmd2 is the
# verdict — and the pass marker you grep for survives a partial failure: a suite
# printing "3 failed, 9 passed" satisfies `grep -q "9 passed"`, and generalising
# to `grep -qE "[0-9]+ passed"` matches the same output. Keep the exit code:
#     python3 -m pytest <file> -q > /tmp/.out 2>&1 && grep -q passed /tmp/.out
# or add the guard the exit code used to supply:
#     out=$(python3 -m pytest <file> -q 2>&1); grep -q passed <<<"$out" && ! grep -q failed <<<"$out"
#     out=$(bats <file> 2>&1); grep -q '^ok 1 ' <<<"$out" && ! grep -q '^not ok' <<<"$out"
# The close gate refuses the unguarded form. Bypass: FW_ALLOW_UNJUDGED_TEST_RUN=1.
#
# ── A SKIPPED BATS TEST REPORTS `ok` (T-3217) ─────────────────────────────────
#
# `! grep -q "^not ok"` does NOT mean the suite ran. Bats emits a skip as
#     ok 6 <name> # skip <reason>
# which is not a `not ok`, so the gate passes and the report says ok while the
# thing the test covers was measured NOWHERE. Origin: T-3213 guarded a test with
# `[ "$(id -u)" -eq 0 ] && skip` — the suite runs as root here and in CI, so it
# skipped on every run that mattered, for as long as it existed.
#
# Add a skip clause to any bats verification line. `# skip` is the marker bats
# writes; counting it is the whole check:
#     timeout 300 bats <file> > /tmp/.out 2>&1 && ! grep -q "^not ok" /tmp/.out
#     test "$(grep -c '# skip' /tmp/.out)" -eq 0
# Two lines, because they answer different questions — "did anything fail" and
# "did everything run". If some skips are legitimate on your host (an optional
# dependency is genuinely absent), assert the COUNT you expect rather than zero,
# and say in the task why that number is right.
#
# Corpus-wide, the same check runs from `bin/fw test lint`
# (tools/bats-silent-skip-lint.py): static mode flags guards that are fixed for
# a deployment rather than probing an optional dependency, and `--tap FILE`
# reports the skips a real run actually fired.
#
# REHEARSING A LINE BY HAND DOES NOT REHEARSE THE GATE (T-2743). Your interactive
# shell has no pipefail. A line has returned 0 by hand and 141 under P-011, from
# the same directory, the same second. To rehearse for real:
#     bash -c 'set -o pipefail; <your verification line>'
#
# NOTE THE MISSING `-e` — it is not a typo (T-3203). This file used to prescribe
# `set -eo pipefail` here, which is NOT the gate: it adds errexit the gate does
# not have, so it FAILS lines the gate PASSES. Measured, 10 lines, 3 diverged:
#     line                            gate    set -eo (old)   set -o (this)
#     false; true                     PASS    FAIL  wrong     PASS  ok
#     cd /nonexistent; echo ok        PASS    FAIL  wrong     PASS  ok
#     grep -q MISS file; true         PASS    FAIL  wrong     PASS  ok
# The divergence is one-directional and that is the trap: the old rehearsal only
# ever fails lines the gate accepts, so it produces false REDS, and an author
# who "fixes" a line to satisfy it is fixing something that was never broken —
# while the line that actually is broken (`cmd1; cmd2` where cmd1 fails) passes
# both. Re-derive rather than trust this table — it is pinned, not asserted:
#     bats tests/unit/t3203_p011_gate_semantics.bats
#
# ── `cmd1; cmd2` IS JUDGED ONLY ON cmd2 (T-3203) ──────────────────────────────
#
# The gate runs each line as the CONDITION of an `if` (update-task.sh:1215), and
# POSIX suppresses errexit for a compound command in an `if` condition — through
# the subshell. So pipefail applies and `set -e` does not, and in a sequence only
# the LAST command's status reaches the verdict. `cd /nonexistent; echo ok` passes.
# 2,644 of 10,997 verification lines in this corpus contain `;` (re-derive with
# the query in docs/reports/T-3203-p011-gate-semantics.md).
#
# SAFE SHAPES — both verified biting, each against a passing control:
#   A. one command whose own status is the verdict (prefer this):
#        out=$(cmd 2>&1); echo "$out" | grep -q PAT && ! echo "$out" | grep -q BAD
#      the leading assignments are setup; the trailing `&&` chain is the verdict.
#   B. an explicit sub-shell, whose errexit the outer `if` cannot reach into:
#        bash -c 'set -eo pipefail; cmd1; cmd2'
#      use when you genuinely need every command in the sequence to count.
#
# The rule of thumb: put the assertion LAST, and make sure it is an assertion.
#
# Enforcement-baseline hint (L-398, T-1886): if you edited `.claude/settings.json`
# (added/removed/reorganised hooks), add `bin/fw enforcement baseline` to your
# Verification block. Otherwise the canonical hash diverges and `fw doctor`
# reports a FAIL ("Enforcement baseline CHANGED") that accumulates silently.
# Origin: T-1849/T-1730/T-1731 each added a legitimate hook without refreshing
# the baseline — FAIL sat for multiple sessions until T-1886 cleaned up.
#
# Vendored-path hint (T-3236, T-4419): if you edited bin/fw, lib/, agents/, policy/,
# web/, tools/ or .tasks/templates/, run `bin/fw vendor self` and add
#     bin/fw vendor self --check --task T-XXXX
# (your own task id). It checks only the files your commits changed, so another
# worker's uncommitted edit does not block your close; that drift is listed as
# "in flight, not this task". The whole-tree `--check` stays for audit/pre-push.
-->
python3 -m pytest tests/web/test_t5629_save_reports_ghosts.py tests/web/test_designer_ghost_minting.py tests/web/test_designer_registry_ghosts.py tests/web/test_designer_api_save_gate.py -q > /tmp/.t5629 2>&1; grep -q " passed" /tmp/.t5629 && ! grep -qE "[0-9]+ (failed|error)" /tmp/.t5629
python3 -c "import ast; ast.parse(open('tools/corpus_spec.py').read())"
bin/fw watchtower current
bin/fw vendor self --check --task T-5629

## Visual Verification

JSON-only change: `/api/save` gains fields; the vendored editor (0.55.0-be.1) reads only `ok`/`v`, so the page is unchanged. Shots confirm the editor and its Save controls still render (`.context/visual/T-5629/designer-editor@{1024,1440,1920}.png`).

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| designer-editor | Save to project | ok | ok | ok | unchanged; response text not shown by the vendored editor (upstream) |
| designer-editor | Save | ok | ok | ok | |

Re-shot 2026-12-08 with a map loaded (`/designer/app?load=/api/version?id=aef-task-lifecycle&v=4`, the Open-project
modal closed), after a Watchtower restart on a build containing bb23583f5. Answers to the first reviewer's amber:
- **The two 404s are by design and predate this change.** A browser network trace of /designer shows exactly two:
  `GET /api/instances?template=investigate` (the route exists, web/blueprints/designer_api.py:454; only the
  aef-task-lifecycle map has instances, T-4831) and `GET /api/field-profile` (no such feature in AEF; the designer
  contract is "absent = 404, the client hides it", designer_api.py:1-9). Neither route is touched by bb23583f5, which
  changes only save()'s JSON reply.
- **A save working** is shown by tests rather than a click on a real map (a real save writes a new map version into
  the project): `tests/web/test_t5629_save_reports_ghosts.py` posts to the real `/api/save` and asserts the reply
  (clean save `{ok, v}`; dangling link adds `dangling_links`, `created_tasks`, `message`); 9/9 with the designer thumbs test.

## RCA

<!-- REQUIRED for bug-class tasks (workflow_type=build with bug-tag, OR title matches
     fix/bug/rca/broken/crash/error/regression/fail/hotfix).
     Non-bug-class tasks may leave this section empty or remove it.

     For bug-class, fill in:
       **Symptom:** what was observed (the user-facing manifestation).
       **Root cause:** the specific structural/logical gap — not "the code was wrong".
       **Why structurally allowed:** what in the framework/code/tooling let this go undetected.
       **Prevention:** what catches the next instance (test/lint/gate/doc/learning) — distinct from the fix itself.

     The completion gate (T-1550, G-019) blocks --status work-completed when
     bug-class AND this section is empty/template-only. Use --skip-rca to bypass (logged).
-->
**Symptom:** A consumer saved a map with an off-page link to a deleted workflow; a human-owned task file appeared, and the save said only `{ok, v}`. Found days later through `fw doctor`'s "Untracked task files" line.

**Root cause:** Task creation is deliberate (T-2577: save-time documentation task for each ghost, operator sketch "in parallel create a task to document the workflow"). `mint_ghost_tasks` returns the tasks it created, but `designer_api.save` called it for its side effect only and dropped the return value, and never named the dangling link. A write with a side effect returned no trace of it (D2 reliability: no silent side effects).

**Why structurally allowed:** The T-2577 tests checked that minting happens and that the save survives a failed mint, never what the save tells its caller. Two older tests pinned a clean save's response to exactly `{ok, v}`, so nothing asked for more. The editor UI is a vendored 832 bundle that reads only `ok` and `v`.

**Prevention:** `tests/web/test_t5629_save_reports_ghosts.py` pins the response: a save that mints names the task and link (`created_tasks`, `dangling_links`, `message`), a re-save names the existing task, a failed mint still names the link, and a clean save keeps `{ok, v}`. The UI side (show `message` after "Saved vN") is an upstream 832 change, named for the parent to route.

## Evolution

<!-- REQUIRED for arc-tagged build tasks (tags include arc:*). Captures how
     understanding evolved during build — what was learned that wasn't known at
     filing, what in the original plan no longer fits, what triggered pivots
     or new sub-tasks. Mandatory at slice boundaries (when applicable) and
     before --status work-completed.

     Origin: T-1717 grill Q4 — "the understanding of what we need and want
     evolves with the process of materialisation." Structural counter to §ACD:
     spec-vs-build divergence is logged as soon as it happens, not lost as
     folklore.

     Format (one entry per slice boundary or significant insight):
       ### YYYY-MM-DD — [topic]
       - **What changed:** [what we learned that we didn't know at filing]
       - **Plan impact:** [what in the plan no longer fits]
       - **Triggered:** [new sub-task / pivot / scope cut, with task ID if filed]

     The completion gate (T-1718) blocks --status work-completed when this
     section exists but is empty/template-only. Use --skip-evolution to bypass
     (logged Tier-2). Non-arc tasks may leave this empty.
-->

## Recommendation

<!-- T-2945: same shape as inception.md's block — the gate that reads it
     (audit_inception_recommendation, lib/task-audit.sh:117) is shared, so the
     shape is copied rather than reinvented.

     REQUIRED once this task reaches partial-complete: Agent ACs done, at least
     one `### Human` AC still unticked. `lib/review.sh:205-211` (T-2421) BLOCKS
     `fw task review` emission for build/refactor/test/decommission tasks in that
     state with no substantive block here — the operator would otherwise open
     /review/<id> to a blank Recommendation card and be asked to approve a form.

     Not required while every Human AC is ticked or the task has none: the gate
     only fires on the partial-complete transition. It is here from the start so
     you write it while you still have the evidence, not when the gate refuses.

     Format (the parser wants the `**Recommendation:**` line at the start of a
     line; a leading `-` or `*` bullet is also accepted):
     **Recommendation:** GO / NO-GO / DEFER
     **Rationale:** Why (cite evidence — what shipped, what was proven, what remains)
     **Evidence:**
     - Finding 1
     - Finding 2

     DEFER is for evidence gaps, not confidence gaps (CLAUDE.md §Presenting Work
     for Human Review). If the artefact is complete and you still don't want to
     commit, that is a calibration failure — recommend GO or NO-GO.
-->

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

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-07T22:27:03Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5629-publishing-a-map-with-an-off-page-link-t.md
- **Context:** Initial task creation

### 2026-12-07T22:46:59Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Change:** horizon: next → now (auto-sync)

### 2026-12-09T14:13:23Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-e07234e3
- **Timestamp:** 2026-12-09T14:14:01Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
