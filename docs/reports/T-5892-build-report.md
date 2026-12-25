# T-5892 build report: history records read with unambiguous framing

Property: no content of a commit message, author name or path can change how any history record is
read; a record that cannot be read refuses. The review that prompted this is private (T-5578).

## What was built

`lib/commit_records.py` is the one reader. It never delimits by a byte that content can hold:

- **Ids first:** `git rev-list`; every word must be an object id.
- **Fields:** one `git cat-file --batch`; each commit is framed by its id and byte length, its
  headers are parsed, and the message is everything after the first blank line.
- **Paths:** one `git diff-tree --stdin --always --raw -z --no-renames`, read by position.
- **Refusal:** the id list is the reference. A missing, extra, reordered, truncated or unparseable
  record raises `HistoryRecordError`. It is a `SubprocessError`, so callers that already fail closed
  when git cannot answer do so here too.
- `GIT_NO_REPLACE_OBJECTS=1` on every read.

## Readers changed

| Reader | Feeds | On an unreadable record |
|---|---|---|
| `lib/verdict_ledger.py:3743` `producers_checked` (indexed and fallback) | producer set | returns an error; callers refuse |
| `lib/verdict_ledger.py:4727` `_all_commit_index` | producer set, components | raises `HistoryUnreadable` |
| `lib/verdict_ledger.py:4124` `load_ledger` | ledger provenance | ledger fault: nothing counts |
| `lib/verdict_ledger.py:4704` `_task_file_index`, `:4757` `_task_history_fms` (via `:4691` `_path_versions`) | required review strength | raises `HistoryUnreadable` |
| `lib/verdict_ledger.py:4874` `_git_components` (indexed and fallback) | component attribution | raises `HistoryUnreadable` |
| `lib/verdict_ledger.py:5092` `_stale_fault` | whether a green is stale | `stale-review` |
| `lib/verdict_ledger.py:5415` `_producer_commits_between` | vote reuse | returns an error: no reuse |
| `lib/verdict_ledger.py:3488` `_history_fault_walk` | append-only checks | ids only; now `rev-list` |
| `lib/task_commits.py:50` `owned_commits` | task files, render gate, components at close | raises; CLI exits 3 |
| `lib/human_ac_ticks.py:573` `scan_commits`, `:490` `_diff_trees` | human-tick provenance | audit rc 3 (could not run) |
| `lib/outside_commits.py:287` `_read_commits` (also `lib/be_tag_gate.py`) | outside-commit check | `CheckError` |
| `lib/access_grants.py:330` `audit` | grant provenance | WARN "provenance not checked" |

`GIT_NO_REPLACE_OBJECTS=1` was also added to the ledger's shared git helpers (`_git_out`, `_git_raw`,
`_read_blobs`, the long-lived `cat-file` reader) and to the human-tick blob reads, so ids and
contents are read from the same objects.

## Readers found and left alone

| Reader | Why |
|---|---|
| `web/shared.py:2076` | cache invalidation only; every piece of the stream is searched, so odd framing cannot hide a task |
| `agents/git/lib/worker-commits.sh:47`, `web/blueprints/cockpit.py:408` | display only |
| `lib/evidence_gate.py:279` | weekly size totals; no message in the stream |
| `agents/git/lib/foreign-delete-guard.py:85`, `agents/git/lib/stale-index-guard.py:148` | commit-time guards, line-framed; subjects cannot hold a newline and git quotes paths |
| `lib/issues_lag.py:91`, `lib/watchtower_decision_revert.py:53`, `lib/operator_pending.py:62` | one line per commit, free text last |
| `lib/verdict_ledger.py` `_commit_holding`, `lib/reviewer/reverify.py:160`, `lib/index_reconcile.py:74`, `lib/access_grants.py` `provenance` | list ids only |

## Same answers on this repository

- All 19,293 commits: names, addresses, dates, subject and message equal git's own field output, 0
  mismatches.
- 98 tasks with verdicts and 149 reviewed revisions, old readers against new: producer sets,
  ledger rows and their commits, components, commit paths and staleness identical. The task-file
  index differed only by two commits made between the runs.
- The human-tick audit gives the same output.

## Timing

Seconds, three alternating runs on a loaded host (load about 22 on 24 cores).

| Read | Before | After |
|---|---|---|
| Full index build | 3.69–4.45 | 4.25–5.40 |
| Producer set of T-3580, index already built | 0.00 | 0.00 |
| Producer set of T-3580, fallback | 0.23–0.26 | 0.82–0.92 |
| Task-file index | 4.01–4.09 | 3.49–3.89 |
| `load_ledger` | 2.74–3.05 | 2.61–2.66 |
| `owned_files` of T-3580 | 0.25–0.31 | 0.64–0.89 |

The number of git processes stays constant in the number of tasks and commits. The fallback and
`owned_files` are slower because every message is now read here instead of being pre-filtered by git.

## Tests

- New `tests/unit/test_t5892_commit_record_framing.py`: 393 pass. Every reader, both paths, damaged
  streams, unreadable records, replacement refs. Against the previous readers 66 of them fail.
- Regression: the 162 test files that name the ledger, judge, tick, attribution, outside-commit or
  grant modules. Without `PROJECT_ROOT`: 154 passed, 3 are helper files with no tests, 5 failed and
  passed after the updates below. With `PROJECT_ROOT`, all of them plus the new file: 160 passed,
  the same 3 helpers.
- `bin/fw test invariants`: 175 of 175 after the commit. `bin/fw vendor self --check --task T-5892`:
  in sync.

Existing tests changed, assertions kept unless noted:

- `t3580_round8_test.py`, `test_t3579_verdict_ledger.py`: the simulated git failure now hits the new
  read.
- `t4075_*.bats`, `t4768_*.bats`: the fixtures also copy `commit_records.py`.
- `test_t4133_readiness_perf.py`: counts the new walks, and requires exactly two.
- `test_t5196_cat_file_batch.py`: **assertion reversed.** It required replacement refs to be
  honoured; criterion 3 requires the opposite.

## For the reviewers

1. **Renames count as both paths** in `owned_commits` and `_stale_fault`, as they already did in the
   producer set. These two can now see more paths than before, never fewer.
2. Notes on scope and callers are in the private folder (T-5578):
   `.context/private/security/T-5892/residuals.md`.

# Round 2: M1-M6

Property: "could not be determined" is never read as "nothing", and what the readers are given is the
whole history. Commits: `867900ea8` (code and tests), `0aea661fc` (vendored copy), and the commit that
adds this section.

| Item | What holds now |
|---|---|
| M1 | Every git failure in the `task_commits` command (error, timeout, no git, unreadable record) exits 3, reason on stderr, nothing on stdout. Only "no git repository at all" is an empty answer; a repository git cannot open is an error. |
| M2 | `commit_records.require_complete_history` refuses a shallow repository and, on a walk of all refs, a commit whose parent was not listed. Used by the producer set, vote reuse, ledger and register history, task versions, components, staleness and the human-tick audit. Grafts are not honoured and the commit-graph file is not read. |
| M3 | `files -z` prints the exact bytes of each path, ended by NUL. Line mode exits 3 on a path with a newline or bytes that are not UTF-8. |
| M4 | `task_commits.owns` (the subject as git defines it) and `task_commits.mentions` are the only two definitions, with ASCII task ids. |
| M5 | Staleness compares trees with `diff-tree --ignore-submodules=none`. A merge lists what it changed against its first parent, for staleness, components, task versions and `owned_files`. A merge is always producer work. |
| M6 | A date that cannot be read is `None` and counts as in range; a strange zone keeps the instant. A date range is decided per commit, so an old commit no longer hides what lies behind it. Grant and outside-commit reads use the reader's environment. Git output that is not UTF-8 refuses instead of crashing. |

**M4, a choice to check:** the producer set and vote reuse keep the wider relation (the id anywhere in
the message). The subject rule there would drop authors, against the first criterion.

## Callers of `task_commits` on exit 3

| Caller | What it does when git cannot say |
|---|---|
| `lib/render_surface.sh` `task_touches_render_surface` | counts the task as touching the render surface, and says so: the close asks for a `[REVIEW]` criterion or the logged bypass |
| `lib/render_surface.sh` `render_surface_files_in` | prints "(git could not say which files this task changed)" |
| `agents/task-create/update-task.sh`, components at close | warns and leaves `components:` as it was; the review strength reads components from git itself and refuses |
| `agents/task-create/update-task.sh`, verification-servicing row | the row carries `files_unknown` with the reason |
| `lib/reviewer/judge_cli.py` `_changed_web_files` | the judge dispatches nothing and names the reason |

## Other behaviour changes

- A shallow checkout can no longer record or apply verdicts; the message names `git fetch --unshallow`.
  With no ledger row and no ledger at HEAD there is still no fault (T-4314).
- Grants: git failing while provenance is read now means "not counted"; it could read as "never signed"
  before. "The signers list was never committed" needs a complete history.

## Same answers on this repository

Round-1 code against round-2 code: 98 tasks with verdicts and 149 reviewed revisions give identical
producer sets, ledger rows, components and staleness, and the human-tick audit is identical. The
differences are the merges, as intended: 100 more task-file versions, and one owned merge now has paths.

One run each, side by side on a loaded host, seconds before / after: index 5.0 / 5.2, producer-set
fallback 0.9 / 1.2, task-file index 4.9 / 5.4, `load_ledger` 3.6 / 3.8, `owned_files` 0.7 / 1.1,
human-tick audit 19.8 / 17.7. Differences this small are within the noise of one run.

## Tests

- New: `test_t5892_round2_history.py` (40) and `test_t5892_round2_callers.py` (17). Against the round-1
  code 28 and 14 of them fail.
- Regression, each file run with and without `PROJECT_ROOT`: 175 unit files (157 that name the changed
  modules, 16 more that close a task with components, the 2 new ones) and the 5 `tests/web` files of the
  round-1 list. All green after the three updates below. Two more names in the list are helper files
  without tests; `tests/manual/t3582_live_review.py` starts live reviews and was not run.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check --task T-5892`: in sync.
- A wider sweep of other unit files was stopped part-way (it matched 472 files). In what ran, two files
  failed only because this worker's environment sets `FW_DISPATCHED_WORKER`, and
  `t3062_prepush_runtime.bats` was over its budget: 169 s against 150 s on a loaded host. **That budget
  is not met today, and round 2 is not the cause:** the ledger audit (75.5 s) and the human-tick audit
  (14.4 s) take the same time with the round-1 code, two paired runs each. The ledger audit's output is
  identical.
- Changed: `tests/web/test_t4133_readiness_perf.py` (its process counter skips git's leading `-c`
  option; the count is still exactly two), `t3198_render_surface_attribution.bats` (the function both render checks share has a new
  name) and `test_t5196_cat_file_batch.py` (**assertion changed:** undecodable output is now a refusal,
  not a `UnicodeDecodeError`).

Left open, in the private folder: `.context/private/security/T-5892/residuals.md`.

# Round 3: N1-N10

Property: the readers see the whole history of the repository they were asked about, on every side of
every merge, and refuse when they cannot. Commits: `f156daca7` (code and tests), `534362a9a` (vendored
copy), `ce5e17806` (two older tests re-aimed), and the commit that adds this section.

| Item | What holds now |
|---|---|
| N1 | `owned_commits` checks for complete history before it filters, for all refs, HEAD and ranges; so do the outside-commit reader, the ledger and the tick audit. The `task_commits` command exits 3 on a shallow clone. |
| N2 | `commit_records.whole_history` is the walk of all refs. It refuses when a ref's object is missing, a tip (tags peeled, worktree HEADs included) is not in the walk, or git printed a warning. The tips are read before the walk, so a commit made meanwhile is not a gap. |
| N3 | `commit_records.env()` drops the inherited variables that choose a repository, object store, index, namespace, shallow file or pathspec mode, and turns the commit-graph off for every reader that uses it. The caller's own configuration entries stay. |
| N4 | One walk, `_versions`, for the verdict ledger and every file `history_fault` checks. It reads both sides of each merge. After one parent, that parent's rows are the exact beginning; a merge must hold every parent's rows, unchanged and in order. |
| N5 | A path the task had changed by the reviewed revision, and that differs at HEAD, makes the verdict stale, whoever changed it. An owned merge counts for the components against each parent. |
| N6 | "No repository" needs git's own message and no whole or damaged repository, bare included, at or above the directory. |
| N7 | Producer set and vote reuse use `task_commits.names`: mentions or owns. A branch name counts as a mention. |
| N8 | Servicing row: `files_unknown`. Close: `components:` stays and `components_unknown:` beside it gives the reason; a later close that can read removes it. Tick-ledger digests raise when unreadable. Messages, identities and judged text decode strictly or refuse. |
| N9 | A descendant of an in-range commit is in range. `--since` takes ISO 8601 only and starts at the first moment of the day; anything else refuses (audit exit 3). |
| N10 | The source-text test is gone; a test closes a task with the real script while the history cannot be read. |

**Quarantined objects (N3):** no reader here runs in a receiving hook, and client-side pre-push needs no
object variables. A caller that does need them adds them itself: `{**env(), "GIT_OBJECT_DIRECTORY": …}`.

**Asked to confirm: `_git_components` on a failed HEAD lookup.** It did not always raise: a damaged
branch ref read as "no commit yet". Fixed in `_head_checked`, which the ledger walks now use too.

**Also fixed:** the verdict ledger of a project below the top of its repository was looked up at the
wrong path.

## For the operator and the reviewers

1. **N5 as written makes many more greens stale.** Any later edit of a file the reviewed task had changed
   counts, by any task. This repository has 149 pairs of a task and a reviewed revision with a green:
   20 were stale before, 131 are now.

   | | stale before and now | newly stale | not stale |
   |---|---|---|---|
   | active tasks (18) | 4 | 11 | 3 |
   | closed tasks (131) | 16 | 100 | 15 |

   Closed tasks are not affected: the audit does not apply this check, and its output is unchanged. An
   active task must be reviewed again if another task edits one of its files before it closes. A narrower
   rule is possible (stale only when a merge dropped the content), but it is not what N5 says.
2. **Strict decoding (N8) can block a repository for good:** one commit whose message is not valid text in
   its declared encoding refuses every read of all refs. This repository has none in 19,360 commits.
3. A few reads outside this task's file list still run with a plain environment; they are listed in the
   private residuals.
4. Grant provenance is unchanged here (T-5901).

## Same answers on this repository

Round-2 code against round-3 code: 463 ledger rows with their commits, producer sets and components of 98
tasks, resolutions, and append-only results are identical, and so is the whole ledger audit. The one
append-only fault, in the cost ledger (`a5a827fac`), is reported by both.

Seconds before / after, side by side, one run: index 4.2 / 4.3, task-file index 4.8 / 4.7, `load_ledger`
2.8 / 3.1, `owned_files` 0.9 / 0.9, ledger audit 69 / 72.

## Tests

- New: `test_t5892_round3_history.py` (80) and `test_t5892_round3_callers.py` (14). Against the round-2
  code 58 and 12 of them fail.
- Rounds 1 and 2 and `test_task_commits.py`: 464 pass; the source-text test is no longer among them (N10).
- Regression, each file run with and without `PROJECT_ROOT`: the 191 unit and web files that name a changed
  module or close a task with components. 189 green, the two re-aimed ones included; the other two are
  helper files without tests. No test was skipped.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check --task T-5892`: in sync.
- Changed: `test_t5892_round2_history.py` (**assertion changed:** a grant commit that is not text now gives
  the "provenance not checked" warning instead of naming the file), `test_t4824_human_tick_untick.py` and
  `test_t5879_round5_derived_from_git.py` (the simulated failure is aimed at the read it is about;
  assertions unchanged).

Left open, in the private folder: `.context/private/security/T-5892/residuals.md`.

# Round 3b: how wide staleness is, and matching on bytes

Commits: `08e375e57` (code and the adjusted round-3 tests), `971ec91c8` (new tests), `4617fc096` (vendored copy), and the commit that adds this section.

**S1, staleness.** A green reviewed at R is stale when

- a commit the task owns changed a path after R and that path differs at HEAD (as in round 2), or
- a merge after R, whatever task id it names or none, drops what the task had done to a path by R, and
  that path differs at HEAD. Every parent is asked, also when its file has other edits on top.

What the task did is the lines its commits added or removed. For a binary file, a submodule, a move of
lines or a change of the last newline it is the whole entry; a deletion and a file mode count too. Later
non-merge work of others on the same file is not stale. Submodule changes, and an owned merge counting
against each parent for the components, are as in round 3.

Stale among the 149 pairs of a task and a reviewed revision with a green, all measured at the same HEAD:

| | stale | of them on active tasks |
|---|---|---|
| before round 3 | 20 | 4 |
| round 3 | 131 | 15 |
| round 3b | 20 (the same pairs as before round 3) | 4 |

All 149 pairs have at least one merge after R, so the merge rule was asked for each.

**One place where the rule is narrower than the spec's wording.** The spec says stale when a parent has the
task's version and the merge result does not. That also fires when a branch was only behind: it still has
the reviewed file, while the other side had changed it in an ordinary commit. The operator's ruling says
such an edit is not stale, so a parent's version counts as dropped only when the other parent had not
already lost it since the two sides parted. The literal wording gives 21 here; the one extra is T-2240, where
a daily docs commit had rewritten a generated page.

**S2, matching on bytes.** `owns`, `mentions` and `ids_in` read the message bytes with ASCII patterns, and a
walk of all refs no longer decodes. Text is decoded strictly, or the reader refuses, in these places:

| Where | What is interpreted |
|---|---|
| `verdict_ledger._commit_identities` (producer set) | names, addresses and co-author trailers of the task's own or mentioning commits; the rest of the message may be anything |
| `verdict_ledger.load_ledger`, `_applied_origins` | the commits that added ledger rows, whole |
| `verdict_ledger._by_the_judge`, `_not_the_verbs_commit`, `_commit_checked` | names and addresses |
| tick audit, outside-commit reader, grant audit | every commit they list, whole; these files are unchanged |

`commit_records.read` and `commits` still decode everything unless a caller passes `decode=False`.

## For the reviewers

1. The tick audit and the outside-commit reader still refuse a range that holds a commit that is not text.
   They do not walk all refs, and their files were outside this round.
2. A commit that declares an encoding outside the supported list still refuses every all-refs read. This repository has none.
3. An id straight after a non-ASCII byte and one letter or digit counts as a mention, because in GBK or
   Shift_JIS those two bytes can be one character. In doubt that adds a producer, never leaves one out.

The known limits of the merge rule are in the private residuals, `.context/private/security/T-5892/residuals.md`.

## Same answers on this repository

Round-3 code against 3b code: producer sets and components of 98 tasks, 463 ledger rows with their
commits, 32,967 commit and task pairs for both relations, and the whole ledger audit output are identical.

## Tests

- New: `test_t5892_round3b.py` (73). 34 of them fail against the round-3 code. The merge that keeps the
  first parent whole, and conflict resolutions that drop or change the task's line, are stale under any
  merge message.
- Changed in `test_t5892_round3_history.py`, only where the wider rules were asserted:
  - `test_reviewed_paths_are_compared_whoever_changed_them` is now `test_other_work_on_a_reviewed_file_is_not_stale`.
  - `test_text_that_does_not_decode_refuses` is now `test_a_producer_whose_name_does_not_decode_refuses`: an
    unreadable name still refuses and a trailer case is added; the two message cases moved to the new file,
    where such a commit is attributed.
- Regression: the 122 unit and web files that name a changed module or its callers, all of rounds 1-3
  included, first without and then with `PROJECT_ROOT`: 122 of 122 green each time, no test skipped.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check --task T-5892`: in sync.

# Round 4: P1-P7

Property: whether the history is whole is asked first, "could not be read" is never "not there", and a close
that rests on a verdict refuses when it cannot be read. Staleness is out of scope and unchanged (T-5904).
Commits: `c38337103` (code and tests), `f26214f83` (vendored copy), `fbe5ecd34` (a project in no repository),
`3b1bf2d3f` (vendored copy), and the commit that adds this section.

| Item | What holds now |
|---|---|
| P1 | `history_fault` and `load_ledger` ask for complete history before they filter anything. A history that cannot be read is a fault also when the file is absent from HEAD and the working tree. `_versions` and `_applied_origins` ask themselves. |
| P2 | Evidence at the reviewed revision is looked up in the tree first. Not in the tree: not a fault, as before, since a review writes its own report later. In the tree and unreadable, or a tree that cannot be listed: a fault that says so. |
| P3 | The ledger and the resolution log read their commits without decoding them. The prose may be anything; names, addresses and co-author trailers must be text, or the ledger refuses. A commit with an unsupported `encoding` header refuses only where its text is needed. |
| P4 | One remaining piece of a repository is enough to refuse: `.git`, `HEAD`, `packed-refs`, `ORIG_HEAD`, `FETCH_HEAD`, a `config` with a `[core]` section, or `refs` or `objects` holding what git keeps there. |
| P5 | `env()` raises `HistoryRecordError` for a `GIT_CONFIG_COUNT` git would not accept. The ledger and tick commands turn that into a refusal. |
| P6 | Enumerated, not documented as a limit: the private refs of every worktree are read from its own git directory, so also when its files are gone, and are part of the all-refs walk. |
| P7 | `apply` stops when a criterion is open for a reviewer, or was ticked by a verdict, and the history cannot be read. It writes nothing, withdraws nothing and exits 1, so the close refuses and the task keeps its status. |

**P1, the contract.** `ids`, `ids_with_parents`, `read` and `commits` do not ask for completeness themselves; their
callers do. `test_t5892_round4_completeness.py` holds the list, fails when a new caller appears anywhere in
`lib/`, `agents/` or `web/`, and runs each history walk on a cut history where filtering first would have answered
"nothing". `access_grants.py` is on the list as T-5901's.

**P6, the memo.** The ledger's per-repository memo now also notices a moved HEAD or private ref of another worktree.

## Behaviour changes

1. A shallow clone, or a repository git cannot open, now has a ledger fault even if the project never recorded a
   verdict, so `fw audit` FAILs there. Until now it passed. The message names `git fetch --unshallow`.
2. In such a clone a task with an open criterion for a reviewer cannot reach partial-complete. A task without one
   closes as before. A project kept in no repository at all also closes as before.
3. While the history cannot be read, a tick made by a verdict stays, and the close refuses. It used to be withdrawn.

## For the reviewers

1. P3 as specified has a price: the task id is looked for in the raw bytes. In an encoding that does not keep ASCII
   as it is, an id git would display can be missing from the bytes, and that commit is then not attributed. Until now
   such a commit refused every all-refs read. It hides no more than leaving the id out does.
2. P4 recognises a repository by what git puts there. One damaged until none of the listed pieces is left still
   reads as "no repository".
3. A folder that is no repository but holds a file named like one of those pieces, for example `HEAD`, is refused.

## Same answers on this repository

The ledger audit prints the same 54 lines before and after round 4 (463 rows, exit 3: warnings only).

## Tests

- New: `test_t5892_round4_completeness.py` (35) and `test_t5892_round4_records.py` (45). Of the 78 that existed before
  the no-repository fix, 57 fail against the round-3b code. They cover several pieces of a repository missing at once.
- **Assertions changed:** `test_t5892_round2_history.py` said that a shallow clone without a ledger has no fault; P1
  reverses that. In `test_t5892_commit_record_framing.py` the case "unknown encoding makes every reader refuse" is
  gone; P3 replaces it with tests in the new file.
- Regression, 247 unit and web files that name a changed module or close a task:
  - With `PROJECT_ROOT`, on the final code: 247 of 247 green, no test skipped.
  - Without it: five close-path files failed in the first run and showed that a project in no repository could no
    longer close; that is the fix in `fbe5ecd34`. They pass now, and so do the 81 close-path files that had run before
    the fix, rerun on the final code. The other files ran once.
  - `t4791_close_requires_vendor_sync.bats` failed once without `PROJECT_ROOT`: a close it expects to be refused went
    through. That run overlapped this worker's own commit and vendor sync. It passed twice since, once in each mode. The
    cause was not established.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check --task T-5892`: in sync.

Left open, in the private folder: `.context/private/security/T-5892/residuals.md`.

# Round 5: U1-U6

Property: the repository that was read is the project's own, "never had a history" and "no commit yet" are claimed only
when nothing says otherwise, a commit that can hide which task it names stops the question, and "could not be read"
reaches the close as itself. Staleness is out of scope and unchanged (T-5904).
Commits: `45223a9a8` (code and changed tests), `466321001` (new tests), `f3c8804e7` (vendored copy), and the commit that
adds this section.

| Item | What holds now |
|---|---|
| U1 | `no_repository` is true only when git finds none, no piece of one is left, no inherited variable names one (`GIT_DIR`, `GIT_COMMON_DIR`, `GIT_WORK_TREE`, `GIT_OBJECT_DIRECTORY`) and none of the six review logs has a row. The close adds: no criterion of the task carries a verdict. Every reader shares the first part, so `task_commits files` exits 3 there too. |
| U2 | `commit_records.require_matchable` is asked before commits are selected by task. One commit in an encoding that can hide a task id refuses producers, files, components, vote reuse and verdicts for every task. Encodings that keep ASCII are matched on their bytes. The ledger audit gives a WARN per commit and repeats the ids in its last line. |
| U3 | `require_complete_history`, which every reader asks first, walks from the project up to the repository git took and refuses at a nearer directory that holds part of another. More pieces are recognised. A `config` too long to search, a link that points nowhere or a special file raises. |
| U4 | The same function refuses when HEAD names no commit and there is another ref, a worktree HEAD or a HEAD log. `_head_checked` and the tick audit ask it before they say "no commit yet". |
| U5 | `verdict_ledger.Unreadable` is the type of a "could not be read" reason. Evidence, the criterion at the reviewed revision, ancestry, the ledgers, the review strength, the producers and the panel's registry give it; `Decision.unreadable` carries it; `apply` stops on it before it withdraws or ticks. The shallow message says to fetch at full depth and how. |
| U6 | The state token includes the reftable table list, also of linked worktrees. The caller list sees `from ... import`, aliases, star imports, `getattr` and `import_module`. |

## Behaviour changes

1. **One commit in such an encoding on any ref blocks the verdicts of every task**, and only rewriting that commit
   lifts it. Refused: UTF-16/32, UTF-7, EBCDIC, the ISO-2022 family, HZ, the Arabic Mac sets, and names Python does not
   know. This repository has none in 19,411 commits.
2. A project outside git that has review-log rows can no longer close a task that needs a reviewer's verdict.
3. An orphan checkout, and a repository that was fetched into but has no commit checked out, refuse until HEAD has
   a commit.

## For the reviewers

1. **U5 does not cover the staleness check.** It still answers a failed read with a plain "stale", and a tick can be
   withdrawn on that. It is a one-line change that belongs to T-5904; details are in the private residuals.
2. ISO-2022 and UTF-7 are refused although a plain id does show in their bytes, because it need not.
3. The reftable part is tested by replacing the table list by hand: git 2.43 here cannot create such a repository.

## Same answers on this repository

The ledger audit prints the same 54 lines before and after (exit 3: warnings only).

## Tests

- New: `test_t5892_round5_encodings.py` (28) and `test_t5892_round5_repository.py` (70). Against the round-4 code 19 and
  62 of them fail (two names the tests import were added there so that the file loads).
- **Assertions changed:** `test_t5892_round4_completeness.py`, rows without a repository now refuse (U1), and its caller
  list was rewritten (U6); `test_t5892_round4_records.py`, the two encoding cases moved to the new file, where they
  refuse (U2); `test_t5892_round3_history.py`, a repository named by an inherited variable is not "no repository" (U1).
- `test_t5879_round7_reported_by_the_reader.py`: its simulated fault now has the new type; assertion unchanged.
- Regression, each file run without and then with `PROJECT_ROOT`: 374 unit and web files that name a changed module or
  close a task. 370 green each time. Two of the rest are helper files without tests. Two are red, neither from this round:
  - `tests/web/test_t3843_arc_close_recommendation.py`: the same 5 tests fail on the round-4 code.
  - `test_audit_cron_drift.bats`, test 1: its fixture has no commit yet, and the review-evidence check
    (`lib/evidence_gate.py`, not changed here) fails there on listing HEAD.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check --task T-5892`: in sync.

Left open, in the private folder: `.context/private/security/T-5892/residuals.md`.

# Round 6: W1-W4 (final)

Property: a git call that fails is no answer. It neither makes a verdict invalid nor lets one count, at any point
where the close asks. On-host manipulation (T-3581) and staleness (T-5904) are out of scope and unchanged.
Commits: `4eb8e0b77` (code and tests), `6259c41d7` (vendored copy), and the commit that adds this section.

| Item | What holds now |
|---|---|
| W1 | `_worker_fault` and `_producer_commits_between` ask `_is_commit` and `_is_ancestor`. "Absent" is what git's object listing says, "not an ancestor" is exit 1 with nothing on stderr, and both only on a whole history. All else is an `Unreadable`. `reusable_votes` raises on one, so a vote is not left out of a panel because it could not be checked. The same holds for the operator's resolutions it reads and for the outside-work question. |
| W2 | `apply` takes each answer from `_answer`: the decision, the degraded note and the panel sources together. It stops on an `Unreadable`, and all answers are in before the first write to the task file or the applied log. |
| W3 | `git reflog exists` means "no log" only with exit 1 and nothing on stderr. Any other failure raises. |
| W4 | Each call is made to fail at the first look and only at the second, on an open and on a ticked criterion. The task file and the applied log stay byte for byte the same. |

## Behaviour changes

1. A tick is no longer withdrawn, and a close refuses, when one of these calls fails. The next close decides as usual.
2. A reused vote whose range cannot be read used to be dropped without a word. It now stops the decision for that
   criterion. An earlier revision that is established to be gone still only means "no reuse".
3. When the judge plans a run and the range cannot be read, it reuses nothing and gives the reason, so it may dispatch
   seats it could have saved. The ledger asks again when the verdict is applied.

## For the reviewers

One reader outside the files this task may touch still turns a failed git call into "does not count". It is named in
the private residuals.

## Same answers on this repository

The ledger audit prints the same 54 lines before and after (exit 3: warnings only).

## Tests

- New: `test_t5892_round6_unread.py` (29) and `test_t5892_round6_reuse.py` (13). Against the round-5 code 22 and 11 of
  them fail; the other 9 pin answers that must not change. For the first file two names the tests use were added to
  the old code; for the second the old functions were loaded over the new module.
- No assertion in an existing test was changed. `panel_sources` had no caller left and was removed.
- Regression, 425 unit and web files that name a changed module or close a task, each run without and then with
  `PROJECT_ROOT`. 417 were green both times, one more after a fix, and three are helper files without tests. The rest:
  - `test_t5879_run_end_and_operator_commits.py`: one test failed in the first pass because a message had been
    reworded. The wording is back; that test passed on its own and the file passed in the second pass.
  - `test_t3843_arc_close_recommendation.py` (5 tests) and `test_audit_cron_drift.bats` (test 1): red here and on the
    round-5 code, as reported in round 5.
  - `continuous_task_counter.bats` (3 tests): red in a dispatched worker, whose environment it reads, also on the
    round-5 code. Green with a clean environment.
  - `verification_pipe_buffer.bats` (2 tests): red both times under the background runner, green run directly. It uses
    none of the changed code; that the runner ignores SIGPIPE is the likely cause, not checked.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check --task T-5892`: in sync.

Left open, in the private folder: `.context/private/security/T-5892/residuals.md`.

# Round 6b: Y1-Y5

Property: whatever the close could not read reaches it as that, however it was noticed, and the close writes nothing
before its last decision. On-host manipulation (T-3581) and staleness (T-5904) are out of scope and unchanged.
Commits: `5f8923730` (code and tests), `12f460f87` (vendored copy), and the commit that adds this section.

| Item | What holds now |
|---|---|
| Y1 | A note that something could not be read counts also when the panel evaluation returns no fault. `criterion_decision` then gives "invalid, unreadable" in place of a green, so every reader of a decision sees it, and `_answer` looks at the notes before the fault. |
| Y2 | `_answer` writes nothing. `apply` collects the torn ledger lines of all decisions, green or not, and records them after the last one. If a later criterion cannot be read, no file changes. |
| Y3 | `_is_commit` takes "missing" for absent only beside a new walk of every ref that does not list the commit. A commit the walk does list, or a walk that fails, is unreadable. The other helpers raise already, see below. |
| Y4 | The tests also raise `TimeoutExpired`, `FileNotFoundError` and `PermissionError`. A later criterion fails after an earlier one was decided, as a tick and as a withdrawal. A real red vote of run 1 is all that keeps run 2 from closing, and it is never left out. |
| Y5 | See the callers below. Nothing calls `panel_sources`; the name is left only as a key of the applied log. |

**Y3, what needed no change** (lines of `lib/verdict_ledger.py` at `5f8923730`). `dispatch_record` (2264) and `_signed_ok`
(2298) read through `_numbered` (648) and `_dispatch_key` (737). Neither catches an error, so a register or key that
cannot be read raises `OSError`. `criterion_decision` and `_answer` turn that into an `Unreadable`. What the helpers
return as a reason or as "no" (not registered, no key, bad signature) comes from what was read. Tested with the
dispatch, run and completion registers and the key.

**Y5, the callers.** `operator_resolutions` has one, `reusable_votes`, which passes `unread` and raises.
`reusable_votes` has two: `_panel_core`, whose errors `criterion_decision` and `_answer` catch, and `reuse_plan`. The
judge's `_note_reuse` catches the latter's, reuses nothing and gives the reason. That reason no longer repeats a
failed command line.

## Behaviour changes

1. A revision that git calls missing costs one walk of every ref before the row is called invalid.
2. A torn ledger line is recorded after the decisions, so not at all when the close stops on something unreadable. The
   next close records it.

## For the reviewers

1. No path in today's code leaves a note without a fault, so the tests of Y1 add the note themselves. In the same way a real
   torn line makes every criterion refuse at once, so the test in which a later criterion fails simulates both decisions.
2. `satisfying_verdict`, which the judge and the render check use, still records a torn line at once. It decides no tick.

## Same answers on this repository

The ledger audit prints the same output before and after (463 rows, exit 3: warnings only).

## Tests

- New: `test_t5892_round6b_answers.py` (64) and `test_t5892_round6b_reuse.py` (22). Against the round-6 code 15 of the
  first fail. The other 49 and all 22 of the second pass there: they pin what already held (Y3, Y4, Y5).
- The answers file and the red-vote tests also pass with an empty home directory and no git identity in the environment.
- No existing test was changed.
- Regression, 430 test files that name a changed module or close a task, each run without and then with `PROJECT_ROOT`:
  423 green both times, three are helper files without tests. Four are red both times, the same tests as in round 6:
  - `test_t3843_arc_close_recommendation.py` (5 tests) and `test_audit_cron_drift.bats` (test 1), as reported in round 5.
  - `continuous_task_counter.bats` (3 tests): green with a clean environment.
  - `verification_pipe_buffer.bats` (2 tests): red under the background runner, green run directly.
- `bin/fw test invariants`: 175 of 175, exit 0. `bin/fw vendor self --check --task T-5892`: in sync.

Left open, in the private folder: `.context/private/security/T-5892/residuals.md`.
