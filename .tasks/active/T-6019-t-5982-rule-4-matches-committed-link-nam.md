---
id: T-6019
name: "T-5982 rule 4 matches committed link names as substrings: short link names
  (repo, tsc) make ordinary rows cite every report"
description: >
  be.124 field check by proxmox-ring20-management: rule 4 of _mentions in lib/verdict_ledger.py
  searches a committed link's name as a bare substring, so 'repoint' or a T-3188-risk-matrix.md
  path cites every report. Match the name as a whole path component only.

status: started-work
workflow_type: build
owner: agent
horizon: now
tags: [verdict-ledger, be124-field, bug]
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
created: 2026-12-28T13:30:43Z
last_update: '2026-12-28T13:31:37Z'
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
bvp_scores_proposed:
  - ts: '2026-12-28T13:31:37Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 1
      D2: 0
      D3: 0
      D4: 0
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=1 (body:fix-without-learning); D2=0 (no-signal); D3=0 
      (no-signal); D4=0 (no-signal); F-RECALL=2 (body:lightly-promoted); 
      F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 
      (no-signal)
    rubric_sha: e4a00f38e801
---

# T-6019: T-5982 rule 4 matches committed link names as substrings: short link names (repo, tsc) make ordinary rows cite every report

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** proxmox-ring20-management ran the read-only field check of T-5982 (round 9, be.124) on their commit 14734e388 (messages df66e70e and cc507a64, 2026-12-28). It found 189 blocking citations over 173 rows: 24 before the commit, 163 after it, 2 its own. By field: guidance 73, ac_text 18, structured.counter_search.searched 16, check.criteria.*.items.*.location 17, counter_search.found 8.

**Problem / hypothesis:** rule 4 of `_mentions` (lib/verdict_ledger.py) looks for the last part of each committed link's path as a bare substring. Their history holds links named `repo`, `tsc`, `esbuild`, `js-yaml`, `LATEST.md` and others, so "repoint", "repository" and `docs/reports/T-3188-risk-matrix.md:36` (`repo` is in "reports") read as citing a T-764 report. Nearly any later row then ends the exception the operator ruled in T-5982.

**Goal:** a link's name counts only as a whole path component. Rules 1, 2, 3 and 5 and the evidence fields stay exactly as they are.

**Expected outcome:** ordinary words that merely contain a link's name cite nothing; a text that writes the name itself still does. What other rules still find in the field's examples is reported, not changed.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] Rule 4 of `_mentions` matches a link's name only when each side of it is the start or end of the text or a character that is not a letter, digit, `.` or `-`, on the normalised text; rules 1, 2, 3 and 5 and the evidence fields are unchanged
- [x] New tests, failing on the code before: with a link named `repo`, the field's texts and "repository" do not cite; `see repo/x`, `` `repo` ``, `(repo)`, `repo:3`, `_repo_` and `repo—` do; `LATEST.md` cites and `LATEST.md.bak` does not
- [x] All T-5879, T-5892, T-5904, T-5972 and T-5982 tests pass, and `python3 lib/verdict_ledger.py audit` reports 0 failures
- [x] On a fixture with the field's link names, each example text that still cites is listed in Decisions with its rule
- [x] The row counts on our own ledger are measured again (round 9: 354 own task, 143 other, of 463)
- [x] The field-check command in Decisions has the same rule and agrees with `_may_cite` on all our rows
- [x] `bin/fw vendor self --check --task T-6019` is clean, and the review bundle is written and passes the leak check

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
env -u FW_DISPATCHED_WORKER python3 -m pytest -q tests/unit/test_t5982_judge_rewrites_own_evidence.py > /tmp/.t6019a 2>&1 && grep -q passed /tmp/.t6019a
env -u FW_DISPATCHED_WORKER python3 -m pytest -q tests/unit/test_t5972_declared_review_files.py tests/unit/test_t5879_run_end_and_operator_commits.py > /tmp/.t6019b 2>&1 && grep -q passed /tmp/.t6019b
python3 lib/verdict_ledger.py audit > /tmp/.t6019c 2>&1; grep -qE "row\(s\), 0 failure\(s\)" /tmp/.t6019c
bin/fw vendor self --check --task T-6019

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
**Symptom:** in the field project the three T-764 rows still fail the audit under be.124 and be.125; the field check lists 189 citations, most from words that merely contain `repo`.

**Root cause:** rule 4 asked whether a link's name is anywhere in a text (`n in t`), with no condition on what stands beside it. A short link name is then part of ordinary words.

**Why structurally allowed:** the cost of the rule was measured only on our own ledger, whose seven links have names that ordinary words do not contain. The tests used one link, `current.md`. Nothing asked what a short name would do.

**Prevention:** the tests now use the field's ten link names, with its own texts, directly and through a whole history. The field check prints the link that was found, so a next case names its cause.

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

### 2026-12-28 — what bounds the name of a link
- **Chose:** a link's name counts when each side of it is an end of the text or a character that is no letter, digit, `.` or `-`, as the orchestrator gave it. A letter is one of any script.
- **A dash is a boundary, a `-` is not.** The normalising step writes every dash as `-`, so on its text `repo—` would not cite. Rule 4 therefore reads the text with its dashes kept (`_readings(text, r"\g<0>")`), all else normalised, and in the name any dash may stand for a `-`. So `repo—` cites, and `js‑yaml` with another hyphen still names `js-yaml`.
- **A link whose name is not text** still may be in every text.
- **Limits, for the orchestrator:** a name with a full stop right after it (`see repo.`, `read LATEST.md.`) is not seen, because `.` is no boundary; round 9 found it. The same for a name that touches a letter of a script written without blanks. Both follow from the rule as given and are pinned or stated, not changed.
- **Tests:** on the old rule the new tests on words fail (19 direct cases, 5 through a whole history). Two older tests used links named `0`, `9`, `green` and `t-9`, found inside ids; they now use whole names.

### 2026-12-28 — which of the field's texts still cite, and by which rule
Asked with the field's ten link names, about a T-764 report:
- "repoint them at a public https endpoint", "a public dns repoint", `docs/reports/T-3188-risk-matrix.md:36`, "repository": **none cites**, by any rule.
- "attach a /var/log/torrent-relocate.l": the visible part cites by no rule, and holds none of the ten names. The message cuts it off there; a pattern later in that word (rule 5) would explain the hit. Not established.
- The messages quote no text of `ac_text` or `counter_search`, so what remains there is not known; the command below prints the rule's text for each.

**Not solved by this task: rules 3 and 5 make unrelated rows cite in our own ledger.** Of our 463 rows, 143 still cite a report of a task that has nothing to do with them; no link name plays a part. Rows by what finds them: rule 5 only 101, rule 3 only 26, both 9, the evidence fields only 7.
- **Rule 5** takes shell code in quotes and lists for a pattern: `"$tmpdir/run"`, `"$(_fw_cmd`, `[high]/[med]/[low]`, and image paths that begin with `../tmp/review-evidence/`. Fields: `check.criteria.*.items.*` (location, evidence, quote, image, source), `structured.criterion` (evidence, location), `guidance`.
- **Rule 3** takes the shared image store, `.context/reviews/evidence/blobs/<hash>`, for the folder of all reports, in the same fields and `crop`.
- **Rule 4** with the field's link names finds 12 of our rows, 2 of them by nothing else. `repo` is also an ordinary word, so "framework repo", "a LAN repo" and `upstream_repo:` still cite.
- One such row after the commit is enough to end the exception for a dropped report. So the field's rows may still fail after this fix. Rules 1, 2, 3 and 5 were left as they are, as asked; what to do is the orchestrator's to decide.

### 2026-12-28 — what it costs on our own ledger
463 rows, a report no row names: **354** on the row's own task and **143** on another, both as in round 9. With our own seven links, rule 4 finds nothing in the 143. Audit: 463 rows, 0 failures.

### 2026-12-28 — the command a field project runs (replaces the one in T-5982)
Read-only (it runs git and prints), needs Python 3.9 and git, and nothing of this version. Run it in the project's folder; the commit is the first argument. `0 citation(s)` means no row blocks the exception. It does not check the rule's other conditions (author, address, signed dispatch, trailers): the audit does. It gave the same answer as `_may_cite` for all 463 rows of our ledger, each asked about four reports, with our own links, with the field's ten names and with four odd names (5,556 answers, no difference), and for 143 made-up rows with each of the three. One difference: a link whose name is not text is not treated as able to match everything.

```
python3 - 14734e388 <<'PY'
import functools, json, re, subprocess, sys, unicodedata
V, D = ".context/reviews/verdicts.jsonl", ".context/reviews/evidence"
def git(*a):
    r = subprocess.run(["git", "--literal-pathspecs", *a], capture_output=True)
    if r.returncode: sys.exit("git could not answer: " + r.stderr.decode("utf-8", "replace"))
    return r.stdout.decode("utf-8", "surrogateescape")
def fold(t): return unicodedata.normalize("NFC", t).casefold()
NW, DASH = "[\u200b-\u200d\u2060\ufeff]", "[\u2010-\u2015\u2212\ufe58\ufe63\uff0d]"      # no width; written for a -
def plain(t, dash="-"): return re.sub(r"[/\\]+(?:\.[/\\]+)*", "/", fold(re.sub(DASH, dash, re.sub(NW, "", t))))
def readings(t, dash="-"): return {plain(x, dash) for u in (t, re.sub(r"\\[nrt]", " ", t)) for x in (u, re.sub(NW, " ", u))}
def once(p):
    if len(dict(p)) != len(p): raise ValueError("a field is named twice")
    return dict(p)
def texts(v, at=()):                                                  # a field's name is at (), no value is
    if isinstance(v, str): yield at, v
    elif isinstance(v, dict):
        for k, x in v.items(): yield (), k; yield from texts(x, (*at, k))
    elif isinstance(v, list):
        for i, x in enumerate(v): yield from texts(x, (*at, i))
@functools.lru_cache(8)
def body(oid): return git("cat-file", "blob", oid).split("\n")[:-1]
def lines(rev): return body(row.split()[2]) if (row := git("ls-tree", "--full-tree", rev, "--", top + V)) else []
@functools.lru_cache(None)
def mode(sha, e): return git("ls-tree", "--full-tree", sha, "--", top + e)[:6]
top = git("rev-parse", "--show-prefix").strip()
if git("rev-parse", "--is-shallow-repository").strip() != "false": sys.exit("the history is cut short: fetch all of it first")
judged = git("rev-parse", "--verify", sys.argv[1] + "^{commit}").strip()
raw = git("diff-tree", "-r", "-z", "--no-renames", "--no-commit-id", "--name-status", judged).split("\0")
reports = [p[len(top):] for s, p in zip(raw[::2], raw[1::2]) if s != "A" and p.startswith(top + D + "/")]
print("reports it rewrote, emptied or deleted:", *reports, sep="\n  ")
links = {fold(m[1][len(top):]) for m in re.finditer(r":(?:1[26]0000 \d{6}|\d{6} 1[26]0000) [0-9a-f]+ [0-9a-f]+ [A-Z]\d*\0([^\0]+)\0",
         git("log", "-m", "--root", "--format=", "--raw", "-r", "-z", "--no-renames", "--no-abbrev", "HEAD", judged)) if m[1].startswith(top)}
# a link's name as a whole part of a path; a dash of any kind may stand for a `-` in it, and only `-` itself bounds nothing
NAMES = "|".join(re.escape(n).replace(r"\-", f"(?:-|{DASH})") for n in sorted({plain(x).rsplit("/", 1)[-1].strip() for x in links}))
LINKED = re.compile(rf"(?<![^\W_])(?<![.-])(?:{NAMES})(?![^\W_])(?![.-])" if links else "(?!)")
J = r"judge-t-\d+-r\d+(?:-[a-z0-9]+)*-[0-9a-f]{12}"
RV = rf"reviewer-{J}(:[a-z0-9-]+)?"
IDS = {("dispatch_id",): J, ("worker",): "reviewer-" + J, ("reviewer",): RV, ("run_id",): r"run-t-\d+-[0-9a-f]+",
       ("judgement", "judge"): RV, ("judgement", "judged"): r"T-\d+#AC\d+"}        # the row's own ids: they name its task
SKIP = {"id": r"V-\d{8}-[0-9a-f]{8}", "ts": r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", "task": r"T-\d+", "ac_digest": "[0-9a-f]{12}",
        "revision": "[0-9a-f]{40}|[0-9a-f]{64}", "evidence_sha256": "[0-9a-f]{64}"}
def why(sha, line, rep):
    try: row = json.loads(line, object_pairs_hook=once)
    except (ValueError, RecursionError) as e: return f"cannot be read as one row ({e})"
    ev, hs = (row.get("evidence"), row.get("evidence_sha256", {})) if isinstance(row, dict) else (0, 0)
    if not isinstance(ev, list) or not isinstance(hs, dict) or not all(isinstance(e, str) for e in ev): return "evidence fields of another shape"
    want = fold(rep); stem = want.rsplit("/", 1)[-1].removesuffix(".md"); task = want.split("/")[-2]
    def other_file(e):
        n = fold(e)
        if e != e.strip() or re.search(r"[*?\[\]{}$%\\~:#\x00-\x1f\x7f]|\.\.", e) or {"", "."} & {*e.split("/")} or want.startswith(n + "/"): return False
        if any(not x or (n + "/").startswith(x + "/") or x.startswith(n + "/") for x in links): return False
        return mode(sha, e) in ("100644", "100755")
    for e in {*ev, *hs}:
        if stem in fold(e) or not other_file(e): return f"evidence {e!r} is the report, or no file of commit {sha[:9]}"
    mine = isinstance(row.get("task"), str) and re.fullmatch(r"T-\d+", row["task"], re.A) and fold(row["task"]) == task
    for at, t in texts(row):
        skip = SKIP.get(at[0], "(?!)") if at and len(at) == 1 + (at[0] == "evidence_sha256") else "(?!)"
        if t in {*ev, *hs} or re.fullmatch(skip, t, re.A): continue
        own = mine and re.fullmatch(IDS.get(at, "(?!)"), t, re.A)
        for s in readings(t):
            hit = (re.search(re.escape(stem), s) or not own and re.search(rf"(?<![a-z0-9]){task}(?![0-9])", s)
                   or re.search(rf"{re.escape(D)}(?!/(?!{task}(?![0-9]))t-[0-9])", s)
                   or next((m for m in re.finditer(r"\S+", s) if "/" in m[0] and re.search(r"[*?\[\]{}$%~]|\.\.", m[0])), None))
            if hit: return f"{'.'.join(map(str, at)) or 'a field name'}: {s[max(0, hit.start() - 30):hit.start() + 60]!r}"
        for s in readings(t, r"\g<0>"):
            if hit := LINKED.search(s): return f"{'.'.join(map(str, at)) or 'a field name'}: the link {hit[0]!r} in {s[max(0, hit.start() - 30):hit.start() + 60]!r}"
found, own = 0, set()
for rec in git("rev-list", "--full-history", "--topo-order", "--reverse", "--parents", "HEAD", judged, "--", top + V).splitlines():
    sha, *_ = rec.split(); old = {x for p in git("rev-parse", sha + "^@").split() for x in lines(p)}
    def leads_on(a, b): return not subprocess.run(["git", "merge-base", "--is-ancestor", a, b]).returncode
    when = "ITS OWN ROW" if sha == judged else "before it" if leads_on(sha, judged) else "after it" if leads_on(judged, sha) else "beside it"
    new = [x for x in lines(sha) if x not in old]
    if sha == judged: own = {rep for rep in reports if any(f'"{rep}"' in x for x in new)}   # what its own rows cite
    for line in new:
        for rep in [x for x in reports if when in ("before it", "beside it") or x not in own]:
            w = why(sha, line, rep)
            if w: found += 1; m = re.search(r'"id": ?"([^"]+)"', line); print(f"{when}: {m[1] if m else line[:40]} -> {rep.rsplit('/', 1)[-1]}: {w}")
print(f"{found} citation(s) that block it")
PY
```

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-12-28T13:30:43Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-6019-t-5982-rule-4-matches-committed-link-nam.md
- **Context:** Initial task creation

### 2026-12-28T13:31:35Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
