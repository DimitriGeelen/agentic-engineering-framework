---
id: T-5819
name: "Review seat cannot record its verdict in a consumer: pinned review-worker-settings.json
  is deny-only, so the seat's own protocol steps are auto-denied headless"
description: >
  aef-project (msg 631ce242, their T-011/G-001): run.sh launches the seat with --setting-sources
  user plus the pinned policy/review-worker-settings.json (deny-only: pkill/killall/kill
  patterns). The seat's protocol (printenv FW_SIDECAR_AGENT_ID; fw reviewer verdict
  digest / record; Write under .context/reviews/evidence/**) is auto-denied in headless
  mode, and commands containing "$FW_SIDECAR_AGENT_ID" are refused outright; seats
  finished full amber reviews 3 times with 0 ledger rows. Works here likely only because
  this host's user settings allow those steps (verify). Their proposed fix: allow
  exactly those steps in review-worker-settings.json (an absolute Edit/Write rule
  for the evidence dir written at dispatch), put the literal dispatch id in the prompt
  instead of an env lookup, and a preflight that fails the dispatch when the seat
  cannot record. Security-sensitive: the settings file is signed into the review run
  (T-3580); widen only to the exact protocol commands.

status: started-work
workflow_type: build
owner: agent
horizon: now
tags: [reviewer, consumer]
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
created: 2026-12-16T12:56:15Z
last_update: '2026-12-25T11:46:12Z'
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
  - ts: '2026-12-16T13:00:29Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? 
      (no-components-no-fabric-paths-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=303,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-24T11:45:28Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (1-fabric-paths, 734-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=310,acs=6)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-16T13:01:00Z'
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
  - ts: '2026-12-24T11:45:58Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 2
      D2: 0
      D3: 0
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=2 (body:concern-ref); D2=0 (no-signal); D3=0 (no-signal); D4=0
      (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 (no-signal); F3=0 
      (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-25T11:46:12Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 2
      D2: 4
      D3: 0
      D4: 2
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=2 (body:concern-ref); D2=4 (body:fw-audit-or-doctor); D3=0 
      (no-signal); D4=2 (body:env-class-handled); F-RECALL=0 (no-signal); 
      F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 
      (no-signal)
    rubric_sha: e4a00f38e801
---

# T-5819: Review seat cannot record its verdict in a consumer: pinned review-worker-settings.json is deny-only, so the seat's own protocol steps are auto-denied headless

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->

Possible second consumer, 2026-12-22 (greenfield, relayed by the operator; matched by description only, causes not compared): greenfield's T-388 "reviewer seats cannot execute anything" looks like this defect, and its T-447 "the reviewer seat uses an old login" may relate to T-5820 (worker binary resolution). If the causes match, the seat-permission defect is not aef-project-specific; ask greenfield for T-388's evidence before building.
**Background / trigger:** aef-project (msg 631ce242, their T-011 and G-001, vendored be.120): three `fw reviewer judge` seats finished full amber reviews and recorded 0 ledger rows. The v1.8.16 readiness report (T-4940, 2026-12-24) lists it as an open field FAILS. Operator ruling 2026-12-24, verbatim: "1 fix them first, start with T-5819". Greenfield's T-388 ("reviewer seats cannot execute anything") may be the same defect.

**Problem / hypothesis:** A claude review seat is launched with `--setting-sources user` plus the pinned, signed `policy/review-worker-settings.json`, which today holds only `deny` rules (kill patterns) and no `allow`. Headless (`claude -p`), any tool call that no allow rule covers is auto-denied. The seat's recording protocol needs to run `printenv FW_SIDECAR_AGENT_ID`, `fw reviewer verdict digest` and `fw reviewer verdict record`, and to write under `.context/reviews/evidence/`. Whether it may depends entirely on the USER settings of whoever runs the dispatch. Here, `/root/.claude/settings.json` is `defaultMode: auto` with 929 Bash allow rules, so it works. On a consumer with default user settings it is auto-denied, and the seat ends amber with nothing recorded.

**Goal:** A review seat can record its verdict on any host, independent of the user's own settings, with permission widened to exactly the recording protocol and nothing else.

**Expected outcome:** With empty user settings, a claude review seat can run the protocol's exact commands and write its evidence, and nothing else beyond what it could before. A dispatch whose seat could not record fails early with a clear reason, instead of finishing amber with 0 rows.

### Protocol steps (what a claude seat is told to do; read from code 2026-12-24)

Source: `_build_brief` and `record_command` in `lib/reviewer/judge_cli.py`. The fixed preamble (`REVIEW_PREAMBLE`, `lib/verdict_ledger.py`) names no command. `<fw>` is `bin/fw` here and `.agentic-framework/bin/fw` in a vendored project.

As built in round 2 (2026-12-24):

1. `cd <root> && <fw> reviewer verdict digest <task> --ac <N>`. In a review seat it prints the digest, then `report: .context/reviews/evidence/<task>/AC<N>-<dispatch id>.md`.
2. Write that report file (the only file the seat writes itself).
3. Only for a screenshot not already in the store: `cd <root> && <fw> reviewer verdict store-evidence <file>` (the verb writes `.context/reviews/evidence/blobs/<sha256>.webp`).
4. `<fw> reviewer verdict record <task> --ac <N> --outcome <OUTCOME> --rung <rung> --run-id <run> --digest <DIGEST> --evidence <REPORT> --commit`, plus optional repeated `--evidence <png>` and `--guidance "..."` (the verb writes and commits the ledger row and evidence). Reviewer and dispatch id come from the seat's signed environment.

Before round 2, steps 2 and 4 carried `$FW_SIDECAR_AGENT_ID`, and seats ran `printenv FW_SIDECAR_AGENT_ID` (never in the brief) to learn it. Neither is needed now.

### Round 2 (2026-12-24): applied

- The allow rules proposed below are in `policy/review-worker-settings.json` and `WORKER_SETTINGS_WANT`. The deny rules are unchanged. The deny-only content stays in `WORKER_SETTINGS_ACCEPTED`, for reviews of older revisions.
- `verdict digest` and `verdict record` take the id from the seat's environment only when the dispatch's signed `env.json` (hash checked) names the same id; otherwise they refuse. Outside a seat, `record` still requires `--reviewer`.
- The brief contains no `$`. `agents/termlink/termlink.sh` holds no protocol text, so it is unchanged.
- **Not built:** the early failure for a seat that cannot record (last sentence of Expected outcome). No criterion covers it.
- The rule tests model Claude Code's matching from the probe below. No real seat has run under the new settings yet.

**Known limits** (one static file cannot express these; brief the independent review on them):

1. The evidence rule cannot name the seat's own task or dispatch id, so a seat could overwrite another judge's report file.
2. `record` accepts any `--evidence` path the verb itself allows.
3. `record` still accepts explicit `--reviewer` and `--dispatch-id` values, as before; the ledger's own provenance checks decide whether such a row counts. `store-evidence` takes any image file the seat's user can read.

### Round 1 findings (2026-12-24, before T-5846 freed `lib/verdict_ledger.py`)

- **Settings.** `WORKER_SETTINGS_WANT` / `WORKER_SETTINGS_ACCEPTED` in that file pin the exact content of `policy/review-worker-settings.json`. `_worker_settings` refuses to register any review dispatch whose committed file differs. Committing allow rules without changing that constant would stop every review dispatch, so the settings file is unchanged.
- **Literal id.** Allow rules alone do not fix the seat. Claude Code refuses a command containing `$FW_SIDECAR_AGENT_ID` even when an allow rule matches it (probe below). The dispatcher cannot simply put the id in the brief: the brief's hash is signed into the review run before `termlink.sh` appends the random suffix to the id, and a format correction round (T-5448) must reuse the original brief under a new id.

**Probe** (Claude Code 2.1.357, scratch project with a stub `bin/fw`, no user settings, `--settings` with the rules proposed below, not a review dispatch):

| Call | Result |
|---|---|
| `cd <root> && bin/fw reviewer verdict digest …` | ran |
| `bin/fw reviewer verdict record …` with a literal id | ran |
| the same `record` with `$FW_SIDECAR_AGENT_ID` | denied: "A variable in this command can't be checked before it runs" |
| `bin/fw audit`; `printenv FW_SIDECAR_AGENT_ID` | denied |
| `bin/fw reviewer verdict digest … > file` | denied |
| Write `.context/reviews/evidence/<task>/AC1-judge-1.md` | ran |
| Write under `evidence/blobs/`, and at the project root | denied |

**Proposed change (applied in round 2, except the early failure in item 3):**

1. `permissions.allow`, in the policy file and in `WORKER_SETTINGS_WANT` together. Keep today's content in `WORKER_SETTINGS_ACCEPTED`, because older revisions carry it:
   - `Bash(bin/fw reviewer verdict digest:*)`, `Bash(bin/fw reviewer verdict record:*)`, `Bash(bin/fw reviewer verdict store-evidence:*)`
   - the same three with `.agentic-framework/bin/fw`
   - `Edit(.context/reviews/evidence/T-*/AC*-judge-*.md)`. `Edit(path)` covers the Write tool; `Write(path)` rules are not matched. The path is relative to the seat's working directory, which is the project root. A leading `/` would anchor at the settings file's own directory, the worker directory.
2. Remove the id from the brief instead of passing it in. `verdict digest` also prints the exact report path when run in a review worker. `verdict record` takes the reviewer and dispatch id from the worker's signed environment when the flags are omitted. This needs no caller-chosen id, and correction rounds keep working.
3. Update `t3580_round9_test.py` (it asserts that `permissions` holds only `deny`), add the settings-rule tests, and add the early failure named in Expected outcome.

**Not expressible narrowly in one static file:** the evidence rule cannot name the seat's own task or dispatch id, so a seat could overwrite another judge's report. It cannot touch blobs, `gate-baseline` or `migration-map.jsonl`. The `record` prefix also allows any `--evidence` path the verb itself accepts. Brief the independent review on both.

**Done now:** step 4 hard-coded `bin/fw`, which does not exist in a vendored project, so a consumer seat could not have run it even with permission. `record_command` now names the project's own fw path. The runtime test fixture hid this: it was described as a consumer but had a `bin/fw` shim at its root. The shim is gone, and the stub seat now records through `.agentic-framework/bin/fw`.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] The exact commands and paths the review protocol makes a claude seat use are listed in the task (from the brief/preamble code, not from memory). The pinned `policy/review-worker-settings.json` gains `allow` rules for exactly those, and nothing broader (no `Bash(*)`, no wildcard on `fw` itself, no write outside the evidence directory). The `deny` rules are unchanged.
- [x] The seat's commands contain no `$VAR` expansion: Claude Code refuses a command containing `$FW_SIDECAR_AGENT_ID` even when an allow rule matches. RESTATED 2026-12-24 (worker finding). The literal id cannot go in the brief, because the brief hash is signed before the id gets its suffix and a correction round reuses the brief. So `verdict digest` prints the report path the seat writes to, and `verdict record` reads the id from the seat's own signed environment. The pinned settings in `lib/verdict_ledger.py` (`WORKER_SETTINGS_WANT`) and `policy/review-worker-settings.json` change together, and the signed-settings chain still verifies.
- [x] A test shows that, with an empty user settings source, the pinned settings allow each protocol command, and still deny the kill patterns plus a representative out-of-scope command (another `fw` verb, a write elsewhere). It checks the settings rules themselves, so no real seat or account is needed. The existing review-dispatch and settings tests pass, including the signed-settings checks of T-3580.
- [ ] An independent two-vendor review of the settings diff, briefed to find any way the new allow rules let a seat do more than record, finds no widening, or every finding is fixed. Uses are logged with `bin/fw review cost log`.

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

# Covers only the fw-path fix. Add the settings-rule tests when the blocked part is built.
python3 -m pytest -q tests/unit/test_t5819_review_seat_settings.py tests/unit/t3580_round3_test.py tests/unit/t3580_round9_test.py > /tmp/.t5819.out 2>&1 && grep -q passed /tmp/.t5819.out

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

### 2026-12-24 — independent review round 1 (codex UNSAFE, claude-code UNSAFE; both independent; uses logged)
- **R1, cross-seat record:** `record` calls `seat_dispatch()` only when `--reviewer` or `--dispatch-id` is missing. Both given skips the signed-environment check; one given is never compared with it. → FIX (round 3): inside a review seat, always derive both from the signed env, and refuse any explicit value that differs.
- **R2, evidence confinement:** `record --evidence` and `store-evidence` may take paths outside the seat's own evidence (`--commit` then commits them; private images could enter git). Unconfirmed from the bundle. → FIX (round 3): inside a seat, `--evidence` must be the report path `digest` printed for this dispatch, and `store-evidence` only files under the seat's own capture/evidence directory.
- **R1/R2 fixed in 77a252847.** Deviation from R2's wording: beside its own (required) report a seat may also cite store blobs and images its signed brief names, because the brief tells it to cite screenshots.
- **R3, any judge's report is writable** (Edit glob cannot name the seat's own id; a known limit since round 1). Recorded reports carry evidence_sha256, so a changed one is detected at audit; an in-flight report of a concurrent seat is not. → RESIDUAL, for the operator to accept or reject.
- **R4, `cd <subdir> && bin/fw …`** matches the rule by text and would run a planted `<subdir>/bin/fw`; a seat cannot plant one itself (its only write allow is the evidence glob). → RESIDUAL, for the operator.
- **Operator ruling 2026-12-24 on R3-R5, verbatim: "2"** (keep T-5819 open until they are narrowed; not accepted as known limits). Plan:
  (a) R3: drop the Edit allow entirely. A `verdict` verb writes the seat's report to its own dispatch's path only (content passed as an argument or stdin the verb reads), so the seat needs no file-write permission at all.
  **R3 fixed in d066c6fd1** (`verdict write-report`, stdin only: Claude Code refuses an argument with a line starting with `#`; the Edit-glob settings are no longer accepted, so a review pinned to a revision between 6d37da5f8 and d066c6fd1 is refused).
  (b) R4: allow rules on this project's ABSOLUTE fw path, via per-dispatch settings derived from the committed file and signed at registration. This changes the T-3580 signed-settings chain, so it gets its own task and review.
  (c) R5: closed inside a seat by R1's fix (explicit ids refused); env-prefixed commands match no allow rule.
- **R5, consistency is not process identity:** an env-prefixed `FW_SIDECAR_AGENT_ID=<other> …` passes the consistency check, but the allow rules do not match an env-prefixed command. → RESIDUAL (low), covered by R1's fix inside a seat.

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

### 2026-12-16T12:56:15Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5819-review-seat-cannot-record-its-verdict-in.md
- **Context:** Initial task creation

### 2026-12-24T11:35:46Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
