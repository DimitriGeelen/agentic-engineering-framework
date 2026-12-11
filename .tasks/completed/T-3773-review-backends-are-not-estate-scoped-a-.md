---
id: T-3773
name: "Review backends are not estate-scoped: a vendored policy/review-backends.yaml
  carries this estate's internal subscriptions (codex, opencode, antigravity) to any
  consumer anywhere; make backend entitlement bound to the estate (operator ruling
  relayed by 832, 2026-10-03)"
description: >
  832 consult 7e88ade2: operator ruling — the three internal subscriptions are usable
  by any agent in THIS estate, easily; strictly estate-scoped (AEF installed in another
  estate must not reach them, and uses its own); a fourth subscription will be added.
  Today: the registry ships in the vendored tree; credentials happen to live only
  on this host (CLI logins, root-owned files, sudo user), so another estate fails
  at use time, not at declaration. Make the estate binding explicit (estate id / host
  allowlist in the registry or a host-local overlay), a doctor/audit check, and a
  one-command way to add the fourth backend.

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: [arc:independent-review]
components: [agents/context/check-project-boundary.sh, agents/termlink/termlink.sh, bin/fw, lib/config.sh, lib/review_cost.py, lib/review_credential.py, lib/review_isolation.py, lib/review_seat_health.py, lib/verdict_ledger.py, tests/unit/t3586_review_cost.bats, tests/unit/t3766_review_credential.bats, tests/unit/t3773_estate_vendor.bats, tests/unit/t4457_opencode_seat_test.py, tests/unit/test_review_isolation.py, tests/unit/test_t3773_estate_backends.py, tests/unit/test_t5370_mistral_seat.py, web/blueprints/config.py]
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
arc_id: independent-review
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
created: 2026-10-03T16:23:19Z
last_update: 2026-12-11T18:53:17Z
date_finished: 2026-12-11T18:53:17Z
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
  - ts: '2026-10-03T16:30:23Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? (no-components-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=269,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-11-23T15:00:40Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (6-fabric-paths, 729-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=303,acs=9)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-10-03T16:30:46Z'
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
  - ts: '2026-10-22T07:45:41Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 3
      D2: 4
      D3: 0
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=3 (body:test-or-audit-check); D2=4 (body:fw-audit-or-doctor); 
      D3=0 (no-signal); D4=0 (no-signal); F-RECALL=0 (no-signal); F-AUTONOMY=0 
      (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-31T13:15:21Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 3
      D2: 4
      D3: 3
      D4: 0
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=3 (body:test-or-audit-check); D2=4 (body:fw-audit-or-doctor); 
      D3=3 (body:component-discoverability); D4=0 (no-signal); F-RECALL=0 
      (no-signal); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal);
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-12-11T18:45:24Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 3
      D2: 4
      D3: 3
      D4: 0
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=3 (body:test-or-audit-check); D2=4 (body:fw-audit-or-doctor); 
      D3=3 (body:component-discoverability); D4=0 (no-signal); F-RECALL=2 
      (body:lightly-promoted); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 
      (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-3773: Review backends are not estate-scoped: a vendored policy/review-backends.yaml carries this estate's internal subscriptions (codex, opencode, antigravity) to any consumer anywhere; make backend entitlement bound to the estate (operator ruling relayed by 832, 2026-10-03)

## Context

**Background / trigger:** the operator's ruling (relayed by 832, 2026-10-03) says this estate's review subscriptions (codex, opencode, antigravity) are for agents in this estate only; checking showed the framework's own `policy/review-backends.yaml` carries them and `fw upgrade` vendors it to every consumer.

**Problem / hypothesis:** the registry has one scope, so a consumer in another estate is declared entitled to this estate's backends and their host details, and only fails at use when the credential is missing (details in ## RCA).

**Goal:** Option 1, chosen by the operator 2026-12-11: generic entries stay in the vendored registry; this estate's entries move to a committed, non-vendored file with an estate binding, refused at use outside it.

**Expected outcome:** consumers receive no estate-bound backend; a backend bound to another estate is refused with a message; doctor/audit report the local declaration; one command adds a backend to it; the committed-registry provenance still verifies existing ledger rows.

Operator ruling (relayed by 832, 7e88ade2 + b9708bc6, 2026-10-03): the estate's subscriptions are usable easily by every agent IN this estate, and strictly estate-scoped. No credential values are committed (verified 2026-10-03), but the vendored registry and docs/harnesses.md DESCRIBE this estate's subscriptions (login paths, the dimitri-mint-dev sudo user, account kinds). Scope agreed with 832: move estate-specific entries and descriptions into estate-local config outside the vendored framework (not committed in the framework repo); ship only the mechanism plus an empty/example registry; a doctor/audit check that an estate's backends are declared locally; one command to add a backend (a fourth subscription is coming).

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] Defect re-checked at HEAD (2026-10-21, 1ff8ea451): still reproduces — evidence under ## RCA
- [x] Operator picks an option under ## Recommendation (blocks the build: the agreed scope conflicts with the committed-registry provenance model of T-3580/T-3766/T-4437)
  **Evidence:** operator 2026-12-11, verbatim "9 and 10 yes, accept your recommendations"; the recommendation for item 10 is this task's "GO — Option 1". Recorded under ## Decisions.
- [x] Estate-specific backends (codex, opencode, antigravity and the coming fourth) are no longer shipped to consumers by `fw upgrade` / `fw vendor`, and the shipped registry still loads and pins `openrouter` paid
  **Evidence:** 2092b7e3f moved codex, antigravity, opencode and mistral-vibe (the fourth) to `.context/estate/review-backends.yaml` (estate ring20); `policy/review-backends.yaml` keeps claude-code, local-gpu, openrouter. `bin/fw vendor --print-includes --upgrade` covers no `.context/estate` path; `tests/unit/t3773_estate_vendor.bats` 4/4 ok (the vendored copy has no estate entry; the consumer lists none); `test_t3773_estate_backends.py` pins openrouter paid on the shipped file alone.
- [x] A backend bound to another estate is refused at use (`fw review credential`, `fw review isolated-run`, review dispatch) with a message naming the estate binding
  **Evidence:** 7652e37f1: `review_cost.estate_refusal` ("backend 'codex' is bound to estate 'ring20'; this project's estate is 'other' …") is called by `review_credential.main`, `review_isolation.main` and the `termlink.sh` review dispatch (`review_cost.py estate-check --kind`, before the model/binary pin); the judge plans no such seat. Config key `ESTATE` in lib/config.sh and web/blueprints/config.py (parity bats 3/3 ok); `.framework.yaml` sets ESTATE: ring20. Four refusal tests in `test_t3773_estate_backends.py`.
- [x] `fw doctor` / `fw audit` report whether this estate's backends are declared locally
  **Evidence:** doctor prints "OK  Estate review backends declared locally: .context/estate/review-backends.yaml, 4 entries (codex, antigravity, opencode, mistral-vibe), estate ring20"; `fw audit` gets the same line through `review_cost.py audit`. It WARNs when ESTATE is set and the file is missing or empty, or when the file's estate differs (`test_estate_status_line_for_each_state`).
- [x] One command adds a backend to the estate's local declaration
  **Evidence:** `bin/fw review backend add --estate --id X --name "..." --class internal` creates or extends `.context/estate/review-backends.yaml`, bound to ESTATE; adding a paid backend stays operator-only (`test_backend_add_estate_creates_and_extends_the_local_declaration`).
- [x] Regression test(s) for the above; `bin/fw vendor self --check --task T-3773` clean
  **Evidence:** e5190f9a1: `tests/unit/test_t3773_estate_backends.py` 13 passed; `tests/unit/t3773_estate_vendor.bats` 4 ok, 0 skipped. The pre-split commit 7652e37f1 resolves the same six kinds as HEAD, and its pin equals the single file's sha256. `python3 lib/verdict_ledger.py audit` is identical before and after (436 rows, 0 failures, exit 3). a594f758f vendor self; `--check --task T-3773` rc 0.

### Human
- [x] [REVIEW] The Watchtower configuration page shows the estate setting with readable help text
  **Steps:**
  1. Open http://192.168.10.107:3000/config
  2. Find the row for `ESTATE`
  3. Read its value, source and help text
  **Expected:** The row is present with this project's value (`ring20`, source file); its help text says review backends in the committed, non-vendored estate file are refused at use unless this matches, and that empty means only the shipped generic backends; nothing is cut off and the row matches its neighbours.
  **If not:** Note what is missing or misrendered; the entry lives in web/blueprints/config.py and lib/config.sh.
  **Evidence (producer, 2026-12-11):** Visual Verification state `config` shot with a crop steps file (`.context/visual/T-3773/config.steps.yaml`), one shot per width; Watchtower current.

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
  **Reviewer verdict:** green V-20261211-52de7a69 — reviewer-judge-t-3773-r5-antigravity-35ce80d3119d:antigravity (rung rung-5-panel:antigravity), digest 58fc823c5d49; dispatch judge-t-3773-r5-antigravity-35ce80d3119d; evidence: .context/reviews/evidence/T-3773/AC1-judge-t-3773-r5-antigravity-35ce80d3119d.md, .context/reviews/evidence/blobs/194ffa57b6487df64a158603cd91308f6a8112f1d3f7b91ebf3cef40eb28379f.webp, .context/reviews/evidence/blobs/4232a0012c089a85060911b8b383fb3c1f7f9ee14a332760e63889bb36852b0d.webp, .context/reviews/evidence/blobs/5518e0aa2f4dd468ab1e430ea750d76b244f531654f1a9b120dcbec3a4ac6375.webp, .context/reviews/evidence/blobs/be7bee1b55a29d7f979eab75c86b0708084d53d37f6ec9e6da573e4a40da2f2a.webp, .context/reviews/evidence/blobs/bb3f685763ce8d85a3f2365b425e2cf59809e0cfde34b332745beb0fa274b5fe.webp, .context/reviews/evidence/blobs/18d89f05418f67ff735249bf7888f5de2a5529398b53561ac6f455571eae3c02.webp, .context/reviews/evidence/blobs/c0a92321253ceb20b8932f64b1be0cd7e7c94cc1b7803682492199bfa1420e70.webp, .context/reviews/evidence/blobs/951c6a7aa4503b49bc22ddc3e96e74af0b335f69d18ad3186662c5221f95a4aa.webp, .context/reviews/evidence/blobs/e094555ed29c8348f0bf66e0e49d7e10e084c40d4480ca1d6cc55b420701a8b8.webp, .context/reviews/evidence/blobs/b68a47feb840ae4c2e0207424718dc15838356cacc4a810f0c8c4285eff4aab2.webp, .context/reviews/evidence/blobs/fddaa113df7b75905fa19880d2bd1489182fa1a0ecaff6258be5b39e52ef660f.webp, .context/reviews/evidence/blobs/7ae79dbdffa96afd11c21b3714a8c33272a45904627b62a4ee0fdf0845a30ce8.webp, .context/reviews/evidence/blobs/a39d4bf4c699eeca73f49590d9c16783533b062d3406ca8509d605592f5e956b.webp, .context/reviews/evidence/blobs/78fe834c16dc4f334b24b4c9f7af023a9e2ea6a2632e15d22a8296e3d4c2ea28.webp, .context/reviews/evidence/blobs/31a8dccb8850d0d0f991239136c5df8093ab3dfe94685a39bb44bb0f9052d4ff.webp, .context/reviews/evidence/blobs/20165b56f7fb5349d359c6797f78e745b450e2b133b27319077f5045496f0cb5.webp, .context/reviews/evidence/blobs/0ce1265ce0560d15bee966aedb6677917d362b771da814ac80576dff8eb85a0b.webp, .context/reviews/evidence/blobs/2bfff705b456a333c4865b653d3ea357e428619204e2da95375af65cd72d7c09.webp; ledger .context/reviews/verdicts.jsonl

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| config | ESTATE row (value ring20, source file, help text) | ok | ok | ok | producer's observation at 1024: help text wraps within its cell, nothing cut off |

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

timeout 600 python3 -m pytest -q -p no:cacheprovider tests/unit/test_t3773_estate_backends.py > /tmp/.t3773-py.out 2>&1 && grep -q " passed" /tmp/.t3773-py.out
timeout 600 bats tests/unit/t3773_estate_vendor.bats > /tmp/.t3773-bats.out 2>&1 && ! grep -q "^not ok" /tmp/.t3773-bats.out && grep -q "^ok 4 " /tmp/.t3773-bats.out
test "$(grep -c '# skip' /tmp/.t3773-bats.out)" -eq 0
timeout 300 bats tests/lint/config-registry-parity.bats > /tmp/.t3773-par.out 2>&1 && ! grep -q "^not ok" /tmp/.t3773-par.out
python3 lib/review_cost.py estate-status > /tmp/.t3773-est.out 2>&1 && grep -q "^PASS.*declared locally" /tmp/.t3773-est.out
bin/fw vendor self --check --task T-3773
bin/fw watchtower current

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

**Reproduces at HEAD (2026-10-21, 1ff8ea451):**
- `grep -n "id:" policy/review-backends.yaml` → claude-code, codex, opencode, local-gpu, openrouter, antigravity; antigravity's `description:`/`credential.note:`/`binary:` (lines 165-171) name the `dimitri-mint-dev` sudo user and `/home/dimitri-mint-dev/.local/bin/agy`.
- `lib/upgrade.sh:439` vendors `review-backends.yaml` verbatim to every consumer (`_svp_name` loop), and `lib/review_cost.py:66-69` (`policy_path`) falls back to the vendored FRAMEWORK_ROOT copy, so a consumer in another estate is declared entitled to all six.
- `docs/harnesses.md` still names `dimitri-mint-dev` 10 times.
- No estate concept exists anywhere: `grep -n estate lib/*.py lib/*.sh` → nothing.

**Symptom:** a framework installed in another estate carries this estate's internal subscriptions (and their host details) as declared, internal, approval-free backends; it only fails at use time, when the credential is not on that host.

**Root cause:** the registry has one scope — "the framework" — and one location, `policy/review-backends.yaml`, which is both the framework's mechanism config (openrouter pin, schema) and this estate's subscription list. T-3580 round 5 (`lib/upgrade.sh:435-438`) added it to the vendored policy set because the vendored `lib/verdict_ledger.py` derives vendors from it, so the estate list rode along.

**Why structurally allowed:** nothing distinguishes a framework-generic backend from an estate entitlement; the T-3580/T-3766/T-4437 provenance model deliberately reads the registry **as committed in git** (`lib/verdict_ledger.py:1064-1099` `_registry_blob`/`_committed_registry_map`, `lib/review_credential.py:147` `committed_credentials`), which makes "keep it in the repo" the path of least resistance.

**Prevention:** pending the operator's choice below — the estate binding plus a doctor/audit check is the prevention; a regression test that a consumer vendor sync ships no estate-bound backend pins it.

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

### 2026-12-11 — build (Option 1)
- **What changed:** the "coming fourth" subscription had already landed (mistral-vibe, T-5370), so four entries moved, not three; the pre-split single file held seven backends, not six. The overlay path is `.context/estate/review-backends.yaml`: all of `policy/` is vendored (`fw vendor --print-includes`), so a `policy/estate/` path would have shipped. The committed-provenance readers keep their pins stable: at a revision with no overlay the registry text is the shipped blob byte for byte, and the overlay is read only from the project's own commit, never from the framework tree as `_committed_blob` falls back for the shipped file.
- **Plan impact:** about 20 test fixtures treated the shipped file as "the whole registry". They now read shipped plus overlay (`_review_runtime.full_registry_doc`, `seed_estate_registry`, `seed_estate`). A consumer project with no overlay now plans a rung-5 panel of claude-code plus placeholder seats, which is the intended consumer behaviour.
- **Triggered:** nothing new filed. Left as before: `docs/harnesses.md` and the moved antigravity entry still name the estate's sudo user and home path (the accepted public-mirror cost of Option 1).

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

**Operator decision needed before build (worker w3773, 2026-10-21).** The scope agreed with 832 says estate entries move to config "not committed in the framework repo". Every consumer of the registry that carries a security guarantee reads it **as committed in git**: the review run pins one registry blob (`lib/verdict_ledger.py:1064-1099`), the dispatcher pins model and binary from the committed copy (`agents/termlink/termlink.sh:998-1043`), and credential locations come from the committed registry only (`lib/review_credential.py:147`). An uncommitted, host-local file would bypass those guarantees. That is a trade-off for the operator to make, not the worker. Options:

1. **Committed estate overlay, not vendored.** Framework `policy/review-backends.yaml` keeps only generic entries (claude-code, local-gpu, openrouter pin + schema), and it is the only file `lib/upgrade.sh` vendors. This estate's entries move to a committed, non-vendored file (e.g. `policy/estate/review-backends.yaml`, with an `estate:` id). `review_cost` merges the two; the committed-blob readers pin both. `fw review backend add --estate` writes the overlay; doctor/audit check that the overlay matches the host's estate id. **Keeps all provenance guarantees.** Cost: the descriptions stay in this repo and therefore in the public GitHub mirror (`master`) at release.
2. **Host-local, uncommitted overlay** (e.g. `~/.config/agentic-framework/estate/review-backends.yaml`), exactly as agreed with 832. The signed run record hashes its content instead of a git blob. **Nothing estate-specific is published.** Cost: weakens T-3580/T-3766, because a same-user process can edit the overlay between runs with no git attribution. Needs a design pass on how verdict provenance survives (larger task, possibly an inception).
3. **Tag and filter only:** add `estate:` to each estate-bound entry, filter those out when vendoring to consumers, and refuse any entry whose estate is not the host's. The registry stays as one committed file. Smallest change and keeps provenance. Cost: same public-mirror exposure as option 1, and mechanism and estate data stay in one file.

**Recommendation:** GO — Option 1
**Rationale:** It is the only option that keeps consumers from receiving or being entitled to this estate's backends **and** keeps the committed-registry provenance that T-3580/T-3766/T-4437 rely on. Option 2 meets the "not committed" wording but reopens the forgery gap the verdict ledger was hardened against. Option 3 works but keeps mixing mechanism and estate data, which is the root cause. If the public mirror must not carry host detail (the `dimitri-mint-dev` user, home paths), combine option 1 with stripping those strings to a host-local credential note. That part needs no provenance because `credential:` is location, not value.
**Evidence:**
- Defect reproduces at HEAD: see ## RCA (registry lines 159-171, `lib/upgrade.sh:439`, `lib/review_cost.py:66-69`)
- Provenance readers that require committed state: `lib/verdict_ledger.py:1064-1099`, `lib/review_credential.py:147-154`, `agents/termlink/termlink.sh:998-1043`

## Decisions

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

### 2026-12-11 — Operator picks Option 1
Operator, verbatim: "9 and 10 yes, accept your recommendations" (item 10 = this task's recommendation, GO — Option 1).
- **Chose:** Option 1, committed estate overlay, not vendored: the framework `policy/review-backends.yaml` keeps only generic entries (claude-code, local-gpu, the openrouter pin, schema) and is the only registry file vendored; this estate's entries move to a committed, non-vendored file.
- **Why:** the only option that both keeps consumers from receiving or being entitled to this estate's backends and keeps the committed-registry provenance T-3580/T-3766/T-4437 rely on.
- **Rejected:** Option 2 (host-local uncommitted overlay: reopens the same-user forgery gap the verdict ledger closed); Option 3 (tag and filter only: same public-mirror exposure as Option 1 with weaker separation).
- **Accepted cost, stated to the operator:** the estate's backend descriptions remain in the committed repository and so on the public mirror; credential values are not and never were committed.

## Decision

<!-- Filled at completion of inception tasks via:
     fw inception decide T-XXX go|no-go|defer --rationale "..."

     For non-inception tasks this section is ignored. Kept in template
     so `fw inception decide` (lib/inception.sh) finds the anchor heading
     without auto-creating; T-1832 added auto-create as fallback for
     legacy tasks lacking this section. -->

## Updates

### 2026-10-03T16:23:19Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-3773-review-backends-are-not-estate-scoped-a-.md
- **Context:** Initial task creation

### 2026-10-21T07:00:50Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-23T17:35:09Z — status-update [task-update-agent]
- **Change:** tags: +arc:independent-review

### 2026-12-11T18:53:17Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-b3e9b0ce
- **Timestamp:** 2026-12-11T18:54:03Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** none
