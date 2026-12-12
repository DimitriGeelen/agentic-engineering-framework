---
id: T-2410
name: "check-active-task hook: false positives block legitimate fw commands"
description: >
  Bug report: check-active-task PreToolUse hook produces false positives blocking
  legitimate fw commands when focus is on a completed task.

status: started-work
workflow_type: build
owner: human
horizon: now
tags: [arc:payload-mediation]
components: []
related_tasks: []
arc_id: payload-mediation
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
created: 2026-06-15T19:55:42Z
last_update: 2026-12-11T10:50:06Z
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
  - ts: '2026-06-15T21:12:52Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 0
      D3: 0
      D4: 2
      F-RECALL: 0
      F-ORCH: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=0 (no-signal); D3=0 (no-signal); 
      D4=2 (body:env-class-handled); F-RECALL=0 (no-signal); F-ORCH=0 
      (no-signal); F-AUTONOMY=0 (no-signal); F3=0 (no-signal); F1=0 (no-signal);
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-07-07T10:45:08Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 0
      D3: 0
      D4: 2
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 0
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=0 (no-signal); D3=0 (no-signal); 
      D4=2 (body:env-class-handled); F-RECALL=0 (no-signal); F-AUTONOMY=0 
      (no-signal); F3=0 (no-signal); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-08-12T19:45:08Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 0
      D3: 0
      D4: 2
      F-RECALL: 0
      F-AUTONOMY: 0
      F3: 1
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=0 (no-signal); D3=0 (no-signal); 
      D4=2 (body:env-class-handled); F-RECALL=0 (no-signal); F-AUTONOMY=0 
      (no-signal); F3=1 (body/components:prompt-incidental); F1=0 (no-signal); 
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-08-13T20:00:07Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 2
      D3: 0
      D4: 2
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 1
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=2 
      (body:telemetry-or-audit-entry); D3=0 (no-signal); D4=2 
      (body:env-class-handled); F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0
      (no-signal); F3=1 (body/components:prompt-incidental); F1=0 (no-signal); 
      F2=0 (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-10-22T07:45:15Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 4
      D2: 2
      D3: 0
      D4: 0
      F-RECALL: 2
      F-AUTONOMY: 0
      F3: 1
      F1: 0
      F2: 0
    rationale: D1=4 (body:structural-gate); D2=2 
      (body:telemetry-or-audit-entry); D3=0 (no-signal); D4=0 (no-signal); 
      F-RECALL=2 (body:lightly-promoted); F-AUTONOMY=0 (no-signal); F3=1 
      (body/components:prompt-incidental); F1=0 (no-signal); F2=0 (no-signal)
    rubric_sha: e4a00f38e801
cost_estimate_proposed:
  - ts: '2026-06-15T21:15:04Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 0
      tier: 2
      effort: 4
    rationale: blast_radius=0 (no-signal); tier=2 (no-signal); effort=4 
      (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-07-07T08:00:05Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 0
      tier: 2
      effort: 7
    rationale: blast_radius=0 (no-signal); tier=2 (no-signal); effort=7 
      (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-08-12T19:45:05Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 0
      tier: 2
      effort: 8
    rationale: blast_radius=0 (no-signal); tier=2 (no-signal); effort=8 
      (no-signal)
    rubric_sha: e4a00f38e801
  - ts: '2026-08-17T12:36:08Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius:
      tier: 2
      effort: 8
    rationale: blast_radius=? (no-components-UNMEASURED-not-zero); tier=2 
      (workflow:build); effort=8 (lines=304,acs=4)
    rubric_sha: e4a00f38e801
  - ts: '2026-11-23T15:00:26Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 9
      tier: 2
      effort: 8
    rationale: blast_radius=9 (4-fabric-paths, 728-dependents-cross-cutting); 
      tier=2 (workflow:build); effort=8 (lines=304,acs=4)
    rubric_sha: e4a00f38e801
---

# T-2410: check-active-task hook: false positives block legitimate fw commands

## Context

**Background / trigger:** agents were blocked by the task gate on harmless commands while the focused task was completed: `fw inception start` refused because a completed task id appeared inside a `--rationale` string, and `fw upstream --help` / `status` refused purely because of focus state (cases below).

**Problem / hypothesis:** check-active-task.sh matched task ids anywhere in the command text and treated read-only subcommands as writes under a completed focus.

**Goal:** match task ids only where they name a target, and exempt read-only subcommands regardless of focus status.

**Expected outcome:** both cases pass the gate, real writes under a completed task are still refused, and regression suites pin it (delivered: check_active_task_fp_fix.bats and siblings).

The check-active-task PreToolUse hook produces two false positives, both when the focused task is work-completed under CLAUDECODE=1.

Case 1 (task-ID substring match in free text): `fw inception start` / `fw work-on` were BLOCKED as "Cannot modify completed task T-065" only because that completed task ID appeared inside an unrelated `--rationale` string. The byte-identical command with the ID reworded out of the prose succeeded. The hook scans the whole command string for any task-ID token and treats a mention as a modification target.

Case 2 (non-mutating subcommand blocked under completed focus): `fw upstream --help` and `fw upstream status` (read-only, reference no task) were BLOCKED as "Cannot modify files under a completed task" purely due to focus state.

Suggested fix: match task IDs only in argument positions that denote a target (the task-ref arg), not anywhere in free text such as `--rationale`/`--body`; and exempt read-only/query subcommands (`upstream status`/`--help`, `list`) regardless of focus status, like the existing `work-on`/`task` unblock exemptions.

Reported from field install /mame/project. A GitHub-mirror issue (#19) was filed in error; this is the canonical onedev-side report.

### Case 3 (added 2026-08-12, T-2952) — the gate refuses the remediation the framework itself printed

Two independent sightings, one of them from a consumer project.

`fw task update T-XXXX --status work-completed` clears focus as its last act, then
prints:

    LEARNING PROMPT — This looks like a bugfix task
    Consider: cd /opt/... && bin/fw fix-learned T-XXXX "what was learned"

The next command is refused by this hook with *"BLOCKED: No active task."* So the
framework emits an instruction and then blocks it, at the exact moment the agent
has the most context for capturing what it learned. Workaround each time is
`fw context focus T-XXXX` pointing back at a task that was just completed —
which is Case 2's state, so the workaround for Case 3 lands the session in the
condition that produces Cases 1 and 2.

Sightings:
- **Here**, this session, after closing T-2921 and again after T-2951. The
  `.gate-bypass-log.yaml` recorded **47** entries across the session; not all are
  this shape, but the shape recurred at every close.
- **832 (workflow-designer)**, independently, filed on their side as their OBS-036
  — *"the framework's own learning prompt is blocked by its own focus gate"*.
  Handed back to us at rail 578 per §Gap Homing: a gap belongs in the register
  where the FIX lives, not where it was HIT, and this is not fixable from a
  consumer.

**Why this is a design error and not a third false positive.** L-588 (T-2944)
established that a gate's remediation text is part of its predicate — G-020 was
bypassable precisely via the text it printed to unblock you. Case 3 is the mirror
image: the framework prints an instruction the gate then refuses. Either the
prompt should not fire at a moment the gate forbids acting on it, or the gate
should exempt the capture verbs (`fix-learned`, `context add-learning`,
`context add-decision`, `context add-pattern`) that can only sensibly run about a
task that has just finished. Two independent instances is the threshold at which
this stops being a false positive and becomes a contract mismatch between two
framework components.

Candidate fix, narrower than Cases 1-2: exempt the capture verbs when their task
argument names the task focus was JUST cleared from — the close already knows the
id, so a short-lived `.context/working/.last-closed` would let the hook allow
exactly that verb-plus-id pair without widening the gate generally.

### Frequency evidence (added 2026-08-13, session S-2026-0813-0953)

**Twelve sightings in one session**, which changes what this is. Two instances read
as a contract mismatch worth fixing eventually; twelve in a single working day is
the dominant interruption in the session, and every one of them cost a real
detour.

The distribution matters more than the count:

- **Ten of the twelve blocked read-only commands.** A `find`+`grep` census over
  `*.bpmn`; reading the observation inbox with `python3 -c`; reading the rail via
  `termlink channel state`; `cat .context/working/.budget-status`; `fw arc list`;
  `sed -n '/x/,/y/p'`; `fw task review-batch`. None of these modify anything. The
  hook's own block text says *"Framework rule: nothing gets done without a task"* —
  but nothing was being **done**.
- **Three blocked a `git push`** of work that was already committed under a task
  that had just closed correctly. The push is the last step of the governed
  workflow, and the gate fires precisely when the task it wants no longer exists.
- **The chain ran three deep twice**: no-active-task → (set focus) → captured-status
  → (pick another) → G-020 placeholder-ACs. Each unblock exposed the next gate.

Two secondary observations from working through it twelve times:

1. **`fw context focus T-XXX` is not always a sufficient unblock.** Focusing a task
   with `status: captured` trades the no-active-task block for the started-work
   block; focusing a `owner: human` task is *not* an acceptable workaround, because
   flipping it to `started-work` to satisfy the gate would misrepresent a task
   awaiting the operator. Twice the only honest unblock was to create a new task
   for work that was genuinely next — which is fine, but it means the gate is
   shaping the task ledger rather than recording it.
2. **The gate evaluates the whole compound command.** `bin/fw context focus T-2410
   >/dev/null 2>&1; git push …` was blocked as a unit, because focus was not yet
   set when the hook read the command string. The self-remediating one-liner does
   not work; the two halves must be separate calls. Worth naming in the block text.

None of the twelve was resolved by a bypass. The cost is not correctness, it is
attention — and the failure mode is that an agent under budget pressure learns to
reach for `FW_SAFE_MODE` rather than write the task.

## Acceptance Criteria

### Agent
- [x] check-active-task matches task IDs only in target-arg positions, not in free-text args (regression test for the --rationale case) — `tests/unit/check_active_task_fp_fix.bats:CONTROL case1`. Note: the existing T-1730 focus-drift regex anchors are already scoped (`fw task update T-NNNN`, `fw context add-* --task T-NNNN`, `git commit … T-NNNN:`); the reported `fw inception start --rationale "T-065 …"` doesn't actually trip them — pinned as regression guard.
- [x] read-only fw subcommands (upstream status/--help, list) are exempt from the completed-focus block (regression test) — two layers:
      (a) universal `--help`/`--version` early exit in `agents/context/check-active-task.sh` after the fw-hook fast-path, and
      (b) `upstream status|list|info|show|help` added to fw safe-sub-list in `agents/context/lib/safe-commands.sh`. Mutating sub-verbs (e.g. `upstream pin`) still block under work-completed focus — pinned by `CONTROL: fw upstream pin … still blocks`.
- [x] `bash -n` passes on both edited files (L-408)
- [x] 7/7 new bats PASS; 35/35 existing hook bats PASS (no regression).

### Human
- [ ] [REVIEW] Close-readiness: the work meets its Agent criteria and the Verification section passes (T-2410, reviewer-judged, T-4156)
  **Steps:**
  1. Run `cd /opt/999-Agentic-Engineering-Framework && bin/fw reviewer judge T-2410`
  **Expected:** an independent reviewer records a green verdict for this criterion's current text
  **If not:** remediate the findings the reviewer lists, then re-run the judge

**Review panel attempt 1 (2026-12-11): claude-code green, codex red — stopped.** Codex: the same false-positive class remains for quoted prose: under T-1100 focus, `echo "example fw task update T-1200 --status started-work"` is refused (exit 2, "Action target: T-1200"). A fix loosens a gate, so it is filed as its own task, T-5722, rather than patched in this run; re-run `bin/fw reviewer judge T-2410` after it lands.

**Review panel attempt 3 (2026-12-12, after T-5745): claude-code red — stopped.** The seat showed that since T-5722 real cross-task commands pass under `timeout`, `if … then`, `{ … }` and an unmodelled runner, which the pre-T-5722 hook refused: the helper read unmodelled heads as data (fail-open). Fixed under T-5759 (fail closed; 11 controls). Re-run `bin/fw reviewer judge T-2410` after T-5759 lands, on the operator's word.

**T-5745 landed 2026-12-12 (de75fbafd, closed 902e04344), operator: "go ahead":** both of codex's attempt-2 probes now exit 0. `env echo fw task update T-9999 …` passes because each wrapper's value-taking options are modelled in `lib/drift_target.py`. `echo "example git commit -m 'T-9999: docs'"` passes because pattern 3 is read from an executed `git commit`'s own `-m` value. Real cross-task commands still refuse, including `env -S`, `bash -c 'git commit …'` and `git -C DIR commit`, which the old regex missed. Recorded output at 902e04344: `tests/unit/t5722_focus_drift_executed_words.bats` 32 ok, 0 skip; all 89 test files driving check-active-task pass; the verification suites below have unchanged counts.

**Review panel attempt 2 (2026-12-12, after T-5722, operator: "yes" to one re-run): claude-code green, codex red — stopped.** Codex found two remaining false positives: `env echo fw task update T-9999 …` (the T-5722 wrapper rule reads past `echo`) and `echo "example git commit -m 'T-9999: docs'"` (pattern 3, left on the old regex by T-5722). Filed as T-5745; re-run `bin/fw reviewer judge T-2410` after it lands.

**T-5722 landed 2026-12-12 (34a24ed11, a894453de, closed f53fe0006):** focus-drift patterns 1 and 2 now take a task id only from words bash executes (`lib/drift_target.py`, called from `_fw_extract_drift_target` in agents/context/check-active-task.sh). Codex's probe, `echo "example fw task update T-1200 --status started-work"` under another focus, now exits 0. `tests/unit/t5722_focus_drift_executed_words.bats` (22 ok, 0 skip) pins it with 16 controls showing a real cross-task command is still refused in every executed position, plus 2 fail-closed cases.

**Recorded verification output (producer run, 2026-12-12, HEAD f53fe0006, after T-5722; same counts as 2026-12-11; for reviewers whose sandbox may not run bats):**
- `bash -n agents/context/check-active-task.sh` and `bash -n agents/context/lib/safe-commands.sh` → exit 0.
- `bats tests/unit/check_active_task_fp_fix.bats` → 7 ok, 0 not ok, 0 skip.
- `bats tests/unit/check_active_task_memory_exempt.bats` → 6 ok, 0 not ok, 0 skip.
- `bats tests/unit/check_active_task_switch_focus.bats` → 9 ok, 0 not ok, 0 skip.
- `bats tests/integration/check_active_task.bats` → 20 ok, 0 not ok, 0 skip.
- Verification lines guarded against unchecked exit codes and skips (T-2738, T-3217) on 2026-12-11; same suites. The close gate re-runs them itself.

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
# Pipefail/SIGPIPE hint (L-387): P-011 runs each command under `set -eo pipefail`.
# `cmd | grep -q PATTERN` exits 141 (SIGPIPE) when grep matches and closes stdin
# while the upstream is still writing — verification then "fails" even though
# the pattern was present. Safe pattern: capture first, grep the capture:
#     out=$(cmd 2>&1); echo "$out" | grep -q "PATTERN"
# Or:
#     cmd > /tmp/.out 2>&1 && grep -q "PATTERN" /tmp/.out
# Origin: L-387, captured 4× (T-1716, T-1838, T-1862, T-1863) before this hint.
#
# Single pipe only — no intermediate tail/awk/sed stages between capture and grep
# (T-2090): `echo "$out" | tail -3 | grep -q PAT` re-introduces the SIGPIPE risk
# the capture step closed off — the middle stage is what `grep -q` slams its
# stdin on. `echo "$out"` is small and immediate; grep scans the whole captured
# string anyway, so the tail-3 was cosmetic. Drop it: `echo "$out" | grep -q PAT`.
#
# Enforcement-baseline hint (L-398, T-1886): if you edited `.claude/settings.json`
# (added/removed/reorganised hooks), add `bin/fw enforcement baseline` to your
# Verification block. Otherwise the canonical hash diverges and `fw doctor`
# reports a FAIL ("Enforcement baseline CHANGED") that accumulates silently.
# Origin: T-1849/T-1730/T-1731 each added a legitimate hook without refreshing
# the baseline — FAIL sat for multiple sessions until T-1886 cleaned up.

bash -n agents/context/check-active-task.sh
bash -n agents/context/lib/safe-commands.sh
timeout 900 bats tests/unit/check_active_task_fp_fix.bats > /tmp/.t2410a 2>&1 && ! grep -q "^not ok" /tmp/.t2410a && test "$(grep -c '# skip' /tmp/.t2410a)" -eq 0
timeout 900 bats tests/unit/check_active_task_memory_exempt.bats > /tmp/.t2410b 2>&1 && ! grep -q "^not ok" /tmp/.t2410b && test "$(grep -c '# skip' /tmp/.t2410b)" -eq 0
timeout 900 bats tests/unit/check_active_task_switch_focus.bats > /tmp/.t2410c 2>&1 && ! grep -q "^not ok" /tmp/.t2410c && test "$(grep -c '# skip' /tmp/.t2410c)" -eq 0
timeout 900 bats tests/integration/check_active_task.bats > /tmp/.t2410d 2>&1 && ! grep -q "^not ok" /tmp/.t2410d && test "$(grep -c '# skip' /tmp/.t2410d)" -eq 0

## Recommendation

**Recommendation:** GO

**Rationale:** Two narrow, targeted fixes. (a) Universal `--help`/`--version`
exemption — read-only by convention in every CLI tool; eliminates an entire
class of false positives where help reads were blocked under work-completed
focus. (b) `upstream` added to fw safe-sub-list for read-only sub-verbs
(`status|list|info|show|help`) — mutating sub-verbs (`pin`/`set`/`sync`) still
hit the gate. Conservative: doesn't widen the safe-list further than necessary.
Pinned by 7/7 new bats with CONTROL cases proving the exemptions don't leak
(mutating `fw upstream pin` still blocks).

Case 1 (task-ID in --rationale) doesn't reproduce on current code — the T-1730
regex anchors are already scope-correct. Test is a regression guard.

**Evidence:**
- `agents/context/check-active-task.sh:69-79` — universal `--help`/`--version` exemption
- `agents/context/lib/safe-commands.sh:100-114` — upstream sub-verb gate
- 7/7 new bats PASS (incl. 3 CONTROL cases)
- 35/35 existing hook bats PASS (no regression)
- `bash -n` exit 0 on both files

## RCA

**Symptom:** Operator-reported in field install (`/mame/project`):
1. `fw upstream --help` and `fw upstream status` blocked under work-completed
   focus with "Cannot modify files under a completed task" — pure read needs
   shouldn't require a started task.
2. `fw inception start --rationale "T-065 was the proof of concept"` reportedly
   blocked as "modifying T-065" — though under current code this does NOT
   actually reproduce (regex anchors are scope-correct).

**Root cause:**
1. `is_bash_safe_command` in `lib/safe-commands.sh` exempts `doctor|metrics|
   audit|version|resume|help|status|fabric|gaps|promote` and a few sub-verb
   helpers but had no entry for `upstream` — so any `fw upstream <anything>`
   fell through to the work-completed-focus block.
2. No universal `--help`/`--version` short-circuit. Any new fw verb not in
   the safe-list would block its `--help` form by default — repeat of the
   same class.

**Why structurally allowed:** the safe-list is verb-by-verb enumeration; new
verbs (`upstream` added without updating the list) silently fall into the
"unsafe" bucket. The hook's correct behavior on read-only intent was coupled
to manual list maintenance.

**Prevention:** the `--help`/`--version` exemption breaks the coupling for
help-reads regardless of which verb. The verb-list remains enumeration but
adding any new fw verb no longer leaks at the help affordance. bats CONTROL
cases pin that mutating sub-verbs (`upstream pin`) still gate properly.

## RCA-old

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

## Decisions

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

### 2026-08-13 — Case 3: six sightings in one session (S-2026-0813)

Recorded as frequency evidence, not a fix. Every instance is the same chain: a task
closes, focus goes empty, and the next command — including read-only ones — is refused.

    1. git push (already-committed work)          -> No active task
    2. termlink channel state --json (read-only)  -> No active task
    3. fw arc list (read-only)                    -> No active task
    4. sed -n '/x/,/y/p' file (read-only print)   -> matched as a mutation
    5. cat .context/working/.budget-status        -> No active task
    6. fw task review-batch (read-only emit)      -> No active task

Sightings 2, 3, 5 and 6 are **read-only observability commands**, and 4 is a read-only
`sed -n …p`. The gate's purpose is to stop unscoped *editing*; what it actually stopped
six times in one session was looking at state. Twice the chain ran three deep
(no-active-task -> captured-status -> G-020 placeholder ACs) and was resolved by writing
real ACs for a task that needed them anyway — never by bypass.

Note the compounding cost: each unblock costs a task file, so the session's task-creation
rate is partly an artifact of the gate rather than of the work. T-2956/2957/2959 were all
legitimate units, but the *timing* of when they had to be filed was set by the gate, not
by the work breaking down that way.

Still owner: human. No fix proposed here.


### 2026-06-15T19:55:42Z — task-created [task-create-agent]
- **Action:** Created task via task-create agent
- **Output:** /opt/999-Agentic-Engineering-Framework/.tasks/active/T-2410-check-active-task-hook-false-positives-b.md
- **Context:** Initial task creation

### 2026-06-15T21:12:52Z — status-update [task-update-agent]
- **Change:** status: captured → started-work

### 2026-11-23T17:35:16Z — status-update [task-update-agent]
- **Change:** tags: +arc:payload-mediation

### 2026-12-11T10:50:06Z — delegate ready-to-close [fw-task-delegate]
- **Ruling:** D-626 / T-3557 / T-4156 — no Human criteria, Agent criteria done: one reviewer-judged close-readiness criterion added; owner unchanged.
- **Close path:** `bin/fw reviewer judge T-2410`; a green verdict ticks it, red/amber returns findings to remediate.

## Reviewer Verdict (v1.5)

- **Scan ID:** R-e3674cb9
- **Timestamp:** 2026-06-15T21:16:08Z
- **Catalogue:** v1.3-seed
- **Overall:** PASS
- **Needs Human:** no
- **Findings:** none
