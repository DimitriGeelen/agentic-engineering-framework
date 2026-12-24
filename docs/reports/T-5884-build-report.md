# T-5884 build report: `fw git commit` names the task's unstaged files

## What changed

`agents/git/lib/commit.sh` (vendored copy synced):

- `:41` `_task_write_set_globs`: reads `write_set:` from the task's frontmatter, as a block list or a flow list (wrapped lines included). A malformed field yields nothing.
- `:70` `_warn_unstaged_task_files`: one `git status` over `docs/reports/<ID>-*`, `docs/reports/<ID>.*` and the `write_set:` globs. It prints one WARN on stderr with the files and the `git add` line that includes them. It never stages and always returns 0. If git fails, it prints nothing.
- `:237`: the call, inside the existing auto-stage block. Pathspec-scoped commits, bypass commits and commits without an active task file never reach it.

Behaviour beyond the spec:

- With `-a` / `--all`, only untracked files are named, because git commits the tracked changes itself.
- `write_set:` entries that are absolute or contain `..` are skipped, because git would reject the whole query.
- When the project is a subdirectory of its repository, paths are printed relative to the project. This costs a second git call, in that layout only.

## Tests

| Run | Passed | Failed | Skipped |
|---|---:|---:|---:|
| `tests/unit/t5884_commit_warns_unstaged_task_files.bats` (new) | 16 | 0 | 0 |
| `handover_commit_scope` plus 9 suites that mention `commit.sh` or `fw git commit` | 110 | 0 | 0 |
| 31 suites that reference `commit.sh`, `git.sh` or `GIT_AGENT` (overlaps the row above) | 237 | 0 | 0 |
| `bin/fw test invariants` | 175 | 0 | not counted |

Invariants were red twice on "every collectable test file is tracked by git": first for this task's new test file before it was committed, then for another worker's `tests/unit/test_t5885_mcp_egress_release.py`. The final run is green.

`shellcheck -S warning` reports nothing on `commit.sh`.

## Not done

- Files named only in the task's `## Verification`, and the reviewer-dispatch check against HEAD: both are in the task description but not in its acceptance criteria.
- No fabric card for the new test file: `.fabric/` is outside this worker's scope. Command: `bin/fw fabric register tests/unit/t5884_commit_warns_unstaged_task_files.bats`.
- A file passed to `fw git commit` as a bare argument (without `--`) is committed by git but can still be named in the WARN. The auto-stage block treats that form as a commit without a pathspec, and this follows it.
- The task is not closed and nothing is pushed, as instructed.
