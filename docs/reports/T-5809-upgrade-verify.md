# T-5809: an upgrade verify step (release tests on the installed copy vs a pristine copy)

Status: exploring. Task: T-5809. Source: 832-Workflow-designer proposal, 2026-12-13 (msgs 4fe78788, 273ba85e;
their report docs/reports/T-1893-aef-unit-suite-on-832.md, not yet read).

## The proposal

Run the release tag's fast unit tier twice, in identical scratch trees: once against the consumer's installed
vendored copy (with its local changes), once against the tag's pristine vendored tree. Report only the tests
that fail on the installed copy, named by the local change they hit.

## The proposer's evidence (832, be.120)

| | Count |
|---|---|
| Failures, installed copy alone | 270 |
| Fail in both trees (environment) | 228 |
| Fail only on the installed copy | 42 |
| Fail only on pristine | 0 |
| Local changes the 42 fall in | 7 of 43 |
| Fixed on their side since | 15 (handover wrapper around the T-3210 selector) |
| Deliberate difference | 1 (`--owner human` needs `--human-ac`) |

Cost on their host: ~5 min per tree (12 jobs; 4,908 bats + 3,990 pytest), ~10 min both; 23 files hit the
120 s per-file cap in both trees. Tests come from a sparse checkout of `/tests/` at the tag (~20 MB, seconds).

## What exists here (checked 2026-12-13)

- `fw upgrade` already makes a `--filter=blob:none --no-checkout` clone with a sparse checkout of what it
  vendors: lib/upgrade.sh `_upgrade_sparse_checkout` (T-5655). `/tests/` would be one more path.
- The unit-suite runner takes `FW_UNIT_SUITE_TIER=fast` (membership tests/unit/tiers.yaml) and
  `FW_UNIT_SUITE_DIR` (T-5775).

## 832's report (received 2026-12-13, msg be72b193; their docs/reports/T-1893-aef-unit-suite-on-832.md at f8c9e14d7)

Method: AEF's `tests/` from a partial sparse clone at the be.120 tag; two scratch trees differing only in the
framework code (55 paths: their declared changes and their divergence register); in each
`FRAMEWORK_ROOT=PROJECT_ROOT=<tree> FW_UNIT_SUITE_DIR=<tree>/tests/unit FW_UNIT_SUITE_TIER=fast bash agents/audit/unit-suite.sh`,
about 5 minutes each. Installed: bats 193 failed of 4,908, pytest 77 of 3,990; pristine: 158 and 70; the same 23
files timed out in both. The 42 installed-only failures sit in 14 test files and 7 local changes (handover
Suggested First Action 15; inception decide/task-audit 8; bvp estimator 7; review gates in bin/fw 6; CTL-012
scan 3; safe-commands / check-active-task 2; create-task owner gate 1).

Their mapping (answers IW-3 in practice): (1) set difference of failing test NAMES between the two reports
(LATEST.yaml legs.bats.failed / legs.pytest.failed); (2) grep each failing test file for the framework paths it
drives and intersect with the changed paths (they use their own `.vendor-divergence.yaml`, which also names the
owning task per path); (3) confirm per case on the test output and a diff of the two copies. Step 2 is a
heuristic: a test driving several changed files needs step 3.

Note for the design: `.vendor-divergence.yaml` is 832's own convention, not a framework feature (no reference in
lib/, bin/, agents/); ring20 marks changes in-file instead. The changed-path set is derivable without any
register, from a diff of the installed copy against the pristine tree; a register only adds the owning task.

## Spike (2026-12-13, operator "yes"; scripts in docs/reports/T-5809-spike/)

Two scratch trees from this repo's vendored copy (= HEAD) plus this repo's `tests/`: pristine, and "installed"
with two deliberate local changes. The fast tier in each, the same command as 832
(`FRAMEWORK_ROOT=PROJECT_ROOT=<tree> FW_UNIT_SUITE_DIR=<tree>/tests/unit FW_UNIT_SUITE_TIER=fast`).

**First run: a finding, not a result.** Both changes were covered only by tests written today, and the manifest
puts unmeasured tests in the slow tier (tests/unit/tiers.yaml rule: "slow: everything else (unmeasured
included)"). Installed-only = 0: the fast tier simply did not run the covering tests. Consequence for the design:
a fast-tier-only verify step is blind to local changes that only newer tests cover. Options: also run, in any
tier, the test files that name a changed path; or measure new tests into a tier sooner.

**Second run** (changes covered by fast-tier tests: zero padding dropped from decision ids in
agents/context/lib/decision.sh; T-5784's outcome-row rule removed from lib/resolver.py):

| | pristine | installed |
|---|---|---|
| wall time (load 22-33, 24 cores) | 161 s | 185 s |
| failed | 280 | 284 |
| failed in both | 280 | 280 |
| installed-only | - | **4** |
| pristine-only | 0 | - |

- Changed paths from a plain tree diff: exactly the 2 changed files, once compiled `__pycache__` files are
  ignored (the first comparison listed ~80 .pyc files as changes).
- All 4 installed-only failures trace to the right file: 3 context_decision.bats cases → decision.sh;
  test_resolver.py::test_t5784_… → lib/resolver.py. Two parsing details matter: bats reports `file: name`,
  pytest `tests/unit/file.py::name`; a pytest test names its target by import (`import resolver`), not path.
- The 280 failing in both are environment tests that expect this repo's task corpus (e.g. AC-body sweeps over
  `.tasks/`): the noise the pristine control exists to remove.

So A1 (control removes noise) and A3 (failures map back to changes, from a tree diff alone) hold on this
sample; A2 (time) is ~3 minutes per tree here; the tier-membership blind spot is new.

## Open questions

IW-1 to IW-5 in the task file.

## Dialogue Log

- 2026-12-13, 832 proposed it with their be.120 report; agent filed T-5809 and recorded their answers on
  source, cost and opt-in. Operator: "1" (explore T-5809 now). Template filled; the spike waits for the
  operator's look at the template (inception rule).
