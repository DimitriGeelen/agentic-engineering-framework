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

## Round 2

Spec: R1-R5 in the task file (`## Decisions`, "independent review round 1"). Where this section differs from the text above, this
section holds.

Commits: `b52343b17` (code and tests), `181f00e46` (vendored copy), and the commit that adds this section.

### What holds now

| | Property | Choice made |
|---|---|---|
| R1 | Reviewed paths are followed through renames from the task's commits up to R, and then after R. A path that has R's version again is left out itself, but its successor is still judged. | |
| R2 | A revert counts when it takes back a commit the task owns, or a merge that brought one in: reachable from the merge, not from the parent the revert names (the first parent if it names none). | An id that names no commit here, or more than one, or a named parent that is not one, is unreadable. A definite reason in another commit is reported first. |
| R3 | No merge driver has a part in "git's clean merge". | **Recomputed without the attributes**: none committed, set for the user or set for the system is read, and `merge.default` is plain text. `$GIT_DIR/info/attributes` cannot be turned off, so a path it gives a driver is **stale**. |
| R4 | A merge is judged only at the reviewed paths: a conflict there, or a result other than git's. A merge the task owns adds only the paths where it is not git's own. A merge equal to git's own is judged by (c) alone, also when its message names the task. | A merge of more than two parents that touches a reviewed path is still stale. |
| R5 | A reviewed path that disappears after R, with no rename git can name, is stale, whoever removed it. | **Stale, not followed**: this covers copy then delete, a move onto an existing file, and a move with a large rewrite. |

If somebody else removed one of the task's paths **before** R and git names no successor, a later commit or merge on any changed
path is asked the same questions, because the work may be in any of them.

### Accepted limits (operator's task file, not fixed)

1. A merge that is clean as text can still change how the reviewed code is reached. git judges text, not behaviour.
2. An undo by somebody else that neither uses git's wording ("This reverts commit ...") nor names the task is later work of others.

Also not covered:
- Renames are git's own (50 % similarity). A path that git pairs with the wrong new file is followed to that file.
- HEAD is resolved more than once during one evaluation, so a commit that lands in between may be missed until the next one.
- The declared release-artifact paths are read at HEAD, as before (T-5079).

The last two were LOW points of the round 1 review and are not in R1-R5.

### Measured again

The same 149 pairs of a task and a reviewed revision with a green, 18 on active tasks.

| Rule | stale | on active tasks |
|---|---|---|
| before round 2 (at `0a5a9f492`) | 32 | 4 |
| **round 2** (at `181f00e46`) | **28** | **4** |

- **Active tasks newly affected: none.** The 4 are all T-5301, as before. None of the 149 is unreadable.
- Fresh again (R4): T-3999, T-4000, T-4347, T-4350, T-4467. The merge they share had a conflict, but not in their paths.
- Newly stale (R5): T-4838, completed. A versioned file it was reviewed on is gone.
- By reason: 20 later work of the task itself, 7 a later commit names the task, 1 a path is gone.
- Cost: the walk before R makes the first question about a revision slower (T-3580: 1.4 s before, 6.3 s now, 1.4 s when asked again). Its result is
  kept within the process, so further criteria reviewed at the same revision do not pay for it again.

### Tests

- New: `tests/unit/test_t5904_round2_history_of_the_paths.py`, 82 cases. 70 fail against the code before round 2; the other 12
  are controls that must hold with both.
- Changed in `test_t5904_staleness.py`: deletion by somebody else is no longer among the edits that are not stale (R5).
  Removed there: `test_the_attributes_are_the_committed_ones_of_the_first_parent`, since no attribute is honoured now (R3).
- `test_t5892_round4_completeness.py`: the list of callers names `_reviewed_by` in place of `_stale_since`.
- Regression: the 125 Python files under `tests/` that name `verdict_ledger` or `commit_records` (T-5904, T-5892, T-5879, T-5908
  and T-5910 included; `tests/manual` left out because it starts live reviews), first all without and then all with
  `PROJECT_ROOT`, eight files at a time: 123 green each time, the other two are helper files without tests.
  `FW_DISPATCHED_WORKER` was unset.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.

## Round 3: content check

Operator ruling 2026-12-26 (task file, `## Decisions`). This section replaces what is said above about rules (a) and (c), R1-R5
and the measured numbers, where they differ.

Commits: `b62b6e3f8` (code and tests), `12426f9ee` (vendored copy), `b7dbc6b5d` (what the task added and took out again before
the review is no change), `691ad08ce` (its vendored copy), and the commit that adds this section.

**Needs an operator decision before close: 106 of 149 greens are stale under this rule; it was 28.** See "Measured".

### What holds now

`lib/verdict_ledger.py` `_stale_since`, with `_reviewed_change`, `_new_work`, `_not_at` and `_lost`; git reads in
`lib/commit_records.py` `moves`, `hunks`, `made_by_merge` and `common_ancestor`.

- **Reviewed change:** the diff from before the task's first commit (the best common ancestor of the parents of its commits) to the
  reviewed revision R, at the paths its commits changed, a merge counted against every parent. A commit that names the task, and
  no other task in its subject, counts as the task's. A file moved before R is found by comparing the task's commit with R.
- **Present at HEAD:** no difference between R and HEAD overlaps or directly adjoins a changed line, or the place of a removed one.
  A file that git finds renamed between R and HEAD (`-M`) is compared under its new name. The reason names the first part that is gone.
- **No lines to compare:** binary files, links and submodule pointers must have the same entry at HEAD as at R. So must a file
  the task made: all of it was reviewed. A file mode counts when it was part of the change.
- **Kept:** later work of the task is stale; so is a later commit that names the task on a reviewed file, and an R outside HEAD's
  history. Anything git does not answer is the typed unreadable reason, and `_as_close` passes it on.
- Nothing is stored: the change is made again from git at each check. HEAD is resolved once per check.

**Choice made: a per-hunk check, not `git apply --reverse`.** Without context, `git apply` accepts a line wherever it stands and
cannot see a removed line come back. This check compares by place. The price is that an edit directly next to a reviewed line is
stale (accepted in the ruling); one with a single unchanged line in between is not.

**Removed:** the rename graph (`_renamed`, `_reached`, `_touching`, `renames`), recognition of reverts (`_undoes`, `_REVERTS_RE`,
`named_commit`), recomputation of merges (`_by_hand`, `_task_paths`, `clean_merge`, `merge_drivers`, `_no_attributes`), and
`_reviewed_by` with `_paths_by`.

### Measured

At `691ad08ce`: 149 pairs of a task and a reviewed revision with a green, 18 of them on active tasks.

| Reading | stale | on active tasks |
|---|---|---|
| round 2 | 28 | not measured again |
| **this rule** | **106** | **13** |
| for comparison: without "directly next to" | 94 | 13 |
| for comparison: only lines the task wrote itself | 89 | 9 |

- 27 of the 106 are stale by the kept rules; the other 79 because the reviewed lines are not at HEAD as they were.
- **Active tasks newly affected:** T-2410, T-2801, T-3078, T-4239, T-5517. T-5301 was stale before. T-2410 and T-2801 are stale only
  through lines that others wrote in the same files between the task's first commit and R.
- Most are finished tasks whose files have been developed further since. The rule does what it says: those lines no longer ship as
  they were reviewed. A narrower reading does not change that much, as the last row shows.
- None is unreadable. Three revisions, all of T-5301, have no reviewed change: only the kept rules apply to them.
- **Run time per revision:** median 1.0 s, 90 % within 2.9 s, slowest 18 s, on a busy host with six to eight checks at once.

### For the operator and the reviewers

1. **Decision:** accept that a green goes stale when its lines are developed further, or narrow the rule. Counting only the task's own
   lines gives 89 and spares T-2410 and T-2801, and T-3078, T-4239 and T-5517 still need a new review.
2. A merge of main that the task made before R makes main's files part of the reviewed change ("against every parent").
3. Limits:
   - Renames are git's own (50 % similarity). After R a move with a larger rewrite, or one that leaves another file under the old
     name, is stale. **Before R, work moved with a larger rewrite is not found, and then not checked.**
   - Work that no commit connects to the task has no reviewed change.
   - A merge or edit elsewhere that changes how the reviewed code is reached is beyond a comparison of text.

### Tests

- New: `tests/unit/test_t5904_round3_content.py` (86 pass; 3 skipped, where an empty list is a valid answer). It covers every
  scenario of both review rounds, near and far edits, git settings and attributes, and git calls that fail or say nothing.
- Changed because they asserted that the path was followed, or that an edit which takes the reviewed lines away is not stale:
  - `test_t5904_staleness.py`: the tests of edits by others, of another id, of who made it, reverts, renames, merges by hand,
    conflicts, more than two parents, entries without lines, what a merge kept out, a project below the top, many paths and failed
    reads. Removed: `test_a_merge_away_from_the_reviewed_paths_is_not_asked`.
  - `test_t5904_round2_history_of_the_paths.py`: the R1-R5 tests ask for the content. Copy then delete is now not stale. The task's
    own merge of main now counts main's files. Removed: `test_a_revert_that_names_nothing_here_is_unreadable`,
    `test_a_revert_to_what_is_no_parent_is_unreadable`, `test_a_revert_of_a_commit_no_branch_has_any_more_is_read`,
    `test_the_conflicted_paths_are_read_as_they_are` and its `test_a_failed_read_is_unreadable`.
  - `test_t5892_round3_history.py`, `test_other_work_on_a_reviewed_file_is_not_stale`: the other edit leaves the reviewed line alone.
  - `test_t5892_round4_completeness.py`: the list of callers names `_reviewed_change`.
- Regression on `691ad08ce`: the 125 Python files under `tests/` that name `verdict_ledger` or `commit_records` (T-5904, T-5892, T-5879,
  T-5908 and T-5910 included; `tests/manual` left out because it starts live reviews), first without and then with `PROJECT_ROOT`:
  123 green each time, the other two are helper files without tests. `FW_DISPATCHED_WORKER` was unset, as before.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.

## Round 4: review fixes

Fixes for the two independent reviews of round 3. Where this section differs from the text above, this section holds.

Commits: `f290a9b29` (code and tests), `d60b43011` (vendored copy), `23a023b81` (criteria F1-F9 in the task file), and the commit that adds this section.

### What holds now

| | Property |
|---|---|
| F1 | A path's type (file, link, submodule) is compared before its content; another type is stale. A link or submodule that differs in any way is stale. The executable bit counts only when it was part of the change, as before. |
| F2 | Kept answers are per complete entry, mode and object. |
| F3 | What a task commit undid that others had done before the review is reviewed work too: next to the diff from before the task's first commit, the diff from each parent of each of its commits must stand. A file the task took away is protected unless only the task ever added it, also when nothing came before the task's work. |
| F4 | A reviewed file that is gone is looked for under every name git finds made from it. **Choice: the change must hold in all of them**, not "more than one is stale". |
| F5 | A file the task made is new as a whole. It has a past only when a commit of the task, no merge, moved it. |
| F6 | Every command that names paths runs at the top of the repository with `--no-relative`. |
| F7 | "No difference" is believed only when both trees are the same, or when their full listings differ only in what is left out of the check. "No commit after the review" is believed only when HEAD is the reviewed revision. A disagreement is the typed unreadable reason. |
| F8 | A later merge that names the task and changes a reviewed file against any parent is stale. |
| F9 | Paths, sources included, go to git in groups of at most 400 and about 200 kB. An operating-system error is the typed unreadable reason. |

### Measured

Both versions on the same history (`0bddfae65`), 149 pairs of a task and a reviewed revision with a green, 18 on active tasks:

| | stale | on active tasks | run time per revision: median, 90 % within, slowest |
|---|---|---|---|
| round 3 | 106 | 13 | 1.8 s, 6.6 s, 33 s |
| **round 4** | **108** | **15** | 1.5 s, 11.3 s, 51 s |

- **Active task newly affected: T-3541**, with both of its reviewed revisions, for one place in a vendored file. No pair that was stale is
  fresh now, and none is unreadable.
- The times were taken side by side with other work running on the host (load above 60 on 24 cores), so only the comparison counts.
  The slowest is T-3580, a task with many commits: each is now compared with its parents.

### For the operator and the reviewers

1. **F8 includes the task's own merge.** Work reviewed on a branch and then delivered by a merge that names the task is stale when
   main had changed the same file meanwhile, also when git merged it cleanly. If main had not, the file is as reviewed and the green stands.
2. F4 refuses too much when many files are alike: a file that moves together with near-copies of it must have its lines in each of them.
3. Known limits, besides those stated for round 3:
   - git finds a move only to a file that is new, and at least half alike. Work carried into a file that existed already is not found; if
     another copy of the reviewed file has the change, the green stands.
   - An empty answer about renames before the review, or about what a merge made itself, is not corroborated. Nor is a difference
     that names some paths and leaves out others.

### Tests

- New: `tests/unit/test_t5904_round4_review.py`, 52 cases; 35 fail against the code of round 3, the other 17 are controls.
- Changed:
  - `test_t5904_round2_history_of_the_paths.py`, `test_a_later_merge_that_names_the_task_is_judged_by_its_result`, and
    `test_t5904_round3_content.py`, `test_the_tasks_own_delivery_after_the_review`: a merge that names the task is stale when main had
    changed the reviewed file too (F8).
  - `test_t5904_round3_content.py`, `test_no_answer_is_unreadable`: its history no longer has a merge that F8 makes stale; the question that no
    longer exists (`--diff-filter=A`) is replaced by the one for the top directory.
  - `test_t5904_staleness.py`, `test_more_paths_than_git_is_given_by_name`: 401 files, as groups are smaller now, and no longer near-copies of
    each other (F4).
- Regression on `d60b43011`: the 126 Python files under `tests/` that name `verdict_ledger` or `commit_records` (T-5904, T-5892, T-5879,
  T-5908 and T-5910 included; `tests/manual` left out because it starts live reviews), first without and then with `PROJECT_ROOT`:
  124 green each time, the other two are helper files without tests. `FW_DISPATCHED_WORKER` was unset, as before.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync at `d60b43011`. It reports drift since,
  for `agents/termlink/termlink.sh`, which another session is editing; the two files of this task are the same in both copies.

## Round 5: review fixes

Fixes for the two independent reviews of round 4. Where this section differs from the text above, this section holds.

Commits: `85e00a226` (code and tests), `826bb886e` (vendored copy), and the commit that adds this section and criteria G1-G9 in the task file.

### What holds now

| | Property |
|---|---|
| G1 | A reviewed file, or one the task made, that is absent under its own name at HEAD is stale. No successor is looked for after the review, so a plain rename after it is stale too (accepted). |
| G2 | Every reviewed path is compared with HEAD directly. The set of changed paths serves only to find new work, and is believed only when git's comparison and the full listings of both revisions name the same entries. |
| G3 | Each task commit's version of a file is compared with the reviewed revision, not only the last one's. What others moved out of it into a new file before the review is protected there. |
| G4 | A file of the task that was gone by the review is "unplaced" when git finds no file that still has its work. The green is then stale after any later change outside framework state and release artifacts. |
| G5 | A declared release artifact is left out only when it is declared both at the reviewed revision and at HEAD, as committed. Exclusions match on a path boundary. |
| G6 | `commit_records.env()` already removed the four `GIT_*_PATHSPECS` variables from every git call here, so no code changed. Each is now tested, set to 1 and to 0. |
| G7 | An incomplete or malformed listing, id or object size is the typed unreadable reason. |
| G8 | A merge of the task after the review counts with everything it differs in from any parent, also what it took from one side as it was. |
| G9 | Whole commands have a limit (500 kB, 131 kB for one argument). Commit ids go by standard input, or in groups of 1,000 for the common ancestor. What cannot be bounded is the typed unreadable reason. |

**Speed, without changing an answer:** files more than twice as large or small as every source are not asked about (git finds no likeness there),
and reviewed files that kept their name are checked first. Moves before the review are only followed when nothing is stale yet.

**Removed:** `commit_records.made_by_merge` (the combined diff), and in `verdict_ledger.py` `_require_same`, `_added` and `_none_lost`; the search for a
successor after the review with its "answered two ways" check; the use of the changed set to choose which reviewed paths to compare;
the separate treatment of unnamed commits that a merge of the task brought in (G8 covers them).

### Measured

149 pairs of a task and a reviewed revision with a green, 18 on active tasks:

| | stale | on active tasks | run time per revision: median, 90 % within, slowest |
|---|---|---|---|
| round 4 | 108 | 15 | 0.7 s, 7.3 s, 26 s |
| **round 5** | **108** | **15** | 1.0 s, 1.8 s, 4.7 s (1.7 s, 3.3 s, 9.4 s with the regression running beside it) |

- The same 108 pairs. **No active task is newly affected**, none is fresh again, none is unreadable. Active tasks with a stale green:
  T-2410, T-2801, T-3078, T-3541, T-4239, T-5301, T-5517.
- Two pairs, both on finished tasks (T-2240, T-4836), have unplaced files. Both were stale already.
- Other work was running on the host, and round 4 was measured with five checks at once and round 5 with eight, so the times are a rough comparison.

### For the operator and the reviewers

1. **G8 makes the task's own delivery stale** when it is a merge that names the task and main had moved on. A merge that does not name the task is judged by content.
2. A file renamed after the review needs a new review, or its old name back.
3. Known limits, besides those stated for rounds 3 and 4 that still apply: before the review, git finds moves only to files that are new. Work moved
   into a file that existed already is caught when its own file is gone, but not when that file is still there, nor when a new copy still has the work.
   Listings of commits before the reviewed revision are checked for form, not against a second source.

### Tests

- New: `tests/unit/test_t5904_round5_content.py` and `tests/unit/test_t5904_round5_unplaced.py`, 81 cases; 60 fail against the code of round 4, some only
  because the function they call is new. The rest are controls, or pin what already held (G6).
- Changed:
  - Rename or copy-and-delete after the review is now stale: `test_a_rename_by_somebody_else_is_followed` (now `..._is_stale`),
    `test_a_rename_then_a_merge_that_drops_the_work_is_stale`, `test_any_path_is_compared_as_it_is`, `test_a_project_below_the_top_of_its_repository`,
    `test_copied_then_deleted_ships_under_the_new_name` (now `test_copied_then_deleted_is_stale`), `test_copy_then_delete`.
  - The move now stands before the review, where it is still followed: `test_more_paths_than_git_is_given_by_name`, `test_a_failed_read_is_unreadable`,
    `test_no_setting_changes_the_answer`, `test_no_answer_is_unreadable`, `test_every_file_made_from_a_reviewed_one_must_have_the_change`,
    `test_every_question_about_paths_is_asked_at_the_top`, `test_too_long_a_command_line_is_unreadable`.
  - An owned merge counts as a whole: `test_unnamed_commits_brought_in_by_the_tasks_own_merge_are_its_work`,
    `test_a_merge_that_names_the_task_counts_against_any_parent` (wording of the reason).
  - `test_groups_of_paths_fit_on_a_command_line` (a path that is too long is refused), `test_an_empty_difference_is_not_believed` and
    `test_a_difference_without_the_reviewed_file_is_not_believed` (the question and its wording),
    `test_a_project_below_the_top_with_relative_paths_set` (no rename at its end), and the list of history readers in `test_t5892_round4_completeness.py`.
  - Removed with its code: `test_two_answers_about_what_a_file_became_are_no_answer`.
- Regression on `826bb886e`: the 128 Python files under `tests/` that name `verdict_ledger` or `commit_records` (T-5904, T-5892, T-5879, T-5908 and
  T-5910 included; `tests/manual` left out because it starts live reviews), first without and then with `PROJECT_ROOT`: 126 green each time, the
  other two are helper files without tests. `FW_DISPATCHED_WORKER` was unset, as before.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.

## Round 6: displacement

Fixes for the two independent reviews of round 5. Where this section differs from the text above, this section holds.

Commits: `84a3d6915` (code and tests), `68ac91e79` (vendored copy), `a951d809d` (one more check of git's answer, with its test), `8cab4e88d`
(its vendored copy), `e85cca99a` and `97f414400` (two T-5892 tests), and the commit that adds this section and criteria H1-H8 in the task file.

### What holds now

| | Property |
|---|---|
| H1 | What each task commit left in a file is compared with what the task's next commit there started from, on every line of descent, or with the reviewed revision where there is none. If it is not whole there, or the file is absent, the file is **unplaced**: the green is stale after any later change outside framework state and release artifacts. Finding a copy or a new name places nothing; following moves only adds protection. Only parent links decide what comes after what. |
| H1, further than asked | Each commit is judged from before *all* the task's earlier commits on that file, also through the task's own rename. Otherwise, work of an earlier commit that others removed after a later one would not be noticed. |
| H2 | Any work of the task after the review, outside framework state and release artifacts, is stale, whatever became of it. The one exception: when everything that ships is identical to the reviewed revision, no question is asked. |
| H3 | Files changed before the review by commits that name the task but are not its own are unplaced, a merge's against every parent. |
| H4 | A missing object is accepted only for a submodule entry. Any other is the typed unreadable reason. |
| H5 | `_commit_paths` refuses an answer for another number of commits than were asked about, for all its callers. |
| H6 | `_git_raw` raises `HistoryUnreadable` for a command that is too long or an environment git cannot read. `RUN_ERRORS` did not cover `ValueError` (text that cannot be an argument or does not decode): that was a crash, never a green, and is now the typed refusal too. |
| H7 | The call already gave an explicit limit, `-l0`, which is git's "no limit". No code changed; tests with `diff.renameLimit=1` added. |
| H8 | The docstring is corrected, the pass is not made identical: without following moves the check can only refuse more, never less. |

Also new: a path that git says a commit changed, but lists neither in it nor in any parent, is the typed unreadable reason.

### Measured

149 pairs of a task and a reviewed revision with a green, 18 on active tasks. Both rows were measured side by side, six checks at once, on a
host busy with other work:

| | stale | on active tasks | run time per revision: median, 90 % within, slowest |
|---|---|---|---|
| round 5 | 108 | 15 | 1.4 s, 2.4 s, 9.0 s |
| **round 6** | **120** | **16** | 1.5 s, 2.8 s, 12.9 s |

- The final code, with the extra check, gives the same 120 and 16 (1.7 s, 3.4 s, 11.6 s under higher load). None is unreadable, none is fresh again.
- **Newly affected active task: T-4458.** Later work by others changed what it had made of some of its files before the review, and two commits name it.
  Active tasks with a stale green: T-2410, T-2801, T-3078, T-3541, T-4239, T-4458, T-5301, T-5517.
- The other 11 new ones are on finished tasks: T-3335, T-3999, T-4000, T-4001, T-4350, T-4394, T-5084, T-5085, T-5167, T-5629 (two revisions).
  Of all 12, six are stale by H3 alone, two by H1 alone, four by both.
- 67 pairs have unplaced files (2 in round 5); 55 of them were stale already.

### For the operator and the reviewers

1. **H3 is the broadest rule.** One earlier commit that mentions the task, a field-test record for example, is enough: the green is stale at the next change.
2. A file that others renamed before the review now makes the green stale at the next change, also when git finds the new name.
3. Out of scope, as instructed: finding 2 of the codex review of round 5, a verbatim copy made before the review of a task file that stays unchanged at
   its reviewed place. The reviewed lines still ship where they were reviewed.
4. Known limit: H2 covers the task's own commits. A later commit that only names the task still counts only through the reviewed files.
   The limits of round 5 on the form of git's answers about older commits still apply.

### Tests

- New: `tests/unit/test_t5904_round6_displacement.py` (31 cases) and `tests/unit/test_t5904_round6_answers.py` (24). Of the 54 cases of the first commit,
  41 fail against the code of round 5, some only because a function or its arguments are new. The rest are controls, or pin what already held (H7).
- Changed, because a file displaced before the review is now stale at the next change:
  - Expectation: `test_a_file_renamed_before_the_review_is_reviewed_under_its_new_name`, `test_a_file_that_went_away_before_the_review_is_looked_for_everywhere`,
    `test_the_old_name_was_in_use_again_before_the_review`, `test_a_line_the_task_restored_is_protected`, `test_a_split_before_the_review_is_followed`,
    `test_an_empty_answer_about_moves_before_the_review_places_nothing` (now `test_no_answer_about_moves_before_the_review_places_anything`).
  - Set-up (a copy, and the original gone on with, so that following moves is still what is tested): `test_no_setting_changes_the_answer`,
    `test_no_answer_is_unreadable`, `test_every_file_made_from_a_reviewed_one_must_have_the_change`, `test_every_question_about_paths_is_asked_at_the_top`,
    `test_no_inherited_way_to_read_paths_changes_the_answer`, `test_commands_about_many_paths`, `test_more_paths_than_git_is_given_by_name`,
    `test_a_failed_read_is_unreadable`.
- Changed for H2: `test_new_work_of_the_task_that_went_on_under_another_name`, and in T-5892 `test_other_work_on_a_reviewed_file_is_not_stale` (its last line).
- Changed for the wording, argument or error type: `test_work_that_cannot_be_placed_is_stale_after_any_change`, `test_sizes_that_are_not_whole_are_refused`,
  `test_a_command_that_is_too_long_is_not_run`. The list of history readers in `test_t5892_round4_completeness.py` has one more.
- Regression: the 130 Python files under `tests/` that name `verdict_ledger` or `commit_records` (T-5904, T-5892, T-5879, T-5908 and T-5910 included;
  `tests/manual` left out because it starts live reviews), library code as of `8cab4e88d`. Without `PROJECT_ROOT`: 126 green and two T-5892 files with
  one outdated test each; those tests were then changed (`e85cca99a`, `97f414400`) and both files pass. Then with `PROJECT_ROOT`: all 128 green.
  The other two are helper files without tests. `FW_DISPATCHED_WORKER` was unset, as before.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.

## Round 7: later mentions, the history that is read, the recorded revision

Fixes for the two independent reviews of round 6. Where this section differs from the text above, this section holds.

Commits: `2afa1e4a1` (code, tests, criteria J1-J5 in the task file), `bfd9d3874` (vendored copy), and the commit that adds this section.

### What holds now

| | Property |
|---|---|
| J1 | A commit after the review that names the task and touched a reviewed path is stale, whether or not that path is as reviewed at HEAD. So is one that starts from, or itself makes, a new file made from a reviewed one; merges and ordinary commits alike. Naming the task in work that touches no reviewed path is not stale. The exception of H2 stays: when everything that ships is identical to the reviewed revision, no question is asked. |
| J2 | Whether the history is whole is asked first; a shallow one is the typed unreadable reason. The task's commits before the review are read from the reviewed revision's own history; no branch or index has a part in it. With no commit of the task's own there, any later change outside framework state and release artifacts is stale. |
| J3 | The recorded revision must be the whole or abbreviated id of a commit, in lower case. It is resolved once, the result must start with what was recorded, and the whole id is used from then on. A name, an ambiguous abbreviation or the id of a tag is the typed unreadable reason. A reviewed revision missing from its own listing is too. |
| J4 | Rows below an asked path that is a directory at that commit are left out. Any other row that was not asked for is still the typed unreadable reason. The false refusal was confirmed first, for a file that became a directory and the other way round. |
| J5 | Tests only: one line of several that displaces the work, across criss-cross and octopus merges, also where the task went on on that line; and a merge of others that drops the work. All held already. |

A shallow repository and work that only a detached HEAD reaches were handled correctly before this round too; the tests now pin it.
`commit_records.ids_from`, added earlier in this task, had no caller left and is removed.

### Measured

The same 149 pairs of a task and a reviewed revision with a green, 18 on active tasks; six checks at once, one version after the other, on a host busy with
other work (load above 30 on 24 processors):

| | stale | on active tasks | unreadable | run time per revision: median, 90 % within, slowest |
|---|---|---|---|---|
| round 6 | 120 | 16 | 0 | 1.0 s, 1.7 s, 7.5 s |
| **round 7** | **120** | **16** | 0 | 1.3 s, 2.0 s, 5.2 s |

- **No active task is newly affected.** Every pair has the same answer with the same reason. The active tasks with a stale green are those named in round 6.
- Reading each reviewed revision's own history costs about 0.3 s per revision.
- Every recorded revision here is a whole id, so J3 refuses none. No pair lacks a commit of its task before the review.

### For the operator and the reviewers

1. The two reviewers differ on J1. This is the narrow rule, as instructed; the broader one (any later mention that changes anything is stale) was not built or measured.
2. The task's own commits count as found also when they changed only framework state; then nothing is protected and the green stands. No green here is like that.
3. Items 1 to 3 of round 6 still hold. Of item 4, what is left is point 1 here and the round 5 limits on the form of git's answers about older commits.

### Tests

- New: `tests/unit/test_t5904_round7_history.py` (23 cases) and `tests/unit/test_t5904_round7_answers.py` (39). 39 of the 62 fail against the code of round 6,
  some of them on the wording of the refusal only; the rest are controls or pin what already held.
- Changed: `test_a_mention_in_the_body_is_a_producer_and_not_an_owner` (T-5892; its review had no work of the task before it, which is now stale after any change),
  `test_commands_about_many_commits_and_parents` (no longer asks the removed function), and the list of history readers in `test_t5892_round4_completeness.py`.
- Regression: the 132 Python files under `tests/` that name `verdict_ledger` or `commit_records` (`tests/manual` left out because it starts live reviews), first
  without, then with `PROJECT_ROOT`; `FW_DISPATCHED_WORKER` unset. Two are helper files without tests. All T-5904, T-5892, T-5879, T-5908 and T-5910 files are green in
  both runs. **The regression is not all green:**
  - `test_t5913_field_catalog.py`: 8 of 21 fail in both runs, and still do. T-5951, committed during the first run (`6b2fcc7db`), records a new field,
    `identity_fingerprint`, in `agents/termlink/termlink.sh` that the field catalog neither names nor omits. Not caused here and not fixed here; it needs a fix under T-5951.
  - Five files that start a worker through that same script (T-4844, T-5008, T-5292, T-5293, T-5852) had 7 failures in the first run, while the script was being changed.
    Rerun after that commit, all five pass; the link to the edit is inferred from the timing.
  - With `PROJECT_ROOT`, one T-5008 test failed once because the seat's isolation did not start in time under load; the file passed twice when rerun alone.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.

## Round 8: what the task took away again, and whole ids

Fixes for the findings of one of the two independent reviews of round 7. The other review's three findings are outside the operator's design (a green stands while the exact
reviewed change is at HEAD) and are not implemented. Where this section differs from the text above, this section holds.

Commits: `3e1d90027` (code, tests), `97961b044` (vendored copy), and the commit that adds this section and the criteria K1-K6.

### What holds now

| | Property |
|---|---|
| K1 | Every path that a commit of the task took away last, and that is not at the reviewed revision, is part of the reviewed change, also when the task itself had added it. At HEAD again, brought back by a mention, an unrelated commit or a merge, it makes the green stale. This refuses more than strictly needed, which is accepted. |
| K2 | A review has something to compare with only when the task's own commits changed or took away something that ships. If not, any later change that ships is stale; the reason reads "no reviewed change of T-n can be told". |
| K3 | One shared predicate, `_concerns`, selects the commits before and after the review. It accepts everything that makes a commit the task's own; tested over 14 subject forms, and in the check itself on both sides of the review. |
| K4 | `GIT_DIFF_OPTS` is removed from git's environment. |
| K5 | `HistoryRecordError` derives from `subprocess.SubprocessError`, so the check already caught it and malformed answers already were the typed unreadable reason. It is now also caught by name. Tested with two malformed answers each to `common_ancestor`, `sizes`, `moves` and `hunks`. |
| K6 | The recorded revision must be the whole id of a commit, 40 or 64 digits in lower case, and must resolve to itself. This replaces J3's abbreviated id. All 463 rows of `.context/reviews/verdicts.jsonl` hold a whole id of 40 digits, so it refuses none. |

### Measured

The same 149 pairs of a task and a reviewed revision with a green, 18 on active tasks, both versions at the same HEAD and at the same time, on a busy host:

| | stale | on active tasks | unreadable | run time per revision: median, 90 % within, slowest |
|---|---|---|---|---|
| round 7 | 120 | 16 | 0 | 1.9 s, 3.0 s, 11.9 s |
| **round 8** | **121** | **16** | 0 | 1.8 s, 3.1 s, 11.2 s |

- **No active task is newly affected.** The active tasks with a stale green are the same: T-2410, T-2801, T-3078, T-3541, T-4239, T-4458, T-5301, T-5517.
- Newly stale: T-5726, a completed task, by K1. Its commits had swept in a file of another task and taken it out again before the review; the other task added it later.
  This is the accepted over-refusal.

### For the operator and the reviewers

1. A file swept into a task's commit and taken out again before the review makes the green stale once its owner adds it (T-5726 is the one case here).
2. A mention after the review in work that touches no reviewed path is not stale, as decided. Point 2 of round 7 is closed by K2.

### Tests

- New: `tests/unit/test_t5904_round8_history.py` (47 cases) and `tests/unit/test_t5904_round8_answers.py` (24). 44 of the 71 fail against the code of round 7, 24 of them only
  because the shared predicate has no name there; the rest are controls or pin what already held.
- Changed, because they pinned the opposite of K1, K2 or K6: one test in round 3, two in round 4, one in round 5 (it used a file added and taken out as its example of an
  unreviewed path) and the wording of one in round 7; the two round 7 tests that accepted abbreviated ids are replaced by tests that refuse them.
- Regression: the 141 Python files under `tests/` that name `verdict_ledger` or `commit_records` or belong to T-5904, T-5892, T-5879, T-5908, T-5910 or T-5913
  (`tests/manual` left out because it starts live reviews), first without, then with `PROJECT_ROOT`; `FW_DISPATCHED_WORKER` unset. Two are helper files without tests.
  3984 tests passed in each run, with one failure each that did not repeat:
  - Without: `test_unreadable_ledger_never_reads_as_ready` (T-4053). Slow files were run in slices, and this test needs an earlier one of its file to have run. The whole file
    passes, and was run whole in the second pass.
  - With: one T-5008 test, because the seat's isolation did not start in time under load, as in round 7. The file passed twice when rerun alone.
  - The T-5913 catalog tests that failed in round 7 are green; T-5951 fixed them.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.

## Round 9: removals, and commits that change no file

Fixes for the findings of both independent reviews of round 8. Where this section differs from the text above, this section holds.

Commits: `baa7632f8` (code, tests), `8fbea8695` (vendored copy), and the commit that adds this section and the criteria L1-L3.

### What holds now

| | Property |
|---|---|
| L1 | A file the task took away has to stay away, up to the task's next commit on that file or else up to the reviewed revision, just as its lines have to stay. If others brought it back, the file is "unplaced" and any later change that ships makes the green stale. A file the task itself made again is judged by the commit that made it. |
| L2 | A review has something to compare with only when the change took a file away, or a file differs between before the task's work and the reviewed revision. |
| L3 | A commit of the task after the review that changes no file at all makes the green stale. The exception is as before: when everything that ships is identical to the reviewed revision, no question is asked. |

### One deviation in L3, for the operator and the reviewers

The assignment said "any commit after R owned by the task". A commit that changed **only framework state or release artifacts still does not count** (H2). The literal
reading was built and measured: all 149 greens are stale, because the commit that records a verdict is itself a commit of the task. No green could stand once anything
else ships.

### Measured

The same 149 pairs of a task and a reviewed revision with a green, 18 on active tasks:

| | stale | on active tasks | unreadable |
|---|---|---|---|
| round 8 | 121 | 16 | 0 |
| **round 9** | **121** | **16** | 0 |
| L3 read literally (not built in) | 149 | 18 | 0 |

- **No active task is newly affected**, and no verdict or reason changed. The active tasks with a stale green are the same: T-2410, T-2801, T-3078, T-3541, T-4239,
  T-4458, T-5301, T-5517.
- Run time per revision (median, 90 % within, slowest): 1.4 s, 2.3 s, 6.3 s for round 8. Round 9 took 1.3 s, 2.0 s, 7.3 s right after it, and 1.9 s, 3.5 s, 15.8 s with
  the test suites running beside it.

### Tests

- New: `tests/unit/test_t5904_round9_history.py`, 37 cases. 21 fail against the code of round 8; the others are controls or pin what already held.
- With L1 in place no history was found in which L2 alone decides, so L2 is tested on given values.
- Regression: the 142 Python files selected as in round 8, first without, then with `PROJECT_ROOT`; `FW_DISPATCHED_WORKER` unset. 4022 passed in each run, no failures.
  Two of the files are helpers without tests.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.

## Round 10: files that come back elsewhere, release artifacts, authored files, limits

Fixes for the findings of both independent reviews of round 9. Where this section differs from the text above, this section holds.

Commits: `b1fe364cb` (code, tests), `f487a1a21` (vendored copy), and the commit that adds this section and the criteria M1-M7.

### For the operator: M2 turns around the answer of T-4779 and T-5079

T-4779 (a field report of project 832) said that a release commit which only adds `dist/` files must not make the greens of the shipped tasks stale. T-5079 extended
that to declared artifacts. Under M2 it does, whenever that commit counts as work of the task:

| Release commit that touches only artifacts | Greens of the tasks it names |
|---|---|
| subject lists them: `T-1, T-2: release 1.0` | **stale** (stood before) |
| subject without a task id, body lists them: `release 1.0` … `Ships T-1` | **stale** (stood before) |
| subject is another task's: `T-9: release 1.0` … `Ships T-1` | stand, as before |

In this repository that costs nothing (measured below), because it has no `dist/`. **A project that releases as in the first two rows needs a new review of every shipped
task that is still open, at each release.** To avoid that, it has to give the release commit its own task id. The two tests that pinned the old answer now pin both answers.
Whether the narrow rule stays is the operator's decision.

### What holds now

| | Property |
|---|---|
| M1 | A later commit that names the task and makes a file from one the task took away makes the green stale. Every version the file had just before one of the task's commits counts as the source. A file that was already there beside the removed one is not made from it. |
| M2 | Of the task's later commits only those that change nothing but framework state are exempt. One that touches a release artifact counts, also when nothing but artifacts changed. |
| M3 | Framework state is a list of places (below). Every other file in the two trees is compared like any work. |
| M4 | A subject that lists the task in any place of its opening list (`T-2, T-1: …`) makes the commit the task's own. It already did; it is now tested. |
| M5 | `fw reviewer verdict status` names, for a green that counts, all commits of the task since the reviewed revision, with up to 5 paths of each. It is part of the reason text: the documented JSON keys are unchanged. |
| M6 | One answer of git's is read up to 256 MiB; file content is compared up to 64 MiB at a time. More is the typed unreadable reason. Of a file that is not text only the first 8000 bytes are read. The largest answer in the measurement was 20 MiB. |
| M7 | The boundary of the exemption is tested from both sides. |
| | A listing of changed paths that came with a warning is refused. |

**Kept as framework state (M3)**, everything else is compared:

- `.tasks/`: `active/`, `completed/`, `.id-highwater`, `.id-ledger.jsonl`, `.writing`
- `.context/`, directories: `reviews`, `audits`, `costs`, `approvals`, `working`, `handovers`, `episodic`, `sessions`, `scans`, `arcs`, `inbox`, `pickup`, `issues`, `bus`,
  `sidecar`, `message-archive`, `qa`, `dispatch`, `dispatch-blobs`, `dispatch-results`, `cron` (generated), `monitors`, `telemetry`, `locks`, `circuits`, `releases`, `bvp`
- `.context/`, files: `bypass-log.yaml`, `concerns.yaml`, `inbox.yaml`, `dispatches.jsonl`, `dispatch-outcomes.jsonl`, `triage-dispositions.jsonl`,
  `bvp-auto-promote-log.yaml`, `bvp-driver-proposals.jsonl`, `bvp-weight-history.yaml`
- `.context/project/`, files: `assumptions.yaml`, `concerns.yaml`, `decisions.yaml`, `learnings.yaml`, `patterns.yaml`, `practices.yaml`, `metrics-history.yaml`,
  `enforcement-baseline.sha256`

Compared now, for example: task templates, `.context/project/workflows/`, `governance.yaml`, `cron-registry.yaml`, the process maps in `.context/designer/`, and any place
the list does not know.

### Measured

The same 149 pairs of a task and a reviewed revision with a green, 18 on active tasks, all at `0ca63f7d2`:

| | stale | on active tasks | unreadable |
|---|---|---|---|
| round 9 | 121 | 16 | 0 |
| M2 without M3 | 121 | 16 | 0 |
| M3 without M2 | 121 | 16 | 0 |
| **round 10** | **121** | **16** | 0 |

- **No pair changed, no task is newly affected**, and no reason text changed. The active tasks with a stale green are still T-2410, T-2801, T-3078, T-3541, T-4239, T-4458,
  T-5301, T-5517.
- M3 finds more work that did not stand before the review in T-3580 and T-4706; their greens were stale already.
- Measured again with the final code, HEAD moving on to `dea555a75`: the same counts, twice for each version.
- Run time per revision (median, 90 % within, slowest), two runs each on a busy host: round 9 took 1.6 / 2.5 / 8.3 s and 1.5 / 3.0 / 10.7 s, round 10 took 1.5 / 2.5 /
  17.9 s and 1.1 / 2.1 / 11.0 s.

### Tests

- New: `tests/unit/test_t5904_round10_history.py`, `_answers.py` and `_status.py`, 141 cases. 67 of the 94 that exist under the code of round 9 fail there (the others are
  one case for each entry of the list of state, which has 2 entries there); the rest are controls or pin what already held.
- Changed: the tests of T-4779 and T-5079 as said above; six files of earlier rounds used a made-up state path that is not on the list; one helper and one parameter follow
  the new way of reading.
- Regression: 145 Python files (those of round 9 and the new ones), first without, then with `PROJECT_ROOT`; `FW_DISPATCHED_WORKER` unset. 4165 passed in each run, no
  failures. Two of the files are helpers without tests.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync. `bin/fw vendor self` also refreshed the copies of ten files that other tasks had
  changed; those are not part of these commits.

## Round 10b: release files stay exempt

Operator ruling of 2026-12-26 (task file, Decisions): the exemption of T-4779 and T-5079 stays. M2 of round 10 is narrowed back; M1 and M3-M7 are unchanged. Where this
section differs from the text above, this section holds: the table "For the operator" and row M2 of round 10 no longer apply.

Commits: `720e07af4` (code, tests), `6491e8617` (vendored copy), and the commit that adds this section and the new text of criterion M2.

### What holds now

| Commit of the task, or one that names it, after the reviewed revision | Green |
|---|---|
| touches only framework state, `dist/` or declared artifact paths, in any mix | stands |
| touches one of these and anything else | stale if the commit is the task's own; if it only names the task, judged on the other paths as before |
| changes no file, and something that ships has changed | stale, as in L3 |

- When nothing but framework state and release artifacts differs between the reviewed revision and HEAD, nothing is asked, as before round 10.
- A path counts as declared only when it is declared both at the reviewed revision and at HEAD, as before.
- `fw reviewer verdict status` lists release-only commits among those not counted. No code change was needed; it is now tested.
- **Accepted limit** (part of the ruling): a hand edit to a release artifact in a later commit of the task is not noticed.

### Measured

149 pairs of a task and a reviewed revision with a green, 18 on active tasks, both versions side by side at `6491e8617`:

| | stale | on active tasks | unreadable |
|---|---|---|---|
| round 10 | 121 | 16 | 0 |
| **round 10b** | **121** | **16** | 0 |

No pair and no reason text changed. This repository has no `dist/`, so that is expected; the effect of the ruling shows only in the tests.

### Tests

- The tests of T-4779 and T-5079 assert the exemption again for a release commit whose subject opens with the task's id. The case with another task's subject stays as a
  test of its own.
- New: one release commit of two tasks that touches `dist/` and a declared artifact leaves both greens standing, and the same with a reviewed source file makes both stale.
  It is tested with both tasks in the subject and with both in the body, and with and without an unrelated change after it. The boundary cases of M7 follow the ruling.
- Regression: 146 Python files (every test file that names `verdict_ledger` or `commit_records`, and those of round 10), first without, then with `PROJECT_ROOT`;
  `FW_DISPATCHED_WORKER` unset. 4172 passed in each run, no failures. In three of the files nothing is collected: two helpers and `tests/manual/t3582_live_review.py`.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check`: in sync.

## Round 11

Fixes for the findings of both independent reviews of round 10. Where this section differs from the text above, this section holds. The exemption of release artifacts
(operator ruling 2026-12-26) is unchanged.

Commits: `8cb1056ac` (code, tests), `5ec620061` (vendored copy), and the commit that adds this section and criteria N1-N5.

### What holds now

| | Property |
|---|---|
| N1 | Every path that a later commit naming the task touches is compared with the reviewed files, and with the files the task took away, in each parent and in the commit itself. The file is made from one of them, and the green stale, when git finds it alike and it was absent at the reviewed revision or from a parent of the commit, **or** when what stood under its name then was not like that same file. What else used the name before no longer matters. |
| | The second half goes further than asked. It also catches a removed or reviewed file written over an unrelated one that never went away. |
| | The comparison is of two trees made for it, in a temporary object directory. Nothing is written to the repository. If it cannot be made, the answer is the typed unreadable reason. |
| N2 | Every git read forces `core.precomposeUnicode=false` beside `core.commitGraph=false`. Tested as a setting on Linux; nothing was run on macOS. |
| N3 | The docstring states the precedence, and a test pins it: when all that ships is at HEAD as at the reviewed revision, the green stands, also after an empty commit of the task or a change and its revert. |
| N4 | `fw reviewer verdict status` lists the later commits that only name the task too, apart from the task's own. Too little memory to read them is said, not a crash. |
| N5 | `.context/arcs/`, `.context/qa/`, `.context/concerns.yaml` and, in `.context/project/`, `assumptions`, `concerns`, `decisions`, `learnings`, `patterns` and `practices` are compared. The generated `metrics-history.yaml` and `enforcement-baseline.sha256` stay state. |

**Refused although nothing may be wrong (accepted):** a file that was like the reviewed one beside it, was deleted, and is put back by a commit that names the task.
**Cost of N5:** a commit of the task after its review that records a learning, decision or concern makes the green stale. So does an edit by others next to such an entry of
the reviewed change. Record these before the review.

### Measured

149 pairs of a task and a reviewed revision with a green, 18 on active tasks, both versions side by side at `bbc028ec8`:

| | stale | on active tasks | unreadable | run time per revision: median / 90 % within / slowest |
|---|---|---|---|---|
| round 10b | 121 | 16 | 0 | 1.7 / 2.8 / 18.9 s |
| **round 11** | **128** | **16** | 0 | 1.7 / 2.8 / 18.9 s |

- **7 greens are newly stale, all on closed tasks and all by N5:** T-2741 (3, `decisions.yaml`), T-5344 (3, `learnings.yaml`), T-5316 (1, `concerns.yaml`).
  Eight greens that were stale already give another reason (T-5316: 7, T-3335: 1). No green became valid again.
- An earlier run with N5 alone gave the same changes, so N1 changes no answer in this repository.
- The active tasks with a stale green are the same: T-2410, T-2801, T-3078, T-3541, T-4239, T-4458, T-5301, T-5517.

### Tests

New: `test_t5904_round11_history.py` (49) and `test_t5904_round11_answers.py` (4). 47 of the 53 fail with the code of round 10b; the other 6 are controls or pin what
already held. Changed: `test_t5892_round4_records.py` (two forced settings instead of one) and `test_t5904_round10_answers.py` (the listing says whose a commit is).

Executed on the committed code, `FW_DISPATCHED_WORKER` unset:

| Command | Result |
|---|---|
| each file below: `env -u PROJECT_ROOT python3 -m pytest -q --tb=short -p no:cacheprovider -p slice_t5904 <file>` | 148 files, **4216 passed, 1 failed** (below) |
| then the same with `PROJECT_ROOT=/opt/999-Agentic-Engineering-Framework` | 148 files, **4217 passed**, no failures |
| `bin/fw test invariants` | **175 of 175**, exit 0 |
| `bin/fw vendor self --check` | in sync |

- Files: `grep -rlE 'verdict_ledger|commit_records' tests --include=*.py`, and every `tests/unit` file of T-5904, T-4779, T-5079, T-5892, T-5879, T-5908, T-5910 and T-5913.
  `slice_t5904` is a local helper that splits long files into parts; 14 parts ran at a time. In three files nothing is collected: two helpers and
  `tests/manual/t3582_live_review.py`.
- **The failure is an intermittent one that was there before.** `t5008_seat_process_isolation_test.py::…::test_pkill_inside_the_seat_leaves_the_outside_decoy_alive` expects
  `run.sh` to see the seat's process while it runs; on a busy host the stub can be gone by then ("process gone", `_fw_seat_pidns_record` in `agents/termlink/termlink.sh`).
  In two clones under the same load it failed 1 time in 40 at `3c7774590` (before this round) and 1 in 40 at `5ec620061`. Running the
  whole file there, it failed in 0 of 21 runs before and 1 of 12 after. In this checkout it failed more often, 4 of 9 further runs; the old code was not run here, so why
  is not known. It is outside the files of this task and was not changed.

## Round 11b

The operator's ruling of 2026-12-26 on the project registers: compare their content, exempt commits on registers alone. Where this section differs from round 11, this one
holds.

Commits: `071a138db` (code, tests), `a3ff82dc1` (vendored copy), and the commit that adds this section and the new text of N5.

### What holds now

- **Registers:** `.context/concerns.yaml` and, in `.context/project/`, `assumptions.yaml`, `concerns.yaml`, `decisions.yaml`, `learnings.yaml`, `patterns.yaml` and
  `practices.yaml`. They are still compared. Arcs and QA files are compared and not exempted.
- **Exempt:** a later commit whose paths all lie in the registers, framework state or release artifacts. If it touches anything else, it counts, and the reason names that
  other file.
- **Also for commits that only name the task.** Otherwise a commit by another task would have been judged more strictly than one of the task's own. The ruling does not
  name this case.
- An entry the task delivered that is edited or dropped makes the green stale through content, whoever does it.
- `fw reviewer verdict status` lists a commit on registers alone among those not counted.

### Needs a decision: the exemption does not reach a task that delivered an entry itself

A task that delivered a register entry gets a stale green at the **next append to that file, by anyone**, though its entry is untouched. The content check also asks for the
lines next to the reviewed change. Verbs append, so what the change added runs to the end of the file, and its neighbour is that end.

- In this repository that is the case for **6 of the 7** greens that round 11 made stale (T-2741: 3, T-5344: 3). Between the reviewed revision and HEAD no line of the
  register was removed or changed, only added after it. The seventh (T-5316 at `d28383619`) was a real edit.
- Not changed here, because the instruction was to keep the comparison. It is pinned by
  `test_an_entry_added_at_the_end_after_the_task_delivered_one_is_refused`.
- Possible fix: in a register, do not count the end of the file as a neighbour. Edits and removals would still be seen.

### Measured

149 pairs of a task and a reviewed revision with a green, 18 on active tasks, both versions side by side at `442da7221`:

| | stale | on active tasks | unreadable |
|---|---|---|---|
| round 10b (from round 11) | 121 | 16 | 0 |
| round 11 | 128 | 16 | 0 |
| **round 11b** | **128** | **16** | 0 |

- **No answer changed.** Eight greens of T-5316 give another reason: 7 now name the later commit on `docs/reports/T-5300-risk-matrix.md`, 1 the edited register entry.
- So no green here was stale only because of a commit on registers alone. The exemption acts on future ones.
- The active tasks with a stale green are the same eight as in round 11.

### Tests

New: `test_t5904_round11b_registers.py` (35) and one test in `test_t5904_round11_answers.py`; 21 of these 36 fail with the code of round 11, the others are controls or pin
what already held. Changed: in `test_t5904_round11_history.py` the test that a later commit counts now covers arcs and QA files only (7 cases fewer).

Executed on the committed code, `FW_DISPATCHED_WORKER` unset:

| Command | Result |
|---|---|
| each file below: `env -u PROJECT_ROOT python3 -m pytest -q --tb=short -p no:cacheprovider -p slice_t5904 <file>` | 146 files, **4246 passed, 2 skipped**, no failures |
| then the same with `PROJECT_ROOT=/opt/999-Agentic-Engineering-Framework` | 146 files, **4246 passed, 2 skipped**, no failures |
| `bin/fw test invariants` | **175 of 175**, exit 0 |
| `bin/fw vendor self`, then `bin/fw vendor self --check` | in sync |

- Files: `grep -rlE 'verdict_ledger|commit_records' tests --include=*.py`, and every `tests/unit` file of T-5904, T-4779, T-5079, T-5892, T-5879, T-5908, T-5910 and T-5913:
  149, of which 3 collect nothing (two helpers and `tests/manual/t3582_live_review.py`). `slice_t5904` is a local helper that splits files into parts of at most
  25 tests; 13 parts ran at a time.
- The 2 skips are in `test_t5904_round3_content.py:420`, which this round did not touch; it skips the cases that `test_t5904_round5_unplaced.py` covers.
- The intermittent failure of `t5008_seat_process_isolation_test.py` that round 11 reports did not occur in either pass.

## Round 11c

In the project registers, an append after a reviewed entry no longer makes the green stale. This settles the open point of round 11b; where the two differ, this section
holds.

Commits: `a24025735` (code, tests), `59dc09159` (vendored copy), and the commit that adds this section and criterion N6.

### What holds now

- **Stands:** in a register file (the seven paths of round 11b), what is only added directly after the last line of a reviewed change, whoever adds it.
- **Stale, as before:** a reviewed line changed or removed, with or without an append beside it; a line put between reviewed ones; an entry put directly before them.
- **Outside the registers** nothing changed: the same append is stale.

### Two cases the instruction did not name

- **Appends before the review.** The same comparison decides whether the task's work was still whole at the reviewed revision, so it follows the same rule. Otherwise an
  append made between the task's commit and the review would still make the green stale after any later change.
- **A register the task created.** The whole file is then one reviewed change, and an append after its last line stands. Any other file the task made must still be the same as a
  whole.

### Limits

- The check knows lines, not entries. A field added below the last line of a delivered entry is an append to it and is not noticed.
- If the task removed the last entry, the next append is still stale: there is no reviewed line it comes after.
- If the file does not end in a newline, an append changes its last line and is stale. All seven registers here end in one.

### Measured

149 pairs of a task and a reviewed revision with a green, 18 on active tasks, both versions side by side at `97c0c32ed`:

| | stale | on active tasks | unreadable |
|---|---|---|---|
| round 10b (from round 11) | 121 | 16 | 0 |
| round 11b | 128 | 16 | 0 |
| **round 11c** | **122** | **16** | 0 |

- **Six greens stand again:** T-2741 at `0ba6c6361`, `5ba3ec285` and `ff60f92eb` (appends to `decisions.yaml`), and T-5344 at `78391d0bc`, `c593ee020` and `f32ba86aa`
  (appends to `learnings.yaml`). None became stale, and no other reason changed.
- The one left above round 10 is T-5316 at `d28383619`: reviewed lines 5914-5915 of `.context/project/concerns.yaml` were edited.
- The active tasks with a stale green are the same eight as before.

### Tests

New: `test_t5904_round11c_appends.py` (68). With the code of round 11b 33 of them fail: 29 on the answer, 4 only on the wording of the reason; the others are controls. Removed: the
test of round 11b that pinned the old answer (3 cases).

Executed on the committed code, `FW_DISPATCHED_WORKER` unset, one pass after the other:

| Command | Result |
|---|---|
| each file below: `env -u PROJECT_ROOT python3 -m pytest -q --tb=short -p no:cacheprovider -p slice_t5904 <file>` | 147 files, **4311 passed, 2 skipped**, no failures |
| then the same with `PROJECT_ROOT=/opt/999-Agentic-Engineering-Framework` | 147 files, **4311 passed, 2 skipped**, no failures |
| `bin/fw test invariants` | **175 of 175**, exit 0 |
| `bin/fw vendor self`, then `bin/fw vendor self --check` | in sync |

- Files: `grep -rlE 'verdict_ledger|commit_records' tests --include=*.py`, and every `tests/unit` file of T-5904, T-4779, T-5079, T-5892, T-5879, T-5908, T-5910 and T-5913:
  150, of which 3 collect nothing (the same as in round 11b). `slice_t5904` is a local helper that splits files into parts; 14 parts ran at a time.
- Another task committed a change to `fw init` (T-5968: `817c84751`, `2804011d0`) while these ran; it does not touch the files of this round.

## Round 12

Fixes for the confirmation reviews of rounds 11 to 11c. Where this section differs from the text above, this section holds. Codex finding 1 (a removed file brought back only
in part, below git's similarity threshold) waits for the operator and is **not** changed.

Commits: `1404997c4` (code, tests), `c07e2966e` (vendored copy), and the commit that adds this section and criteria P1-P4.

### What holds now

| | Property |
|---|---|
| P1 | `commit_records.answer` returns what git said only when the reader came to its end, or to the limit. When the reader fails, the call fails, also when git exited 0. `_stale_fault` then gives the typed unreadable reason, and `moves` raises instead of finding no renames. |
| P2 | When no thread can be started, that is a `HistoryRecordError`, so the same typed reason and no crash. Both ends of the pipe are closed on every way out. |
| P3 | `made_from` keeps git's similarity score. A file that a commit naming the task touches is made from a reviewed or removed one also when it was somewhat like it already and is **more** alike now, or is that file itself now and was not before. |
| P4 | In a project register, an append is exempt only after the last line of all that was reviewed in that file. A line added after an earlier reviewed place makes the green stale. |

- **P4, one step further than asked:** the last line is taken over every comparison the reviewed change is told from (from before the task's first commit, and from before each
  one). Otherwise a place that only one of them shows would not count as the last.
- **P3, refused although nothing may be wrong:** any edit, by a commit that names the task, that brings a similar file at least one per cent closer to the reviewed one.
- **P3, limit:** git gives whole per cents and names only the most alike source. A rise of less than one per cent is not seen unless the file becomes the source itself.

### Measured

149 pairs of a task and a reviewed revision with a green, 18 on active tasks, both versions side by side at `200023493`:

| | stale | on active tasks | unreadable | run time per revision: median / 90 % within / slowest |
|---|---|---|---|---|
| round 11c | 122 | 16 | 0 | 2.2 / 4.3 / 25.3 s |
| **round 12** | **122** | **16** | 0 | 2.2 / 4.6 / 29.3 s |

No answer and no reason changed. The active tasks with a stale green are the same eight as before.

### Tests

New: `test_t5904_round12_answers.py` (28) and `test_t5904_round12_history.py` (62). With the code of round 11c 25 and 34 of them fail; the others are controls. One of the 34,
`test_the_sibling_is_somewhat_alike`, fails there only because `made_from` returned no score. Changed: two assertions on `made_from` in `test_t5904_round11_history.py`, for the
score it returns now.

Executed on the committed code, `FW_DISPATCHED_WORKER` unset, one after the other:

| Command | Result |
|---|---|
| `bin/fw test invariants` | **174 of 175, exit 1** (below) |
| each file below: `env -u PROJECT_ROOT python3 -m pytest -q --tb=short -p no:cacheprovider -p slice_t5904 <file>` | 149 files, **4401 passed, 2 skipped**, no failures |
| then the same with `PROJECT_ROOT=/opt/999-Agentic-Engineering-Framework` | 149 files, **4401 passed, 2 skipped**, no failures |
| `bin/fw vendor self`, then `bin/fw vendor self --check` | in sync |

- **The invariant that fails is not of this task.** `tests/lint/bats-git-discovery-fence.bats` refuses `tests/unit/t5968_init_seeds_audit_jobs.bats` (T-5968, `817c84751`): it
  runs `fw init` without a fence against git finding a repository above its temporary directory. The lint names the fix: `load ../test_helper` or `load ../git_fence` near the
  top. Not changed here, because it is outside the files of this round.
- Files: chosen as in round 11c, 152, of which 3 collect nothing (the same as there). `slice_t5904` is a local helper that splits files into parts; 14 parts ran at a time.

### Helpers the reviewers did not have

Lines as of `1404997c4`, for the next bundle.

- `lib/commit_records.py`: `HistoryRecordError` 70, `TooMuch` 74, `_FORCED` 159, `env` 162, `bounded` 184, `answer` 192, `whole` 243, `_git` 250, `top` 315, `parse_ids` 550, `ids` 563,
  `ids_with_parents` 568, `parse_commit` 626, `parse_batch` 660, `sizes` 682, `require_comparable` 702, `start` 710, `read` 721, `parse_paths` 736, `paths` 759, `moves` 787,
  `_likenesses` 796, **`made_from` 812**, `hunks` 849
- `lib/verdict_ledger.py`: `why_failed` 272, `_git_raw` 2738, `_owns` 5272 (is `task_commits.owns`), `declared_release_artifacts` 5566, `_left_out` 5603, `_batches` 5608, `_entries` 5626,
  `_tree_rows` 5645, `_listing` 5659, `_lost` 5688, `_if_register` 5716, `_first_lost` 5724, `_made` 5744
- `lib/task_commits.py`: `owns` 60, `names` 75, `ids_in` 80

## Round 13

Fixes for the final confirmation of round 12. Where this section differs from the text above, this section holds. Partial copies below git's copy threshold stay an accepted limit
(operator, see Decisions in the task file).

Commits: `090c1b9e5` (code, tests), `4b2f7d0be` (vendored copy), and the commit that adds this section and criteria Q1-Q4.

### What holds now

| | Property |
|---|---|
| Q1 | A file touched by a later commit that names the task is compared with what was in its place at R, in **each parent** of that commit and, for a removed source, also just before the removal. The green is stale when git finds the file a copy and in **any** of these it was absent, had another source or was less alike. A sibling that is not brought closer than in any of them stands. |
| Q2 | The reader thread is made and started in one cleanup scope with the pipe. When it cannot be made, both ends are closed and the answer is the typed unreadable reason. |
| Q3 | git runs in a session, and so a process group, of its own (`_run`). On a timeout, or any other failure of the wait, the group is killed. The reader is waited for at most 30 s after git has ended (`_REST`); if something still holds the answer open, the group is killed and `HistoryRecordError` is raised, also when git exited 0. Every read sets `GIT_NO_LAZY_FETCH=1`. |
| Q4 | `_PROJECT_REGISTERS` is pinned by name. It is exactly the set below. |

**The set (Q4), seven files:** `.context/concerns.yaml`, and in `.context/project/`: `assumptions.yaml`, `concerns.yaml`, `decisions.yaml`, `learnings.yaml`, `patterns.yaml`,
`practices.yaml`. That is learnings, decisions, concerns and the other register files N5 brought in, as the ruling says; no source, policy, arc or QA file is among them.

Limits and costs:

- **Q1, refused although nothing may be wrong:** a merge that names the task and keeps a similar sibling which one of its parents had replaced; a commit that names the task and puts
  such a sibling back as it was at R.
- **Q1, limit:** a copy that a commit **not** naming the task makes is compared with R and the state before the removal only, when a later commit that names the task touches it. If it
  is less alike than the sibling was there, and that later commit does not bring it closer, the green stands.
- **Q3, limit:** a process that left git's group and holds the pipe is not killed. The call is refused after the bound, but its reader thread and one descriptor stay until that process ends.
- **Q3, not tested against git:** git here is 2.43.0, which does not know `GIT_NO_LAZY_FETCH`; only the setting is tested. Such a git still fetches, and the timeout is what bounds it.

### Measured

149 pairs of a task and a reviewed revision with a green, 18 on active tasks, both versions side by side:

| | stale | on active tasks | unreadable | run time per revision: median / 90 % within / slowest |
|---|---|---|---|---|
| round 12 | 122 | 16 | 0 | 1.7 / 3.9 / 20.2 s |
| **round 13** | **122** | **16** | 0 | 1.7 / 4.0 / 20.4 s |

No answer and no reason changed. The active tasks with a stale green are the same eight as before.

### Tests

New: `test_t5904_round13_history.py` (36) and `test_t5904_round13_answers.py` (13). With the code of round 12, 13 and 12 of them fail; the others are controls or cases round 12 already
caught. Six of the 12 use a fake git and fail there at once, because `_REST` does not exist; three of these, run without needing it, were still waiting when stopped after 40 s.

Changed: 14 older test files replace `subprocess.run` to fake git's answers. `answer` now calls `commit_records._run`, so they replace that too (22 added lines). No assertion changed.

Executed on the committed code, `FW_DISPATCHED_WORKER` unset, the two passes one after the other:

| Command | Result |
|---|---|
| `bin/fw test invariants` | **175 of 175**, exit 0 |
| each file below: `env -u PROJECT_ROOT python3 -m pytest -q --tb=short -p no:cacheprovider -p slice_t5904 <file>` | 151 files, **4449 passed, 2 skipped, 1 failed** (below) |
| then the same with `PROJECT_ROOT=/opt/999-Agentic-Engineering-Framework` | 151 files, **4449 passed, 2 skipped, 1 failed** (below) |
| `bin/fw vendor self`, then `bin/fw vendor self --check` | in sync |

- **The one failure, the same in both passes,** is `test_pkill_inside_the_seat_leaves_the_outside_decoy_alive` in `t5008_seat_process_isolation_test.py`. It is a race in the seat launcher, not in the
  files changed here: `_fw_seat_pidns_record` (`agents/termlink/termlink.sh`) looks at the launched process after the launch, and the short stub had already ended ("process gone"), so it recorded the
  isolation as not available. The seat was isolated: the check before it, that its process id is 1, passed. It failed only with 14 parts at a time; run on its own, the file passed four times out of
  four and the same part three out of three. The code of round 12 was not run under that load again, so that it fails there too is not shown. Not fixed: outside the files of this round.
- Files: chosen as in round 11c, 154, of which 3 collect nothing (the same as there). `slice_t5904` is a local helper that splits files into parts; 14 parts ran at a time.

### Helpers the reviewers did not have

Lines as of `090c1b9e5`, for the next bundle.

- `lib/verdict_ledger.py`: `_REGULAR` 2766, `_git_state_token` 4067, `_git_out` 4294, `_PROJECT_REGISTERS` 5546, `_ARTIFACT_PROTECTED` 5561
- `lib/commit_records.py`: `_ID_RE` 48, `_STATUS_RE` 53, `MOST_OUTPUT` 67, `MOST_CONTENT` 68, `Commit.subject_bytes` 119 (uses `_subject` 652), `require_matchable` 139 (uses `unmatchable` 133),
  `is_ancestor` 310, `_require_nearest` 456, `commits` 768
- `lib/task_commits.py`: `OWN_SUBJECT_RE` 51, `_ANY_TASK_RE` 53, `mentions` 67
- New or moved in this round: `_REST` 195, `_end_group` 198, `_run` 206, `answer` 223, `_likenesses` 833, `made_from` 849 in `lib/commit_records.py`; `_named_since` 6180 in `lib/verdict_ledger.py`

## Round 14

Fixes for the confirmation of round 13 (both seats: safe with fixes). Where this section differs from the text above, this section holds.

Commits: `34d284c21` (code, tests), `d9e6a0101` (vendored copy), and the commit that adds this section and criteria R1-R6.

### What holds now

| | Property |
|---|---|
| R1 | A file that a later commit naming the task touches is compared with the reviewed files as they were at R **and as each parent of that commit has them**. So a copy is told also when others grew or cut the reviewed file to beyond a factor of two since R. What was in its place is still taken at R and in every parent. |
| R2 | A merge that names the task and keeps a similar sibling only one parent had replaced is stale, in either parent order. The code did this already; it is pinned now. |
| R3 | `_git_out`, `common_ancestor` and the HEAD check run through `_run` (via `_captured`): when the answer is not there in time, git's process group is ended and the answer is the typed unreadable reason. `_show_bytes`, `_yes` and `no_repository` had the same gap and go the same way. |
| R4 | `UndecodableOutput` derives from `HistoryUnreadable` and `HistoryRecordError`; `_stale_fault` catches both. A `.framework.yaml` that is not UTF-8, at R or at HEAD, is a typed refusal. |
| R5 | A process group is only ended while git, its leader, has ended or is running but is **not reaped yet**, so the id cannot be another group's. `_Process.wait` looks with `waitid(WNOWAIT)`, waits for the reader, ends the group if needed, and only then reaps. |
| R6 | When a commit naming the task changed a file's content and git finds it as much alike as before, in whole per cent, the green is stale. |

Limits and costs:

- **R6, refused although nothing may be wrong:** a small unrelated edit of a file that was already similar to a reviewed or removed one, by a commit that names the task. Rounds 12 and 13 let
  this stand. A change that makes the file less alike by a whole per cent still stands.
- **R3:** a short answer that something else holds open is waited for the whole time limit (60 or 120 s), also when git itself ended at once. What left git's group is not killed.
- **R3, not covered:** `git cat-file --batch` readers and the calls that write or commit still use `subprocess` directly.
- **R5:** where Python has no `os.waitid` (macOS before Python 3.13), or something else reaped git, the late kill is skipped: the answer is refused all the same, and the process left behind stays.
  An interrupt during `communicate` can reap git first; then nothing is killed either.

### Measured

149 pairs of a task and a reviewed revision with a green, 18 on active tasks, both versions side by side:

| | stale | on active tasks | unreadable | run time per revision: median / 90 % within / slowest |
|---|---|---|---|---|
| round 13 | 122 | 16 | 0 | 2.8 / 6.7 / 24.8 s |
| **round 14** | **122** | **16** | 0 | 2.7 / 6.8 / 25.3 s |

No answer and no reason changed. Both versions ran at once, 14 processes on a busy host, so the times compare with each other and not with those of round 13's section.

### Tests

New: `test_t5904_round14_history.py` (30) and `test_t5904_round14_answers.py` (20).

- With the code of round 13, 16 of the 28 history tests there were at the time fail: the 12 of R1 and the 4 of R6. The others are controls and R2. Two more cases of R6 were moved in afterwards.
- The answers tests were not all run to an end on that code: most parts were still waiting when stopped after 110 s, so no count of failures is given for them.

Changed: four cases of older tests expected what R6 now refuses: "a line more" in `test_t5904_round13_history.py` (2) and "a line of its own changed" in `test_t5904_round12_history.py` (2),
each for a removed and a reviewed file. They are now in the round 14 file with the opposite answer.

`FW_DISPATCHED_WORKER` unset, the two passes one after the other:

| Command | Result |
|---|---|
| `bin/fw test invariants` | **175 of 175**, exit 0 |
| each file below: `env -u PROJECT_ROOT python3 -m pytest -q --tb=short -p no:cacheprovider -p slice_t5904 <file>` | 153 files, **4496 passed, 2 skipped**, no failures (below) |
| then the same with `PROJECT_ROOT=/opt/999-Agentic-Engineering-Framework` | 153 files, **4496 passed, 2 skipped**, no failures |
| `bin/fw vendor self`, then `bin/fw vendor self --check` | in sync |

- The first pass began before the commit, with `lib/` as committed. Its only 2 failures were the "a line of its own changed" cases above; after moving them, that file and both round 14 files
  were run again in full, and the count is with those runs. The second pass and the invariants ran on the committed code.
- The race in `t5008_seat_process_isolation_test.py` reported in round 13 did not show in either pass.
- Files: chosen as in round 11c, 156, of which 3 collect nothing. `slice_t5904` is a local helper that splits files into parts; 12 parts ran at a time.

### For the next bundle

Lines as of `34d284c21`.

- `lib/commit_records.py`: `_end_group` 199, `_End` 208, `_Process` 232, `_run` 264, `_captured` 287, `answer` 293, `_yes` 364, `common_ancestor` 381, `no_repository` 492, `require_complete_history` 607
- `lib/verdict_ledger.py`: `_git_out` 4294, `_show_bytes` 4323, `UndecodableOutput` 5125, `_named_since` 6179
