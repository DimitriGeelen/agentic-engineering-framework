---
id: T-5892
name: "Producer set must be read from git history with unambiguous framing: a commit's
  message text must never be able to alter or hide another field or record"
description: >
  Found by the independent review of T-5879 round 2 (details private: .context/private/security/T-5879/round2/results/,
  T-5578). The verdict ledger's producer set (T-3581: authors of commits referencing
  a task) is read from a batched git history listing (lib/verdict_ledger.py _all_commit_index
  / producers_checked, format from T-4133, 2026-10-13) whose record framing can be
  influenced by commit message content. Property to hold: no content of a commit message,
  author name or path can change how any record is parsed, so every commit referencing
  a task is attributed to its author; an unparseable record refuses (never skipped).
  Applies to every history reader in the ledger (indexed and fallback paths). Needs
  an adversarial test per reader and its own independent review. Security-relevant:
  it bears on whether a producer can review their own work.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [security, review-ledger, provenance]
components: [agents/task-create/update-task.sh, lib/access_grants.py, lib/commit_records.py, lib/human_ac_ticks.py, lib/outside_commits.py, lib/render_surface.sh, lib/task_commits.py, lib/verdict_ledger.py, tests/unit/test_t3579_verdict_ledger.py]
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
created: 2026-12-24T22:55:34Z
last_update: 2026-12-25T17:48:34Z
date_finished: 2026-12-25T17:48:34Z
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
bvp_scores_proposed:
  - ts: '2026-12-24T22:57:10Z'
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
cost_estimate_proposed:
  - ts: '2026-12-24T23:00:37Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (2-fabric-paths, 734-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=309,acs=7)
    rubric_sha: e4a00f38e801
---

# T-5892: Producer set must be read from git history with unambiguous framing: a commit's message text must never be able to alter or hide another field or record

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** The independent two-vendor review of T-5879 round 2 (2026-12-24) found that the verdict ledger's git-history readers frame records in a way commit content can influence. Details stay private until fixed (T-5578): `.context/private/security/T-5879/round2/results/`.

**Problem / hypothesis:** Several readers in lib/verdict_ledger.py (and possibly other lib/ modules) list commits with `git log --format=…` and split the output on separator bytes, with the free-text message body inside the same stream. The producer set (T-3581) and the vote-reuse barrier depend on these readers, so any framing ambiguity bears on whether a producer can review their own work. The batched index dates from T-4133 (2026-10-13).

**Goal:** Every git-history reader in the review ledger parses records so that no commit message, author or path content can change how any record is read; an unparseable record refuses instead of being skipped.

**Expected outcome:** The producer set contains every author of every commit referencing a task, whatever its message says; reviews that depend on it are trustworthy again.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] Every git-history reader that feeds the producer set, vote reuse, ledger provenance or component attribution (all `git log`/`rev-list` parses in lib/verdict_ledger.py, plus any other lib/ module found by grep that frames records with separator bytes) reads structured fields in a way message/author/path content cannot alter (e.g. commit ids first, then per-commit fields read separately or NUL-framed with a validated field count; paths via `diff-tree -z`); listed in the build report
- [x] An unparseable or malformed record makes the reader refuse (the caller treats it as an error), never `continue`
- [x] `GIT_NO_REPLACE_OBJECTS=1` on these verification reads
- [x] Adversarial tests for each reader (indexed and fallback paths): messages containing each separator byte, NUL-like and control characters, fake path lists; the author still appears in the producer set and the commit still counts for vote reuse
- [x] Existing verdict-ledger, judge and attribution tests green with and without PROJECT_ROOT; `bin/fw test invariants` passes; a two-vendor independent review of the change before close
- [x] M1 (round 2): every git failure in the `task_commits` command exits 3 with a reason; only "no git repository at all" stays an empty answer; each in-repo caller treats exit 3 as undetermined, in the safe direction (listed in the build report)
- [x] M2 (round 2): the readers that need the whole history refuse on a shallow repository and when a listed commit's parent is missing from a full walk; grafts are not honoured
- [x] M3 (round 2): `task_commits.py files -z` prints exact paths ended by NUL and the in-repo scripts use it; line mode refuses (exit 3) a path with a newline or bytes that are not UTF-8
- [x] M4 (round 2): one ownership function (git's subject, ASCII task ids) and one mention function, used by the index, the fallbacks, vote reuse and staleness
- [x] M5 (round 2): staleness, components and task-file versions see submodule changes whatever `.gitmodules` says, and what a merge changed against its first parent; a merge is producer work (staleness part moved to T-5904, operator 2026-12-25)
- [x] M6 (round 2): a date that cannot be read is in range; grant and outside-commit reads use the reader's environment; text that is not UTF-8 refuses instead of crashing
- [x] N1 (round 3): the shared owned-commits reader, the ledger and tick audits and the outside-commit reader refuse incomplete history before they filter; the `task_commits` command exits 3 on a shallow clone (grant audit: T-5901)
- [x] N2 (round 3): a walk of all refs is complete only when every ref's object exists, every commit tip (tags peeled, worktree HEADs included) is in it, and git gave no warning
- [x] N3 (round 3): the readers this task changed take the repository from the directory only, whatever git variables are inherited, and all run with the same settings, commit-graph off included; the caller's own configuration entries stay
- [x] N4 (round 3): the append-only checks read every version on both sides of a merge and hold each one against every parent
- [x] N5 (round 3): a path the task had changed by the reviewed revision and that differs at HEAD makes the verdict stale; an owned merge counts for the components against each of its parents
- [x] N6 (round 3): "no repository" only when git says exactly that and no whole or damaged repository, bare ones included, is found at or above the directory; everything else is an error
- [x] N7 (round 3): whoever made a commit that mentions or belongs to the task is a producer; a branch name counts as a mention, a longer id does not
- [x] N8 (round 3): a refused read is `files_unknown` in the servicing row and `components_unknown` beside `components:`; tick-ledger digests tell unreadable from absent; messages, identities and judged text decode strictly or refuse
- [x] N9 (round 3): a commit that descends from one in the date range is in range whatever its own date; a date that is not ISO 8601 refuses
- [x] N10 (round 3): the close-path test closes a task with the real script while the history cannot be read
- [x] S1 (round 3b): a green is stale when the task's own later commit changed a reviewed path, or when a merge after the reviewed revision drops what the task had done, judged against every parent, whatever id the merge carries; later non-merge work of others on the same file is not stale; measured on this repository (staleness moved to T-5904, operator 2026-12-25; the round-3b code stays until it lands)
- [x] S2 (round 3b): ownership and mentions match on the raw message bytes, so a commit that is not valid text blocks no other task and is still attributed; text read as policy (names, addresses, co-author trailers) decodes strictly or refuses
- [x] P1 (round 4): the append-only checks and the ledger ask for complete history before anything is filtered out, and a history that cannot be read is a fault also when the file is absent now; the readers that do not ask themselves have a pinned list of callers, each tested
- [x] P2 (round 4): evidence at the reviewed revision that cannot be read is a fault; "not there yet" is only what the tree listing says
- [x] P3 (round 4): a ledger commit's prose need not be text, who made it must be; an unsupported encoding refuses only where that commit's text is needed
- [x] P4 (round 4): one remaining piece of a git repository makes "no repository" refuse; ordinary directories with ordinary names do not; damage of several pieces at once is tested
- [x] P5 (round 4): a configuration count git would not accept is a refusal in every reader and command, never a crash
- [x] P6 (round 4): the refs private to every worktree are enumerated and walked, also when the worktree's files are gone
- [x] P7 (round 4): a close that needs a reviewer's verdict refuses on history that cannot be read, and withdraws nothing
- [x] U1 (round 5): "never was in a repository" holds only when no review log has a row, no criterion of the task carries a verdict and no inherited variable names a repository; otherwise the readers and the close refuse
- [x] U2 (round 5): while a commit declares an encoding that can hide a task id, the producer, file, component and verdict questions refuse for every task; encodings that keep ASCII are matched on their bytes; the audit names every such commit
- [x] U3 (round 5): one shared check refuses when a directory nearer than the repository git took holds part of another one; what is left of a repository and cannot be looked at, or not all of it, is not "none"
- [x] U4 (round 5): a HEAD that names no commit is an empty history only without any other ref, worktree HEAD or HEAD log
- [x] U5 (round 5): "could not be read" is a type of its own from the evidence checks to the close, and the close stops on it before it withdraws a tick (the staleness check still gives plain text: T-5904); the shallow-history message names the remedy
- [x] U6 (round 5): the state token follows the reftable format; the list of callers sees every import form and alias
- [x] W1 (round 6): a git call that fails at the object check, the ancestry check or the commit range of a reused vote gives the "could not be read" type; only git's own status for "absent" and "not an ancestor", on a whole history, means that
- [x] W2 (round 6): the close asks for every answer before its first write and stops when one cannot be read, also when only the second look fails
- [x] W3 (round 6): only the documented status for "no log" means that HEAD has no log; any other raises
- [x] W4 (round 6): tests make each of these calls fail, at the first and at the second look, on an open and on a ticked criterion, and no tick is written or withdrawn
- [x] Y1 (round 6b): a note that something could not be read makes the decision and the close unreadable, also when the panel evaluation returns no fault
- [x] Y2 (round 6b): the close records torn ledger lines only after every criterion is decided, for green and non-green results alike; when a later one cannot be read, no file changes
- [x] Y3 (round 6b): "missing" from git's object listing means absent only beside a new walk of every ref that does not list the commit; that `dispatch_record` and `_signed_ok` raise when a file cannot be read is tested, and the report names the lines
- [x] Y4 (round 6b): the tests also raise a timeout, a missing git and a refused permission; a later criterion fails after an earlier decision; a real red vote of an earlier run is not left out
- [x] Y5 (round 6b): every caller of `reusable_votes` and `operator_resolutions` handles the typed fault, and nothing calls `panel_sources`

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

python3 -m pytest -q -p no:cacheprovider tests/unit/test_t5892_commit_record_framing.py tests/unit/test_t5892_round2_history.py tests/unit/test_t5892_round2_callers.py tests/unit/test_t5892_round3_history.py tests/unit/test_t5892_round3_callers.py tests/unit/test_t5892_round3b.py tests/unit/test_t5892_round4_completeness.py tests/unit/test_t5892_round4_records.py tests/unit/test_task_commits.py > /tmp/t5892-verify.out 2>&1 && grep -q passed /tmp/t5892-verify.out
bin/fw vendor self --check --task T-5892

## RCA

**Symptom:** an independent review found that commit content could influence how the ledger's history readers parsed a record.
**Root cause:** free text and structured fields shared one stream, delimited by bytes the free text may contain, and a record that did not parse was skipped.
**Why structurally allowed:** each reader had its own copy of the format, so a fix in one did not reach the others, and no test fed a reader hostile content.
**Prevention:** one shared reader (`lib/commit_records.py`) framed by id and length that refuses what it cannot read, and `tests/unit/test_t5892_commit_record_framing.py`, which runs every reader against the same hostile inputs.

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

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

### 2026-12-25 — independent review round 1 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5892/results/`. Both: the new reader's framing holds (no content-driven mis-attribution or forged paths found); most changed readers refuse correctly. Round 2 → FIX (property level):
- M1: every history-read failure in the `task_commits` CLI is an error exit, not an empty result.
- M2: checks that need complete history refuse on a shallow repository (or verify every parent is in the walked set).
- M3: `task_commits.py files` output cannot be split by path content (a NUL-framed mode for callers, or refusal of unsafe paths); non-UTF-8 paths do not crash.
- M4: one definition of "this commit belongs to the task" across all readers (subject handling and ASCII-only task-id digits in the index, fallbacks and staleness).
- M5: staleness and component attribution see submodule (gitlink) changes regardless of `.gitmodules` ignore settings, and see content a merge introduces (or an owned merge that differs from its automatic merge counts as work).
- M6: unreadable dates refuse or count as in scope; every git read in the changed modules (grant provenance and outside-commit helpers included) uses the reader's environment; strict-decode crashes become refusals.
- Not chosen: rewriting existing callers that already swallow git failures in shell (render surface, update-task); recorded as a residual unless M1 covers them through the CLI exit code.

### 2026-12-25 — independent review round 2 (codex UNSAFE, claude-code UNSAFE; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5892/round2/results/`. Both: framing (M3) holds; ownership is consistent. Both find ways history can still be incomplete while git exits 0. Round 3 → FIX (property level):
- N1: every public history API (the shared owned-commits reader included, and the ledger and outside-commit audits) refuses incomplete history before it filters.
- N2: "complete" covers every ref: each ref's object exists, every commit tip is in the walk, and a ref warning refuses.
- N3: no inherited environment can point a verification read at another repository; every verification read (not only the shared reader) runs with the same settings, the commit-graph off included.
- N4: walks of a file's versions (verdict ledger, history-fault walk) see every parent's version, and append-only holds against each parent, not just a linear prefix.
- N5: staleness compares the paths the task changed between the reviewed revision and HEAD directly, so content a merge throws away is seen.
- N6: a damaged repository (a bare one included) is never read as "no repository".
- N7: everyone whose commit the task owns is in the producer set (ownership implies mention).
- N8: "could not read" stays distinct from "absent" in callers (servicing ledger, close components, tick-ledger digests); policy text decodes strictly.
- N9: a date window cannot drop a commit by a backdated date, and an unreadable window refuses.
- N10: the close-path test drives a failing reader instead of searching source text.
- Split out: grant-provenance completeness (signer history read in full, completeness before any provenance decision, absent vs unreadable) → T-5901; different module, own review.

### 2026-12-25 — round 3 follow-up: how wide staleness is, and strict decoding (round 3b)
- **Chose (operator, 2026-12-25, verbatim: "go with the narrower N5 staleness rule"):** a review green is stale when the task's own commits changed a reviewed path after the reviewed revision, or when a merge drops content the task added — judged against every parent of that merge, whichever task's id the merge carries. A later edit to the same file by unrelated work does not make it stale.
- **Why:** the round-3 rule (any difference in the task's paths between the reviewed revision and HEAD) closed the reviewers' gap but made 131 of 149 reviewed revisions stale (20 before), 11 of them on active tasks, for edits that were not this task's code.
- **Rejected:** keeping the round-3 rule (option 1) and measuring first (option 3).
- **Chose (agent, operator informed, no objection):** task-id matching for ownership and mentions works on the raw message bytes (ASCII-only), so a message that is not valid text cannot block history reads; strict decoding stays where message text is interpreted as policy.
- **Why:** with strict decoding everywhere, one malformed message anywhere in history permanently blocks every all-refs read.
- Filed: the remaining readers outside this task's files that do not use the shared git settings → T-5903.

### 2026-12-25 — independent review round 3 + 3b (codex UNSAFE, claude-code UNSAFE; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5892/round3/results/`. Both: N2-N4, N7, N9, N10 hold for the cases shown; S2 (matching on bytes) is sound. The blocking findings are about S1, the staleness rule: judging whether reviewed code still ships by counting lines lets a green survive for code that is moved, neutralised or reverted; a revert or a commit under another task id by the same producer counts as "other work"; a reviewed revision that is no longer in HEAD's history is not stale; renames end the protection. Non-staleness gaps: completeness is checked after filtering in two places; an unreadable evidence blob passes; one undecodable message can still fault the ledger; a heavily damaged bare repository can read as "no repository"; an over-long config count crashes; other worktrees' private refs are not enumerated.

### 2026-12-25 — scope: staleness split out; "work of others" by who made it (operator)
- **Chose (operator, 2026-12-25, verbatim: "split staleness out and define work of others by who made it"):** the staleness rule (M5/S1) moves to T-5904, which defines "work of others" by identity (producers, mentions, reverts), plus ancestry and git's clean merge. T-5892 round 4 fixes only the non-staleness gaps and then closes on its own review.
- **Why:** staleness is a separate property from history framing and completeness, and line counting cannot tell other people's work from a producer undoing reviewed code.
- **Rejected:** one more combined round; content-based checks for staleness.
- Until T-5904 lands, the round-3b staleness code stays in place (stricter than round 2, weaker than T-5904's rule).
- Round 4 → FIX (property level): P1 completeness is checked before any filtering, whenever HEAD exists, and the fault is recorded even when the file is absent now; P2 an evidence blob that cannot be read is a fault, distinct from "absent at that revision"; P3 the ledger's commit identities are read without strict decoding of prose, and an unsupported encoding header refuses only reads that need that commit's text; P4 any remaining repository evidence makes "no repository" refuse; P5 an invalid or over-long config count is a refusal, not a crash; P6 refs private to other worktrees are enumerated (or the limit is documented and tested); P7 a close that needs a reviewer verdict refuses on damaged history.

### 2026-12-25 — independent review round 4 (codex UNSAFE, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5892/round4/results/`. Both: P1, P2 (in the reader), P5, P6 hold; failing the audit on shallow or unreadable history is fail-closed and proportionate. Gaps: the "no repository" exemption added this round can be reached by a project that does have history; a commit encoded so the raw bytes do not contain the ASCII task id drops its author from the producer set; a damaged inner repository is replaced by a healthy outer one; an unborn HEAD skips completeness; an unreadable evidence blob is not treated as unreadable by the close path. Round 5 → FIX (property level):
- U1: the no-repository exemption applies only when no review log has rows, no criterion carries a verdict annotation, and no repository-selecting variable was discarded; otherwise refuse. The test that allowed rows is changed to expect refusal.
- U2: a commit whose declared encoding is not ASCII-compatible (UTF-16/32, UTF-7 and similar) makes task-dependent history queries refuse; ASCII-compatible encodings keep byte matching; the audit names every such commit.
- U3: one shared preflight refuses when a directory between the project and the repository git selected holds repository evidence (a nearer damaged repository is never replaced by an outer one); evidence inspection that is truncated or uncertain is "unverifiable", not "none".
- U4: an unborn HEAD with any other ref, worktree HEAD or non-empty HEAD log is a completeness fault.
- U5: "could not read" is a typed fault carried from evidence checks to the close path and evaluated before any withdrawal; the audit's shallow-history message names the remedy (full-depth fetch).
- U6: the state token covers reftable; the caller-pinning test covers import forms and aliases.

### 2026-12-25 — independent review round 5 (codex UNSAFE, claude-code UNSAFE; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5892/round5/results/`. Both: U2 holds for UTF-16/32, UTF-7 and EBCDIC and its blast radius is acceptable as fail-closed; U6 holds. Two groups of findings. (A) Filesystem-level manipulation of the repository by a process on this host: removing or relocating `.git` under an outer repository, a dangling object-store link, deleting refs and logs while leaving review logs or annotations, and multibyte encodings whose trail bytes are ASCII letters next to a task id. (B) Plain defects in the typed "could not read" path: two readers still turn a failed git call into an ordinary "invalid"/"not an ancestor", the close step re-decides without stopping on unreadable, and a reflog probe treats any failure as absence.

### 2026-12-25 — scope: on-host manipulation is the T-3581 limit; final round fixes real defects (operator)
- **Chose (operator, 2026-12-25, option "1"):** findings that need a process on this host to manipulate the repository or the review logs on disk (relocating or removing `.git`, dangling links, deleting refs or logs, planting rows, encodings chosen to hide an id) are accepted under the existing identity limit T-3581 — such a process can already read the signing key and forge a valid-looking record. Only real defects are fixed. If the final round's review finds only that class, the task closes.
- **Why:** five rounds each closed their targets while the reviewers found new variants of the same class, which gives no protection beyond what T-3581 already concedes; the real defects can withdraw a valid tick by accident.
- **Rejected:** fixing every on-host variant (option 2).
- Round 6 (final) → FIX (property level): W1 the remaining readers that turn a failed git call into "invalid" or "not an ancestor" (`_worker_fault`'s object check, `_producer_commits_between`, the vote-reuse caller) return the typed unreadable fault; only the documented "absent"/"not an ancestor" exit statuses mean that; W2 the close step stops on unreadable before any write when it decides again (or reuses the preflight's decisions); W3 the reflog probe accepts only the documented absence status and raises otherwise; W4 tests inject a failure at each of these points and assert no tick is written or withdrawn. The multibyte-encoding note goes to T-5903.

### 2026-12-25 — independent review round 6 (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5892/round6/results/`. Both: W1 and W3 hold; neither found a path that wrongly writes or withdraws a tick outside the accepted residuals. Small remaining items → round 6b (property level), then a narrow confirmation review of that diff only:
- Y1 an unreadable note during panel evaluation is reported as unreadable even when the evaluation returns no fault.
- Y2 torn-ledger diagnostics are collected and written only after every decision succeeds, for green and non-green results alike.
- Y3 the helpers the reuse and object checks lean on (`require_complete_history` on a "missing" object answer, `_signed_ok`, `dispatch_record`) surface read failures as the typed fault; where they already do, the build report says so with the line.
- Y4 failure injection also raises `TimeoutExpired`, `FileNotFoundError` and `PermissionError`; a multi-criterion close where a later criterion fails after an earlier decision; a real red vote from an earlier run.
- Y5 callers of `reusable_votes`, `operator_resolutions` and the removed `panel_sources` are checked: decision-making callers pass `unread` and handle the typed fault; no caller of a removed name remains.

### 2026-12-25 — confirmation review of round 6b (codex SAFE-WITH-FIXES, claude-code SAFE-WITH-FIXES → SAFE by its own condition; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5892/round6b/results/`. Both: Y1, Y2, Y4 hold; neither found a wrongly written or withdrawn tick. claude-code made its SAFE verdict conditional on `whole_history` catching a branch tip the walk skips: verified in `lib/commit_records.py` `whole_history` → `require_complete_history(root, got, tips)`, which refuses when any tip from `_tips` is not in the walk, so that condition holds. Remaining, none changing a tick:
- `_as_close` returns an ordinary reason where the decision carries the typed unreadable one, so `satisfying_verdict`'s callers see a refusal rather than "could not read" → moved to T-5904 (it edits the same function's neighbours).
- A torn line in the dispatch register reads as "not registered"; a short or uppercase revision in `_is_commit` → recorded in the private residuals; T-5903 takes read failures of the remaining readers.
- **Chose:** close T-5892 on this review under the operator's ruling (only non-tick items remain, each with an owner). **Rejected:** a further round for items that change no tick.


<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-24T22:55:34Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5892-producer-set-must-be-read-from-git-histo.md
- **Context:** Initial task creation

### 2026-12-24T22:57:08Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-25T17:48:34Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-29f631d1
- **Timestamp:** 2026-12-25T17:50:31Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Per-AC findings:**

- **AC#1 (Agent)** — Every git-history reader that feeds the producer set, vote reuse, ledger provenance or component attribution (all `git log`/`rev-list` parses in lib/verdict_ledger.py, plus any other lib/ module found
  - **AC-verify-mismatch** (narrow, heuristic) — `path=lib/verdict_ledger.py in: Every git-history reader that feeds the producer set, vote reuse, ledger provenance or component attribution (all `git log`/`rev-list` parses in lib/v`
