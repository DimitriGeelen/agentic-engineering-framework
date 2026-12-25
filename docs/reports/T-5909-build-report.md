# T-5909 build report: t3580_round2 partial-capture tests

**Result:** the failure that was reproduced when the task was filed is explained and fixed in the test fixture. The red that refused the push is a different event. It did not reproduce, and its cause is not known.

## Two failures, not one

| | Push red (2026-12-25, range check) | Reproductions in the task |
|---|---|---|
| Where | live checkout | `git archive` exports under `/tmp`, which have no `.git` |
| Failing tests | `[partial-capture]` only | `[partial-capture]` and `test_judge_persists_partial_capture_results_in_the_run` |
| Repeatable | no | every time, at every commit |

The bisect, the be.121 run and the `env -i` run were all done in exports. They therefore do not show that the test was already failing at those commits in a normal checkout.

## Cause of the failure in exports

1. The fixture project (`repo` / `rprod`) commits no `policy/review-backends.yaml`, `agents/termlink/termlink.sh` or `policy/review-worker-settings.json`.
2. The ledger reads these as committed. `verdict_ledger._committed_only` (`lib/verdict_ledger.py:1916`) falls back to the git HEAD of the framework running the tests. An export has none, so it reads nothing.
3. `kind_vision` (`lib/verdict_ledger.py:2230`) then returns `{}`, and `lib/reviewer/judge_cli.py:2865` marks every kind blind. `_plan_seats` (line 2696) drops them all, and the judge offers the seat to the paid backend.
4. `[partial-capture]` fails earlier, at registration: `worker kind 'claude' has no vendor` (`lib/verdict_ledger.py:1791`).

The task's hypothesis pointed at `_backends` and `estate_refusal`. Neither empties the list: `_backends` reads the shipped registry from disk, which has an unbound `claude` seat. The vision gate empties it.

Refusing when no committed registry can be read is the library's intended behaviour, so no `lib/` change is needed for this.

## Fix

`fdd24232b`, `tests/unit/t3580_round2_test.py` only: `rprod` now commits the three shipped files into the fixture project (`_seed_framework_files`, using `rt.commit_registry`). No assertion changed.

`TestUnseenPages`, 12 tests: all pass in the live checkout, a clone and an export. Before the fix, the two partial-capture tests failed in the export and passed in the clone.

## The push red

- It was not a budget kill: the runner drops reds from files it times out (`agents/audit/unit_suite_range.py`, `run_one`). The run used 121s of its 120s budget; the runner retries a red file only when more than 5s remain. The report does not say whether a retry ran.
- Before the fix, the two tests passed in the live checkout with `PROJECT_ROOT` set, unset, with `env -i`, and with a minimal PATH. The whole file passed 68/68 in both modes.
- 26 further runs of the pair in clones, 15 of them during 148 concurrent commits, gave no failure.
- I found no direct edit to `lib/` by another session's Edit or Write tool, or by the common shell forms I searched for, during the push window.
- The failure text was not kept, so there is nothing further to read.

The fixture no longer reads those three files from the live repository's HEAD. That removes one dependency on live state, but nothing shows it caused the push red. If it recurs, the runner's `tail` for that file is the evidence to keep.

## Test runs after the fix

| Run | Result |
|---|---|
| `t3580_round2_test.py`, PROJECT_ROOT unset | 68 passed |
| `t3580_round2_test.py`, PROJECT_ROOT set (after the unset run) | 68 passed |
| the other eight `t3580_*_test.py` files | 333 passed |
| `t3580_round7_cleanup.bats` | 4 ok, 0 skipped |

Each mode of `t3580_round2_test.py` ran as three parallel shards split by test class; the shards add up to all 68 tests. The other files ran at the same time.

## Commits

- `fdd24232b`: fixture fix
- the commit that adds this report, with the task file: `T-5909: build report, criteria 2 and 3 ticked`

The first agent criterion (root cause) is left open because the push red is unexplained. Nothing was pushed and the task is not closed.
