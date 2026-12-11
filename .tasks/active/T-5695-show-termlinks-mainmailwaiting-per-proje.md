---
id: T-5695
name: "Show TermLink's main.mail_waiting per project in Watchtower and notify the
  operator after 30 min of waiting mail (010 request P-45, arc-011)"
description: >
  010-termlink msg c471418b (2026-12-10, on their operator's go): their sidecar status
  now carries main.mail_waiting {count, oldest_age_s, holder, holder_human_age_s,
  since}, raised when role mail is stored but not handed over for 10 min while the
  project main is vacant, lapsed, unknown or has had no human prompt for 10 min. Requests:
  (1a) a Watchtower view of main.mail_waiting per project; (1b) one out-of-band notice
  to the operator after 30 min of waiting mail (GP-11 channel standard), at most one
  per project per hour; (1c) a report with a PASS line each (their E-28, E-29) plus
  the negative control (no mail waiting, no notice). Until 1b exists their status
  says 'oob: not available'. Directly serves G-142/T-5682 (idle sessions never see
  mail). Proposal only; build decision is the operator's.

status: started-work
workflow_type: build
owner: agent
horizon: now
tags: []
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
created: 2026-12-10T19:24:43Z
last_update: 2026-12-11T00:28:45Z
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
  - ts: '2026-12-10T19:30:39Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? 
      (no-components-no-fabric-paths-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=303,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-11T00:27:26Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (1-fabric-paths, 732-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=315,acs=8)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-12-10T19:31:23Z'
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
  - ts: '2026-12-11T00:27:22Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 2
      D2: 0
      D3: 0
      D4: 0
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 1
      F1: 0
      F2: 0
    rationale: D1=2 (body:concern-ref); D2=0 (no-signal); D3=0 (no-signal); D4=0
      (no-signal); F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0 (no-signal);
      F3=1 (body/components:prompt-incidental); F1=0 (no-signal); F2=0 
      (no-signal)
    rubric_sha: e4a00f38e801
---

# T-5695: Show TermLink's main.mail_waiting per project in Watchtower and notify the operator after 30 min of waiting mail (010 request P-45, arc-011)

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** 010-termlink asked for it (P-45, msg c471418b, 2026-12-10); operator 2026-12-11 "5 and 6 yes, accept your recommendations" (item 6). TermLink answered the data-source question with the full definition (msg f2c45322). It serves G-142 / T-5682: peer mail never reaches an idle session, and nobody is told.
**Problem / hypothesis:** role mail can sit stored and never handed over while no session reads, and the operator does not find out (the reboot broadcast reached 2 of 10 projects; earlier shutdown notices have waited 1,000+ hours). TermLink defined one signal, `main.mail_waiting`, that the receiver holding the mail computes. AEF's framework receiver holds every project's mail on this host and computes nothing.
**Goal:** AEF computes the same signal from its own store, by TermLink's definition and field names, shows it per project in Watchtower, and sends the operator one out-of-band notice per episode.
**Expected outcome:** Watchtower shows, per project, either no waiting mail or the episode (count, oldest age, holder, lease state); after 30 minutes the operator gets one notice per episode, at most one per project per hour; a report has PASS lines E-28 and E-29 plus the negative control.

**Spec from TermLink (msg f2c45322; source of truth: their crates/termlink-sidecar/src/mail_waiting.rs, constants WAIT_MS, READING_MS, OOB_MS, OOB_CLAIM_MS):**
- Data source: the receiver that HOLDS the role mail computes it. For inboxes the framework receiver serves (every project here, mail to its project id): compute from our own store. For a TermLink sidecar inbox: read `main.mail_waiting` from `termlink sidecar status --json` with `TERMLINK_SIDECAR_STATUS_SOCKET=/var/lib/termlink/sidecar/<agent>.status.sock`. There is no hub-side query.
- Raise only when all hold: role mail (addressed to main or the project, never an exact instance) is STORED and not HANDED_OVER for 10 minutes, AND nobody is a reading main: lease `main:<project>` is unknown, vacant, lapsed or provisional, or its holder's last human prompt is unknown or older than 10 minutes, or the holder is another agent's session while this receiver still holds the mail unforwarded. Clears only when the 10-minute-old mail is handed over. Lease facts: `termlink main status --project <id> --json` (generation, holder, holder_human_age_s, claimed_until_ms).
- Notice: when the oldest waiting message is 30 minutes old, once per episode, at most one per project per hour across all receivers. No channel configured → `not available`; a send without the channel's own receipt → `not confirmed`; never "sent" without a receipt.
- Field schema: no episode → null; cannot compute or not computed yet → {"state":"unknown","why":"…"} (never null for "not looked"); active → {"count", "oldest_age_s", "holder", "holder_human_age_s", "lease_state" (held|vacant|lapsed|provisional|unknown), "since_ms", "oob" (null or notice state), "episodes" (count this week)}, plus "attention_error" when a needs-attention entry could not be written.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] One function computes `main.mail_waiting` per project from the framework receiver's store by TermLink's definition (10-minute wait; reading-main test from `termlink main status --project <id> --json`; role mail only), returning exactly the schema above (null / unknown with why / active episode); unit tests cover each branch, including "lease held and holder prompted within 10 minutes → null"
- [x] For an agent whose inbox a TermLink sidecar serves, the value is read from `termlink sidecar status --json` on its status socket, not recomputed; a missing socket gives {"state":"unknown","why":…}
- [x] Watchtower shows the signal per project (a page or a section of an existing one, linked from the dashboard); a JSON route returns the same per-project values
- [x] Out-of-band notice through the framework's notification channel (fw notify): when the oldest waiting message reaches 30 minutes, once per episode, at most one per project per hour; the recorded oob state is `sent` only with the channel's receipt, otherwise `not confirmed`, and `not available` when no channel is configured
- [x] A report (docs/reports/T-5695-mail-waiting.md) with a PASS line for E-28 (signal raised and shown) and E-29 (one notice, rate-limited), and the negative control (no role mail waiting, or the holder prompted within 10 minutes: no signal and no notice), each with the command or test that shows it
- [ ] `bin/fw vendor self --check --task T-5695` clean; Watchtower restarted and `bin/fw watchtower current` passes

### Human
- [ ] [REVIEW] The mail-waiting view reads clearly: for each project you can tell at a glance whether mail is waiting, how long, and whether anyone is reading its main session
  **Steps:**
  1. Open http://192.168.10.107:3000/ and find the "Mail waiting" strip under the token line; click "Per project".
  2. On http://192.168.10.107:3000/mail-waiting read the "Projects on this host" table: projects with mail waiting come first, then any that could not be checked, then the rest.
  3. Open http://192.168.10.107:3000/api/mail-waiting and compare one project's values with its row.
  **Expected:** Each row says either "No mail waiting", "Unknown: <why>", or the count, oldest age, main-session state, last human prompt, since and notice state; the wording needs no explanation; the JSON matches the rows.
  **If not:** Note which row or column is unclear or wrong (a screenshot helps) and send it back on this task.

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
-->
test -f docs/reports/T-5695-mail-waiting.md && grep -q 'E-28.*PASS\|PASS.*E-28' docs/reports/T-5695-mail-waiting.md && grep -q 'E-29.*PASS\|PASS.*E-29' docs/reports/T-5695-mail-waiting.md
bin/fw vendor self --check --task T-5695
bin/fw watchtower current
python3 -m pytest tests/unit/test_mail_waiting_t5695.py -q > /tmp/.t5695.out 2>&1 && grep -q passed /tmp/.t5695.out
curl -sf "$(bin/fw watchtower url)/api/mail-waiting" -o /tmp/.t5695.json && python3 -c "import json; d=json.load(open('/tmp/.t5695.json')); assert isinstance(d['projects'], dict)"
<!--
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

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| mail-waiting | projects table | ok | ok | ok | parent's observation 2026-12-11 (fw ux shots): table renders, columns Project / Waiting / Oldest / Main session / Last human prompt / Since / Notice. Data is suspect, not layout: see Updates (106 of AEF's own rows were claimed by the injector but never confirmed HANDED_OVER) |
| dashboard | Mail waiting strip link | ok | ok | ok | parent's observation: link present in the cockpit strip; this state's full-page shots are 175 segments, over the 20-image seat cap, so it must be re-shot with a crop step before `fw reviewer judge` |

### 2026-12-11 — parent finding before review (not fixed here)
- The page reports 16 projects with mail waiting, e.g. AEF 106 messages (67.5 d), 832 185 messages (66.2 d), while 832 reads its mail daily. For AEF's own store: 2,968 messages with .ready, 108 dropped, 2,754 HANDED_OVER; the remaining 106 all carry a `.injected` marker (the injector's claim that a line was typed into a session) and no HANDED_OVER confirmation. `lib/sidecar/hooks.py:715-727` removes `.injected` when a handover is unconfirmed, so a surviving marker means claimed, not confirmed — likely mail from before handover confirmation existed.
- Decision needed (not taken by the agent): treat legacy injected-but-unconfirmed mail as handed over, set a cutoff date before which stored mail is not counted, or keep counting it (and drop/acknowledge it). Until then the signal shows legacy backlog as waiting. No notice was sent: the oob state reads "not available" (no channel configured).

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

### 2026-12-11 — where the periodic check and the host view live
- **Chose:** each project's own watcher tick runs `mail_waiting.tick()` (episodes and notice; state in that project's `.context/working/mail-waiting/`); Watchtower reads every project read-only through the receiver host registry.
- **Why:** the receiver that holds the mail computes it (TermLink's rule); one writer per project keeps "once per episode, one per hour" without writing into other projects.
- **Rejected:** AEF's Watchtower computing and notifying for all projects (writes into other projects' state, and stops whenever Watchtower is down).

### 2026-12-11 — oob on today's channel
- **Chose:** a dispatched notice is recorded `not confirmed`, never `sent`: the framework dispatcher returns no ntfy receipt.
- **Why:** the spec says never "sent" without the channel's own receipt.
- **Rejected:** posting straight to ntfy to get a receipt (a second notify path beside the framework channel).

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

### 2026-12-10T19:24:43Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5695-show-termlinks-mainmailwaiting-per-proje.md
- **Context:** Initial task creation

### 2026-12-11T00:28:45Z — status-update [task-update-agent]
- **Change:** status: captured → started-work
- **Change:** horizon: next → now (auto-sync)
