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

# Round 2

Fixes J1-J6 from the independent review of round 1. Each check now compares content byte for byte, and what is committed is exactly what was checked.

## What changed

| Item | Property now held | Where (lib/verdict_ledger.py unless named) |
|---|---|---|
| J1 | A commit touching the task file is skipped by vote reuse only when the file equals the parent's version plus the notes and owner hand-over that verified, committed escalation records render. Any other file in the commit may only add rows. Doubt means producer work. | `_annotation_only`, `_noted_file` |
| J2 | `verdict release` and `resolve-escalation` refuse before writing anything when `applied.jsonl` is not its committed rows plus whole added ones. It is checked again before the commit, which holds only the verb's own row and edit. | `operator_verb_and_commit` |
| J3 | The judge's note commit is checked against HEAD plus verified records, and is skipped when `applied.jsonl` cannot be committed. | `commit_run_end`, `_commit_exact` |
| J4 | A cost-ledger commit counts as a review record only when it adds whole rows. This holds for vote reuse and for the producer list. | `_records_only`, `_only_adds` |
| J5 | A git error is never read as "file absent", and an unfinished committed line is refused. File moves are listed at both ends, and merges are producer work. | `_append_state`, `_tree_entry` |
| J5 | The cost lock follows the ledger file's resolved path, also takes the old lock file where one exists, and is released before commit hooks run. | `_ledger_lock`, lib/review_cost.py |
| J5 | Resolving an escalation ends reuse of that run and every earlier one, so the next judge run seats a new panel. | `reusable_votes` |

## Worth a reviewer's look

- **`_commit_exact` replaces `git commit` for these commits.** `git commit` accepts neither given bytes nor an expected HEAD. The function builds a private index, runs the project's hooks in git's order (a refusal still stops the commit), then moves HEAD only if it has not changed, holding the real index lock. It retries on a moved HEAD. The seats' and `verdict apply`'s commits still use the old path.
- **The writers and the check share one renderer** (`_escalated_text`, `_without_escalations`), so they cannot drift apart.

## Behaviour to know about

- If `applied.jsonl` already holds another step's uncommitted rows, an operator verb still takes effect but commits nothing, and says so. Committing its row alone would break the append-only history.
- A commit that changes only a reviewer-verdict line (`verdict release`, or a re-cited verdict) is now producer work. Round 1 skipped it.
- An escalation whose verdict does not verify, for example because its seat never completed, keeps its note uncommitted and named.
- A resolution record is not signed. As with the rest of this ledger (T-3581), a process running as the same user can write one. The effect is a new panel, never a green.
- File moves now list the old path too, in the commit index that component attribution also reads. 40 tasks in this repository have different path lists; none has a different component set.
- In a project with no git repository an operator verb still works and reports that nothing was committed. A repository git cannot read refuses.

## Tests (final code)

- `test_t5879_run_end_and_operator_commits.py`: 39 tests, 20 of them new. They cover every J6 case, plus an edit saved during a hook, a commit made meanwhile, and a merge in progress.
- Every Python file naming verdict_ledger, judge_cli or review_cost (128 with tests, T-5852's and all T-5854 rounds included): 2228 passed, 0 failed, both with and without `PROJECT_ROOT`. Round 1 counted 133 files with its own file selection.
- Related bats: 196 ok, 0 not ok, 0 skipped. `bin/fw test invariants`: 175 ok, 0 not ok.
- `bin/fw vendor self --check --task T-5879`: in sync.
- The new commit path was also run in a scratch clone with this project's real hooks: it committed cleanly, and a `commit-msg` refusal left nothing staged.
- An earlier full run had three failures. `test_t3853_producer_text.py` found the no-repository regression, now fixed. `t5008_seat_process_isolation_test.py` failed once under heavy host load and passed on every rerun. The invariants run flagged another task's untracked test file, since resolved.

No live judge run was made. The "Not done" list of round 1 still stands.
