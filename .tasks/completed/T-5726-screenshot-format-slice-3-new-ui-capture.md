---
id: T-5726
name: "Screenshot format slice 3: new UI captures stored as lossless WebP via one
  setting with per-project lossy profile gated by an OCR check; evidence resolved
  by hash and magic bytes; recorded files never re-encoded"
description: >
  T-5723 GO (operator 2026-12-11: "go ahead with the three build slices"). Spec: docs/reports/T-5723-screenshot-storage.md
  (brief, measurements, outside consultation synthesis).

status: work-completed
workflow_type: build
owner: agent
horizon: null
tags: []
components: [bin/fw, lib/config.sh, lib/screenshots.py, tests/unit/test_t5726_screenshots.py, web/blueprints/config.py]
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
created: 2026-12-11T15:40:48Z
last_update: 2026-12-11T17:58:45Z
date_finished: 2026-12-11T17:58:45Z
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
  - ts: '2026-12-11T15:45:30Z'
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
  - ts: '2026-12-11T15:46:07Z'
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

# T-5726: Screenshot format slice 3: new UI captures stored as lossless WebP via one setting with per-project lossy profile gated by an OCR check; evidence resolved by hash and magic bytes; recorded files never re-encoded

## Context

<!-- All four parts are required before source edits (T-4907). Plain language; link design docs for substantial tasks. -->
**Background / trigger:** operator 2026-12-11 (T-5723 GO, slice 3 of 3), originating in 117's 4.2 GB of PNG game captures in one session ("it doesn't have to be JPEG ... 4 gigs for this session is a lot"). Slices 1, 2 and 2b (T-5724, T-5727, T-5725, T-5728) cut AEF's own review screenshots; AEF's evidence store was already lossless WebP.

**Problem / hypothesis:** projects that take their own screenshots (117's emulator frames, other Playwright users) have no framework setting or helper, so each picks a format ad hoc; and there is no safe way to compact an existing archive. Measured: UI captures are 2.9x smaller as lossless WebP (JPEG is larger than PNG there); photographic/game frames need lossy, and q90 lost OCR digits on 117's game font while q97 matched (docs/reports/T-5723-screenshot-storage.md).

**Goal:** one framework setting and helper that projects use to store screenshots, defaulting to lossless WebP, with a lossy profile only after a readability check, and a compact command that never touches review evidence.

**Expected outcome:** `fw config get` returns the screenshot format/quality; a small library saves and finds screenshots by stem whatever their extension; a compact command converts an archive with a decode check before deleting each original and refuses any file a review ledger cites; a quality check compares OCR on original vs encoded frames and is NOT CHECKED when no OCR tool exists.

## Acceptance Criteria

### Agent
<!-- Criteria the agent can verify (code, tests, commands). P-010 gates on these. -->
- [x] Registry keys for screenshot format (webp-lossless default; also webp, jpeg, png) and quality (default 95, used only by lossy formats), in BOTH lib/config.sh and web/blueprints/config.py; `fw config get` prints them; parity lint green — SCREENSHOT_FORMAT (webp-lossless) and SCREENSHOT_QUALITY (95) in lib/config.sh FW_CONFIG_REGISTRY and web/blueprints/config.py SETTINGS; `bin/fw config get` prints webp-lossless / 95; tests/lint/config-registry-parity.bats 3/3 ok
- [x] A library (`lib/screenshots.py`, or a name the worker prefers) with `save(image_or_png_bytes, dir, stem, purpose=None)` honouring the setting (per-purpose override, e.g. png for pixel diffs) and `find(dir, stem)` that resolves .webp/.png/.jpg/.jpeg; documented for consumer projects in the help of the CLI below — lib/screenshots.py `save()` (atomic write; lossless output decoded and pixel-compared; >16383 px side saved as PNG with a warning; purpose map pixel-diff/diff -> png; `fmt=` override) and `find()` (.webp/.png/.jpg/.jpeg, configured extension first); usage documented in `bin/fw screenshots help`
- [x] A compact command (e.g. `fw screenshots compact <dir> [--apply]`, dry-run default) converting PNGs to the configured format, decoding each output and comparing pixels (lossless) or dimensions (lossy) before deleting the original; it refuses every path under `.context/reviews/` and every file a review ledger cites by path (reuse lib/evidence_sweep.py's citation reader); prints counts and bytes saved — `fw screenshots compact <dir> [--apply] [--json]` (bin/fw route, `fw help` line); output decoded and verified, re-verified from disk before the original is unlinked; refuses `.context/reviews/` (dir and files) and ledger-cited files via evidence_sweep.scan_refs/cited plus a literal path match on every ledger line; prints converted/refused/skipped/failed counts and MB before/after/saved
- [x] A quality check (e.g. `fw screenshots check-quality <dir> --format jpeg --quality N`) that OCRs a sample as original and as encoded and reports mismatching text per file; exit 3 NOT CHECKED with the reason when no OCR tool is installed — `fw screenshots check-quality <dir> --format F [--quality N] [--sample K]`: tesseract on original and re-encoded, per-file match/mismatch with word diff; exit 3 `NOT CHECKED: no OCR tool on PATH (tesseract)…` (also when OCR finds no text); manual run on a fixture: jpeg q30 1 checked, 0 mismatched
- [x] Tests (fixture images, no live repo state): save/find round trip per format; compact converts, verifies and deletes; a cited file and a `.context/reviews/` file are refused; quality check NOT CHECKED path; plus the render criterion for the new config rows (web/blueprints/config.py is a render surface), Visual Verification table, `bin/fw watchtower current` in Verification; `bin/fw vendor self --check --task T-5726` clean — tests/unit/test_t5726_screenshots.py 25 passed (round trip ×4 formats, setting/env/purpose, tall-image PNG fallback, dry-run no-op, apply converts+verifies+deletes, failed verify keeps original, reviews dir/file refused, cited file refused (scoped and literal), CLI counts, NOT CHECKED, tesseract path); Human [REVIEW] criterion + Visual Verification table + `bin/fw watchtower current`; vendor check below

### Human
- [x] [REVIEW] The Watchtower configuration page shows the two screenshot settings with readable help text
  **Steps:**
  1. Open http://192.168.10.107:3000/config
  2. Find the rows for `SCREENSHOT_FORMAT` and `SCREENSHOT_QUALITY`
  3. Read their default values and help text
  **Expected:** Both rows are present, SCREENSHOT_FORMAT with default webp-lossless and SCREENSHOT_QUALITY with default 95; the help text names the allowed formats, says quality applies only to webp and jpeg, and points to `fw screenshots check-quality`; the rows' layout matches the neighbouring rows and nothing is cut off.
  **If not:** Note what is missing or misrendered (row absent, text cut off); the entries live in web/blueprints/config.py and lib/config.sh.
  **Evidence (producer, 2026-12-11):** Visual Verification state `config` shot with a steps file cropping to these two rows (`.context/visual/T-5726/config.steps.yaml`, crop step), one shot per width; Watchtower restarted first and `bin/fw watchtower current` passes. Producer's observation: in the narrow raw-default column the value `webp-lossless` wraps mid-word ("webp-lossles / s") at every width; the bold value column shows it whole. The same column style is used by every row.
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
  **Reviewer verdict:** green V-20261211-90068ec5 — reviewer-judge-t-5726-r5-codex-28fff6d43c01:codex (rung rung-5-panel:codex), digest b08773dee60c; dispatch judge-t-5726-r5-codex-28fff6d43c01; evidence: .context/reviews/evidence/T-5726/AC1-judge-t-5726-r5-codex-28fff6d43c01.md, .context/reviews/evidence/blobs/51512b343dd2aace88641a6c2479104149811e5b83d158a30e6d07da191277a2.webp, .context/reviews/evidence/blobs/7acf45ca0faff49658d1fc8e206a59fdd88aaa6244ef9adae6c5367ee1f2aadf.webp, .context/reviews/evidence/blobs/2a117562db5ba14c168f15631c0dd1cbdb31f1762ee79587b1a53b7a683fcd64.webp, .context/reviews/evidence/blobs/930f2a9e88145082cb3d1962fcb7fc74a11452741b3ef6bfaac236831681cda5.webp, .context/reviews/evidence/blobs/c455ad46c68a8e8f2176ecb800ff94fc2df13bbba9d1dd0070dcad066aba44d9.webp, .context/reviews/evidence/blobs/40ebda7a871accb223c5af955c2c92549130fc2a3e8230e56f99c08d584e229f.webp, .context/reviews/evidence/blobs/2928728ed553d700d687032854e6822495686f7d4c9a458fa330a4ae5b85b2c6.webp, .context/reviews/evidence/blobs/66d331348ab53daf2c6d91dfa16605f281a100949f011cdea7af313913566950.webp, .context/reviews/evidence/blobs/eb728247be2af8ddced5dd0304552d529bead308d6ed4b7a3b5784943efa5056.webp, .context/reviews/evidence/blobs/d7e5e7746011b817ed37f6cfe89577258a1bccf5ca2fbc79ece845f6cb42902b.webp, .context/reviews/evidence/blobs/a60995148a6355e8ed506bf611510c1d2b4b2608b26ff916b2ee98f8184e0acf.webp, .context/reviews/evidence/blobs/74ae20df53405bf8715af448d73fe5ff12168efc86a5f927cc442803ae607d09.webp, .context/reviews/evidence/blobs/d8484d77bf911edf7e3c2e2221bb9d74647eda505118b7d55d03a9008147538b.webp, .context/reviews/evidence/blobs/fe1ccc4fb2d1da59bddfe804826314809748239a35f9133096f276ecce004522.webp, .context/reviews/evidence/blobs/f9daf5dddbdffabfe4dbf1ee4d4f1866c6ab41afd091cec300632891b8e7d2bf.webp, .context/reviews/evidence/blobs/cad574f440d8c73f7ba1e83ec83ed84edab3e911ea4a94962172db728529e492.webp, .context/reviews/evidence/blobs/5d6340aa586e6c5ebea706fc9920090d46852129b85d506d970b0b72122f6de1.webp, .context/reviews/evidence/blobs/e1ecd934e162c6542f75c673f0711677b3de8eeb09c2546920778c171e67a34c.webp; ledger .context/reviews/verdicts.jsonl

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

bin/fw watchtower current
python3 -m pytest tests/unit/test_t5726_screenshots.py -q > /tmp/.t5726-pytest 2>&1 && grep -q "25 passed" /tmp/.t5726-pytest && ! grep -q "failed" /tmp/.t5726-pytest
timeout 300 bats tests/lint/config-registry-parity.bats > /tmp/.t5726-bats 2>&1 && ! grep -q "^not ok" /tmp/.t5726-bats
test "$(grep -c '# skip' /tmp/.t5726-bats)" -eq 0
bin/fw config get SCREENSHOT_FORMAT > /tmp/.t5726-cfg 2>&1 && grep -qx "webp-lossless" /tmp/.t5726-cfg
bin/fw help > /tmp/.t5726-help 2>&1 && grep -q "screenshots" /tmp/.t5726-help
bin/fw screenshots help > /tmp/.t5726-shelp 2>&1 && grep -q "find(" /tmp/.t5726-shelp
bin/fw vendor self --check --task T-5726

## Visual Verification

| state | control | 1024 | 1440 | 1920 | note |
|-------|---------|------|------|------|------|
| config | SCREENSHOT_FORMAT and SCREENSHOT_QUALITY rows (defaults, help text) | ok | ok | ok | producer's observation: both rows present with defaults webp-lossless and 95; help text wraps within its cell; the raw-default column wraps webp-lossless mid-word, as that narrow column does for any long value |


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

### 2026-12-11 — citation test for compact outside the sweep scopes
- **Chose:** lib/evidence_sweep.py's `scan_refs`/`cited` (unchanged), plus a literal match of the file's repo-relative path, or a directory above it cited as itself, on any `.context/reviews/**/*.jsonl` line.
- **Why:** the sweep's reader only collects `.context/visual` and `.context/working/judge-evidence` paths; a project's own archive (e.g. `shots/`) would otherwise read as never cited. The extra match errs toward keeping.
- **Rejected:** widening `_PATH_RE` in evidence_sweep (would change the sweep's behaviour, which is another task's surface).

### 2026-12-11 — per-purpose format
- **Chose:** a built-in map PURPOSE_FORMATS (pixel-diff, diff -> png) plus an explicit `fmt=` argument; no extra registry key.
- **Why:** the brief names exactly two keys; a pixel diff needs PNG regardless of project setting.

### 2026-12-11 — compact keeps a file whose encoding is not smaller
- **Chose:** skip ("encoding is not smaller") rather than convert; JPEG of a flat UI capture can be larger than its PNG (T-5723 measurement).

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

### 2026-12-11T15:40:48Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-5726-screenshot-format-slice-3-new-ui-capture.md
- **Context:** Initial task creation

### 2026-12-11T17:12:10Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-12-11T17:58:45Z — status-update [task-update-agent]
- **Change:** status: started-work → work-completed

## Reviewer Verdict (v1.5)

- **Scan ID:** R-35eeb8ef
- **Timestamp:** 2026-12-11T17:59:28Z
- **Catalogue:** v1.3-seed
- **Overall:** CONCERN
- **Scope:** static anti-pattern scan; PASS means no anti-pattern was found, not that the criteria hold
- **Needs Human:** no
- **Findings:** 3

**Per-AC findings:**

- **AC#1 (Agent)** — Registry keys for screenshot format (webp-lossless default; also webp, jpeg, png) and quality (default 95, used only by lossy formats), in BOTH lib/config.sh and web/blueprints/config.py; `fw config g
  - **AC-verify-mismatch** (narrow, heuristic) — `path=web/blueprints/config.py in: Registry keys for screenshot format (webp-lossless default; also webp, jpeg, png) and quality (default 95, used only by lossy formats), in BOTH lib/co`
- **AC#5 (Agent)** — Tests (fixture images, no live repo state): save/find round trip per format; compact converts, verifies and deletes; a cited file and a `.context/reviews/` file are refused; quality check NOT CHECKED 
  - **AC-verify-mismatch** (narrow, heuristic) — `path=web/blueprints/config.py in: Tests (fixture images, no live repo state): save/find round trip per format; compact converts, verifies and deletes; a cited file and a `.context/revi`
- **AC#1 (Human)** — [REVIEW] The Watchtower configuration page shows the two screenshot settings with readable help text
  - **human-ac-mechanical-signal** (partial, heuristic) — `matched='points to' in Expected: Both rows are present, SCREENSHOT_FORMAT with default webp-lossless and SCREENSHOT_QUALITY with default 95; the help text names the allowed `
