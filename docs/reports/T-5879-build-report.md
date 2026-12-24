# T-5879 build report: commit the review writes T-5852 left behind

After a judge run, and after `verdict release` / `verdict resolve-escalation`, the files those steps wrote are now committed by the framework. One judge-written file outside this task's list is still left: `proposals.jsonl` (see "Not done").

## What changed

| Writer | Change | Where |
|---|---|---|
| `verdict release`, `verdict resolve-escalation` | Commit `applied.jsonl` and the task file as `verdict-operator`, on the same terms as T-5852's apply | `operator_verb_and_commit`, lib/verdict_ledger.py:6042 |
| Escalation note in the task file | Committed at the end of the judge run as `review-judge` | `commit_run_end`, lib/verdict_ledger.py:2473 |
| `costs/reviews.jsonl`, `vision-probes.jsonl` | Same end-of-run step, in a separate commit from the note | same; called from `judge_with_reassign`, lib/reviewer/judge_cli.py:3185 |
| Start row of a seat that died before `complete` | Same end-of-run commit takes dirty rows of the registers T-5852 commits | same |

- **Only additions are committed.** A log whose committed rows were changed, or whose last line is unfinished or not JSON, is left and named (`_append_fault`, :2427). Verdict rows are never swept.
- **Refused commits** are printed as `NOT COMMITTED: …` and journalled in `commit-errors.jsonl`. They do not change the exit code.
- **Cost lock:** the commit holds the lock `log_cost` appends under (`append_lock`, lib/review_cost.py:674). I moved that lock file from `.context/costs/.reviews.lock` to the gitignored `.context/locks/review-costs.lock`, because it showed as untracked forever. The old empty file can be deleted.

## The escalation note

The note stays in the task file, and the judge's own commit takes it, never the reviewer's. A commit naming the task and touching its file makes its author a producer, so the reviewer committing it would void its own verdict. It is committed only when the task file holds nothing else uncommitted.

**A side effect I had to prevent:** vote reuse (T-5486) treats such a commit as new work. Committing the note would have let the next judge run seat a fresh panel although the escalation still stood. `_producer_commits_between` now skips commits that, by content, hold only review records and reviewer annotations (`_annotation_only`, :4922). A commit touching only the cost ledger no longer makes its author a producer either. This is a change to provenance code and worth a reviewer's look.

## Behaviour to know about

- The weekly spend ceiling reads committed cost rows only, so judge spend now counts at the end of each run instead of whenever someone committed the ledger.
- The judge does not write `vision-probes.jsonl`; `fw reviewer probe-vision` does. Its row is committed by the next judge run, not by the probe.

## Tests

- New: `tests/unit/test_t5879_run_end_and_operator_commits.py`, 19 tests, with fake review workers.
- Every test file touching verdict_ledger, judge_cli or review_cost (T-5852's and T-5854's included): 133 Python files, 2257 passed, 0 failed, both with and without `PROJECT_ROOT`.
- Related bats: 17 files, 196 ok, 0 not ok, 0 skipped.
- `bin/fw test invariants`: 175 ok, 0 not ok.
- `bin/fw vendor self --check --task T-5879`: in sync.

No live judge run was made (review runs were out of scope).

## Not done

1. The judge also writes `.context/costs/proposals.jsonl` (paid-seat proposals and withdrawals) and does not commit it. It was not in this task's list and it also holds operator approvals.
2. `commit-errors.jsonl` stays uncommitted after a refused commit, as before.
3. An escalation recorded outside a judge run keeps its note uncommitted until the next judge run on that task.
4. On an undecided inception that has used up its exploration commits, the commit-msg hook will refuse the note commit; it is then reported, not lost.
