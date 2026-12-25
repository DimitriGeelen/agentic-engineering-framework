---
id: T-5854
name: "Review seat allow rules on the project's absolute fw path: per-dispatch settings
  derived from the committed file, signed at registration (T-5819 R4)"
description: >
  From T-5819's independent review (R4, both seats): the seat allow rules Bash(bin/fw
  reviewer verdict …:*) match by text, so 'cd <subdir> && bin/fw …' would run a planted
  <subdir>/bin/fw. Operator ruling 2026-12-24 ('2'): narrow, do not accept. Fix: derive
  per-dispatch settings from the committed policy/review-worker-settings.json with
  allow rules on this project's ABSOLUTE fw launcher path (and, with T-5819 (a), no
  Edit allow), sign that derived file at dispatch registration in place of the committed
  copy, and have run.sh/complete verify it (T-3580 chain: the ledger signs the settings
  a seat runs with; a seat cannot change them). Needs its own independent review.
  Blocks closing T-5819.

status: started-work
workflow_type: build
owner: agent
horizon: now
tags: [reviewer, security, signed-settings]
components: []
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
created: 2026-12-24T12:55:58Z
last_update: '2026-12-25T13:15:44Z'
date_finished:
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
  - ts: '2026-12-24T13:00:44Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? 
      (no-components-no-fabric-paths-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=303,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-25T13:15:44Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (2-fabric-paths, 733-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=385,acs=25)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-24T13:01:31Z'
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
---

# T-5854: Review seat allow rules on the project's absolute fw path: per-dispatch settings derived from the committed file, signed at registration (T-5819 R4)

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** T-5819 two-vendor review round 1 (codex and claude-code, both UNSAFE), finding R4: the review seat's allow rules in `policy/review-worker-settings.json` are RELATIVE (`Bash(bin/fw reviewer verdict <verb>:*)`, same under `.agentic-framework/bin/fw`). Claude Code matches them by text, so `cd <subdir> && bin/fw reviewer verdict …` is allowed and would run `<subdir>/bin/fw`. The operator ruled "2" (2026-12-24): narrow it, do not accept it as a known limit. Recorded under T-5819 `## Decisions`.

**Problem / hypothesis:** A relative launcher path names no particular file. The rule can only name THE project's fw if it carries the project's absolute path, which the committed file cannot know (every consumer lives at a different root). So the settings the worker loads must be derived per dispatch from the committed file, and the derived copy is what the T-3580 chain signs.

**Goal:** A review worker's allow rules name only this project's own fw launcher by absolute path; the derived settings are a pure, checked function of the committed file and the project root, signed at registration and re-checked at start and complete exactly as the copied file is today.

**Expected outcome:** `cd sub && bin/fw reviewer verdict record …` matches no allow rule in a review seat; the seat's brief prints the absolute command, which does match; everything else in the T-3580 chain (accepted set, hashes, start/complete re-check) is unchanged in strength.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] Registration writes `<wdir>/settings.json` = derive(committed settings at the reviewed revision, project root): every relative launcher allow rule is replaced by the same rule on the absolute path of that launcher under the root, only for launchers that exist there as executables; no relative allow rule remains; deny rules and `crossSessionInbound` unchanged; its hash is signed as today
- [x] Registration refuses (fail closed, clear message) when the project root's absolute path contains a character that is special in a permission rule or a shell word (anything outside `[A-Za-z0-9._/+@-]`)
- [x] The committed-file check still accepts exactly WORKER_SETTINGS_ACCEPTED; start and complete reject a `<wdir>/settings.json` that differs from derive(committed, root) by one byte
- [x] The seat's brief (`judge_cli._build_brief`) prints the recording commands with the same absolute launcher path the derived settings allow
- [x] Tests: a unit test pins derive() (both layouts, a missing launcher, a refused root, a deny-only committed file passes through); a test shows a relative `bin/fw reviewer verdict record` string matches no allow rule of a derived file while the absolute one does; existing T-3580/T-5819 tests stay green (`tests/unit/test_t5819*`, the verdict-ledger and judge suites) and `fw test invariants` passes
- [x] F1 (round 2): the signed registry row records, for each launcher with an allow rule, its resolved path and sha256; registration requires that content to be the blob committed at the reviewed revision; start, every verb the seat runs, and complete refuse a launcher whose path or content changed
- [x] F2 (round 2): the row signs the project root; run from a subdirectory that is itself a project with its own launcher, the four verbs act on the registered project, and they refuse when the resolved project is another one; a project that is a home directory (where fw ignores `PROJECT_ROOT`) is refused at registration
- [x] F3 (round 2): suffixed forms of the four verbs, and `record-for-worker`, are refused by the CLI with a nonzero exit and write nothing
- [x] F4 (round 2): the judge preflight and registration refuse a Claude-kind seat unless the derived settings hold all four rules for the launcher its brief prints; committed shapes with no allow list still pass through
- [x] F5 (round 2): the root and launcher checks do not apply to HARNESS_KINDS (their file gets an empty allow list); a launcher path that cannot be resolved is a clean refusal
- [x] User settings (round 2): the judge preflight, registration and start refuse a Claude-kind seat when the operator's user settings allow a relative fw launcher or every Bash command; the message names the rule and the remedy, and the file is only read
- [x] G1 (round 3, supersedes F4's last clause): every kind whose brief prints the recording commands (all but HARNESS_KINDS, so Claude kinds and ollama-loop) has the launcher its brief names pinned in the signed row and is refused before launch when that launcher is missing, not executable or not the committed one, with or without a committed allow list
- [x] G2 (round 3): warn mode lets through only the relative-launcher finding; user settings that are unreadable or have a malformed `permissions`, `allow`, `defaultMode`, `env` or `hooks` are refused, and a second fault beside a warned rule still refuses
- [x] G3 (round 3): what the user settings add (relative-launcher, wrapper and launcher-reaching glob rules, `env` keys, hooks, a permissive default mode) is warned and recorded as code, count and names in the signed dispatch row, never with a rule's arguments or an env value; a change before start is recorded in the signed start row
- [x] G4 (round 3): start and complete refuse when the resolved root is not the signed one, for every worker kind
- [x] G5 (round 3): git missing or timing out, and a path that cannot be resolved, are refusals with a reason at registration, start, complete, `review-env`, the seat verbs' identity check and the judge preflight; a command-running seat with no revision is refused in the preflight; the brief without commands is chosen only on `LauncherPathError`, and dispatched seats are matched by name
- [x] H1 (round 4): start reads the user settings once; that reading decides the refusal, is what stderr warns about and is what the signed start row records; settings that become unreadable or malformed after registration refuse the start
- [x] H2 (round 4): stderr, refusals and the signed rows show a user rule only as a first word from a fixed list or as `Bash(…)`, with its position in permissions.allow, a default mode only from a fixed list or as `other`, and env and hook names capped at 40 characters, never a value
- [x] H3 (round 4): a rule chaining more than 20 wrappers is refused as uncheckable, without recursion; git, subprocess and file errors behind record, write-report, store-evidence, digest and commit_completion are refusals, and so is an unknown launcher; a row without `user_settings` reads "unrecorded", an empty one "no known route found", and the start row of a kind that loads Claude settings always has the field
- [x] K1 (round 5, supersedes H2's last clause): `env` keys and hook entries of the user settings are printed and recorded only as fixed categories with a count (`env:FW_*`, `env:PROJECT_ROOT`, `env:PATH`, `env:BASH_ENV`, `hooks:<known event>`, `hooks:other`); no part of an unknown name is copied to stderr, a refusal, the dispatch row or the start row
- [x] K2 (round 5): the settings file is named `~/.claude/settings.json` or `$CLAUDE_CONFIG_DIR/settings.json`, never by its path; why it cannot be checked is a fixed reason; failed commands and files behind the user-settings check and the seat verbs are told as program, subcommand and exit status or timeout, or as the system's fixed error text; an unknown launcher value is not repeated
- [x] K3 (round 5): when the commit step raises after a verdict row was appended, the row is reported committed if HEAD holds it, "appended but NOT committed" if HEAD lacks it, and "commit state unknown; do not re-record" if git cannot say, for self-recording and runtime-recorded seats; `commit_completion` returns `(sha, error)` for these failures too; a failed append says the file may hold a partial line
- [x] K4 (round 5): a project root that cannot be found is a refusal in every seat verb, `digest` included; the docstring for "unrecorded" names all three kinds of row it covers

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
python3 -m pytest tests/unit/test_t5854_derived_seat_settings.py tests/unit/test_t5854_round2_seat_identity.py tests/unit/test_t5854_round3_seat_guards.py tests/unit/test_t5854_round4_findings.py tests/unit/test_t5854_round5_fixed_text.py tests/unit/t3580_round9_test.py -q
python3 -m pytest tests/unit/test_t5819_review_seat_settings.py -q
bin/fw vendor self --check --task T-5854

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

### 2026-12-24 — independent review round 1 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details stay in `.context/private/security/T-5854/results/` (T-5578). Both agree the textual R4 bypass is closed. Properties still to establish, all → FIX in round 2:
- F1: the allowed launcher's identity (resolved target and content) is bound at registration to the reviewed revision and re-checked at start, record and complete, not only the settings text.
- F2: the recording verbs act on the registered project whatever the seat's working directory.
- F3: the permission layer's lack of a verb boundary is harmless: an unknown or suffixed verb is refused by the CLI, pinned by a test.
- F4: a Claude seat that cannot record (no rules for the launcher its brief prints) is refused before launch, in the judge preflight and at registration.
- F5: the safe-root check applies to the seat kinds that need it; resolve errors (symlink loops) refuse cleanly.
- F6: tests model whole-command authorization, launcher change mid-run, suffixed verbs and redirects.
- Residual, for the operator: rules in the operator's USER settings merge into a seat's permissions; a user rule on a relative launcher would reopen R4. Proposed: refuse at registration and start when user settings allow a relative fw launcher (round 2 builds the check).
- Residual: a launcher swapped and restored between checks by another process with write access is not detectable by checks alone (needs an immutable launcher); a seat has no write permission.

### 2026-12-24 — independent review round 2 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details in `.context/private/security/T-5854/round2/results/` (T-5578). Both: F1-F5 largely hold, the signed chain is not weakened, warn mode downgrades only the user-settings result. Round 3 → FIX:
- G1: every seat kind whose brief prints the recording commands (Claude kinds and ollama-loop) pins and checks the brief's launcher and refuses when it cannot record, whatever the committed allow list holds (the accepted deny-only shape currently skips both).
- G2: warn mode downgrades only the relative-launcher rule finding; unreadable or malformed user settings still refuse.
- G3: the warning is recorded in the signed dispatch row, so a verdict shows it was produced in warn mode; it also names user `env` keys touching FW_*/PROJECT_ROOT/PATH/BASH_ENV, hooks, a permissive defaultMode, and wrapper rules (bash, env, python3) that reach a launcher.
- G4: the signed `root` is compared at start and complete for every kind.
- G5: clean refusals for subprocess errors and a missing revision in the preflight; the brief fallback uses a dedicated exception and compares seat names.
- G6: tests for the above plus record/store-evidence from the decoy directory, record-for-worker on a started dispatch, warn mode combined with another fault.
- Residual (both, codex high): a hostile launcher, or the framework code it loads, swapped and restored mid-run is not caught by checks; closing it needs seats to run from a read-only per-dispatch export of the revision. Belongs with arc-030 (T-5862 review seats from admitted types, T-5872 containment). For the operator.
- Residual: until T-5862, a seat on this host can run any command (user settings allow all); the controls mostly catch accidents, not a hostile seat.

### 2026-12-24 — independent review round 3 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details in `.context/private/security/T-5854/round3/results/`. Both: G1, G4 hold; G2 holds at registration; no signed-chain break; no kind lost a check. Round 4 → FIX:
- H1: start reads the user settings once; the same findings drive the refusal, the warning and the signed start row (an unreadable file between two reads must refuse).
- H2: nothing from a rule's arguments, a private path or an arbitrary `defaultMode` value reaches stderr or the signed row: record and print only known wrapper/launcher heads and fixed categories, other rules as `Bash(…)` with their index; tests for quoted assignments, private paths and stderr.
- H3: wrapper-chain parsing iterative with a limit (no RecursionError); the remaining entry points behind record/write-report/store-evidence/digest/commit_completion refuse cleanly; `launcher_path`'s unknown-launcher error is a refusal; legacy rows without `user_settings` read as "unrecorded", not clean.
- Chose NOT to widen the user-settings detector further (more env names, option-taking wrappers, plugins): it is a warn-only stopgap until T-5862 stops seats loading user settings at all; its record is described as "no known route found", not "clean". Rejected: chasing every wrapper form, which T-5862 makes moot.

### 2026-12-24 — independent review round 4 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details in `.context/private/security/T-5854/round4/results/`. Both: H1 holds; H3 mostly holds; no fail-open, signed chain intact. (The bundle omitted the round-4 test file, so the coverage findings are partly moot; no dispatch since round 3 wrote a `user_settings` row, so nothing private was committed.) Round 5 → FIX:
- K1: no name from the user settings is copied anywhere: env keys and hook entries are recorded and printed only as fixed categories with counts (e.g. `env:FW_*`, `env:PATH-like`, `hooks:N`), never their text.
- K2: the settings location is printed as a fixed label (`~/.claude/settings.json` or `$CLAUDE_CONFIG_DIR/settings.json`), never the resolved path; errors map to fixed reasons (unreadable, invalid JSON, wrong type at a known key, wrapper limit); raw exception text (OSError paths, subprocess argv) is not rendered in refusals or warnings from these paths; an unknown launcher value is not echoed.
- K3: a commit that raises after the verdict row was appended reports "commit state unknown; do not re-record" unless HEAD is checked to contain/lack the row; `commit_completion` keeps its (sha, error) contract; append failures get their own message.
- K4: `_digest_lines(_root(), …)` root discovery inside the refusal boundary; docstring for "unrecorded" corrected.
- Process note: the round-4 test file was swept into an unrelated commit (ecd1b7ee0) because the orchestrator committed without a pathspec while a worker had staged it (T-3090 class); orchestrator commits now name their paths while workers run.

### 2026-12-25 — independent review round 5 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details in `.context/private/security/T-5854/round5/results/`. Both: K1, K4 hold; K2 holds for the user settings; no new fail-open in dispatch or the user-settings check. Round 6 → FIX (narrow), then the final whole-change T-5819 review covers it (no separate round-6 review):
- L1: never advise a caller to re-record. After a verdict row is appended, the outcome is one of: committed (with the commit that introduced the row, verified), "refused: the row is on disk, retry the commit (do not re-record)" (only when git refused before creating a commit), or "commit state unknown; do not re-record" for everything else (branch or HEAD changed, returned or raised errors, unreadable history, empty log). Pin the symbolic ref and pre-commit HEAD; reconcile on returned errors as well as raised ones; catch any exception after the append.
- L2: `why_failed` passes text through only for refusals whose messages are fixed; any other exception is "unexpected error"; `_resolved` and the vote-report check name a fixed label or project-relative path; `_command_name` names only allow-listed git subcommands.
- L3: `_append` truncates back to the saved size on failure (under the lock), warns only if truncation fails; `_record_for_worker_locked` tracks an appended-but-failed row separately (carries its id, never filed as refused).
- L4: tests for each, including branch switch, a later ledger-changing commit, a returned commit error, a non-RUN_ERRORS exception, the completion CLI's three states, and a lowercase secret-like git argument.

### 2026-12-24 — round 2 build choices
- **Which kinds get which check (F5).** HARNESS_KINDS load no `settings.json` and are given no command, so they get an empty allow list and no root, launcher or user-settings check. `ollama-loop` loads no settings but runs the printed commands: root and launcher checks, not the Claude-only ones. Claude and any kind not named: every check (fail closed).
- **A symlinked launcher must resolve to one of the project's two launcher paths**, not to just any tracked file. Rejected: accepting any tracked target, because the target could then be another program.
- **An untracked launcher is refused, with no exception route.** The T-4013 exception list is pinned by its own tests to exclude `bin/fw`, so it was not widened. Effect: a consumer that does not track `.agentic-framework/bin/fw` must commit that one file before a Claude or ollama-loop seat can review there.
- **User rules:** refused when the rule starts with a relative fw path, or its wildcard would match one. What it does not cover is listed in `.context/private/security/T-5854/round2-residuals.md`.

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

### 2026-12-24 — the brief's commands carry no `cd`
- **Chose:** every recording command in the brief is the bare absolute launcher plus its verb. `digest` and `store-evidence` used to print `cd <root> && <relative fw> …`.
- **Why:** one form, built by the same helper as the allow rules (`launcher_path`), so the two cannot drift. The runtime exports PROJECT_ROOT, so the verbs do not depend on the seat's directory.
- **Rejected:** `cd <root> && <absolute fw> …`: it needs Claude Code to accept the `cd` part without a rule, for no gain.

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-24T12:55:58Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5854-review-seat-allow-rules-on-the-projects-.md
- **Context:** Initial task creation

### 2026-12-24T14:41:40Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
