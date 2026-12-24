# T-5886 build report: bare `T-XXX` in `unlocks_inception_decision:`

## What changed

| File | Change |
|---|---|
| `lib/inception_decisions.py` | `GO_DECISION_RE` (moved here from audit.sh, same pattern), `bare_link_error()` (the one rule), `parse_unlocks_field` and `validate_unlocks_references` accept the bare form |
| `agents/audit/audit.sh` (GO-scope scan) | imports `GO_DECISION_RE` and `bare_link_error`; new `bare_link_counts()`; `harvest()` counts a bare entry only when the validator would accept it; WARN mitigation and report criterion 5 name the bare form |
| `agents/context/check-inception-decisions.py` | block message states the bare rule and points to the guide section; logic comes from the lib |
| `lib/task_link_fields.py`, `agents/task-create/update-task.sh` | `fw task update --unlocks T-XXX` accepts the bare form through the shared validator; docstring and `--help` text only |
| `050-Inceptions.md` | new section "Linking a build to its inception" |
| `tests/unit/test_t5886_bare_unlocks_link.py` | new, 37 tests |
| `tests/unit/t3469_go_scope_tiers.bats` | its extractor now also binds `$FRAMEWORK_ROOT`, which the scan uses for the import |

A bare entry is refused when the target is missing, is not an inception, has no
recorded GO, has a malformed `inception_decisions:`, has unparsable frontmatter,
or lists decisions (the message then gives the `T-XXX:id` forms to use).

`lib/inception_lifecycle.py` needed no change: it reads any task id in the
field, so a bare link already counts there (pinned by a test).

## Behaviour change to know about

The old scan counted any task id in the field, valid or not. A bare entry
against an inception that lists decisions used to count and now does not. No
task in this repo has one. `T-XXX:id` entries count exactly as before.

## Tests

- New file: 37 passed. `test_inception_decisions_parser.py`: 57 passed.
- Six existing bats files (hook, close gate, T-3099, T-3469, T-4192, T-3105): 79 ok, 0 not ok.
- Lifecycle and decided-unclosed pytest files: 50 passed.
- `bin/fw test invariants`: 174 ok, **1 not ok**. The failure is
  `every collectable test file under tests/ is tracked by git`, and the only file it
  names is `tests/unit/t5884_commit_warns_unstaged_task_files.bats`, the T-5884
  worker's uncommitted test. Nothing from T-5886 fails. It clears when T-5884
  commits.

## Audit count on this repo

The shipped GO-scope scan, run alone (not a full `fw audit`): **272 before, 272
after**, of 483 GO-recorded completed inceptions. The number is unchanged because
no task here declares a bare link yet. It falls by one for each older inception
whose known build gets the entry.

## Not done

- Agent criterion 4 is left unticked: it requires `bin/fw test invariants` to
  pass, and it does not until T-5884 commits its test file. Re-run
  `bats tests/lint/no-untracked-test-files.bats` then, and tick it.
- No build was linked to an older inception; which build implements which is a
  per-inception judgement.
- The ontology agent's second proposal (decision ids in an appended Updates
  entry) was not built; the bare form covers the need.
- `050-Inceptions.md` is not vendored to consumers, as with the other hooks that
  cite it. The block message therefore states the rule itself.
- CLAUDE.md still describes only the `T-XXX:id` form (out of scope by instruction).
- The task is not closed and nothing is pushed.
