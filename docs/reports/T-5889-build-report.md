# T-5889 build report: declaring `write_set:` through the task commands

Built 2026-12-25 on `bleeding-edge`. Not pushed, task not closed.

## Flag forms

| Form | Effect |
|------|--------|
| `fw task create … --write-set "lib/a.py,tests/unit/a_*"` | `write_set: ["lib/a.py", "tests/unit/a_*"]` |
| `fw task create … --write-set none` | `write_set: []` (declared: writes nothing) |
| option left out | field absent (undeclared) |
| `fw task update T-XXX --write-set …` or `none` | set or replace |
| `fw task update T-XXX --clear-write-set` | field removed (undeclared) |
| `"write_set": [...]` in a `create-batch` row | list; `[]` = writes nothing; absent or `null` = undeclared |
| `write_set: [...]` on a task in an arc template | same, with `{param}` substitution |

`--write-set ""` is refused, with a message naming `none`. An empty string is usually an unset
shell variable, and an empty declaration scores blast radius 0.

## What changed

- `lib/write_set.py:420` `validate_entries`, `:451` `parse_option`, `:476` `set_field`, `:515`
  the `validate|set|clear` commands. The setter replaces flow, wrapped and block lists whole,
  leaves the template's commented block alone, and refuses if any other field would change.
- `lib/render_task.py:283` writes the field; `:498` checks batch rows; `:535` the option.
- `lib/arc_instantiate.py:153` carries the field from arc templates.
- `agents/task-create/create-task.sh:120` checks before an id is reserved.
- `agents/task-create/update-task.sh:2235` checks before anything is written; `:3098` applies.
- `agents/task-create/create-batch.sh:13`, both `--help` texts, `fw task help`,
  `agents/task-create/AGENT.md:74`: documentation.

## Difference from the spec

The task says to reuse the existing `lib/write_set.py` rules for `..` and absolute paths. There
were none: the module only read the field, and it accepts absolute paths. The rules were added
there, so there is still one validator. Also refused: empty entries, a comma or brace inside an
entry (brace expansion is not supported by the reader), a leading `-` or `~`, control
characters, and `none` mixed with other entries. Reading existing task files is unchanged.

## Tests

- New `tests/unit/t5889_write_set_option.bats`: 11 passed, 0 skipped. Covers create, update,
  batch, arc template, refusals, and `fw bvp estimate-cost` (undeclared reports unmeasured;
  a two-file list and `none` do not).
- 184 existing and new bats files that mention the task commands, 10 at a time: 1,698 passed,
  2 failed, 0 skipped. Neither failure comes from this change:
  - `t5221_create_batch.bats` test 13 (under 3 s): over the limit under parallel load. Alone:
    2,312 ms, and the whole file then passed 21 of 21.
  - `t4879_inherited_consumer_session.bats` test 3: fails on unmodified HEAD too when
    `FW_SESSION_SCOPED_FOCUS=1` is set, as it is in this worker. Passes 4 of 4 with it unset.
- Python tests that mention the changed modules: 732 passed.
- `bin/fw test invariants`: 175 passed.
- `bin/fw vendor self --check --task T-5889`: in sync.

## Not done, and worth knowing

- `t4879` test 3 does not isolate itself from session-scoped focus; not fixed here.
- The estimator counts matched paths, so a bare directory such as `lib/` counts as one path and
  scores low. `lib/**` counts the files. Estimator behaviour was not in scope.
- `fw task create-batch --dry-run` validates `write_set` but does not list it.
- `fw work-on` and `fw inception start` have no `--write-set`; use `fw task update` after them.
- The new test file has no fabric card, and `tests/unit/tiers.yaml` (generated) was not
  regenerated, so the file counts as unmeasured, i.e. slow tier.
- The 50 existing tasks at 150-skills-manager still need a `fw task update … --write-set` each.
