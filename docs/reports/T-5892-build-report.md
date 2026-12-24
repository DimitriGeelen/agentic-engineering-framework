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
- `bin/fw test invariants`: 174 of 175 before the commit; the one red was the new test file not yet
  being in git. The result after the commit is in the task file.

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
