# T-5904 build report: when a reviewer's green goes stale

Property: a green stands only while the reviewed work still ships. That is decided by who made a later change, by
whether the reviewed revision is still in the history, and by git's own merge. No line is counted any more.

**Needs an operator decision before close: on this repository the rule makes 129 of 149 greens stale; it was 20.**
See "Measured" below.

Commits: `9edae813a` (code and tests), `e6acba131` (vendored copy), and the commit that adds this report.

## What holds now

`lib/verdict_ledger.py` `_stale_fault`, with `_stale_since`, `_renamed`, `_touching` and `_clean_merge`; git reads in
`lib/commit_records.py` `renames` and `clean_merge`. A green reviewed at R is stale when:

| Rule | Condition |
|---|---|
| (a) | a commit after R, on either side of any merge, touches a reviewed path, and its author or committer is a producer of the task, its message names the task, or it says `This reverts commit <id>` of one of the task's commits (short ids too) |
| (b) | R is not an ancestor of HEAD |
| (c) | a merge after R that touches a reviewed path has another entry for it than `git merge-tree --write-tree` gives, or the merge conflicts anywhere, or it has more than two parents |

- **Reviewed paths** are those the task's own commits changed up to R. A merge the task owns counts against every
  parent. Renames after R are followed with git's detection, without a file limit.
- **A read that fails** gives a typed `Unreadable` reason (T-5892 U5). The close then stops and does not withdraw the tick.
- **`_as_close`** returns that typed reason before outcome or staleness (T-5892 round 6b), so the judge and the
  render check see "could not read".
- Submodules are compared as before. Attributes for (c) are the ones committed in the merge's first parent.

Removed: `_FileVersions`, `_task_lines`, `_dropped_by_merge` (with `lost`), `_merge_bases`.

## Kept from the earlier rule, beyond the wording of (a)-(c)

1. A commit the task owns that changes any **other** path after R is stale too: that work was never reviewed. Tests of
   T-4779, T-5079 and T-5116 require it.
2. A path that has R's version again at HEAD is left out, as are release artifacts and framework state (T-4779, T-5079).

## Measured

149 pairs of a task and a reviewed revision with a green. The first two rows were taken at `d6f7855c2`; the others while
later commits were landing.

| Rule | stale | of the 18 on active tasks |
|---|---|---|
| before round 3 | 20 | 4 |
| round 3b | 20, the same pairs | 4 |
| **this rule** | **129** | **13** |
| for comparison: this rule without the shared worker name | 112 | 12 |

- No pair that was stale before is fresh now. None is unreadable.
- **Active tasks newly affected:** T-2410, T-3078, T-3541, T-4239, T-5517. T-5301 was stale already. T-2801, T-3341 and
  T-4458 are not stale.
- **Why so many:** the 109 new ones are all rule (a), "by a producer". In this repository nearly every commit
  carries the operator's git identity or the name `fw worker (termlink-dispatch)`, which all dispatched workers share.
  The rule cannot tell one maker from another here. 84 of the 109 matches rest on that shared name alone.
- Round 3 gave 131, which led to the ruling that later edits by others are not stale. In a project where people and
  workers have their own identities, the rule does keep the two apart.

## For the operator and the reviewers

1. **Decision:** accept that a green here goes stale at almost any later edit of its files, or tell makers apart
   better. Ignoring the shared worker name alone brings 129 to 112. The larger part is the operator's own identity on
   agent commits.
2. **A producer's merge** counts under (a) for what it brings into its branch, also when it is git's own clean merge. That is
   the literal wording. A clean merge by anyone else is not stale.
3. **A conflict anywhere** in a merge that touches a reviewed path makes the green stale, also when the conflict was in
   another file. That is the literal wording too.
4. Rule (c) needs git 2.38; with an older git such a merge is unreadable and the close stops.
5. `merge-tree` leaves unreferenced objects in the repository. No ref, index or file changes.
6. Known limits are in the private folder: `.context/private/security/T-5904/residuals.md`.

## Tests

- New: `tests/unit/test_t5904_staleness.py` (109): all cases of criterion 5, each git call made to fail, odd file names
  and a project below the top of its repository. Of the first 96, 79 fail against the round-3b code; the last 13 were not run there.
- Removed with the old rule, from `test_t5892_round3b.py` (its whole merge section):
  `test_a_clean_merge_of_two_edits_is_not_stale`, `test_a_resolution_that_drops_the_tasks_line_is_stale`,
  `test_a_parent_that_has_the_change_among_other_edits_counts`, `test_merging_a_branch_that_was_behind_is_not_stale`,
  `test_a_merge_that_loses_what_both_parents_have_is_stale`, `test_the_same_change_on_both_sides_is_kept_once`,
  `test_a_drop_that_was_put_back_is_not_stale`, `test_every_parent_of_a_merge_is_asked`,
  `test_changes_that_add_no_line_are_seen`, `test_changes_that_are_not_content_are_seen`,
  `test_any_path_is_compared_as_it_is`, `test_a_merge_that_cannot_be_judged_refuses`.
- Changed:
  - `test_t5892_round3_history.py`, `test_other_work_on_a_reviewed_file_is_not_stale`: the other edit now has another author.
  - `test_t5892_round4_completeness.py`: the list of callers names `_stale_since`.
  - `test_t5892_round6b_answers.py`, `test_every_reader_of_the_decision_sees_it`: asserts the type of the reason.
  - `test_t5892_round2_history.py`, `test_t5892_commit_record_framing.py` and `test_t5892_round3_history.py`: the helper
    passes a real context, which knows the producers.
- Regression, the 136 test files that name `verdict_ledger` or `commit_records` (all of T-5892 and T-5879 included,
  `tests/manual` left out because it starts live reviews), first without and then with `PROJECT_ROOT`: 134 green each time,
  the other two are helper files without tests. `FW_DISPATCHED_WORKER` was unset, since this worker's environment sets it.
  The last 13 new tests were added after that and pass in both modes; no other code changed.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.

## Follow-up: rule (a) without identity

Operator ruling 2026-12-25 (task file, `## Decisions`). This section replaces what is said above about producers in rule (a),
the "Measured" table's conclusion, and points 1 and 2 of "For the operator and the reviewers".

Commits: `8d926b7d4` (code and tests), `37c465b17` (vendored copy), and the commit that adds this section.

**Rule (a) now:** a commit after R that touches a reviewed path (renames followed) makes the green stale when its message
names the task, ownership included, or it says `This reverts commit <id>` of one of the task's commits. Who made it is
not asked, so producers or author names that cannot be read no longer matter to staleness. Rules (b) and (c), the typed
unreadable reason, `_as_close` and the two kept older behaviours are unchanged.

**Accepted cost:** the same person editing a reviewed file under another task id, without naming this one, is not caught.
`test_the_producer_under_another_id_is_not_stale` pins it.

### Measured again

All four on the same history (`3ba8e9624`), 149 pairs of a task and a reviewed revision with a green, 18 on active tasks.

| Rule | stale | on active tasks |
|---|---|---|
| before round 3 | 20 | 4 |
| round 3b | 20, the same pairs | 4 |
| first T-5904 build | 129 | 13 |
| **this rule** | **32** | **4** |

- **Active tasks newly affected: none.** The 4 are all T-5301, which was stale before.
- No pair that was stale before is fresh now, and none is unreadable.
- The 12 new pairs are on completed tasks:
  - 7 because a later commit names the task: T-4836, T-5172 (3), T-5303 (2), T-5374.
  - 5 under rule (c), all from one merge that resolved a conflict (`8e9465cfb`): T-3999, T-4000, T-4347, T-4350, T-4467.

### Tests

- Removed from `test_t5904_staleness.py` with the identity clause: `test_a_producer_under_another_id_or_none_is_stale`,
  `test_either_identity_and_either_part_of_it_counts`, `test_a_name_without_ascii_letters_is_compared_too`,
  `test_unreadable_producers_and_names_are_unreadable`.
- Added there: `test_the_producer_under_another_id_is_not_stale`, `test_who_made_it_is_not_asked`,
  `test_a_later_commit_that_could_hide_the_id_is_unreadable`.
- Changed there:
  - `test_a_commit_that_names_the_task_is_stale_whoever_makes_it` (fixup, `fix(T-…)`, no colon, body, id list) runs for
    the producer and for somebody else.
  - The later commit now names the task, where it was a producer's, in `test_a_change_that_was_put_back_is_not_stale`,
    `test_a_rename_by_somebody_else_is_followed`, `test_what_an_owned_merge_kept_out_is_reviewed_work_too`,
    `test_any_path_is_compared_as_it_is`, `test_a_project_below_the_top_of_its_repository` and
    `test_more_paths_than_git_is_given_by_name`.
  - `test_a_failed_read_is_unreadable` no longer prepares the producers first.
- The plain `git revert` of an owned commit was already covered: `test_a_plain_revert_is_stale_whoever_makes_it`.
- `test_t5892_round3_history.py`, `test_other_work_on_a_reviewed_file_is_not_stale`: the other edit has the same author again.
- Regression: the 122 Python files under `tests/` that name `verdict_ledger` or `commit_records` (T-5904, T-5892, T-5879 and
  T-5908 included; `tests/manual` left out because it starts live reviews), first without and then with `PROJECT_ROOT`:
  120 green each time, the other two are helper files without tests. `FW_DISPATCHED_WORKER` was unset, as before.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.
