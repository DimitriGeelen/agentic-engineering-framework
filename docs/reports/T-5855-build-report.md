# T-5855 build report: project-declared trusted read-only scripts

## Design choice

A project lists its read-only scripts in `.trusted-read-scripts` at its root, one path per line,
relative to the root. The no-task Bash gate reads that list **at HEAD** and admits a listed script
only while the bytes on disk match HEAD.

- **Location.** A root file is not exempt from the task gate, so editing it needs a task. A file under
  `.context/` can be written with no task; `.framework.yaml` is rewritten by upgrades and would need
  YAML parsing in bash.
- **"Unchanged from HEAD".** The file must be tracked, its hash must equal the blob at HEAD, and the
  index must equal HEAD. This replaces the suggested `git diff --quiet HEAD`, which calls an edited
  file clean when it is marked assume-unchanged or skip-worktree.
- **Relative paths** resolve against the directory the command will run in, so
  `cd /elsewhere && scripts/x.sh` is not judged as the project's script.
- **Symlinks.** An alias of a listed script is refused as well as a listed name that points elsewhere:
  the script would see the alias's directory in `$0`.
- Any git failure refuses.

## What changed

| File | Change |
|---|---|
| `agents/context/lib/safe-commands.sh` | In `_fw_single_command_is_safe`, a path word the T-5838 check refuses is now tried against the declared list. New functions: `_fw_trust_git`, `_fw_declared_read_scripts`, `_fw_read_script_state`, `_fw_is_declared_read_script`, placed after `_fw_path_word_trusted` |
| `lib/doctor-trusted-read-scripts.sh` (new) | `fw doctor` lists the entries and WARNs on missing, untracked, modified, symlinked or outside ones, and on an uncommitted list. Uses the gate's own functions. Silent when nothing is declared |
| `lib/doctor-upstream-leftovers.sh` | Calls the new check |
| `docs/consumer-project-setup.md` | Section "Trusted read-only scripts" |
| `tests/unit/t5855_trusted_read_scripts.bats` (new) | 23 tests |

git runs only when the first word is an existing file inside the project that the gate would
otherwise refuse. One admitted call took about 90 ms on this (loaded) host.

## Tests

| Run | Result |
|---|---|
| New `t5855_trusted_read_scripts.bats` | 23 pass |
| Every unit and lint bats file that names the gate or the allowlist (t5836, t5837, t5838, t5842, t3425 included), plus the two doctor suites t5623 and t5637 | 1,498 pass, 0 fail, 0 skipped |
| `t3425` with `PROJECT_ROOT` unset | 9 pass |
| `bin/fw test invariants` | 175 pass |
| `fw doctor --quick` on a scratch project declaring one good and one missing script | lists the first, WARNs on the second |

The 1,498 were run in parallel parts. In one part `t3148_section_extract.bats` stalled on a `sed` reading
the terminal's stdin; rerun with stdin closed it passes 13 of 13. There is no t5847 test file: that
fix is covered by the t3425 run with `PROJECT_ROOT` unset.

## Limits

- The gate does not inspect a listed script, the files it sources, or the environment it gets.
  Listing one vouches for it with any arguments and environment. The docs say so.
- After `cd` into a subdirectory in the same command, `./x.sh` is refused; the absolute path works.
- A checkout that converts line endings is refused, because its bytes differ from HEAD.

## Not done / for the parent

1. **Existing bypass, not fixed here (needs its own task).** `cd /elsewhere && ./cat f` is admitted with
   no task, and was before this change. `_fw_path_word_trusted` resolves a relative word against the
   directory at the start of the command, not after the `cd`; finding no `./cat` there, it treats the
   word as harmless, and the `cat` rule admits it. It then runs `/elsewhere/cat`. The likely fix is to
   resolve against the tracked directory (`_FW_GIT_CWD`), as the new check does.
2. **Doctor wiring.** `bin/fw` was off limits, so the check is called from
   `doctor_upstream_leftovers`, which doctor already runs for every project. A direct call from
   `do_doctor` would be clearer.
3. 832 has not been told. To drop their patch they commit `.trusted-read-scripts` containing
   `scripts/session-start-alerts.sh`.
