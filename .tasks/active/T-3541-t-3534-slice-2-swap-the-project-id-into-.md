---
id: T-3541
name: "T-3534 slice 2: swap the project id into slot 3 of the five-part address, retire
  the elision machinery, answer migration, and write the identity-fidelity scoring
  spec"
description: >
  Carries T-3534's four slice-2 criteria verbatim. Depends on T-3534 (the id must
  exist first). Includes an operator-facing question: existing lib/aef_circuit.py
  entries carry path-form addresses, and whether path-form is accepted-and-upgraded,
  rejected, or dual-read during a window is a compatibility ruling on a ratified format
  (T-3287 GO, D-599), not an agent call.

status: started-work
workflow_type: build
owner: agent
horizon: now
tags: [arc:arc-020]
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
arc_id: arc-020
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
created: 2026-09-28T19:23:46Z
last_update: '2026-12-11T20:45:20Z'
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
  - ts: '2026-09-28T19:30:10Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? (no-components-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=269,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-11-23T15:00:36Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (5-fabric-paths, 733-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=345,acs=6)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-09-28T19:30:31Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 4
      D3: 3
      D4: 2
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=4 (body:fw-audit-or-doctor); D3=3
      (body:component-discoverability); D4=2 (body:env-class-handled); 
      F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0 (no-signal); F3=0 
      (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-22T07:45:30Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 0
      D2: 4
      D3: 0
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=0 (no-signal); D2=4 (body:fw-audit-or-doctor); D3=0 
      (no-signal); D4=0 (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 
      (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-31T13:15:15Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 2
      D2: 4
      D3: 3
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=2 (body:learning-ref); D2=4 (body:fw-audit-or-doctor); D3=3 
      (body:component-discoverability); D4=0 (no-signal); F-RECALL=0 
      (no-signal); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal);
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-11-23T17:45:31Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      identity-fidelity: 3
      provisioning-safety: 1
      D1: 2
      D2: 4
      D3: 3
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: identity-fidelity=3 (L1:keyword=identity,L1:keyword=whoami); 
      provisioning-safety=1 (L1:keyword=hub); D1=2 (body:learning-ref); D2=4 
      (body:fw-audit-or-doctor); D3=3 (body:component-discoverability); D4=0 
      (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 (no-signal); F3=0 
      (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-11T20:45:20Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      identity-fidelity: 3
      provisioning-safety: 1
      D1: 2
      D2: 4
      D3: 3
      D4: 0
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: identity-fidelity=3 (L1:keyword=identity,L1:keyword=whoami); 
      provisioning-safety=1 (L1:keyword=provision,L1:keyword=hub); D1=2 
      (body:learning-ref); D2=4 (body:fw-audit-or-doctor); D3=3 
      (body:component-discoverability); D4=0 (no-signal); F-RECALL=2 
      (body:lightly-promoted); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 
      (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-3541: T-3534 slice 2: swap the project id into slot 3 of the five-part address, retire the elision machinery, answer migration, and write the identity-fidelity scoring spec

## Context

**Background / trigger:** T-3534 minted an immutable project id; arc-020's five-part address (T-3287 GO, D-599) still carries a filesystem path in slot 3, which leaks host layout and needs elision machinery to display.

**Problem / hypothesis:** slot 3 should carry the project id, but four consumers dereference it as a path (`aef_resolve.py`, `aef_circuit.py`), and ratified D2 binds a session to a project path, so the swap needs a migration rule and an id -> local root resolver.

**Goal:** operator rulings 2026-12-11 — migration option B (dual-read for a window, then reject) and YES to amending D2 (a session is bound to a project id, resolved to a local root per host).

**Expected outcome:** addresses carry `project=<project-id>`; path-form still resolves during the window with an audit WARN and is refused after it; a per-host id -> root resolver feeds the claim, reconnect and probe paths; the elision machinery is removed or justified.

Slice 2 of T-3534 (closed `ba781dbea`). The four criteria below come verbatim from T-3534 as
filed (`git show da23708cc:.tasks/active/T-3534-project-identity-an-immutable-project-id.md`,
lines 128-131). Slice 1 shipped the id (`project_id: pid-…` in `.framework.yaml`,
`lib/project_identity.sh`, `fw whoami`).

### 2026-10-21 — state at HEAD (`aaf171907`), worker w3541

- **Still open: slot 3 is still a path.** `lib/aef_address.py:120-124` (`display()` elides the
  project path), `:238-244` (`serialize()` refuses the elided form), `:274` (`elide_path`). None
  of the aef_* modules reads `project_id`.
- **Slot 3 isn't only a label. It's used as a filesystem path in 5 places.** That's why the swap
  can't be a local edit:
  - `lib/aef_resolve.py:335` checks that the path exists on disk ("ladder" climb).
  - `lib/aef_resolve.py:360-367` anchors the D7 `WriteClaim` at `intended.project`, and its error
    text cites T-3287 **D2: "a session is bound to a project path"**.
  - `lib/aef_resolve.py:532-533` is a liveness probe through `_path_exists(addr.project)`.
  - `lib/aef_circuit.py:214` / `:374` is the D4-C reconnect: `default_fabric_loader(addr.project)`
    loads `<project>/.context`.

  If an id goes in slot 3, each of these needs an **id → local root** resolver on the receiving
  host. That resolver doesn't exist, and having it would change ratified D2.
- **Migration has nothing real to test against on this host.** `.context/circuits/` is empty: no
  `registry.jsonl`, so there are no pre-migration path-form entries. The criterion asks for a
  test "over a real pre-migration entry, not a synthetic one". If the entries exist anywhere,
  they're on other hosts' circuits.
- **The scoring-spec criterion is already met**, by T-3547 (`7860501a0`). There's an inline
  `scoring:` block on `identity-fidelity` in `.context/arcs/arc-020.yaml`.
  `bin/fw arc review-driver arc-020 identity-fidelity --dry-run` reports PASS: (a) scorable,
  inline spec validates with 3 levels; (b) distinct; (c) distinguishes.

**Stopped here for an operator ruling.** The options are under `## Recommendation`. None of the
three remaining criteria can be built without the ruling: the migration answer decides how
`parse()` treats path-form input, and the id→root question decides whether D2 changes.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] **The minted id replaces the path in slot 3 of the ratified five-part address** — `aef::host=<fqdn>::hub=<H>::project=<project-id>::@<agent>::` instead of `project=<path>`. This task does NOT invent a second identity notion beside `lib/aef_address.py`; it supplies the stable token that slot was always reaching for. — Evidence: `lib/aef_address.py` (`is_project_id`, `project_id_address`, `check_project_slot`; serialize emits `project=<pid>`, display == wire for an id); one per-host resolver `lib/aef_project_root.py` (`project_root()`), which every slot-3 consumer now uses: `aef_resolve.py` provision presence + D7 write-claim + `termlink_probe` project rung, `aef_circuit.py` D4-C reconnect loader; `fw whoami --register` populates the host index; `tests/unit/test_aef_project_root.py` 21 passed (id round trip, resolver, each consumer, static no-direct-dereference guard).
- [x] **The elision machinery is retired or justified, not left dangling.** `elide_path()`, the display-only ellipsis form, and `serialize()`'s refusal to emit it exist *because* slot 3 is a long, layout-leaking path. With an id, display and wire are the same string. Either remove that code or record in the task why it must stay — leaving a mechanism whose reason has gone is how dead guards accumulate. — Justified, not removed: elision kept because migration option B keeps path-form slot 3 legal until `AEF_PATH_FORM_UNTIL`, and a legacy path value still needs the display-only elision and the wire refusal of `…`; for an id it is a no-op (test `test_id_form_round_trips_and_logs_nothing` asserts display == wire). It is deleted together with the path-form branch when the window closes (see Decisions, follow-up).
- [x] **Migration is answered, not assumed:** existing circuit-registry entries (`lib/aef_circuit.py`) carry path-form addresses. State whether path-form is accepted-and-upgraded, rejected, or dual-read during a window — and pin the chosen behaviour with a test over a pre-migration entry: a real one where the host has any, otherwise a labelled fixture copied from the committed T-3287 example (restated by the operator 2026-12-11, verbatim "1", accepting the labelled fixture because `.context/circuits/` on this host is empty). — Answered (operator 2026-12-11, option B: dual-read until `AEF_PATH_FORM_UNTIL`, default 2027-02-09, WARN reported by `fw audit`, then `AddressError`) and pinned with an injected clock (`test_path_form_inside_window_resolves_with_one_warn`, `test_path_form_after_window_is_refused_naming_the_key`, `test_legacy_registry_entry_dual_read_then_refused`). The "real entry" condition cannot be met on this host (`.context/circuits/` is empty); the test uses a FIXTURE copied from the committed T-3287 example, labelled as such. Ticked 2026-12-11 after the operator's restatement; re-run: test_aef_project_root.py 21 passed, the three named tests 3 passed.
- [x] A **scoring spec** is written for arc-020's `identity-fidelity` driver from this use case, checked with `bin/fw bvp driver --validate-scoring`, so the driver stops being a live-looking axis with no mechanism (the audit WARN and today's RED verdict from `fw arc judge-driver`). — Shipped by T-3547 (`7860501a0`). It's an inline `scoring:` block in `.context/arcs/arc-020.yaml`, and `fw arc review-driver arc-020 identity-fidelity --dry-run` → PASS (a)(b)(c).

### Human
- [ ] [REVIEW] The Watchtower configuration page shows the AEF path-form window setting with readable help text
  **Steps:**
  1. Open http://192.168.10.107:3000/config
  2. Find the row for `AEF_PATH_FORM_UNTIL`
  3. Read its default value and help text
  **Expected:** The row is present with default 2027-02-09; its help text says it is the last day a legacy path-form project= in an AEF address is still accepted (with a WARN that fw audit reports) and that the address is refused after it; the row's layout matches the neighbouring rows and nothing is cut off.
  **If not:** Note what is missing or misrendered (row absent, text cut off); the entry lives in web/blueprints/config.py and lib/config.sh.
  **Evidence (producer, 2026-12-11):** Visual Verification state `config` shot with a steps file cropping to this row (`.context/visual/T-3541/config.steps.yaml`, crop step), one shot per width; Watchtower restarted first and `bin/fw watchtower current` passes.
  **Review panel attempt 1 (2026-12-11, rung 5):** one green, but antigravity and claude-code returned not-checkable: they cited image regions larger than the cropped row shots (e.g. "region 0,550,1400,320 outside image"); the reassigned seat could not be filled from internal kinds. Final: escalated to the operator, no verdict on the work. Next attempt: shoot a taller crop (e.g. from the section above the row) so cited regions fall inside the images, or the operator judges this criterion directly.
  **Review panel attempt 2 (2026-12-11, rung 5, taller crop) — stopped (two attempts):** claude-code green, codex green; antigravity's verdict refused by the ledger ("the screenshot of '/config' is not cited as evidence"), and `fw reviewer verdict apply` refuses the run as panel-incomplete (a refused verdict counts as a verdict, not as an unavailable seat). No finding against the work. Next: re-run `bin/fw reviewer judge T-3541` (a fresh antigravity seat that cites the shot completes the panel), or the operator judges the criterion.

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

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| config | AEF_PATH_FORM_UNTIL row (default 2027-02-09, help text) | ok | ok | ok | producer's observation: row present, help text wraps within its cell, nothing cut off; the date value wraps at its hyphen at 1024 and the effective-default column wraps at every width. Re-shot 2026-12-11 after panel attempt 1 with a taller crop (three rows above to three rows below the target) so cited regions fall inside the image |

## Verification

bin/fw watchtower current
python3 -m pytest tests/unit/test_aef_project_root.py tests/unit/test_aef_address.py tests/unit/test_aef_circuit.py tests/unit/test_aef_resolve.py tests/unit/test_aef_resolve_termlink.py -q > /tmp/.t3541-pytest 2>&1 && grep -q passed /tmp/.t3541-pytest && ! grep -q failed /tmp/.t3541-pytest
timeout 300 bats tests/lint/config-registry-parity.bats > /tmp/.t3541-bats 2>&1 && ! grep -q "^not ok" /tmp/.t3541-bats
bin/fw vendor self --check --task T-3541
# Scoring-spec AC (already met by T-3547): the reviewer accepts the driver's spec.
out=$(bin/fw arc review-driver arc-020 identity-fidelity --dry-run 2>&1); echo "$out" | grep -q 'PASS  identity-fidelity' && echo "$out" | grep -q 'scorable       PASS'
# Slot-3 swap (fails until the ruled build lands). NOTE: the address grammar ALREADY round-trips
# an opaque `project=pid-…` (checked 2026-10-21), so a parse/serialize check would pass before any
# fix. The real gap is the consumers that treat slot 3 as a path; they must resolve an id.
grep -q 'project_id' lib/aef_resolve.py && grep -q 'project_id' lib/aef_circuit.py
! grep -q '^def elide_path' lib/aef_address.py || grep -q 'elision kept because' .tasks/active/T-3541-*.md

# Shell commands that MUST pass before work-completed. One per line.
# Lines starting with # are comments (skipped). Empty lines ignored.
# The completion gate runs each command — if any exits non-zero, completion is blocked.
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
# THE EXCEPTION — capture first, grep the capture:
#     out=$(cmd 2>&1); echo "$out" | grep -q "PATTERN"
# Valid ONLY while "$out" fits the 65536-byte pipe buffer, and it is on you to
# know that it does. Above that the form inverts and becomes the very failure
# L-387 describes: echo blocks on the full pipe, grep -q exits, echo takes
# SIGPIPE, rc=141 (T-2743 — measured on a 146,366-byte Watchtower page, 3/3 runs,
# deterministic not racy; rendered routes run 50-200KB, so anything that curls a
# page is over the line). It also discards cmd's exit code, so a 404 yields an
# empty capture that grep merely fails to match rather than a failed line.
# If you do use it: single pipe only, no intermediate tail/awk/sed stage between
# capture and grep (T-2090) — the middle stage is what `grep -q` slams its stdin
# on, and grep scans the whole captured string anyway, so the `tail -3` was
# cosmetic. `echo "$out" | grep -q PAT`, nothing between.
#
# TEST RUNNERS need a guard either way (T-2738). `set -e` is suppressed inside the
# `if` condition the gate runs each line in, so in `cmd1; cmd2` only cmd2 is the
# verdict — and the pass marker you grep for survives a partial failure: a suite
# printing "3 failed, 9 passed" satisfies `grep -q "9 passed"`, and generalising
# to `grep -qE "[0-9]+ passed"` matches the same output. Keep the exit code:
#     python3 -m pytest <file> -q > /tmp/.out 2>&1 && grep -q passed /tmp/.out
# or add the guard the exit code used to supply:
#     out=$(python3 -m pytest <file> -q 2>&1); echo "$out" | grep -q passed && ! echo "$out" | grep -q failed
#     out=$(bats <file> 2>&1); echo "$out" | grep -q '^ok 1 ' && ! echo "$out" | grep -q '^not ok'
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

### 2026-12-11 — the swap is in the consumers, not the grammar
- **What changed:** the grammar already round-tripped `project=pid-…`; the work was one resolver, the window gate and the four consumers. Under option B the elision code stays live for legacy input, so criterion 2 is answered by justification, not deletion.
- **Plan impact:** retiring path-form (and elision) is a dated follow-up tied to `AEF_PATH_FORM_UNTIL`, not part of this task.
- **Triggered:** the follow-up and the S6 materializer question recorded under Decisions.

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

**Recommendation:** GO — built as ruled (option B, D2 amended); accept criterion 3 restated to "pinned with a labelled fixture from the committed T-3287 example", because no real pre-migration entry exists on this host.
**Rationale (2026-12-11 build):** slot 3 carries the project id; one per-host resolver (`lib/aef_project_root.py`) feeds the write-claim, reconnect and probe paths; path-form resolves with an audit WARN until `AEF_PATH_FORM_UNTIL` (2027-02-09) and is refused after; elision kept for legacy input only. Report: `docs/reports/T-3541-build-report.md`. Everything below is the pre-ruling analysis, kept as history.

**Rationale (pre-ruling):** Slot 3 is a ratified wire format (T-3287 GO, D-599), and four consumers
dereference it as a filesystem path (`aef_resolve.py:335,360-367,532`, `aef_circuit.py:374`).
So there are two decisions here, not one, and neither is the agent's to make.

**Question 1 — migration of path-form addresses (the criterion's question):**
1. **A. Accept-and-upgrade:** `parse()` sees a path in slot 3, reads `project_id` from
   `<path>/.framework.yaml`, and rewrites the address. Nothing breaks for old entries. The cost:
   parsing depends on the local disk, and an address naming a path that doesn't exist on this
   host can't be upgraded.
2. **B. Dual-read for a window, then reject:** both forms resolve until a set date, a path-form
   read logs a WARN to `fw audit`, and after the date path-form is refused. This is the
   recommended option. Nothing breaks during the window, and the old form has a visible,
   finite end.
3. **C. Reject now:** path-form is an `AddressError` immediately. This is the simplest option.
   The registry on this host is empty, so nothing breaks here. Other hosts' circuits are
   unverified.

**Question 2 — the id must be resolved back to a root (this changes ratified D2):** the
write-claim, the reconnect loader and the existence/liveness probes all need `<project>/` on
the local disk. Swapping slot 3 means adding an **id → local root** resolver per host (for
example, a host-local index that `fw whoami --register` populates) and amending D2 ("a session
is bound to a project path") to "bound to a project id, resolved to a local root". Yes or no?

**Evidence:**
- `.context/circuits/` is empty at HEAD: there are 0 real path-form entries here to pin a test
  against, so the "real pre-migration entry" condition can't be met on this host.
- The grammar already round-trips `project=pid-…`. The work is entirely in the consumers, plus
  retiring `elide_path`, which stays live under B for legacy input.
- The fourth criterion (identity-fidelity scoring spec) is already met (T-3547, reviewer PASS).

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

### 2026-12-11 — operator rulings on migration and D2
- **Chose:** Question 1, option **B**: path-form and id-form addresses both resolve during a window; a path-form read logs an audit WARN; after the window path-form is refused. Question 2: **YES**, amend ratified D2 to "a session is bound to a project id, resolved to a local root" with a per-host id -> root resolver. Operator, verbatim: "B for T-3541 migration, and yes to D2".
- **Why:** nothing breaks during the window and the old form has a visible, finite end; the consumers that need a local root get it through one resolver.
- **Rejected:** A (accept-and-upgrade: parsing depends on the local disk, cannot upgrade paths absent on this host); C (reject now: other hosts' circuits unverified).
- **Not ruled, agent proposal for the build:** the window's end is a registry config key with a default; the operator may set the date.

### 2026-12-11 — resolver shape (build, worker t3541-slot3)
- **Chose:** one per-host index, `$XDG_STATE_HOME/agentic-framework/project-roots.json` (default `~/.local/state/…`, override `FW_PROJECT_INDEX`), populated by `fw whoami --register`, read only through `lib/aef_project_root.py:project_root()`. An id may list several roots (two checkouts of one project share the id); only roots whose `.framework.yaml` still carries the id count; `$PROJECT_ROOT` wins a tie, else `AmbiguousProjectId`; no root -> `UnknownProjectId` (to the ladder an absence: HALTED / S6; to reconnect `ReactivationUnavailable`, state unchanged). The current project always resolves its own id without being indexed.
- **Why:** "where does project X live here" has no answer inside any one project, and the root is per-host instance data (T-3534). User state dir, not config: tool-written, cheap to lose.
- **Rejected:** a per-project file (cannot locate OTHER projects); scanning the disk for `.framework.yaml` (slow, unbounded, silently picks a checkout); shelling out to `fw` from the consumers (they stay stdlib-only).

### 2026-12-11 — where the window gate sits
- **Chose:** `aef_address.check_project_slot()` runs in `parse()`, `serialize()` and `project_root()`: an id passes; path-form inside the window passes and writes ONE WARN row per distinct value per process to `.context/working/aef-path-form-reads.jsonl` (gitignored; `FW_AEF_PATH_FORM_LOG` overrides); after the window it raises `AddressError` naming `AEF_PATH_FORM_UNTIL`. `fw audit` (enforcement section) reports count, distinct count and one example. Window end: env `FW_AEF_PATH_FORM_UNTIL` > `.framework.yaml` > registry default 2027-02-09 (build date + 60 days); an unparseable value is an error, not a silent default.
- **Why:** the ruling says a path-form READ warns and is refused after the window; parse is where a read happens, and gating serialize too stops new path-form addresses being written.

### 2026-12-11 — "real pre-migration entry" cannot be met here
- **Chose:** pin option B with a FIXTURE copied from the committed T-3287 example (D3 circuit address, host replaced by a placeholder), labelled as a fixture in the test; leave criterion 3 unticked.
- **Why:** `.context/circuits/` on this host is empty — there is no real pre-migration entry. Calling a fixture real would be false evidence. The operator may restate the criterion.

### 2026-12-11 — legacy test fixtures and the window's end
- **Chose:** the pre-T-3541 `test_aef_*` suites keep their path-form fixtures; `tests/unit/conftest.py` pins the window open for those modules only (the window itself is tested with an injected clock). Follow-up, before 2027-02-09: convert those fixtures to id-form, then delete the path-form branch, `elide_path()` and the conftest pin together.
- **OPEN QUESTION:** `aef_repo_source.source_repo()` still receives slot 3 verbatim as `project` and hands it to `materialize(project, artifact)`. With an id, the materializer must choose a root and register it (`aef_project_root.register`) before the second provision walk can find it. No caller exists yet, so nothing breaks today; the S6 contract should say so when it gets a real materializer.

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-09-28T19:23:46Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-3541-t-3534-slice-2-swap-the-project-id-into-.md
- **Context:** Initial task creation

### 2026-10-20T22:06:07Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-23T17:36:33Z — status-update [task-update-agent]
- **Change:** tags: +arc:arc-020
