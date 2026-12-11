---
id: T-2768
name: "fix not-synced guidance to name a source + state LAN precondition (T-2757 GO
  slice 2)"
description: >
  T-2757 GO slice 2 (IW-4), independent of slice 1. The designer not-synced message
  dead-ends: it does not name a source to sync from and does not state the LAN-reachability
  precondition. The placeholder stays reachable whenever a pin is bumped ahead of
  the artifact, so this path survives slice 1 and needs its own fix. Block-message
  discipline per L-399: name every mechanism the reader needs, so they do not route
  around it.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [arc:project-shape-resilience]
components: [agents/designer/designer.sh, tests/unit/t2768_designer_not_synced_guidance.bats, tests/unit/test_t2768_designer_placeholder.py, web/blueprints/designer.py]
related_tasks: []
arc_id: project-shape-resilience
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
created: 2026-08-03T15:31:55Z
last_update: 2026-12-11T16:28:04Z
date_finished: 2026-12-11T16:28:04Z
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
  - ts: '2026-08-03T15:45:06Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 0
      tier: 2
      effort: 7
    rationale: blast_radius=0 (no-signal); tier=2 (no-signal); effort=7 
      (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-08-17T12:36:09Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 7
    rationale: blast_radius=? (no-components-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=7 (lines=179,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-20T22:00:21Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? (no-components-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=198,acs=7)
    rubric_sha: e4a00f38e801
  - ts: '2026-11-23T15:00:29Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (5-fabric-paths, 729-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=226,acs=8)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-08-03T15:45:10Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 0
      D3: 3
      D4: 2
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=0 (no-signal); D3=3 
      (body:component-discoverability); D4=2 (body:env-class-handled); 
      F-RECALL=0 (no-signal); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 
      (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-22T07:45:19Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 3
      D2: 0
      D3: 3
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=3 (body:test-or-audit-check); D2=0 (no-signal); D3=3 
      (body:component-discoverability); D4=0 (no-signal); F-RECALL=0 
      (no-signal); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal);
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-2768: fix not-synced guidance to name a source + state LAN precondition (T-2757 GO slice 2)

## Context

**Background / trigger:** T-2757 (GO, slice 2, IW-4): when the pinned Workflow Designer build is not on disk, `fw designer status`, `fw designer path` and the Watchtower `/designer` page told the operator it was "not synced" and stopped there.

**Problem / hypothesis:** the message dead-ends: it names no source to get the build from and does not say the sync needs the designer's origin to be reachable on the LAN, so the reader cannot recover without asking. The placeholder appears whenever a pin moves ahead of the artifact, so it stays reachable after slice 1.

**Goal:** every not-synced surface names the three ways to get the build (vendored install, sync from a tag at the pin's origin, local clone) and states the LAN precondition.

**Expected outcome:** CLI and page carry the same guidance; regression tests pin it (agent criteria done); the page reads as a usable next step (render criterion, reviewer-judged).

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] Defect reproduces at HEAD before the fix: `fw designer status` NOT SYNCED line (agents/designer/designer.sh:89) and the web placeholder (web/blueprints/designer.py `_placeholder`) name no source and no LAN precondition
- [x] `fw designer status` (not synced) names all three sources: `fw designer install` (vendored copy, offline), `fw designer sync --from-tag` with the pin's `source_origin` and the explicit statement that it must be reachable from this host (LAN), and `fw designer sync --from <file>` for an artifact delivered by 832
- [x] `fw designer path` error and the `/designer` placeholder page carry the same source + LAN-precondition guidance
- [x] Regression tests (bats for CLI, pytest for the placeholder) fail on the old message and pass on the new one; existing designer bats stay green
- [x] `bin/fw vendor self --check --task T-2768` clean

### Human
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
- [x] [REVIEW] The `/designer` "not yet synced" placeholder page reads as a usable next step, not a dead end
  **Steps:**
  1. Look at the captured page at the three widths: `cd /opt/999-Agentic-Engineering-Framework && ls .context/visual/T-2768/` and open `placeholder@1024.png`, `placeholder@1440.png`, `placeholder@1920.png`
  2. Optional, live: the framework repo has the build vendored, so the placeholder only shows against a project without it. Start a throwaway Watchtower on an empty project root: `mkdir -p /tmp/t2768-wt/.context /tmp/t2768-wt/.tasks/active && cd /opt/999-Agentic-Engineering-Framework && PROJECT_ROOT=/tmp/t2768-wt python3 -m web.app --port 3917`, open `http://<this-host>:3917/designer`, stop it with Ctrl-C
  3. Read the page as an operator who has never synced the designer
  **Expected:** three numbered sources (`fw designer install`, `fw designer sync --from-tag` with the pin's origin and a bold "Precondition:" that it is a LAN repo reachable from this host, `fw designer sync --from <file>`), and the sha256 line; nothing clipped or running off the right edge at any width; you would know which command to run
  **If not:** note which source or sentence is unclear (or which width clips) on this task; the text lives in `web/blueprints/designer.py` `_placeholder()` and must stay in step with `agents/designer/designer.sh` `_not_synced_guidance`
  **Reviewer verdict:** green V-20261211-f57fef86 — reviewer-judge-t-2768-r3-5ec3fc06f16d:reviewer (rung rung-3-termlink-single-reviewer), digest 427588b61ce2; dispatch judge-t-2768-r3-5ec3fc06f16d; evidence: .context/reviews/evidence/T-2768/AC1-judge-t-2768-r3-5ec3fc06f16d.md, .context/reviews/evidence/blobs/d058159ed86d8b3f04bb395cab6490c5461c6720c7321ae2d7b77b11885db033.webp, .context/reviews/evidence/blobs/c271c2e44d794bc98948c88a640f5dc007efe8ff2182516fac7115142e24fc51.webp, .context/reviews/evidence/blobs/63629721056913af32050ca8512f981a3677245005e79e192f2ee82ee14f2cbb.webp, .context/reviews/evidence/blobs/a021ad6a963bb553734fd3758f09fea089ed220d9f34e5f17ef3e21c8117f38e.webp; ledger .context/reviews/verdicts.jsonl

## Verification

# Shell commands that MUST pass before work-completed. One per line.
# Lines starting with # are comments (skipped). Empty lines ignored.
# The completion gate runs each command — if any exits non-zero, completion is blocked.
#
# Toolchain hint (L-291): if you edited *.vbproj/*.csproj/*.xaml add `dotnet build`;
# *.go → `go build ./...`; Cargo.toml → `cargo check`; tsconfig.json → `tsc --noEmit`;
# pom.xml → `mvn -q compile`. P-011 runs only what you write — broken builds slip
# past otherwise (origin: 003-NTB-ATC-Plugin T-077, broken WPF DLL on master 5 days).
#
# Pipefail/SIGPIPE hint (L-387): P-011 runs each command under `set -eo pipefail`.
# `cmd | grep -q PATTERN` exits 141 (SIGPIPE) when grep matches and closes stdin
# while the upstream is still writing — verification then "fails" even though
# the pattern was present. Safe pattern: capture first, grep the capture:
#     out=$(cmd 2>&1); echo "$out" | grep -q "PATTERN"
# Or:
#     cmd > /tmp/.out 2>&1 && grep -q "PATTERN" /tmp/.out
# Origin: L-387, captured 4× (T-1716, T-1838, T-1862, T-1863) before this hint.
#
# Single pipe only — no intermediate tail/awk/sed stages between capture and grep
# (T-2090): `echo "$out" | tail -3 | grep -q PAT` re-introduces the SIGPIPE risk
# the capture step closed off — the middle stage is what `grep -q` slams its
# stdin on. grep scans the whole captured string anyway, so the tail-3 was
# cosmetic. Drop it: `echo "$out" | grep -q PAT`.
#
# AND ONLY WHILE THE CAPTURE IS SMALL (T-2743). The two hints above are correct
# for the captures they were written about, and both invert above the pipe
# buffer. `echo "$out" | grep -q PAT` is NOT SIGPIPE-free — it is SIGPIPE-free
# only while "$out" fits in the 65536-byte pipe buffer. Above that, with an
# early match: echo blocks on the full pipe, grep -q exits, echo takes SIGPIPE,
# pipeline exits 141 under pipefail — the exact failure L-387 exists to prevent.
# Measured: a Watchtower page is 146,366 bytes, rc=141 on 3/3 runs, deterministic
# not racy. Any line that curls a rendered page is exposed (routes run 50-200KB).
# For anything that might be large, redirect to a file:
#     cmd -o /tmp/.out && grep -q "PATTERN" /tmp/.out
#     curl -sf "$(bin/fw watchtower url)/page" -o /tmp/.out && grep -q "PAT" /tmp/.out
# This is the better default even when size is not a concern: `&&` keeps the
# PRODUCING command's exit code in the verdict, where `out=$(cmd)` discards it —
# the T-2738 problem one layer down. A 404 from curl fails the line instead of
# silently producing an empty capture for grep to not-match.
#
# REHEARSING A LINE BY HAND DOES NOT REHEARSE THE GATE (T-2743). Your interactive
# shell has no `set -eo pipefail`. The line above returned 0 when run by hand and
# 141 under P-011, from the same directory, the same second. To rehearse for real:
#     bash -c 'set -eo pipefail; <your verification line>'
#
# BUT NOT for a test runner (T-2738): the capture above discards the command's
# exit code, and `set -e` is suppressed inside the `if` condition the gate runs
# each line in — so in `cmd1; cmd2` only cmd2 is the verdict. For pytest/bats
# that exit code WAS the verdict, and the pass marker you grep instead survives
# a partial failure: a suite printing "3 failed, 9 passed" satisfies
# `grep -q "9 passed"`. Generalising to `grep -qE "[0-9]+ passed"` matches the
# same output. Either keep the exit code:
#     python3 -m pytest <file> -q > /tmp/.out 2>&1 && grep -q passed /tmp/.out
# or add the guard the exit code used to supply:
#     out=$(python3 -m pytest <file> -q 2>&1); echo "$out" | grep -q passed && ! echo "$out" | grep -q failed
#     out=$(bats <file> 2>&1); echo "$out" | grep -q '^ok 1 ' && ! echo "$out" | grep -q '^not ok'
# The close gate refuses the unguarded form. Bypass: FW_ALLOW_UNJUDGED_TEST_RUN=1.
#
# Enforcement-baseline hint (L-398, T-1886): if you edited `.claude/settings.json`
# (added/removed/reorganised hooks), add `bin/fw enforcement baseline` to your
# Verification block. Otherwise the canonical hash diverges and `fw doctor`
# reports a FAIL ("Enforcement baseline CHANGED") that accumulates silently.
# Origin: T-1849/T-1730/T-1731 each added a legitimate hook without refreshing
# the baseline — FAIL sat for multiple sessions until T-1886 cleaned up.
out=$(bats tests/unit/t2768_designer_not_synced_guidance.bats 2>&1); echo "$out" | grep -q '^ok 1 ' && ! echo "$out" | grep -q '^not ok'
out=$(bats tests/unit/designer_sync_sha256.bats tests/unit/t3064_designer_onboarding_install.bats 2>&1); echo "$out" | grep -q '^ok 1 ' && ! echo "$out" | grep -q '^not ok'
python3 -m pytest tests/unit/test_t2768_designer_placeholder.py -q > /tmp/.t2768.out 2>&1 && grep -q passed /tmp/.t2768.out
bin/fw vendor self --check --task T-2768
bin/fw watchtower current

## Visual Verification

**Re-shot 2026-12-11** (the page code changed after the October shots: T-5304/T-5305 command builder, T-5454 designer be cuts): `bin/fw ux shots T-2768 "placeholder=http://127.0.0.1:3917/designer/app?browse=1"` against a throwaway instance of the current checkout (`PROJECT_ROOT=<empty scratch dir> python3 -m web.app --port 3917`, stopped after capture; `/designer` 302-redirects to `/designer/app?browse=1`, which renders the placeholder). Producer's observation at 1024: heading, "not yet vendored" line naming pin v0.55.0-be.2, three numbered sources, **Precondition:** LAN line, sha256 line; nothing cut off, the long origin wraps inside its list item. The commands print as bare `fw` here because the empty scratch project has no `bin/fw` or `.agentic-framework/bin/fw` for the command builder (T-5302) to name; in a real project the builder prints that project's path.

Earlier shots: `bin/fw ux shots T-2768 "placeholder=http://192.168.10.107:3917/designer"` (2026-10-21). The placeholder renders only when the pinned build is absent, and the live Watchtower (:3000) has it vendored, so the shots come from a throwaway Watchtower started from the same checkout with `PROJECT_ROOT=/tmp/t2768-wt` (empty project, same code; stopped afterwards). Measured with Playwright at each width: document scrollWidth equals viewport width (1024/1440/1920), the `<ol>` is 640 px with scrollWidth = clientWidth, and no `<code>` element's right edge passes the body's right edge (the long `ssh://…` origin wraps inside the list item).

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| placeholder | heading + "not yet vendored" line | ok | ok | ok | |
| placeholder | source 1: fw designer install | ok | ok | ok | |
| placeholder | source 2: sync --from-tag + origin + Precondition | ok | ok | ok | origin `ssh://git@192.168.10.201:6611/workflow-designer` shown in full, wraps onto its own line at 1024 |
| placeholder | source 3: sync --from <file> | ok | ok | ok | |
| placeholder | sha256 line | ok | ok | ok | |

## RCA

**Symptom:** a consumer whose designer build is absent sees `NOT SYNCED — 832 must deliver the build, then: fw designer sync --from <file>` (CLI) and the same text on the `/designer` placeholder page. It names no place to get `<file>` and does not mention that the one fetch path (`--from-tag`) needs the LAN origin — a dead end, so readers route around it.

**Root cause:** `agents/designer/designer.sh:89` (`do_status`), `:96` (`do_path`) and `web/blueprints/designer.py` `_placeholder()` were written for the framework host, where 832 hand-delivers artifacts. Neither the `fw designer install` onboarding path (T-3064) nor the `--from-tag` intake (T-2616) were added to the guidance when they shipped, and the pin's `source_origin` (`ssh://…192.168.10.201…`, LAN-only) was never surfaced.

**Why structurally allowed:** the only test asserted the substring `NOT SYNCED`; nothing pinned the guidance's content, so new intake verbs could ship without the message learning about them (L-399 producer/consumer split: mechanisms existed, the block message did not name them).

**Prevention:** `tests/unit/t2768_designer_not_synced_guidance.bats` and `tests/unit/test_t2768_designer_placeholder.py` assert every surface names all three sources and the LAN precondition with the pin's own origin.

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

### 2026-12-11 — render check on current code
- **What changed:** the October shots predated November changes to the page (command builder, designer be cuts), so the placeholder was re-shot on the current checkout via a throwaway instance; the guidance still names all three sources and the LAN precondition.
- **Plan impact:** none; render panel green (V-20261211-f57fef86).
- **Triggered:** nothing new.

## Recommendation

**Recommendation:** GO
**Rationale:** Every not-synced surface (`fw designer status`, `fw designer path`, the `/designer` placeholder) now names all three sources and the LAN precondition with the pin's own origin, and tests pin the content, so a new intake verb can no longer ship without the message learning about it. The page renders clean at 1024/1440/1920 (no overflow, measured). The one judgement left for you is whether the wording reads as a usable next step.
**Evidence:**
- `tests/unit/t2768_designer_not_synced_guidance.bats` and `tests/unit/test_t2768_designer_placeholder.py` green; existing designer bats green
- Screenshots `.context/visual/T-2768/placeholder@{1024,1440,1920}.png`; Playwright: document scrollWidth = viewport at each width, no `<code>` past the body edge
- `bin/fw watchtower current` → current (restarted 2026-10-21 02:0x after the last `web/` change)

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

### 2026-08-03T15:31:55Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-2768-fix-not-synced-guidance-to-name-a-source.md
- **Context:** Initial task creation

### 2026-10-20T21:52:16Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-23T17:36:22Z — status-update [task-update-agent]
- **Change:** tags: +arc:project-shape-resilience

### 2026-12-11T16:28:04Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-37b336af
- **Timestamp:** 2026-12-11T16:28:39Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Per-AC findings:**

- **AC#1 (Agent)** — Defect reproduces at HEAD before the fix: `fw designer status` NOT SYNCED line (agents/designer/designer.sh:89) and the web placeholder (web/blueprints/designer.py `_placeholder`) name no source and n
  - **AC-verify-mismatch** (narrow, heuristic) — `path=web/blueprints/designer.py in: Defect reproduces at HEAD before the fix: `fw designer status` NOT SYNCED line (agents/designer/designer.sh:89) and the web placeholder (web/blueprint`
