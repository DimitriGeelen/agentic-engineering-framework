# T-5887 build report: cron exec-bit check sees generated crontabs

## What changed

`lib/cron_exec_bit.py`
- `:42` `flock` removed from `INTERPRETERS`; `_flock_payload` (`:125`) replaces it. It skips flock's options and the lock file, then returns either the `-c`/`--command` string (parsed recursively) or the command words after the lock.
- `:79` `_segments`: splits on `&&`, `||`, `;`, `|` outside quotes only. The old regex split cut through quoted `-c` strings. An unterminated quote falls back to the old split.
- `:115` `_after_cd`: tracks the last `cd <dir>`. A directory that cannot be known (`cd -`, `cd "$HOME"`) clears it.
- `:173` `_scripts_in_argv`, `:210` `_scripts_in_line`: relative scripts are joined to the current `cd` directory, which a `-c` string inherits. A `cd` inside `-c` does not affect the outer line.
- `:160` `_shell_command_line`: the string after `bash -c` (and sh, dash, zsh, ksh) is parsed too. **Addition to the spec:** the old split found some of these scripts by accident, and a quote-aware split alone would have lost them.

Still skipped on purpose: relative paths with no `cd`; a bare `foo.sh` (the shell looks it up on PATH, not in the directory); any path containing an unexpanded `$VAR`, a backtick or a leading `~`. The last rule now also covers absolute paths, which used to be reported MISSING under their literal text.

## Tests

- `tests/unit/t3380_cron_exec_bit.bats`: 18 ok, 0 not ok, 0 skipped (9 existing, 9 new).
- `bin/fw test invariants`: see "Invariants" below.

## This host's deployed crontabs, before and after

| Crontab in `/etc/cron.d` | `--count` before | after |
|---|---:|---:|
| `agentic-audit-999-agentic-engineering-framework` | 5 | 5 |
| `agentic-audit-050-email-archive` | 1 | 4 |
| `agentic-audit-termlink` | 0 | 1 |
| `agentic-audit-003-vailliant-diagnosis` | 0 | 1 |
| `normalize-nas-video` | 0 | 1 |
| `normalize-nas-video-root` | 0 | 1 |

All other files are unchanged. No script seen before was lost, and nothing is reported broken before or after. This repo's count stays 5 because its flock jobs run `bin/fw`, which has no script extension; the check only examines `.sh`, `.py`, `.pl` and `.rb`.

## Not done / not verified

- The reporter's own crontab was not checked. The `agentic-audit-150-skills-manager` file on this host is an old 322-byte file with no jobs, so their 13-job crontab was not available. Its shape is covered by a fixture; they should re-run `--count` after upgrading.
- `flock` on this host accepts `-c`/`--command` only after the lock file. `-c` before the lock, `-nc` and `--command=` are parsed as the spec asks, but flock itself rejects those lines at run time, and this check does not report that.
- Scripts behind `timeout`, `nice`, `ionice` or `env` are still not examined, although those also execute their command. Existing behaviour, outside this task.

## Invariants

`bin/fw test invariants` exits 1: 174 ok, 1 not ok (two runs, same result). The one failure is `every collectable test file under tests/ is tracked by git`, naming `tests/unit/test_t5885_mcp_egress_release.py`, an uncommitted file of the T-5885 worker. No failure comes from this task's files.

The fourth Agent criterion ("… `bin/fw test invariants` passes") is therefore **left unticked**; every other part of it is met. Once T-5885 commits that file, re-run `bin/fw test invariants` and tick it.
