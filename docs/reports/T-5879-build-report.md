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

# Round 3 (scope reduced)

Two parts of rounds 1 and 2 are gone: the custom commit routine and the exemption that let a commit of the escalation note pass as no work. **An escalation's note in the task file now stays uncommitted**; the judge names the file on stderr. The rest is kept, with stricter checks. Where this section and the earlier ones differ, this one holds.

## What changed (lib/verdict_ledger.py)

| Spec item | Property now held | Where |
|---|---|---|
| 1 | Every framework commit uses the existing path: explicit files, under the ledger lock. `_commit_exact` and its helpers are removed. | `_commit_rows` |
| 2 | The judge's run commits logs only. A commit touching the task file is producer work, whoever makes it. | `commit_run_end`, `_producer_commits_between` |
| 3 | An operator verb commits only when `applied.jsonl` is its committed content plus the exact bytes of the row the verb wrote. Otherwise the verb still takes effect, nothing is committed, and the reason is printed and journalled. | `operator_verb_and_commit` |
| 3 | A log is committed at run end only when its new lines are whole rows with the fields its writer puts there. | `_RUN_END_ROWS`, `_foreign_row` |
| 4 | A commit is a review record only when it adds whole rows to a listed register, or adds new plain evidence files. Rewrites, deletions, executables, links, unknown paths, merges and git errors are producer work. | `_REGISTERS`, `_records_only` |
| 5 | A resolution ends vote reuse only when the operator verb's own commit introduced it. A malformed row never counts, never crashes a reader, and is a WARN in the ledger audit. | `operator_resolutions` |

Also fixed: the append-only check now finds a log's history when the project sits below the top of its repository.

## Where I departed from the spec

1. **New evidence files stay exempt.** The spec's list was registers only. Every verdict commit adds its evidence, so that reading would make each reviewer a producer and void its own verdict. When my first version missed only the image store, 32 existing verdicts failed the audit here.
2. **An operator commit touching only `applied.jsonl` counts as the verb's own.** The spec named that file and the task file. The note is no longer committed, so resolving it usually leaves nothing in the task file to commit.
3. **The operator's ruling and mention-mark ledgers are on the register list**, for added rows only. Without them, recording a ruling would end vote reuse.

## Behaviour to know about

- Committing the task file by hand while it carries the note counts as new work: it ends reuse of the escalation, and the committer becomes a producer. This was so before T-5879.
- If the operator verb's commit is refused or skipped, the resolution does not free the criterion, and a later commit of that row by anyone else does not either. A commit of real work on the task does.
- The operator's commit is recognised by name and address, which any process with this checkout can use (T-3581). It keeps out accidents and other writers, not a deliberate forger.
- These commits take the file as it is at commit time. Writers holding the ledger lock cannot get in between; a program that ignores the lock could.
- `restatements.jsonl` and `human-ac-ticks.jsonl` are not on the register list, so a commit of those that names a task is producer work now.

## Effect on this repository's history

- Ledger audit: the output is the same line for line before and after: 463 rows, 0 failures.
- Producer sets, 121 tasks with reviews: no reviewer added, nobody removed. The identities added come from the T-5664 evidence migration, which rewrote and deleted evidence, so it counts as work.

## Tests (final code)

- `test_t5879_run_end_and_operator_commits.py`: 66 tests. They cover each kind of reviews-only commit that is work, forged and malformed resolutions, replaced operator rows and foreign log rows.
- Every Python test file naming verdict_ledger, judge_cli or review_cost (129, T-5852's and all T-5854 rounds included): 2691 passed, 0 failed, both with and without `PROJECT_ROOT`.
- Related bats: 17 files, 218 ok, 0 not ok, 0 skipped. They ran just before the ruling and mark ledgers joined the list; six that exercise the ledger were rerun after it, all ok.
- `bin/fw test invariants`: 175 ok, 0 not ok. `bin/fw vendor self --check --task T-5879`: in sync.

One existing test changed its setup: `t3580_round7_test.py` re-serialised committed dispatch rows, which is now caught earlier as a rewrite, so it changes only its own uncommitted row. `test_t5486_vote_reuse.py` used an unknown file under `.context/reviews/` as its review record; it now adds a register row.

No live judge run was made.

## Not done

1. The escalation note stays uncommitted (above). This replaces item 3 of round 1's list; its item 4 no longer applies.
2. `proposals.jsonl` and `commit-errors.jsonl` stay uncommitted, as before.
3. The producer-set parsing weakness was T-5892, not touched here.

## Commits of this round

- `c4da2376a`: the reduction itself, its tests, the rewritten criteria and decision
- `d9f10dd2a`: ruling and mention-mark ledgers on the register list; round 7 test setup
- the commit that adds this section (`T-5879: round 3 — build report, criteria ticked`)

# Round 4 (N1-N6)

Closes what the third review found in T-5879's own changes. The evidence and register exemption is T-5897 and was not touched. Where this section and the earlier ones differ, this one holds.

## What changed (lib/verdict_ledger.py)

| Item | Property now held | Where |
|---|---|---|
| N1 | After the operator verbs' commit and the run-end commit, the commit is read back and compared with the checked files, byte for byte. A commit that differs stays in history, but it is journalled, returned as an error, and counts as producer work. It is never a review record or a valid resolution. | `_commit_checked`, `_mismatched` |
| N2 | `verdict release` and `resolve-escalation` refuse before writing anything while `applied.jsonl` holds uncommitted rows, and name them. The ledger audit WARNs, with the reason, on each well-formed resolution that does not count. | `operator_verb_and_commit`, `uncounted_resolution_lines` |
| N3 | A malformed entry inside a valid list is skipped with a WARN. It no longer crashes the audit. | `_applied_entries`, `malformed_entry_lines` |
| N4 | A log line ends at a newline byte and nowhere else. An added line that is not one JSON object is a fault, never skipped. | `_jsonl`, `_foreign_row`, `_added_fault` |
| N5 | A commit list and path lists of different length give the error result, so no commit drops out. | `_producer_commits_between` |
| N6 | In a project below the top of its repository, review records and operator resolutions are recognised, and any path outside the project is work. The append-only history check now reads that project's history too; there it passed without checking. | `_prefix`, `_in_project`, `_history_fault_walk` |

`lib/reviewer/judge_cli.py` changed in one line: a commit that was made but differs is no longer announced as "NOT COMMITTED". `lib/review_cost.py` is unchanged.

## Behaviour to know about

- **Pending rows now stop the operator verbs.** In round 3 the verb took effect without a commit. If an earlier step's commit was refused, commit `applied.jsonl` first, then run the verb again.
- **The mismatch mark is local.** It is a row in `commit-errors.jsonl`, which the framework does not commit. Until someone commits that file, another clone does not see the mark, and discarding the file removes it.
- An added line holding a second kind of line separator inside a string can be valid JSON, but it is still refused: the other readers of these logs would split it.
- A commit that differs because it took someone else's edit is attributed to the framework identity. The person who made the edit is not added to the producer set.

## Tests (final code)

- `test_t5879_run_end_and_operator_commits.py`: 99 tests, 33 more than round 3. They cover writes between check and commit, hooks that change the commit, and projects in a subdirectory.
- Every Python test file naming verdict_ledger, judge_cli or review_cost (131, the T-5852, T-5854, T-5883 and T-5892 tests included): 2782 tests, all passing with and without `PROJECT_ROOT`. The full run had one failure in each mode, in `test_t3581_round4.py`: its setup released a tick while the apply row was uncommitted, which N2 now refuses. The setup commits that row now, and the file was rerun in both modes, all passed.
- Related bats: 17 files, 196 ok, 0 not ok, 0 skipped. `bin/fw test invariants`: 175 ok, 0 not ok.
- `bin/fw vendor self --check --task T-5879`: in sync.
- Ledger audit on this repository: output identical before and after (463 rows, 0 failures).

No live judge run was made.

## Not done

1. The commits of the seats (verdict, completion) and of `verdict apply` are not read back. The spec named the operator verbs and the run-end logs.
2. A malformed `verdict_id` in `recorded.jsonl` looks able to crash the audit still (`load_ledger`). N3 covered `applied.jsonl` only. Seen in the code, not tested.
3. In a project below the top of its repository, `load_ledger` still looks for the verdict ledger's history at the top, so verdict rows there would not count as committed. Seen in the code, not tested; it predates this round.
4. The escalation note, `proposals.jsonl` and `commit-errors.jsonl` stay uncommitted, as in round 3.

## Commits of this round

- `4f37da762`: N1-N6 and their tests
- `3ced62363`: vendored copy synced
- the commit that adds this section (`T-5879: round 4 — build report, criteria ticked`)

# Round 5 (P1-P6)

Round 4 marked a commit that differed from what was checked in an uncommitted local file, so another clone could judge the same commit differently. That mark now decides nothing: the answer comes from the commit itself. Where this section and the earlier ones differ, this one holds. T-5897 (evidence and registers) and T-5892 (history records) were not touched.

## What changed (lib/verdict_ledger.py unless named)

| Item | Property now held | Where |
|---|---|---|
| P1 | A resolution counts only when its commit adds exactly the one row the verb writes, and the task file is its parent's version plus the verb's own edit. If the commit leaves the task file alone, that file must carry no note of the escalation. | `_not_the_verbs_commit`, `_still_noted` |
| P1 | A commit by the judge's identity is a review record only when it adds whole rows, of the kind each writer appends, to the run-end logs and changes nothing else. | `_records_only` |
| P2 | A commit that cannot be read back is reported as "commit state unknown; do not re-run", never as "NOT COMMITTED". | `_commit_checked`; lib/reviewer/judge_cli.py |
| P3 | Whole valid rows appended between the check and the commit are accepted, and the framework identity does not become a producer. | `_commit_differs` |
| P4 | `resolve-escalation` issues a resolution again when the earlier one does not count, even if the note is gone. The refusal and the audit WARN print the command. | `_unresolved`, `_reissue` |
| P5 | Logs are split at a newline byte only. An unfinished last line is no row where rows are validated. The audit judges each resolution by the line it stands on, so a pending copy of a counted row is named. A history failure there is one WARN. | `_numbered`, `_jsonl`, `_foreign_row`, `uncounted_resolution_lines`; `read_jsonl` in lib/review_cost.py |
| P6 | A content filter that would change the committed bytes is refused before anything is written. Without a repository, pending rows refuse nothing. Each commit's paths are asked for by its id. | `_filter_fault`, `operator_verb_and_commit`, `_commit_paths_of` |

## Behaviour to know about

- **One new refusal.** If the committed task file carries the note and the working file holds other edits, `resolve-escalation` now refuses and asks for the task file to be committed first. The resolution could not have counted.
- **`verdict release` needs no re-issue.** It takes effect from the log at once, whether or not its commit succeeds.
- A committed resolution that did not count is no longer named once a later one that counts covers the same escalation.
- On a task file with CRLF line endings, the verb writes newlines, as before. The check now expects exactly that; before, it did not recognise the criterion in such a file.

## Tests

- New: `tests/unit/test_t5879_round5_derived_from_git.py`, 50 tests. The P1 and P3 hook and append cases are evaluated in the checkout and in a fresh clone. Three tests of round 4 changed with the behaviour.
- Every Python test file naming verdict_ledger, judge_cli, review_cost or commit_records (134): 2870 tests in each mode, with and without `PROJECT_ROOT`. 2869 passed and one failed in each: a process-isolation test in `t5008_seat_process_isolation_test.py`. Both modes ran at the same time and that test uses `pkill`, so the two copies probably disturbed each other. Run alone, the file passed in both modes.
- Related bats: 16 files, 179 ok, 0 not ok, 0 skipped.
- `bin/fw test invariants`: 175 ok, 0 not ok, after the new test file was committed. `bin/fw vendor self --check --task T-5879`: in sync.
- On this repository the ledger audit output and the producer sets of all 98 tasks with verdicts are identical before and after. Its log holds no resolution row yet, so the resolution rules are shown by tests only.

No live judge run was made.

## Not done

1. If something replaces the verb's row, inside the verb's own commit, with another row of exactly the verb's form, the operator is told the commit differs, but every clone still counts it. This belongs with the identity limit of T-3581.
2. `load_ledger` and the append-only history check still read a carriage return as a line end. P5 named `_read` only.
3. Items 1 to 4 of round 4's list still stand.

## Commits of this round

- `d5a80c78d`: P1-P6 and their tests
- `e46fe339b`: vendored copy synced
- the commit that adds this section (`T-5879: round 5 — build report, criteria ticked`)

# Round 6 (Q1-Q6)

Round 5 decided from git whether a resolution counts, but the operator verb did not ask that rule about its own commit, so it could report success for a resolution no reader counts. Now it asks. Where this section and the earlier ones differ, this one holds. T-5892, T-5854 and T-5852 code is kept.

## What changed (lib/verdict_ledger.py)

| Item | Property now held | Where |
|---|---|---|
| Q1 | After its commit, `resolve-escalation` applies the counting rule to that commit. A rejection is returned as `commit_error` with the re-issue command, and journalled. | `_commit_checked` (`counts`), `operator_verb_and_commit` |
| Q2 | Only a run-end commit may hold further whole rows. An operator commit holds exactly its own row. Before anything is written, the task file's mode and every other committed copy of the task file are checked. | `_commit_differs`, `_mode_to_commit`, `_still_noted` |
| Q3 | Text that is not UTF-8, or a missing criterion number, is no proof that the note is gone, and refuses. The note is searched by verdict id in the whole committed file. The row must name every note its commit removed. | `_note_fault`, `_still_noted`, `_resolution_edit` |
| Q4 | The verb builds its complete row and hands it to the checks before it writes; the same row is then written. | `release`, `resolve_escalation` (`before_write`) |
| Q5 | Unverifiable history is one WARN, a rewritten history is another, each with advice that fits; neither suggests issuing again. The audit and the re-issue path use a reader that raises instead of returning nothing. | `uncounted_resolution_lines`, `_resolutions_checked`, `_applied_origins` |
| Q6 | Without a repository, nothing in `applied.jsonl` refuses the verb (the unconditional contract, not the narrower one). An unfinished last line is ended first, so the new row is a line of its own. | `operator_verb_and_commit` |
| Also | The verdict ledger, the append-only history check, the acknowledgements and `verdict discard` split lines at a newline byte only. A carriage return directly before the newline is still read as a line end, so a checkout with both bytes is no rewrite. | `_nonblank`, `_show_asis`, `_log_lines` |

`_read_strict` has no callers left. The line-splitting change did not conflict with T-5892 round 3's ledger walk: the walk is the same, only the text it reads keeps its line ends.

## Behaviour to know about

- **More refusals before writing.** `resolve-escalation` now also refuses when the task file's mode changed beside a committed note, when another committed copy still carries the note, when `applied.jsonl`'s history is broken, and when the committed task file lacks that criterion number. Each could not have counted.
- **A working task file that is not UTF-8 is refused by both verbs.** Before, the verb would have written it back with the unreadable bytes replaced.
- `verdict release` leaves and names a task file whose mode changed; it does not refuse.

## Where the spec was not taken literally

- Q3 asked for "raise" when it cannot be told whether the note is gone. The rule returns a reason instead, which refuses that one commit. Raising would have made every other resolution of the task uncountable too. A git failure still raises.
- Q5, origins across merges: T-5892 round 3 already matched rows by content and occurrence. This round adds the test for merged logs and one consistent line numbering.

## Tests

- New: `tests/unit/test_t5879_round6_reported_as_counted.py`, 52 tests in temporary repositories; most cases that judge a commit are evaluated in the checkout and in a fresh clone. Run against the round 5 code, 33 of them fail. The other 19 are controls or properties that already held, the merged logs among them.
- Every operator verb run through `operator_verb_and_commit` or the CLI helper in the three T-5879 test files now also asserts that its reported result agrees with `operator_resolutions`.
- The two round 5 clone cases that did not isolate what they were named after now do, and assert that they do.
- Every Python test file naming verdict_ledger, judge_cli, review_cost or commit_records (140 files): 2992 tests in each mode, without and then with `PROJECT_ROOT`, all passed. The three files that use `pkill` ran by themselves after the others.
- Related bats: 22 files, 218 ok, 0 not ok, 0 skipped. `bin/fw test invariants`: 175 ok, 0 not ok. `bin/fw vendor self --check --task T-5879`: in sync.
- On this repository the ledger audit output (463 rows, 0 failures) and the producer sets of all 98 tasks with verdicts are identical before and after. Its log holds no resolution row yet, so the resolution rules are shown by tests only.

No live judge run was made.

## Not done

1. If something replaces the verb's row, inside the verb's own commit, with another row of exactly the verb's form, the operator is told the commit differs, but every clone still counts the other row. This belongs with the identity limit of T-3581.
2. Row and edit formats are not frozen as versioned schemas: a later change of format could void old resolutions. Recorded as a residual by the round 5 decision.
3. Only `lib/verdict_ledger.py` was changed. Other modules that read these logs (`lib/human_ac_ticks.py`, `lib/issues.py`, `web/shared.py`) were not checked for how they split lines.
4. Items 1 to 4 of round 4's list still stand.

## Commits of this round

- `26b3305c4`: Q1-Q6 and their tests
- `4d9ce3b9c`: vendored copy synced
- the commit that adds this section (`T-5879: round 6 — build report, criteria ticked`)

# Round 7 (R1-R6)

Round 6 applied the per-commit rule after the verb's commit; the readers also require an intact history. Now the verb asks the readers' own function about the very row it wrote, and a resolution issued again resolves only what the operator names. Where this section and the earlier ones differ, this one holds.

## What changed (lib/verdict_ledger.py unless named)

| Item | Property now held | Where |
|---|---|---|
| R1 | After its commit, `resolve-escalation` looks for its row, by commit and content, among the resolutions the readers count. It reports one of four states: it counts; it counts although the commit holds other content (`commit_note`, no re-issue advice, and what counts is named); it does not count, with the way out that fits; or unknown. | `_resolutions_by_commit`, `_written_row_fault`, `_after_the_commit`, `_commit_checked` |
| R2 | Every printed re-issue command names its verdict ids (`--verdict-id`, quoted for the shell). With no note left and no id named, the verb lists the open escalations, one command each, marks those only a resolution row names, and writes nothing. An id that is no open escalation of the criterion is refused, and so is leaving out one whose note would go too. | `_reissue`, `_unresolved`, `_ids_to_resolve`, the CLI |
| R3 | A note in the way is reported with its place and line, and the advice is for that place. The same id under another criterion no longer blocks when the file itself shows that it is another criterion. | `_note_fault`, `_still_noted` |
| R4 | One function splits these logs, for every reader in both modules. The verbs and the checks on them read a task file's text through one function. Only a regular file has a mode git would commit. | `lib/review_cost.py` `split_lines`, `_task_text`, `_mode_to_commit` |
| R5 | Without a repository no history is asked about: a named re-issue works, and the audit gives one "no repository" WARN with advice that fits. | `_unresolved`, `uncounted_resolution_lines` |
| R6 | The comparison in every operator test is by commit, criterion, ids and reason, not by number. | `_agrees`, `_counted` in the tests |

## Behaviour to know about

- **A resolution row now also holds `ac_digest`**, the digest of its criterion. It is what tells another criterion from the same one renumbered. A row without it is still read, and gets the strict rule of round 6.
- **Issuing again needs an id.** Running the same command a second time no longer picks up what is open; it prints the commands to choose from.
- A row another writer added stays in the audit as a WARN, with its own command, until its escalation is resolved. The log is append-only, so the row cannot be taken out.
- Without a repository no resolution can count, so an escalation stays open there and can be issued again when named.

## Where the spec was not taken literally

- R1 asks for re-issue advice whenever a resolution does not count. When the history is not intact, a re-issue would be refused, so the advice is to restore the log or ask the operator, as in the audit.
- One review's case for R4 (task files with other line ends) already held in round 6. It is now read through one function and pinned by tests.

## Tests

- New: `tests/unit/test_t5879_round7_reported_by_the_reader.py`, 44 tests in temporary repositories, the counting cases in the checkout and in a fresh clone. Against the round 6 code, with only the lookup helper the tests compare with added, 29 fail; the other 15 are controls or already held. A few of the 29 fail because the new option does not exist there.
- Changed: three round 5 tests and one round 6 test issue again without naming an id, or expect "nothing to resolve" without a repository. They now follow R2 and R5.
- Every Python test file naming verdict_ledger, judge_cli, review_cost or commit_records (142 files): 3107 tests in each mode, without and then with `PROJECT_ROOT`, all passed. They ran as 12 processes with the tests split between them; the three files that use `pkill` ran by themselves after the others.
- Related bats: 23 files, 229 ok, 0 not ok, 0 skipped. `bin/fw test invariants`: 175 ok, 0 not ok. `bin/fw vendor self --check`: in sync.
- On this repository the ledger audit output (463 rows, 0 failures) and the producer sets of all 98 tasks with verdicts are identical before and after. Its log holds no resolution row yet, so the resolution rules are shown by tests only.

No live judge run was made.

## Not done

1. Item 1 of round 6's list still stands (T-3581): a row of exactly the verb's form, put in the verb's own commit in place of its row, counts. The operator is now told what counts instead.
2. `lib/human_ac_ticks.py` and `lib/review_policy.py` read these logs too and were outside this round's files. Both still split lines their own way.
3. The new test file has no component card: this round was limited to the code and its tests.
4. Item 2 of round 6's list and items 1 to 4 of round 4's list still stand.

## Commits of this round

- `238a67006`: R1-R6 and their tests
- `61562eec5`: vendored copy synced
- the commit that adds this section (`T-5879: round 7 — build report, criteria ticked`)

# Round 8 (T1-T6)

Round 7 let the digest on a resolution row decide whose a note is, without checking the digest itself. Now the digest, the criterion number and the escalations are checked against each other. Where this section and the earlier ones differ, this one holds.

## What changed (lib/verdict_ledger.py)

| Item | Property now held | Where |
|---|---|---|
| T1 | A row's digest must be that of the criterion it names, in the task file of its own commit. None of its escalations may have been raised on another criterion there, as the verdict ledger in that commit says. The verb refuses such a mismatch before writing, and prints the command for the criterion that matches now. A note under another criterion is let pass only for an escalation shown to belong to the resolved one: by its verdict, or because this very commit removed its note there. Vote reuse goes by the digest, not by the number. | `_binding`, `_in_the_way`, `_note_fault`, `_raised_on`, `_same_criterion`, `_recorded_on`, `reusable_votes` |
| T2 | An id that no note and no review shows to be an escalation is refused. The audit, the pending-rows message and the re-issue advice say so and print no command for it. | `_ids_to_resolve`, `_way_out` |
| T3 | A printed command names only escalations still open, for the criterion they belong to now, plus any note there that would go along. For a closed task none is printed. | `_open_ids`, `_way_out` |
| T4 | A verdict id is `V-` and then letters, digits, `-` and `_`. Any other is refused at the verb and makes a row malformed. Other text from the log is printed escaped. | `_is_verdict_id`, `_plain` |
| T5 | A repository check that fails is one "unverifiable" WARN. Committed logs are read as bytes; a version that is not UTF-8 is still unverifiable. | `uncounted_resolution_lines`, `_show_bytes`, `_versions` |

`_show_asis` and `_unresolved` are gone.

## Behaviour to know about

- **A review is the verdict row, not the `escalate` row of the applied log.** The recorder always writes both, and only the first says which text was judged.
- **Rewording the criterion is still a way to answer an escalation.** Its note can be resolved while it stands under that criterion. The vote on the old text is not settled by that; if the old text comes back, it has to be resolved again.
- An escalation on a text no criterion has any more, with its note gone, has nothing to resolve, and the audit says so.
- The criterion must be committed as it stands before its escalation is resolved, because the row is checked against the commit.
- A row written before round 7 has no digest. It is still read, under the strict note rule, and its escalations are checked against their verdicts too.

## Where the spec was not taken literally

- An earlier resolution row binds an escalation only when its verdict has no digest, and only at the verb. The readers do not use it: another writer may have put it there, so it must not let a note pass. Without a verdict digest any remaining note blocks.
- The readers cannot refuse a row only because no review or note is visible in its commit: a note is normally never committed. The refusal is the verb's. Such an id matches no vote, so it changes no reuse.

## Tests

- New: `tests/unit/test_t5879_round8_bound_to_the_criterion.py`, 58 tests in temporary repositories, the counting cases in the checkout and in a fresh clone, printed commands run as printed. Against the round 7 code 49 fail, a few of them only because a helper or message does not exist there; the other 9 are controls or already held.
- Changed: seven tests of rounds 5 to 7 resolved an escalation that no review had raised; they now have its verdict row. Three round 7 tests expected a command for an unshown id, quoting of an id that is now malformed, or the digest alone to let a note pass. They now follow T1, T2 and T4.
- Every Python test file naming verdict_ledger, judge_cli, review_cost or commit_records (141 with tests of their own): 3129 tests in each mode, without and then with `PROJECT_ROOT`, spread over 14 processes, plus 56 tests in the three files that use `pkill`, run by themselves. With `PROJECT_ROOT` all passed. Without it two failed once each, and neither is about this change:
  - `test_one_reader_per_repo_and_concurrent_threads` expects that no other test file used its process; the first spread mixed files. It passes in its own file (3 of 3), and in the second mode, where files were kept together.
  - `test_pkill_inside_the_seat_leaves_the_outside_decoy_alive` failed once and then passed in three full runs of the three files. The launcher writes the line it looks for only when it samples the seat's process name before a short stub seat exits. That is timing in `agents/termlink/termlink.sh`, which this round did not touch.
- Related bats: 19 files naming one of these modules or `reviewer verdict`, 207 ok, 0 not ok, 0 skipped. `bin/fw test invariants`: 175 ok, 0 not ok. `bin/fw vendor self --check`: in sync.
- On this repository the ledger audit output (463 rows, 0 failures) and the producer sets of all 98 tasks with verdicts are identical under the round 7 and round 8 code at the same commit. Its log holds no resolution row yet, so the resolution rules are shown by tests only.

No live judge run was made.

## Not done

1. The identity limit stands (T-3581), as in item 1 of round 7's list.
2. The timing in the seat isolation record, above, is not fixed: outside this round's files.
3. The new test file has no component card.
4. Item 2 of round 7's list, item 2 of round 6's list and items 1 to 4 of round 4's list still stand.

## Commits of this round

- `a9145262d`: T1-T6 and their tests
- `bf930d9ea`: vendored copy synced
- `93281e2d5`: T1 for an escalation whose verdict names no text
- `e160d85af`: vendored copy synced
- the commit that adds this section (`T-5879: round 8 — build report, criteria ticked`)

# Round 9 (V1-V6)

Round 8 bound a resolution to a criterion, but still took some evidence that anyone may write, or that is ambiguous, for proof of which criterion an escalation belongs to. Now one source says it and one rule reads it. Where this section and the earlier ones differ, this one holds.

## What changed (lib/verdict_ledger.py)

| Item | Property now held | Where |
|---|---|---|
| V1 | Where an escalation was raised is read from history only: its verdict row's number, and the text that number had in the task file of the commit that brought the row in. A row that disagrees with its own commit binds nothing. One id on verdicts that disagree is an integrity fault. No resolution row is evidence. | `_escalations`, `_verdict_rows`, `_digests_at` |
| V2 | The criterion is found in the present file by its text. Among criteria with one text its number decides, only while everything up to the last of them stands as it did. "No criterion has the text" and "more than one may be it" are different answers; both refuse, the second naming the candidates. | `_is_now`, `_home` |
| V3 | The verb, the readers and the printed advice ask the same rule. Advice makes the checks the verb makes before it writes, and prints a command only when they pass; otherwise it names the step to do by hand. | `_home`, `_in_the_way`, `_ids_fault`, `_resolution_plan`, `_advice`, `_way_out` |
| V4 | A resolution counts only when a committed verdict row of the recorder's shape raised every escalation it names. Any other row settles nothing in any reader or in the audit. | `_binding`, `_open_ids`, `_resolved_ids`, `reusable_votes` |
| V5 | A note of the escalation anywhere but under its criterion is in the way. Taking a note away is no evidence. | `_note_fault` |

Also: a row whose task is no task id no longer disturbs the audit's other warnings. `_same_criterion`, `_raised`, `_raised_on` and `_recorded_on` are gone. `judge_cli.py` and `review_cost.py` did not need a change.

## Behaviour that is stricter than before

- **After a criterion is reworded, its escalation cannot be resolved with the verb.** No criterion has the text any more (V2), so the note line is removed by hand. The vote on the old text is not reused for the new one. Round 8 allowed this.
- **An id noted under two criteria** is resolved after the copy is removed by hand, and committed if it was. Rounds 7 and 8 resolved each in turn.
- **A note no verdict raised** is removed by hand; the verb refuses it, without a repository too.
- **Criteria with the same text that moved** leave their escalation unresolvable. The way out is to give each its own text and have it judged again.
- Vote reuse goes by the id of the vote alone, which now belongs to one criterion.

## Tests

- New: `tests/unit/test_t5879_round9_one_rule_for_all.py`, 61 tests. Counting is asked in the checkout and in a fresh clone; vote reuse runs end to end with nothing replaced. Against an export of the round 8 code 49 fail: 44 on behaviour or messages, and 5 because the panel run they need did not start in that export, so those 5 show nothing about the old code. The other 12 pass there.
- Changed: the shared fixtures of rounds 3 to 8 now write a verdict row of the recorder's shape behind each note. Tests of rounds 6 to 8 that expected the looser behaviour above now expect the new one; the round 8 test that let a resolution row bind an escalation now shows the commit doing it. Two T-3853 tests got a verdict row, and one was added for a note without a verdict.
- Every Python test file naming one of the four modules (144 with tests): 3355 passed, 0 failed, in each mode, without and then with `PROJECT_ROOT`. An earlier full run found the two T-3853 failures; the code and tests were then corrected and both modes run again in full.
- Related bats: 19 files, 207 ok, 0 not ok. `bin/fw test invariants`: 175 ok, 0 not ok. `bin/fw vendor self --check`: in sync.
- On this repository the ledger audit output (463 rows, 0 failures) and the producer sets of all 98 tasks with verdicts are identical under the round 8 and round 9 code on the same repository state. It holds no escalation and no resolution row, so these rules are shown by tests only.

No live judge run was made.

## Not done

1. The shape of a verdict row is checked, not its signatures: their key is in no clone, and every clone must answer alike. Someone who can commit here can still add a well-formed row (T-3581).
2. If the criterion moved between the reviewed revision and the commit of the verdict, the row and its commit disagree and the escalation cannot be resolved. It has to be judged again.
3. The new test file has no component card.
4. Item 2 of rounds 6, 7 and 8's lists and items 1 to 4 of round 4's list still stand.

## Commits of this round

- `ed88a036e`: V1-V6 and their tests
- `e267473ed`: vendored copy synced
- `667b79d54`: a refused note without a verdict names the step to do by hand
- `87aaaa5e6`: vendored copy synced
- the commit that adds this section (`T-5879: round 9 — build report, criteria ticked`)

# Round 10 (X1-X5, final)

Scope: real defects only. What needs rows put into the ledger or the logs by a process on this host is accepted under T-3581 (operator, 2026-12-25). Where this section and the earlier ones differ, this one holds.

## What changed (lib/verdict_ledger.py)

| Item | Property now held | Where |
|---|---|---|
| X1 | "Resolved already" is part of the check the verb and the printed advice share. Such an id is in no printed command: it is left out beside open ones, and said to be resolved when it is the only one. One exception: a resolved id whose note stands under its criterion again may be named, to remove that note. | `_settled`, `_ids_fault`, `_advice`, `_ids_to_resolve` |
| X2 | A verdict of any outcome is refused at recording when the task file at HEAD does not show the criterion with the text that was judged (refusal class `not-as-committed`). These are two guarantees: recording refuses a mismatch it sees, and the commit refuses one that came up afterwards, which leaves the row on disk, uncommitted. When git cannot say, nothing is committed. An escalation that was committed beside another text names its step by hand: reword the criterion, commit the task file, have it judged again, and remove a note that is left. | `_not_as_judged`, `record`, `_commit_verdicts`, `_escalations` |
| X3 | Advice for a resolution row that is not committed, from the audit and from the verb, is only to commit the log and run the ledger audit again. The audit then says whether anything is left to do. | `_PENDING_ADVICE`, `uncounted_resolution_lines`, `operator_verb_and_commit` |
| X4 | One check of shape decides whether a row is a verdict, before it is used as one or as a conflict. | `_is_verdict`, `_escalations` |

`judge_cli.py` and `review_cost.py` did not need a change.

## Behaviour to know about

- A resolved escalation whose note stands under its criterion again can still be resolved: there is a note to take away, and the advice for it names a command.
- When the text changes between recording and committing, the row stays in the working ledger, uncommitted, and does not count, as after any failed commit. The operator can discard it (`fw reviewer verdict discard`). If a later writer commits it all the same, the step of X2 is what the operator is told.

## Tests

- New: `tests/unit/test_t5879_round10_advice_that_works.py`, 45 tests. With the round 9 module in place of the present one, 35 fail; the other 10 pass there (controls, and cases that already worked). Printed commands are run as printed; counting is asked in the checkout and in a fresh clone.
- Changed: one test of round 5 and one of round 8 expected a command beside a pending row; they now expect the one step of X3.
- Every Python test file naming one of the four modules (146 with tests): 3397 passed, 0 failed, in each mode, first without and then with `PROJECT_ROOT`.
- Related bats: 19 files, 207 ok, 0 not ok. `bin/fw test invariants`: 175 ok, 0 not ok. `bin/fw vendor self --check`: in sync.
- On this repository the ledger audit output (463 rows, 0 failures) and the producer sets of all 98 tasks with verdicts are identical under the round 9 and round 10 code on the same repository state. It holds no escalation and no resolution row, so these rules are shown by tests only.

No live judge run was made.

## Not done

1. Another session's commit that lands between the check before the commit and the commit itself is not seen. The escalation then names its step (X2).
2. The verb refuses to resolve an id a second time without a note; the readers still accept a commit of the verb's form that does. It settles nothing new.
3. The new test file has no component card.
4. Items 1 and 2 of round 9's list still stand; item 2 now has a named step.

## Commits of this round

- `00eed9b4d`: X1-X5 and their tests
- `a7de71d0c`: vendored copy synced
- the commit that adds this section (`T-5879: round 10 — build report, criteria ticked`)

# Round 10b (Z1-Z5)

Short round on advice and recovery after a refusal. Where this section and round 10's differ, this one holds.

## What changed (lib/verdict_ledger.py)

| Item | Property now held | Where |
|---|---|---|
| Z1 | The step "reword, commit, have it judged again" is named only while a criterion has the text the escalation was raised on, and says which one has it now. Afterwards the audit says that the text is gone and there is nothing to resolve. | `_Astray`, `_escalations`, `_home` |
| Z2 | A verdict commit brings in its own rows and no refused one. Every uncommitted row in the ledger is checked; a row goes along only when the committed task file shows its criterion as judged and it is by the worker that commits. Any other is held back with its receipt, and stays in the working ledger, uncommitted and not counting, until the operator discards it. The advice for a refused row is to discard it, no longer to commit it. | `_pending_lines`, `_held_back`, `_put_back`, `_commit_verdicts`, `_uncommitted_why` |
| Z3 | The valid rows of a batch are committed when another is refused. The result then has both the commit and an error that names the refused rows, and each of those is journalled with its own reason only. | `_commit_verdicts`, `_record_for_worker_locked` |
| Z4 | When git does not answer at recording, that is a refusal of its own (class `history-unreadable`), logged, with the advice to record again. It is not taken for another text. | `record` |
| Z5 | For a mix of resolved and open ids the refusal names all resolved ones and every open one, noted or not, with one command for the open ones. An id that is no escalation is said to be that. | `_ids_to_resolve` |

`judge_cli.py` and `review_cost.py` did not need a change.

## X1 and X2 of round 10, stated exactly

- X1: advice never names a resolved id for resolving, unless its note stands under the criterion again; then the command removes that note.
- X2: recording refuses a mismatch it observes. The commit refuses a mismatch that appeared after recording; the row then exists on disk, uncommitted.

## Behaviour to know about

- **Rows of other workers are held back too, not only refused ones.** Before, a verdict commit took along any row another worker had left uncommitted. Such a row never counts, because its commit is not by its worker, and it then fails the audit for good. Now it stays uncommitted and can be discarded. A worker's own earlier row still goes with its next commit.
- While the commit is made, held rows are in `verdicts.jsonl.held` and `recorded.jsonl.held` beside the logs. If the run is killed then, the next verdict commit puts them back.
- A row held back still fails the ledger audit in this checkout until the operator discards it, as any uncommitted verdict does. A clone does not see it.

## Tests

- New: `tests/unit/test_t5879_round10b_refused_rows.py`, 20 tests. In a clone with the round 10 module 17 fail; the other 3 pass there (a control, and rows staying on disk when a commit fails).
- Changed: the round 10 test of the step for X2 now follows it to the end and asserts the audit output, and a test for a text no criterion has was added. All 3 fail on the round 10 module.
- Every Python test file naming one of the four modules (148 with tests): 3483 passed, 0 failed, in each mode, first without and then with `PROJECT_ROOT`.
- Related bats: 21 files, 223 ok, 0 not ok. `bin/fw test invariants`: 175 ok, 0 not ok (one failed before the new test file was committed, because it was untracked). `bin/fw vendor self --check`: in sync.
- On this repository the ledger audit output (463 rows, 0 failures) and the producer sets of all 98 tasks with verdicts are identical under the round 10 and round 10b code on the same repository state. It holds no escalation and no resolution row, so these rules are shown by tests only.

No live judge run was made.

## Not done

1. Only the framework's own verdict commits hold rows back. A commit made another way that takes the whole ledger file still takes a refused row along; Z1's step is then what the operator is told.
2. An id without a row, or a row without a digest, is not refused at commit. The recorder writes both always.
3. After a refused operator `release` with a resolution row pending, the message names the commit and the audit but not to run the release again.
4. The new test file has no component card.
5. Items 1 and 2 of round 10's list still stand.

## Commits of this round

- `40e47062c`: Z1-Z5 and their tests
- `de302b288`: vendored copy synced
- the commit that adds this section (`T-5879: round 10b — build report, criteria ticked`)

# Round 10c (AA1-AA4, last)

The edges of round 10b's holding of rows. Where this section and round 10b's differ, this one holds.

## What changed (lib/verdict_ledger.py)

| Item | Property now held | Where |
|---|---|---|
| AA1 | A failure while rows are held back (no answer from git, a file that cannot be written) is returned as a named refusal and journalled; the caller is told that its verdict is on disk. The rows to hold are taken from the check that was already made, so git is not asked for them again. When HEAD cannot be read either, the refusal says that the commit state is unknown, and that is journalled too. | `_commit_verdicts`, `_held_back` |
| AA2 | The advice for an uncommitted verdict row follows from what a commit of it would do now: "its worker commits it, or an operator discards it" while the committed task file shows the text that was judged; only the discard when it does not, when git does not answer, or when the row has not the recorder's shape. The journal only tells what happened. The refusal to acknowledge an uncommitted row gives the same advice. | `_uncommitted_why`, `acknowledge` |
| AA3 | Held rows are seen by every reader of the ledger module, the audit and `discard` included. Whoever takes the ledger lock next restores them, and so does the start of a verdict commit. A receipt is held before its row and restored after it, so no moment leaves a receipt without its row. Each file is replaced in one step, so a killed run leaves no part of a line. | `_log_bytes`, `_restore_held`, `_swap`, `_ledger_lock` |

`judge_cli.py` and `review_cost.py` did not need a change.

## Behaviour to know about

- Held rows now stand in `.context/locks/` (`verdicts.jsonl.held`, `recorded.jsonl.held`), which is gitignored, no longer beside the logs, where a commit of the whole directory could have taken them along.
- A reader restores nothing. It shows a held row at the end of the log, as uncommitted.
- A lock taken again by the same thread restores nothing either: that is the commit itself writing its journal.

## Tests

- New: `tests/unit/test_t5879_round10c_held_rows.py`, 34 tests. A run is killed for real (its own process) at the commit, before and after each replacement of a file and before each removal, 15 points; after each, the audit, `discard`, the next commit and a fresh clone are asked. All 34 fail with the round 10b module; some of them only because they use names or places that are new in this round.
- Changed: two round 10b tests look for held files in their new place, and the one on a killed run hands over the rows instead of their ids and expects readers to see the held row.
- Every Python test file naming one of the four modules (149 with tests, one process per file): 3536 passed, 0 failed, in each mode, first without and then with `PROJECT_ROOT`.
- Related bats: 16 files, 179 ok, 0 not ok. `bin/fw test invariants`: 175 ok, 0 not ok. `bin/fw vendor self --check`: in sync.
- On this repository the ledger audit output (463 rows, 0 failures) and the producer sets of all 98 tasks with verdicts are identical under the round 10b and round 10c code on the same repository state. These rules themselves are shown by tests only.

No live judge run was made.

## Not done

1. Readers outside the ledger module (Watchtower, the Human-tick audit) read the log file itself and do not see a held row. They look for committed green verdicts, which are never held.
2. When a run is killed but its `git commit` lives on, the next holder of the lock may restore the rows before git has read the file. Such a commit takes them along, as one made another way does (round 10b, item 1).
3. The check of the text and the commit are still two steps (round 10, item 1), and the text is still checked for rows of other workers too, so no answer from git for one of those refuses the commit.
4. The new test file has no component card.
5. Items 1 to 3 of round 10b's list still stand.

## Commits of this round

- `c77b9dd96`: AA1-AA4 and their tests
- `389a0bdc6`: vendored copy synced
- the commit that adds this section (`T-5879: round 10c — build report, criteria ticked`)
