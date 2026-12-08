---
id: T-5638
name: "Terminal off by default: Playwright terminal tests, breadcrumb and saved pins
  still assume it is on"
description: >
  Follow-up of T-5637 (terminal off by default behind TERMINAL_ENABLED). Its worker
  reported: the Playwright terminal tests in tests/playwright/ will fail against a
  server where the terminal is off (not run or changed); while off, the breadcrumb
  still reads 'Architecture > Terminal' and a Terminal pin saved earlier may still
  show in the top bar. Make the Playwright tests turn the terminal on for their run
  (or skip with a stated reason when off), hide the stale pin when the terminal is
  off, and settle the breadcrumb wording.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: []
components: [tests/playwright/conftest.py, tests/playwright/test_api_termlink.py, tests/playwright/test_htmx_nav_page_scripts.py, tests/playwright/test_session_api.py, tests/playwright/test_terminal.py, web/blueprints/settings.py]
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
created: 2026-12-08T19:04:32Z
last_update: 2026-12-08T22:38:50Z
date_finished: 2026-12-08T21:13:49Z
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
  - ts: '2026-12-08T19:30:26Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? 
      (no-components-no-fabric-paths-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=303,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-08T19:30:52Z'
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
date_finalised: 2026-12-08T22:38:50Z
---

# T-5638: Terminal off by default: Playwright terminal tests, breadcrumb and saved pins still assume it is on

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** T-5637 (2026-12-08) put the Watchtower terminal behind `TERMINAL_ENABLED`, default 0: the page shows a "disabled" notice and the nav entry is hidden. Its worker reported three loose ends it did not change: the Playwright terminal tests, a Terminal pin saved earlier in the top bar, and the breadcrumb on the disabled page.

**Problem / hypothesis:** (1) The Playwright terminal tests assume the terminal is on; against a default server they either fail or, worse, pass against the disabled page. (2) A pin to `/terminal` saved in the top bar before T-5637 still shows while the terminal is off, so the menu rule (hidden when off) has a hole. (3) The disabled page keeps the breadcrumb "Architecture > Terminal"; whether that is right depends on where the page actually sits in the nav.

**Goal:** Terminal Playwright tests run against an enabled terminal or skip with a stated reason; a saved Terminal pin is hidden while the setting is 0; the breadcrumb on the disabled page is settled and the choice recorded.

**Expected outcome:** No terminal test can silently pass against the disabled page, the top bar never links to a disabled terminal, and the breadcrumb matches the page's real place. Terminal behaviour when on and the socket/session code are unchanged.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] Playwright terminal tests check the server's terminal state first and skip with a reason naming `TERMINAL_ENABLED` when it is off (or run it on); none asserts terminal behaviour against the disabled page
- [x] A saved top-bar pin to `/terminal` is not rendered while `TERMINAL_ENABLED` is 0 and is rendered when 1 (unit test under tests/web/)
- [x] The disabled page's breadcrumb is settled and the choice with its reason is written under `## Decisions`
- [x] Socket/session code (T-5637) and enabled-terminal behaviour unchanged: T-5637 tests, touched web tests, `bin/fw test invariants` and the range unit suite pass

### Human
- [x] [REVIEW] The disabled Terminal page shows no pin star and keeps its breadcrumb; the top bar shows no Terminal pin
  **Steps:**
  1. Open http://192.168.10.107:3000/terminal (TERMINAL_ENABLED is 0 by default)
  2. Look at the breadcrumb row and the top bar; then open http://192.168.10.107:3000/tasks
  3. Compare with the shots under `## Visual Verification`
  **Expected:** Breadcrumb reads "Architecture › Terminal" with no pin star at its right; neither page shows a Terminal pin in the top bar; layout as before at 1024/1440/1920
  **If not:** Note the page, width and what is out of place on the task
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
  **Reviewer verdict:** green V-20261208-faf73e46 — reviewer-judge-t-5638-r5-codex-b893822385df:codex (rung rung-5-panel:codex), digest 71125f4abe7d; dispatch judge-t-5638-r5-codex-b893822385df; evidence: .context/reviews/evidence/T-5638/AC1-judge-t-5638-r5-codex-b893822385df.md, .context/reviews/evidence/T-5638/01-terminal-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/02-tasks-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/03-settings-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/04-settings-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/05-settings-appearance-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/disabled-terminal@1024-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/disabled-terminal@1440-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/disabled-terminal@1920-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/top-bar@1024-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/top-bar@1440-judge-t-5638-r5-codex-b893822385df.png, .context/reviews/evidence/T-5638/top-bar@1920-judge-t-5638-r5-codex-b893822385df.png; ledger .context/reviews/verdicts.jsonl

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
python3 -m pytest -q tests/web/test_t5638_terminal_off_pins.py tests/web/test_t5637_terminal_setting.py tests/unit/test_pins.py
python3 -c "import ast,sys; [ast.parse(open(f).read()) for f in sys.argv[1:]]" tests/playwright/terminal_state.py tests/playwright/conftest.py tests/playwright/test_terminal.py tests/playwright/test_session_api.py tests/playwright/test_api_termlink.py tests/playwright/test_htmx_nav_page_scripts.py
grep -q 'usefixtures("require_terminal")' tests/playwright/test_terminal.py && grep -q 'usefixtures("require_terminal")' tests/playwright/test_session_api.py && grep -q 'usefixtures("require_terminal")' tests/playwright/test_api_termlink.py
bin/fw watchtower current
bin/fw vendor self --check --task T-5638

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| disabled-terminal | breadcrumb (no pin star) | ok | ok | ok | Architecture › Terminal kept (Decisions); star gone while off |
| top-bar | pin strip | ok | ok | ok | no Terminal pin while TERMINAL_ENABLED=0 |

Shots: `.context/visual/T-5638/`.

## RCA

**Symptom:** after T-5637 turned the terminal off by default, the Playwright terminal tests would fail or pass against the disabled page, a Terminal pin saved earlier still showed in the top bar, and the breadcrumb question was open.

**Root cause:** T-5637 hid the terminal at the menu (`nav_groups`) only; pins are resolved from the unfiltered `NAV_ITEMS` whitelist (`web/blueprints/settings.py`), and the Playwright tests had no notion of the setting.

**Why structurally allowed:** the "is this page reachable from the chrome" rule lives in two places (menu, pins) with no shared predicate.

**Prevention:** `_hidden_pin_endpoints()` reads the same `terminal_enabled()` as the menu, pinned by tests/web/test_t5638_terminal_off_pins.py; the Playwright `require_terminal` fixture skips with a stated reason instead of asserting against the disabled page.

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

**Recommendation:** GO
**Rationale:** The three T-5637 loose ends are closed without touching the socket/session code: a saved Terminal pin is hidden (and kept on disk) while TERMINAL_ENABLED is 0, the disabled page offers no pin star, Playwright terminal tests skip with a stated reason instead of asserting against the disabled page, and the breadcrumb "Architecture › Terminal" is kept as the page's real place (see Decisions). The remaining criterion is a render check for the independent reviewer.
**Evidence:**
- tests/web/test_t5638_terminal_off_pins.py: 10 passed with the fix, 2 red without it; T-5637 tests + tests/unit/test_pins.py green (29 passed together)
- Playwright terminal modules against the default server: 22 skipped with the TERMINAL_ENABLED reason; htmx nav module 2 passed, 1 skipped
- Shots at 1024/1440/1920 in .context/visual/T-5638/; `bin/fw watchtower current` green after restart
- Range unit suite green; invariants' one red is T-5636's untracked bats file, not this task

## Decisions

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

### 2026-12-08 — Playwright terminal tests: skip when off, do not switch on
- **Chose:** a `require_terminal` fixture asks the server once (`GET /api/sessions`); on the T-5637 403 it skips with a reason naming `TERMINAL_ENABLED` and how to run them on (`FW_TERMINAL_ENABLED=1` in the pytest run's environment, which conftest passes to the test server it starts).
- **Why:** the suite may adopt an already-running Watchtower it does not own, and turning a shell-capable terminal on is exactly what T-5635 says needs a deliberate choice. An unknown answer does not skip, so an unreachable server still fails loudly.
- **Rejected:** forcing `FW_TERMINAL_ENABLED=1` in the fixture's server env (does nothing for an adopted server, and enables a shell on a network-bound test port by default).

### 2026-12-08 — Saved Terminal pin while off: hide, keep stored
- **Chose:** pins resolve through `_hidden_pin_endpoints()` (same `terminal_enabled()` as the menu): not rendered, no pin toggle on the disabled page, toggle route refuses it; the stored pin stays in the prefs file and returns when the setting is 1.
- **Rejected:** dropping it from `_valid_pin_endpoints()` — the next unrelated pin toggle would then erase it from disk for good.

### 2026-12-08 — Breadcrumb on the disabled page: keep "Architecture > Terminal"
- **Chose:** unchanged. The page lives at /terminal under the Architecture group in `NAV_GROUPS`; the setting hides the menu entry but does not move the page, and the disabled notice is that page. The crumb tells the reader where the terminal will be once turned on.
- **Rejected:** dropping the crumb (the page would look orphaned) or a new label such as "Terminal (off)" (the page header already says it is off; two places would then need to agree).

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-08T19:04:32Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5638-terminal-off-by-default-playwright-termi.md
- **Context:** Initial task creation

### 2026-12-08T20:55:47Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Change:** horizon: next → now (auto-sync)

### 2026-12-08T21:13:49Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-ac5381ca
- **Timestamp:** 2026-12-08T21:14:25Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
