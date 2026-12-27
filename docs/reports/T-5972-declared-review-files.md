# T-5972: a project declares its own append-only review files

Code commit: `7f34743e3`. Not closed, not pushed.

## The key

In `.framework.yaml`, space- or comma-separated file names:

```
REVIEW_RECORD_FILES: .context/reviews/parked-observations.yaml
```

It is documented next to `RELEASE_ARTIFACT_PATHS` in `lib/config.sh` and `web/blueprints/config.py`.

## The rule

A commit is a review record, so its author does not become a producer, when every change in it is one of:

- whole rows added to one of the framework's review ledgers (as before)
- a new evidence report (as before)
- whole lines added to a declared file: the old content is unchanged and comes first, and both old and new content end at a line boundary. The commit that creates the file counts too. The lines need not be JSON.

An edit, prepend, deletion, unfinished line, mode change or symlink is still work. So is an undeclared file or any other path in the same commit.

**What may be declared:** single files under `.context/reviews/`, except the framework's own files and the evidence tree. Refused entries are ignored. The ledger audit lists accepted files as INFO and refused ones as WARN with the reason.

**Which revision is read:** HEAD only, as committed.

| Declaration | Effect |
|---|---|
| Added after the review commit | Counts for that commit |
| Removed at HEAD | Counts for no commit |
| Uncommitted, or an environment variable | Never counts |

## Open point: criterion 1

Criterion 1 says the key is read "at the commit being judged and at HEAD". That rule could never unblock ring20: their commits are from October and the key is new. It contradicts the task's own Expected outcome, so I used HEAD only and left criterion 1 unticked. The rest of criterion 1 is met. A late declaration is low risk because each commit is still judged by what it did to the file.

## Tests

`FW_DISPATCHED_WORKER` was unset for all runs.

| Command | Result |
|---|---|
| `python3 -m pytest -q tests/unit/test_t5972_declared_review_files.py` | 27 passed |
| The 163 test files that name verdict_ledger, review_records, T-5879, T-5892, T-5904, T-5079 or T-4779, one process per file, `PROJECT_ROOT` unset | 4527 pytest passed, 2 skipped; 95 bats ok, 0 not ok |
| The same files, `PROJECT_ROOT` set | the same counts |
| `bats tests/lint/config-registry-parity.bats` | 3 ok |
| `bin/fw test invariants` | 175 ok, 0 not ok |
| `bin/fw vendor self --check --task T-5972` | in sync |
| `python3 lib/verdict_ledger.py audit` | 463 rows, 0 failures; full output identical before and after the change |

The 2 skips are an existing case in `test_t5904_round3_content.py`, covered by another file. The first invariants run had one failure, because the new test file was not yet tracked by git; the run above is after the commit.

The file list came from:

```
grep -rlE "verdict_ledger|review_records|T-5879|T-5892|T-5904|T-5079|T-4779" tests/unit tests/web tests/integration tests/lint --include=*.py --include=*.bats | grep -vE "/_"
```

## Not covered

- ring20's real repository was not run. The tests rebuild their commit shape and get both of their refusals ("introduced by producer", "reviewer is producer"), and both clear once the file is declared.
- T-764's rows still fail, as intended: that commit rewrites evidence.
- A project that has such a file and has not declared it still sees only the producer failure, which does not name the file.
- Separate existing bug, not fixed: `RELEASE_ARTIFACT_PATHS` is ignored when the project sits below the top of its git repository. `declared_release_artifacts` reads `REV:.framework.yaml` from the top of the repository; a small probe returned an empty list. The new key handles that layout and has a test for it.

Watchtower was restarted, because `web/blueprints/config.py` changed.
