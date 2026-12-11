# Reviewer evidence — T-3298 AC#1

- dispatch: `judge-t-3298-r5-antigravity-6ffd134d4328`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `6a15a8496aaf3c3a1674f98c0d18d49c445ee608`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `fdee3ee304fbf4762b4a7d106dcea4f46765ded23dc8e7f78521c835b0cd3dbe`
- result.md sha256: `cb6d73a55c528b345ec10fc83eaea6aff80d2edc32899652ad66582a176a5fae`

## The worker's verdict block

```
## AC1 Close-readiness: Agent criteria and Verification section
Vote: not-evaluated
Evidence: ".tasks/active/{task_id}-*.md"
Location: lib/reviewer/judge_cli.py:138
Evidence: "Reading only: this seat cannot run commands."
Location: lib/reviewer/judge_cli.py:1655
Evidence: "# T-3298 / OBS-308: the flock arm must NEVER unlink $AUDIT_LOCK_FILE."
Location: agents/audit/audit.sh:650
Rule: criterion: "Close-readiness: the work meets its Agent criteria and the Verification section passes"
Conclusion: Because this read-only seat has only read_file (no list_dir, find_by_name, grep_search, or shell command tool), it could neither locate and read .tasks/active/T-3298-*.md to verify T-3298's Agent criteria and complete Verification section nor execute bats/bash -n at revision 6a15a8496aaf3c3a1674f98c0d18d49c445ee608 (the recorded producer run is from HEAD 3f239861e), so close-readiness could not be evaluated.
Guidance: Reassign AC1 to a reviewer seat that can list and read .tasks/active/T-3298-*.md and run `bats tests/unit/t3298_audit_lock_integrity.bats`, `bats tests/unit/audit_flock.bats`, `bash -n agents/audit/audit.sh`, and any other commands in T-3298's Verification section at revision 6a15a8496aaf3c3a1674f98c0d18d49c445ee608 (or include the exact `.tasks/active/T-3298-*.md` path in the brief for read-only seats).
```

## The worker's full output (result.md)

```
### Independent Review Notes (T-3298, seat `antigravity`, revision `6a15a8496aaf3c3a1674f98c0d18d49c445ee608`)

**What was inspected statically (read-only):**
- [agents/audit/audit.sh](file:///tmp/tl-dispatch/judge-t-3298-r5-antigravity-6ffd134d4328/tree/agents/audit/audit.sh#L648-L897): The flock arm acquires `flock -n 200` on `$AUDIT_LOCK_FILE` via a lock-holder parent (lines 699–739), exits `75` on contention (line 715), never unlinks `$AUDIT_LOCK_FILE` (EXIT trap at line 846 only kills `$AUDIT_TIMEOUT_PID`), and runs a watchdog subshell that closes inherited fds `> 2`, resets `$!` with `: & wait $!`, and traps `TERM` with `kill $! 2>/dev/null; exit 0` (lines 768–778). The mtime stale sweep (`lock_age=`) appears only once, inside the no-flock fallback arm (lines 882–887), which exits `75` on fresh contention (line 892) and unlinks `$AUDIT_LOCK_FILE` and `$AUDIT_LOCK_HOLDER_FILE` on exit (line 896).
- [tests/unit/t3298_audit_lock_integrity.bats](file:///tmp/tl-dispatch/judge-t-3298-r5-antigravity-6ffd134d4328/tree/tests/unit/t3298_audit_lock_integrity.bats#L1-L277): 13 `@test` cases covering flock survival, inode stability, stale-mtime held lock contention (`75`), fresh-mtime contention (`75`), rendezvous persistence, watchdog orphan detection + negative control, source pins for the watchdog trap and flock/fallback arms, fallback stale sweep/release/fresh contention, and `bash -n`.
- [tests/unit/audit_flock.bats](file:///tmp/tl-dispatch/judge-t-3298-r5-antigravity-6ffd134d4328/tree/tests/unit/audit_flock.bats#L1-L101): 5 `@test` cases aligned to the exit-`75` contention contract (foreground stderr message, `--quiet` silence, `bash -n`).

**Why AC1 is `not-evaluated`:**
1. **Unseen Agent criteria and Verification section:** This read-only Antigravity CLI seat exposes only `read_file` (no `list_dir`, `find_by_name`, `grep_search`, or shell command tool). Calling `read_file` on `.tasks/active` fails with `path is a directory, not a file`, and 11 guessed slug paths for `.tasks/active/T-3298-*.md` did not exist. Without the task file's slugged filename, T-3298's Agent criteria and full Verification section could not be read.
2. **Unexecutable verification commands:** Commands (`bats tests/unit/t3298_audit_lock_integrity.bats`, `bats tests/unit/audit_flock.bats`, `bash -n agents/audit/audit.sh`, plus any additional commands in T-3298's Verification section) cannot be run on this read-only seat, and the producer's recorded output in the brief is from `HEAD 3f239861e` rather than the reviewed revision `6a15a8496aaf3c3a1674f98c0d18d49c445ee608` (with no way to run `git diff` to confirm what changed between them).

===VERDICT===
format: verdict/1
task: T-3298
reviewer: antigravity
round: 1
vote: not-evaluated
failed: [1]

## AC1 Close-readiness: Agent criteria and Verification section
Vote: not-evaluated
Evidence: ".tasks/active/{task_id}-*.md"
Location: lib/reviewer/judge_cli.py:138
Evidence: "Reading only: this seat cannot run commands."
Location: lib/reviewer/judge_cli.py:1655
Evidence: "# T-3298 / OBS-308: the flock arm must NEVER unlink $AUDIT_LOCK_FILE."
Location: agents/audit/audit.sh:650
Rule: criterion: "Close-readiness: the work meets its Agent criteria and the Verification section passes"
Conclusion: Because this read-only seat has only read_file (no list_dir, find_by_name, grep_search, or shell command tool), it could neither locate and read .tasks/active/T-3298-*.md to verify T-3298's Agent criteria and complete Verification section nor execute bats/bash -n at revision 6a15a8496aaf3c3a1674f98c0d18d49c445ee608 (the recorded producer run is from HEAD 3f239861e), so close-readiness could not be evaluated.
Guidance: Reassign AC1 to a reviewer seat that can list and read .tasks/active/T-3298-*.md and run `bats tests/unit/t3298_audit_lock_integrity.bats`, `bats tests/unit/audit_flock.bats`, `bash -n agents/audit/audit.sh`, and any other commands in T-3298's Verification section at revision 6a15a8496aaf3c3a1674f98c0d18d49c445ee608 (or include the exact `.tasks/active/T-3298-*.md` path in the brief for read-only seats).

## Counter-search
Searched: .tasks/active directly (returned directory error from read_file), 11 candidate filenames under .tasks/active/T-3298-*.md, agents/audit/audit.sh (lines 1-950), tests/unit/t3298_audit_lock_integrity.bats, tests/unit/audit_flock.bats, tests/unit/t2930_audit_contention_exit_code.bats, .fabric/components/agents-audit-audit.yaml, and lib/reviewer/judge_cli.py for the T-3298 task filename or Agent criteria
Found: agents/audit/audit.sh (lines 650-897) and the two bats suites (13 and 5 tests) are statically consistent with the lock-survival, stale-sweep relocation, contention exit-75, and watchdog-reaping design, but none of the readable files revealed the exact slugged filename of .tasks/active/T-3298-*.md, leaving T-3298's Agent criteria and full Verification section unread and unrun.

## Change-my-mind
Access to the exact path or contents of .tasks/active/T-3298-*.md showing every Agent criterion and Verification command, together with execution output at revision 6a15a8496aaf3c3a1674f98c0d18d49c445ee608 (or a diff showing no code/test changes since HEAD 3f239861e) for every Verification line.
===END===

Summary: 0 green, 0 amber, 0 red, 0 escalate, 1 not-evaluated
```
