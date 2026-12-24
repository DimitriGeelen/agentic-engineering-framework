# T-5852 build report: commit the completion row and what `verdict apply` writes

## Hypothesis: confirmed

- **Completion row.** A seat's verdict commit runs before the worker exits. run.sh signs the completion afterwards (`agents/termlink/termlink.sh`, `complete` step), so the verdict commit can only carry earlier dispatches' completions. Seen on the live ledger: commit 102e0499e holds the last T-2410 verdict, and that seat's own completion row was still uncommitted.
- **Apply.** `apply` writes the task file and `applied.jsonl` and had no commit step.

## What changed (`lib/verdict_ledger.py`)

| Where | Change |
|---|---|
| `commit_completion` (:2169), called by the `complete` command (:6307) | After signing, commits the completion row under the ledger lock as the reviewer's identity. Stages only those of `review-completions`, `review-dispatches`, `review-runs` and `refusals-interim` that are still dirty. Never stages verdict rows, because a row counts by the commit that introduces it. |
| `apply_and_commit` (:5636), called by the `apply` command (:6318) | Runs `apply` and commits `applied.jsonl` plus the one task file it changed, under the lock, as `verdict-apply`. |
| `_commit_rows` (:320) | Also journals a failed commit that names no verdict row (`what: completion` or `apply`) in `commit-errors.jsonl`. |
| `_uncommitted` (:361) | Tells whether a file differs from HEAD, gitignored files included. |

`apply()` and `complete()` themselves are unchanged. run.sh is unchanged. T-5854's code is untouched.

Behaviour to know about:

- **Refused commit:** `NOT COMMITTED: …` on stderr plus a `commit-errors.jsonl` row. The completion stays signed and the tick stays on disk; neither command fails because of it. For a completion, stderr goes to the worker's `stderr.log`.
- **Task file already edited before the apply:** only `applied.jsonl` is committed, and the task file is named on stderr. Committing it would take someone else's edit along. This will be common when an agent closes a task with unsaved-to-git edits.
- **Shared logs are committed whole:** complete rows another seat has already appended to the same register go along. Those rows are signed or are log notes, and none of them counts by its commit.

## Tests

- New: `tests/unit/test_t5852_completion_and_apply_commit.py`, 12 tests. The completion test executes the real run.sh; the main apply tests run the real `apply` command.
- Related Python tests: 118 files, 1917 passed, 0 failed, 0 skipped, both with and without `PROJECT_ROOT`.
- Related bats: 13 files, 111 ok, 0 not ok, 0 skipped.
- `bin/fw test invariants`: 175 ok. The first run had one failure (the new test file was not in git yet); it passed after the commit.
- `bin/fw vendor self --check --task T-5852`: in sync.

No live judge run was made (review runs were out of scope).

## Not done

These also leave files uncommitted and were outside this task:

1. An `escalate` verdict writes a note into the task file; the verdict commit does not include that file. Adding it there would make the reviewer a producer of the task.
2. The operator commands `verdict release` and `verdict resolve-escalation` change the task file and `applied.jsonl` without a commit.
3. `.context/reviews/vision-probes.jsonl` and `.context/costs/reviews.jsonl` are not committed by the judge.
4. A seat whose runtime dies before `complete` leaves its start row uncommitted until the next review commit.
5. Rows that were already uncommitted on this host were left alone; the next completion commit picks up the old completion row.
