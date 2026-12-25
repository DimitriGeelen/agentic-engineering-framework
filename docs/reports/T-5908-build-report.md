# T-5908 build report: one rule for where a Human criterion ends

## What changed
- `lib/criterion_block.py` (new): `block_end(lines, start, limit)`. A criterion's own lines end at the next checkbox, at a line starting with `#`, or at the limit; trailing blank lines and HTML comment blocks are not part of it.
- `lib/human_ac_ticks.py`: `boxes()` and `delegation_cites()` use it. Tick keys are unchanged, so recorded provenance rows still match.
- `lib/verdict_ledger.py`: `apply` puts the `**Reviewer verdict:**` note directly after the criterion's own lines. The reviewer escalation note goes to the same place. `_annotation` reads the own block first, then the rest of the parsed span.
- `lib/delegation.py` is untouched: its wider span feeds every recorded criterion digest, and changing it would void existing verdicts.

## Two things to know
- **Old layout.** A note written before this fix behind `#` lines is still read by `verdict_ledger`, so an active task with that layout can still close or be released. The tick audit still cannot see such a note: a commit already carrying the old layout (010-termlink's T-2837) keeps needing its operator `ack`.
- **Unindented code fences.** If a criterion holds a code fence at column 0 with a `#` comment inside, the note lands inside the fence, before that comment. No Human criterion among the 1,391 in this repository has that shape.

## Checks
| Check | Result |
|---|---|
| Tick audit of this repository, before and after | Same output: no unprovenanced ticks. The one existing NOTE (T-5840, uncommitted row) is unchanged |
| `tests/unit/test_t5908_criterion_block.py` | 18 passed. Includes the old layout as a control that must fail the audit |
| 135 test files naming either module, `PROJECT_ROOT` unset | 133 passed at first; 2 failed because of this change (below), and pass after the fixture fix |
| Same 135 files, `PROJECT_ROOT` set (run afterwards) | 134 passed; 1 failed once (below) |
| `bin/fw test invariants` | Passed (run before the fixture commit) |
| `bin/fw vendor self`, then `--check` | In sync |

Files ran 7 at a time within each mode.

- **Caused by this change, fixed:** `t4075_inception_decide_tick_provenance.bats` and `t4768_cli_decide_commits_tick_provenance.bats` copy a hand-picked list of modules, which lacked the new one. Real installs ship all of `lib/`.
- **Failed once under load:** `t5008_seat_process_isolation_test.py`, "the launch did not start under unshare (process gone)". It passed in the first mode and 3 of 3 times when rerun alone with `PROJECT_ROOT` set. It exercises the seat launcher, which this task does not touch.

## Commits
- `a1485c7a8` shared rule, both modules, tests
- `58224f055` vendored copies
- `913ad9113` the two test fixtures
- the commit adding this report and the task file (criteria 1-3, RCA, verification commands)

## Left for the parent
- Criterion 4: tell 010-termlink the task id and be-tag.
- `lib/criterion_block.py` has no fabric card; `.fabric/` was outside this task's file list. Run `bin/fw fabric register lib/criterion_block.py`.
