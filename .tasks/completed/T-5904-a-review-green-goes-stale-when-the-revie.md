---
id: T-5904
name: "A review green goes stale when the reviewed work stops shipping: later changes
  by the task's producers, a lost reviewed revision, or a merge that differs from
  git's clean merge"
description: >
  Split from T-5892 (operator 2026-12-25)

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: []
components: [lib/commit_records.py, lib/verdict_ledger.py, tests/unit/t5079_declared_release_artifacts_test.py, tests/unit/test_t3579_verdict_ledger.py]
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
created: 2026-12-25T11:55:56Z
last_update: 2026-12-26T23:24:59Z
date_finished: 2026-12-26T23:24:59Z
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
  - ts: '2026-12-25T12:00:42Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (2-fabric-paths, 734-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=307,acs=9)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-25T12:01:28Z'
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
  - ts: '2026-12-26T18:46:21Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 0
      D2: 0
      D3: 0
      D4: 0
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=0 (no-signal); D2=0 (no-signal); D3=0 (no-signal); D4=0 
      (no-signal); F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0 (no-signal);
      F3=0 (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-5904: A review green goes stale when the reviewed work stops shipping: later changes by the task's producers, a lost reviewed revision, or a merge that differs from git's clean merge

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** Split from T-5892 by the operator, 2026-12-25 (verbatim: "split staleness out and define work of others by who made it"). T-5892 rounds 3 and 3b changed when a reviewer's green verdict goes stale (`_stale_fault` in `lib/verdict_ledger.py`). Their two-vendor review (codex and claude-code, both UNSAFE; private: `.context/private/security/T-5892/round3/results/`) found that judging "does the reviewed code still ship?" by counting lines can be fooled.

**Problem / hypothesis:** The current rule (round 3b) treats as "work of others" anything not owned by the task's subject line: a plain revert, a fixup, or a commit under another task id by the same producer. It does not notice a reviewed revision that has left HEAD's history, a rename, or a merge that moves or disables the reviewed code without removing a line. So a green can stand for code that no longer ships.

**Goal:** A green is stale exactly when the reviewed work may no longer ship, decided by who made a later change and by git's own merge, not by line counts. Operator's earlier ruling still holds: later edits by others are not stale.

**Expected outcome:** A green goes stale when (a) a commit after the reviewed revision touches a reviewed path and is by one of the task's producers, mentions the task, or reverts one of its commits; (b) the reviewed revision is not an ancestor of HEAD; or (c) a merge's result for a reviewed path differs from git's clean merge of its parents. Edits to those files by anyone else do not. Known limit (accepted residual T-3581): identities are strings any same-user process can set.

## Acceptance Criteria

### Agent
- [x] Rule (a): a post-review commit touching a reviewed path (renames followed) is stale when its message mentions the task (ownership included) or it reverts an owned commit (`This reverts commit <sha>`); otherwise not — no identity clause (operator ruling 2026-12-25)
- [x] Rule (b): a reviewed revision that is not an ancestor of HEAD makes the green stale
- [x] Rule (c): for each merge after the review that touches a reviewed path, the result for that path equals git's clean merge of its parents (`git merge-tree --write-tree`); a conflict or any difference is stale
- [x] The round-3b line-count rule is removed; failure to answer any of (a)-(c) is "stale" (refusal), never "not stale"
- [x] Behavioural tests: plain revert, fixup and no-colon subjects, a commit under another id by a producer, an edit by a non-producer (not stale), a reset/squash that loses the reviewed revision, a rename then drop, a merge that moves or neutralises the reviewed code, a binary or submodule edited after review then dropped by a merge
- [x] Measured on this repository: stale reviewed revisions before, with round 3b, and with this rule (stated in the build report); existing tests green; `bin/fw test invariants` passes
- [x] R1: reviewed paths are followed through renames from the task's commits up to the reviewed revision and after it; a path whose old name was restored is still followed to its successor
- [x] R2: a revert of a merge that brought in the task's work is stale, judged against the parent the revert goes back to; a reverted id that cannot be resolved is unreadable
- [x] R3: git's clean merge is recomputed without merge attributes or drivers; a path that a driver still governs is stale
- [x] R4: only a conflict or a difference in a reviewed path of a merge counts; a merge the task owns counts only where it differs from git's own; a merge equal to git's own is judged by (c) alone
- [x] R5: a reviewed path that disappears after the review without a rename git can name is stale
- [x] Round 3, content check (replaces rules (a) and (c) and R1-R5 above where they differ): the reviewed change, from before the task's first commit to the reviewed revision, is compared with HEAD line by line, a renamed file under its new name; any part that is not there as reviewed makes the green stale, and the reason names the first one
- [x] Round 3, kept rules: later work of the task, or a later commit that names it on a reviewed file, is stale; a reviewed revision outside HEAD's history is stale; what git cannot answer is the typed unreadable reason
- [x] Round 3, tests: every scenario of both review rounds gives the right answer, and so do an edit next to the reviewed lines (stale) and one further away (not stale) (`tests/unit/test_t5904_round3_content.py`)
- [x] F1: a reviewed path whose type differs at HEAD (file, link, submodule), or a link or submodule that differs in any way, is stale, asked before content is compared; the executable bit counts only when it was part of the change
- [x] F2: kept answers are per complete entry (mode and object), so a later HEAD that changes only the type gets its own answer
- [x] F3: what a task commit undid that others had done before the review is reviewed work: the change from each of the task's commits' parents to the reviewed revision must stand too, and a file the task took away is protected unless only the task ever added it, also when there is nothing before the task's work
- [x] F4: when a reviewed file is gone, every file git finds made from it must have the change
- [x] F5: a file the task made is new as a whole, however much it is like one somebody else deleted; only the task's own move gives it a past
- [x] F6: every command that names paths runs at the top of the repository with `--no-relative`
- [x] F7: an empty difference, or one with nothing to check, is compared with the trees themselves; a disagreement is the typed unreadable reason
- [x] F8: a later merge that names the task and changes a reviewed file against any of its parents is stale
- [x] F9: paths, sources included, are given to git in groups that fit on a command line; an operating-system error is the typed unreadable reason
- [x] G1: a reviewed file that is absent under its own name at HEAD is stale; no successor is looked for after the review (replaces F4 there)
- [x] G2: every reviewed path is compared with HEAD directly; the set of changed paths serves only to find new work, and is believed only when git's comparison and the full listings of both revisions agree
- [x] G3: each task commit's version of a file is compared with the reviewed revision, so what others moved out of it before the review is protected where it went
- [x] G4: a file of the task that was gone by the review, and whose work git does not find in another file, makes the green stale after any later change outside framework state and release artifacts
- [x] G5: a declared release artifact is left out only when the project declares it both at the reviewed revision and at HEAD, read from git, and matched on a path boundary
- [x] G6: no inherited pathspec variable changes the answer
- [x] G7: a git listing, id or size that is incomplete or malformed is the typed unreadable reason
- [x] G8: a merge of the task after the review counts with everything it differs in from any of its parents
- [x] G9: whole git commands have a size limit; commit ids go by standard input or in groups, and what cannot be bounded is the typed unreadable reason
- [x] H1: each task commit's work in a file is compared with what the task's next commit there started from, on every line of descent, or with the reviewed revision; where it is not whole the file is unplaced, found elsewhere or not, and the green is stale after any later change (replaces the placement test of G4); order is by ancestry only
- [x] H2: any work of the task after the review, outside framework state and release artifacts, is stale, whatever became of it, unless everything that ships is as it was reviewed
- [x] H3: files changed before the review by commits that name the task and are not its own are unplaced
- [x] H4: an object that is missing is accepted only for a submodule entry; any other is the typed unreadable reason
- [x] H5: an answer for another number of commits than were asked about is the typed unreadable reason
- [x] H6: a git read that cannot be started raises the ledger's own type, and every error the check can meet is a refusal
- [x] H7: git's rename limit is always given, so no configured limit skips the comparison (tested)
- [x] H8: the pass without following moves is described as what it is: it can only refuse more, never less
- [x] J1: a commit after the review that names the task and touched a reviewed path, or that starts from or makes a file made from a reviewed one, is stale whatever became of that path; naming the task in work that touches none is not
- [x] J2: a history that is cut short is the typed unreadable reason; the task's commits before the review are read from the reviewed revision's own history; with none of its own there, any later change is stale
- [x] J3: the recorded revision is the whole or abbreviated id of a commit and resolved once; a name, an ambiguous id or anything else is the typed unreadable reason
- [x] J4: a directory in the place of an asked path does not make a readable history unreadable; any other row that was not asked for still does
- [x] J5: tests for one line of several that displaces the work, across criss-cross and octopus merges, and for a merge of others that drops it
- [x] K1: a file the task added and took away again before the review is part of the reviewed change: at HEAD again, whoever brought it back and by whatever kind of commit, the green is stale
- [x] K2: when the task's own commits before the review left nothing to compare with, any later change that ships is stale
- [x] K3: the commits before and after the review are selected by one shared predicate, and every subject form that makes a commit the task's own passes it (tested)
- [x] K4: an inherited `GIT_DIFF_OPTS` has no part in what is read
- [x] K5: a malformed answer to any of the history readers is the typed unreadable reason, caught by name (tested for each)
- [x] K6: the recorded revision is the whole id of a commit, 40 or 64 digits; anything shorter is the typed unreadable reason (replaces J3's abbreviated id; all 463 recorded rows hold a whole id)
- [x] L1: a file the task took away and that others brought back before the task's next commit on it, or before the review, is work that did not stand: any later change that ships makes the green stale; a file the task itself made again is not (tested)
- [x] L2: only a removal, or a file that differs between before the task's work and the review, is something to compare with (tested)
- [x] L3: a commit of the task after the review that changes no file at all makes the green stale, unless everything that ships is as it was reviewed; one that changed only framework state or release artifacts stays exempt as in H2, because the commit that records the verdict is one (counting those too makes 149 of 149 greens stale)
- [x] M1: a later commit that names the task and makes a file from one the task took away makes the green stale, from any version the file had before one of the task's commits; a file that was there beside the removed one is not made from it (tested)
- [x] M2 (as ruled by the operator 2026-12-26, see Decisions): of the task's later commits those that change nothing but framework state and release artifacts (`dist/`, declared paths) are exempt, as T-4779 and T-5079 have it; one that also touches anything else makes the green stale. When nothing but these changed since the review, nothing is asked (tested, also with one release commit of two tasks; measured: 121 of 149 before and after)
- [x] M3: framework state is a list of named places; every other file under `.context/` and `.tasks/` is compared like any work (tested for each entry; measured: 121 of 149 before and after)
- [x] M4: a subject that lists the task in any place of its opening list makes the commit the task's own (it already did; tested with an unrelated file and without one)
- [x] M5: `fw reviewer verdict status` lists, for a green that counts, the task's own commits since the reviewed revision with their paths
- [x] M6: one answer of git's is read up to 256 MiB and file content is compared up to 64 MiB at a time; more is the typed unreadable reason, and of a file that is not text only the first 8000 bytes are read (tested with small limits)
- [x] M7: the boundary of the exemption is tested from both sides: state, state with a file, state with a reviewed file, no file, `dist/`, a declared artifact, and a tree that ships as reviewed; a listing of paths that came with a warning is refused
- [x] N1: a file that a later commit naming the task touches is compared with the reviewed and the removed files whatever was under its name before: it is made from one when it was absent at the reviewed revision or before that commit, or was not like that one then; a comparison that cannot be made is the typed unreadable reason (tested with a removed and a reviewed file, and with a later commit that touches or drops the new file)
- [x] N2: every git read forces `core.precomposeUnicode=false` beside `core.commitGraph=false` (tested as a setting, on Linux)
- [x] N3: the precedence is stated and tested: when all that ships is at HEAD as at the reviewed revision the green stands, also after an empty commit of the task or a change of the task's and its revert
- [x] N4: `fw reviewer verdict status` also lists the later commits that only name the task, apart from the task's own, and says so when there is not enough memory to read them (tested)
- [x] N5 (as ruled by the operator 2026-12-26, see Decisions): `.context/arcs/`, `.context/qa/` and the project registers (`.context/concerns.yaml`; in `.context/project/`: assumptions, concerns, decisions, learnings, patterns, practices) are compared like any work, so an edit to a register entry the task delivered makes the green stale; but a later commit whose paths all lie in those registers, framework state or release artifacts is no new task work, and one that also touches anything else, an arc or a QA file included, still is (tested for each; measured: 128 of 149 greens stale with and without the exemption, 121 before the registers were compared, 16 on active tasks throughout)
- [x] N6 (follows from the same ruling): in a project register file, what is only added after the last line of a reviewed change does not adjoin it, also when others appended before the review or the task made the register, so an append leaves the green standing; a changed or removed reviewed line, or a line put between reviewed ones, is stale, and outside the registers the rule is as it was (tested for each; measured: 122 of 149 greens stale, 128 before)
- [x] P1: an answer of git's that was not read to its end or to the limit is never returned, also when git exited 0: the failure of the reader thread is raised in the caller and is the typed unreadable reason, and `moves` cannot take it for "no renames" (tested with a reader that fails before anything was kept, and after a hunk that is not about the review)
- [x] P2: when no thread can be started the answer is the typed unreadable reason, not a crash, and no pipe stays open on any way out (tested)
- [x] P3: a removed or reviewed file written over a file that was somewhat like it already makes the green stale when a commit that names the task touches that file and git finds it more alike than before; one that is no more alike than before leaves it standing (tested with identical and lightly edited content, for both; measured: 122 of 149 greens stale, 16 on active tasks, as before)
- [x] P4: in a project register only what is added after the last line of all that was reviewed there is exempt; a line added between two reviewed places makes the green stale (tested in each register)
- [x] Q1: a file that a later commit naming the task touches is compared with what was in its place at the reviewed revision, in each parent of that commit and, for a removed source, just before the removal; it makes the green stale when git finds it a copy of a reviewed or removed file and in any one of these it was absent, had another source or was less alike; one not brought closer than in any of them leaves it standing (tested with both reviewers' scenarios, for identical, lightly edited and 80 % copies; measured: 122 of 149 greens stale, 16 on active tasks, as before)
- [x] Q2: when the reader of git's answer cannot even be made the answer is the typed unreadable reason, and no pipe stays open (tested)
- [x] Q3: git runs in a process group of its own, which is ended when git does not end in time; what still holds the answer open after git has ended is waited for a bounded time and is then the typed unreadable reason; nothing is fetched to answer where git knows `GIT_NO_LAZY_FETCH` (tested with a fake git that leaves a process behind; the last as a setting)
- [x] Q4: the project registers are exactly the seven files the ruling names, pinned by name in a test
- [x] R1: a file that a later commit naming the task touches is also compared with the reviewed files as each parent of that commit has them, so a copy of one that others grew or cut to beyond a factor of two since the review makes the green stale (tested for a new file and over another one, by a commit and by a merge)
- [x] R2: a merge that names the task and keeps a similar sibling that only one of its parents had replaced makes the green stale, whichever parent that is (tested in both orders)
- [x] R3: every git call of `_git_out`, `_show_bytes`, `common_ancestor`, `_yes`, `no_repository` and the HEAD check runs in a process group of its own, which is ended when the answer is not there in time; that is the typed unreadable reason (tested with a fake git that leaves a process holding its stdout, for `_git_out`, `common_ancestor` and the HEAD check)
- [x] R4: a `.framework.yaml` that is not UTF-8 is the typed unreadable reason, not a crash (tested, at the review and since)
- [x] R5: a process group is only ended while git, its leader, is not reaped yet, so its id cannot be another group's (tested; also that nothing is signalled afterwards)
- [x] R6: a commit naming the task that changes the content of a file, as much alike afterwards as before in whole per cent, makes the green stale; the accepted cost is that a small unrelated edit of such a sibling does too (tested; measured with R1: 122 of 149 greens stale, 16 on active tasks, as before)
- [x] A two-vendor independent review of the change before close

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
python3 -m pytest -q tests/unit/test_t5904_staleness.py > /tmp/t5904-v.out 2>&1 && grep -q passed /tmp/t5904-v.out
python3 -m pytest -q tests/unit/test_t5904_round2_history_of_the_paths.py > /tmp/t5904-r2.out 2>&1 && grep -q passed /tmp/t5904-r2.out
python3 -m pytest -q tests/unit/test_t5904_round3_content.py > /tmp/t5904-r3.out 2>&1 && grep -q passed /tmp/t5904-r3.out
python3 -m pytest -q tests/unit/test_t5904_round6_displacement.py tests/unit/test_t5904_round6_answers.py > /tmp/t5904-r6.out 2>&1 && grep -q passed /tmp/t5904-r6.out
python3 -m pytest -q tests/unit/test_t5904_round10_history.py tests/unit/test_t5904_round10_answers.py tests/unit/test_t5904_round10_status.py > /tmp/t5904-r10.out 2>&1 && grep -q passed /tmp/t5904-r10.out
python3 -m pytest -q tests/unit/test_t5904_round11_history.py tests/unit/test_t5904_round11_answers.py > /tmp/t5904-r11.out 2>&1 && grep -q passed /tmp/t5904-r11.out
python3 -m pytest -q tests/unit/test_t5904_round11b_registers.py tests/unit/test_t5904_round11c_appends.py > /tmp/t5904-r11c.out 2>&1 && grep -q passed /tmp/t5904-r11c.out
python3 -m pytest -q tests/unit/test_t5904_round13_history.py tests/unit/test_t5904_round13_answers.py > /tmp/t5904-r13.out 2>&1 && grep -q passed /tmp/t5904-r13.out
python3 -m pytest -q tests/unit/t4779_stale_review_release_test.py tests/unit/t5116_stale_mention_test.py > /tmp/t5904-w.out 2>&1 && grep -q passed /tmp/t5904-w.out
bin/fw vendor self --check --task T-5904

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

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

### 2026-12-25 — rule (a) without the identity check (operator)
- **Chose (operator, 2026-12-25, verbatim: "drop the identity check, keep the other rules"):** a post-review commit touching a reviewed path makes the green stale when its message mentions the task (ownership included) or it reverts one of the task's commits; the author/committer-in-producer-set clause is removed. Rules (b) (reviewed revision not an ancestor of HEAD) and (c) (a merge whose result for a reviewed path differs from git's clean merge) stay, as do the typed unreadable fault and `_as_close` passing it on.
- **Why:** measured on this repository, the identity clause made 129 of 149 reviewed revisions stale (20 before): nearly every commit carries the operator's git identity or the one shared worker name, so identity cannot tell the producer from anyone else. Five active tasks would have needed re-review for edits that were not the producer's.
- **Rejected:** keeping it as built (option 2); per-task worker identities (option 3) — a larger dispatch change, and existing history stays ambiguous; can be a separate task if wanted.
- **Accepted cost:** the same person editing a reviewed file under another task id with no mention of this one is not caught; that deliberate case falls under the T-3581 ruling.
- Criterion 1's wording is updated to match; the follow-up build re-measures stale revisions with this rule before the review.

### 2026-12-25 — independent review round 1 (codex UNSAFE, claude-code UNSAFE; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5904/round1/results/`. (b) holds; (c) holds as written; the typed fault holds for the tested paths. Real gaps reachable by ordinary git use → round 2 (property level):
- R1: the task's reviewed paths are followed through renames up to R (not only after R), and a path whose old name was restored is still followed to its successor.
- R2: a revert of a merge that delivered the task's work (`git revert -m N M`, git's own wording) is recognised: stale when an owned commit is reachable from M but not from the mainline parent; an unresolvable sha is unreadable.
- R3: a reviewed path with a custom merge driver or `merge=union`/`merge=ours` attribute is not trusted as cleanly merged (stale, or recompute without the driver).
- R4: over-refusal: a conflict elsewhere in a merge does not condemn a reviewed path that merged cleanly and matches git's result (parse conflicted paths); an owned merge counts only the paths that differ from its clean merge; a merge that matches git's result is judged by (c) alone.
- R5: rename-chain edges (copy then delete, `git mv -f` onto an existing file, low-similarity moves) are followed, or a reviewed path that disappears is stale.
- **Accepted, not fixed (limits stated in the build report):** a textually clean merge that changes how the reviewed code is reached (behaviour, not text) cannot be judged by git; an undo by someone else with a non-standard message ("Back out …") that does not name the task is later work of others under the operator's ruling.

### 2026-12-25 — independent review round 2 (codex UNSAFE, claude-code UNSAFE; both independent; uses logged)
Details private (T-5578): `.context/private/security/T-5904/round2/results/`. Ordinary git use still lets a green survive: a task delivered by one clean owned merge leaves no reviewed paths at all (a regression from R4: later deletion, mention or revert of that merge goes unnoticed); new task work after R escapes once someone renames it; a revert of a reapply (revert of a revert) is not recognised; a squash or retitled cherry-pick that names the task only in its body is not recognised when reverted; a rename cycle with a reused name hides a deleted file. Also over-refusal when an unrelated file later reuses a reviewed file's old name, and a valid merge-tree output (a conflict with no conflicted file) read as unreadable. Pattern: each round patches one way of following a path through history, and the next round finds another.

### 2026-12-26 — design: the content check replaces path-following (operator)
- **Chose (operator, 2026-12-26, verbatim: "go with the content check for T-5904"):** a green stands while the exact reviewed change is still present at HEAD. At record time the reviewed change (the diff from just before the task's work to the reviewed revision R) is kept as evidence; at each check it is tested against HEAD (as `git apply --reverse --check` tests whether a patch is still applied, with minimal context to limit over-refusal). Present → the reviewed lines ship unchanged, however history got there; not present → stale. Kept from the earlier rules: a commit after R that names the task (new task work) is stale; R not an ancestor of HEAD is stale; any failure to answer is the typed unreadable fault.
- **Why:** path-following needs a rule per way git moves code (renames, merges, reverts of reverts, squashes, cherry-picks); two review rounds each found more, and round 2 introduced a fail-open. A content check answers all of them with one question.
- **Rejected:** a third round of path-following patches (option 2); shipping with the gaps (option 3, carries a fail-open).
- **Accepted costs:** edits by others right next to the reviewed lines can make a green stale (safe direction); a textually clean merge that changes how the reviewed code is reached is still beyond git (stated limit).

### 2026-12-26 — the strict reading stays: 106 of 149 greens stale (operator)
- **Chose (operator, 2026-12-26, verbatim: "keep T-5904 as built"):** the content check as built in round 3: any later change that overlaps or directly adjoins a reviewed line, whoever made it, makes the green stale. Measured at 691ad08ce: 106 of 149 greens stale (28 before), 13 on active tasks; newly affected active tasks T-2410, T-2801, T-3078, T-4239, T-5517 need a new review before they close. Spot-checked by the parent: T-2410's two greens report the reviewed lines of check-active-task.sh as changed.
- **Rejected:** counting only lines the task wrote itself (89 stale; spares T-2410 and T-2801), because a green should stand only while what was reviewed still ships unchanged.
- **Next:** two-vendor independent review of round 3, then close.

### 2026-12-26 — independent review round 3 (codex UNSAFE, claude-code UNSAFE; both independent; uses logged)
- Nine findings between them, all real (details in `.context/private/security/T-5904/round3/results/`): entry type changes with an unchanged object, a memo keyed without modes, changes by others that the task undid between its commits, an archived copy standing in for a removed file, a created file paired with an unrelated earlier removal, the path namespace under a relative-diff setting, an empty difference trusted, a later merge naming the task not seen against every parent, unbounded argument lists.
- Round 4 (f290a9b29, d60b43011, 23a023b81) fixes F1-F9; 264 T-5904 tests pass (parent re-ran them). Measured: 108 of 149 greens stale, 15 on active tasks; T-3541 newly affected. Worker names three remaining gaps (private notes); round-4 review asked to judge them.

### 2026-12-26 — reviews rounds 4-9 and fix rounds 5-10 (summary)
- Reviews 4-8: each found narrower gaps (moves into existing files, displacement before R, mention-only commits after R, incomplete history, displaced whole-file deletions); fix rounds 5-9 closed them. Review 9: both seats SAFE-WITH-FIXES, no fail-open path. Round 10 (b1fe364cb, f487a1a21, a063084a8) did M1-M7. Measured throughout round 7-10: 121 of 149 greens stale, 16 on active tasks. Design exclusions confirmed by the parent from the operator's rulings: a change made and undone before HEAD or before R is not stale (state at HEAD); a later mention touching no reviewed path is not stale (rule (a)).

### 2026-12-26 — release files after R stay exempt (operator)
- **Chose (operator, 2026-12-26, "1"):** keep the T-4779 / T-5079 exemption: a commit after R that touches only release artifacts (top-level `dist/`, or paths a project declares) does not make a green stale, so a release commit that names the tasks it ships does not withdraw their reviews. Round 10's M2 is narrowed back accordingly; its other changes (framework-state-only bookkeeping exemption, the rest of M1-M7) stay.
- **Why:** release artifacts are generated from reviewed sources, which stay protected; M2 would bring back the regression two field reports fixed (every release withdrawing every shipped task's review), at a cost on every release of every consumer that ships that way.
- **Accepted limit:** a hand edit to a declared release artifact in a task commit after R is not caught. A rebuild-comparison check could be a later, separate task.
- **Rejected:** M2 as built (fresh reviews after each such release, or a separate task id per release commit).

### 2026-12-26 — project registers: compare content, exempt register-only commits (operator)
- **Chose (operator, 2026-12-26, verbatim: "go with compare content, exempt register-only commits"):** the project registers (`.context/project/learnings.yaml`, `decisions.yaml`, `concerns.yaml` and the other register files N5 brought into comparison) stay COMPARED, so an entry a task delivered is protected like any reviewed line and an edit to it makes the green stale; but a commit after R whose paths all lie in those registers (alone, or together with framework state or release artifacts) is added to the bookkeeping exemption and does not count as new task work. A commit that also touches anything else still does.
- **Why:** a register entry can be a task's deliverable (a registered gap, a recorded decision), so skipping registers would leave it unprotected; but appending a learning, decision or concern after a review is routine capture the framework asks for, not new work, and re-reviewing for it would teach agents to record less.
- **Rejected:** skipping the registers (entries a task delivered unprotected); comparing them with no exemption (N5 as built: every learning or decision recorded against a task after its review forces a re-review).

### 2026-12-26 — partial copies after R are an accepted limit (operator)
- **Chose (operator, 2026-12-26, verbatim: "accept the limit for partial copies"):** in rule (a), "made a file from a reviewed or removed one" means git's own move/copy detection (similarity at least 50%, plus the exact and over-a-sibling cases rounds 11-12 added). An excerpt of reviewed or removed content written after R into a file git does not recognise as a copy is not caught. This mirrors the limit already accepted for work moved with a larger rewrite before R.
- **Why:** detecting partial derivations reliably is a different and much larger problem; the conservative alternative would make a green stale whenever unrelated later work merely mentions the task.
- **Rejected:** every commit after R that mentions the task and changes a non-exempt path is stale (codex's broader rule).

### 2026-12-27 — confirmation reviews 10-13 and close (both seats SAFE-WITH-FIXES; both independent; uses logged)
- Review 10 (claude-code SAFE-WITH-FIXES, codex UNSAFE on one narrow rule-(a) case) → round 11 (N1-N5) and 11b/11c (register rulings). Review 11 (claude-code SAFE-WITH-FIXES, codex UNSAFE: partial copies, now an accepted limit; reader-thread failure) → round 12 (P1-P4). Review 12 (claude-code SAFE-WITH-FIXES, codex UNSAFE: likeness baseline at one point) → round 13 (Q1-Q4). **Review 13: BOTH seats SAFE-WITH-FIXES**; codex found no surviving-green path outside the stated exclusions; claude-code named one in-scope case (sources of copies taken only at R) and asked for it plus a merge-order test before close. Round 14 (34d284c21, d9e6a0101, d792980d4) fixed those and every other item of both lists (R1-R6). Parent re-ran the T-5904 tests (1,109 passed); regression 4,496 passed with and without PROJECT_ROOT; invariants 175/175; 122 of 149 greens stale, 16 on active tasks. Closed on the two SAFE-WITH-FIXES verdicts with their fixes applied, without a further round (as for T-5879). Results: `.context/private/security/T-5904/round10..round13/results/`.

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-25T11:55:56Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5904-a-review-green-goes-stale-when-the-revie.md
- **Context:** Initial task creation

### 2026-12-25T17:51:15Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-26T23:24:59Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed
- **Reason:** Content-check staleness built across 14 rounds; final confirmation both SAFE-WITH-FIXES, all fixes applied in round 14; tests re-run by parent

## Reviewer Verdict (v1.5)

- **Scan ID:** R-8c94e684
- **Timestamp:** 2026-12-26T23:27:51Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 1

**Per-AC findings:**

- **AC#66 (Agent)** — N5 (as ruled by the operator 2026-12-26, see Decisions): `.context/arcs/`, `.context/qa/` and the project registers (`.context/concerns.yaml`; in `.context/project/`: assumptions, concerns, decisions,
  - **AC-verify-mismatch** (narrow, heuristic) — `path=context/concerns.yaml in: N5 (as ruled by the operator 2026-12-26, see Decisions): `.context/arcs/`, `.context/qa/` and the project registers (`.context/concerns.yaml`; in `.co`
