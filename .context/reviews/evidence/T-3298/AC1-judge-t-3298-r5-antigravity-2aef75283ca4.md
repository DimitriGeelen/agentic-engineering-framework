# Reviewer evidence — T-3298 AC#1

- dispatch: `judge-t-3298-r5-antigravity-2aef75283ca4`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `78f5670f4a6d70a93e8f1b35e3d2c94b5ba9cc31`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `70a376173f392f82dc815853e3c05d9ad213af00326d31cf30d44f467eac5042`
- result.md sha256: `1d31573229a8a9c59a26f5f8d692807a479dd253d37ba2d12d4eaa1e48c7d771`

## The worker's verdict block

```
## AC1 Close-readiness: Agent criteria and Verification section pass
Vote: not-evaluated
Evidence: ".tasks/active/{task_id}-*.md"
Location: lib/reviewer/judge_cli.py:138
Evidence: "# T-3298 / OBS-308 — audit.sh unlinked the flock'd lock path, breaking the"
Location: tests/unit/t3298_audit_lock_integrity.bats:2
Evidence: "# T-3298 / OBS-308: the flock arm must NEVER unlink $AUDIT_LOCK_FILE. flock"
Location: agents/audit/audit.sh:650
Evidence: "trap 'kill $! 2>/dev/null; exit 0' TERM"
Location: agents/audit/audit.sh:778
Evidence: "# its holder dies (T-3298)."
Location: agents/audit/audit.sh:881
Rule: criterion: "Close-readiness: the work meets its Agent criteria and the Verification section passes (T-3298, reviewer-judged, T-4156)" and operator ruling T-3986 ("Never vote on what you did not see")
Conclusion: Although static reading of agents/audit/audit.sh and the three bats files matches the T-3298 lock-integrity design, this seat could neither discover and read `.tasks/active/T-3298-*.md` (to check the Agent criteria, Verification section, and restored `## Decisions` heading) nor execute the bats and syntax verification commands at revision `78f5670f4a6d70a93e8f1b35e3d2c94b5ba9cc31`, so AC1 cannot be evaluated here.
Guidance: Reassign to a reviewer seat that can list/read `.tasks/active/T-3298-*.md` (or include the task file path in the brief) and run `bats tests/unit/t3298_audit_lock_integrity.bats`, `bats tests/unit/audit.bats`, `bats tests/unit/audit_flock.bats`, and `bash -n agents/audit/audit.sh` on revision `78f5670f4a6d70a93e8f1b35e3d2c94b5ba9cc31`.
```

## The worker's full output (result.md)

```
Static inspection of the exported revision `78f5670f4a6d70a93e8f1b35e3d2c94b5ba9cc31` (read-only via `read_file` only; no files modified and no commands run):

- [audit.sh](file:///tmp/tl-dispatch/judge-t-3298-r5-antigravity-2aef75283ca4/tree/agents/audit/audit.sh#L650-L897): The `flock` lock-holder arm (`L699-L739`) and body arm (`L740-L870`) never unlink `$AUDIT_LOCK_FILE`; the body EXIT trap (`L846`) only reaps `$AUDIT_TIMEOUT_PID`, and the watchdog subshell (`L776-L789`) runs `: &; wait $!` before `trap 'kill $! 2>/dev/null; exit 0' TERM`. The `lock_age=` stale sweep (`L882-L887`) and `rm -f '$AUDIT_LOCK_FILE' '$AUDIT_LOCK_HOLDER_FILE'` EXIT trap (`L896`) live exclusively in the no-flock fallback arm (`L871-L897`), and both contention arms exit `75`.
- [t3298_audit_lock_integrity.bats](file:///tmp/tl-dispatch/judge-t-3298-r5-antigravity-2aef75283ca4/tree/tests/unit/t3298_audit_lock_integrity.bats#L1-L277): Contains 13 `@test` cases covering flock lock survival, inode stability, stale-mtime held-lock contention (75), fresh-mtime contention (75), persistent rendezvous inode across cycles, watchdog orphan check + negative control, watchdog TERM-trap source pin, flock/fallback EXIT-trap & sweep source pin, fallback stale sweep, fallback release on exit, fallback fresh-lock refusal (75), and `bash -n`.
- [audit_flock.bats](file:///tmp/tl-dispatch/judge-t-3298-r5-antigravity-2aef75283ca4/tree/tests/unit/audit_flock.bats#L1-L101): Contains 5 `@test` cases asserting exit 75 under lock contention in foreground and `--quiet` modes.
- [audit.bats](file:///tmp/tl-dispatch/judge-t-3298-r5-antigravity-2aef75283ca4/tree/tests/unit/audit.bats#L1-L325): Contains 20 `@test` cases, including `[ -f "$BATS_FILE_TMPDIR/section-project/.context/locks/audit.lock" ]` (`L155`).

However, this seat cannot evaluate Human AC#1 for two independent reasons:
1. **Task file unreadable:** T-3298's task file (`.tasks/active/T-3298-*.md`) holds the Agent criteria, the `## Verification` section, and the restored `## Decisions` heading referenced from panel attempt 1. The brief does not state its filename, this seat has only `read_file` (no directory listing, glob, or search tool), and shell commands are disallowed, so the exact slug could not be discovered.
2. **Verification commands cannot be executed:** This read-only seat cannot run `bats tests/unit/t3298_audit_lock_integrity.bats`, `bats tests/unit/audit.bats`, `bats tests/unit/audit_flock.bats`, or `bash -n agents/audit/audit.sh` against revision `78f5670f4a6d70a93e8f1b35e3d2c94b5ba9cc31` (the brief's recorded producer output is from earlier commits `3f239861e` / `60f0d7400`).

===VERDICT===
format: verdict/1
task: T-3298
reviewer: antigravity
round: 1
vote: not-evaluated
failed: [1]

## AC1 Close-readiness: Agent criteria and Verification section pass
Vote: not-evaluated
Evidence: ".tasks/active/{task_id}-*.md"
Location: lib/reviewer/judge_cli.py:138
Evidence: "# T-3298 / OBS-308 — audit.sh unlinked the flock'd lock path, breaking the"
Location: tests/unit/t3298_audit_lock_integrity.bats:2
Evidence: "# T-3298 / OBS-308: the flock arm must NEVER unlink $AUDIT_LOCK_FILE. flock"
Location: agents/audit/audit.sh:650
Evidence: "trap 'kill $! 2>/dev/null; exit 0' TERM"
Location: agents/audit/audit.sh:778
Evidence: "# its holder dies (T-3298)."
Location: agents/audit/audit.sh:881
Rule: criterion: "Close-readiness: the work meets its Agent criteria and the Verification section passes (T-3298, reviewer-judged, T-4156)" and operator ruling T-3986 ("Never vote on what you did not see")
Conclusion: Although static reading of agents/audit/audit.sh and the three bats files matches the T-3298 lock-integrity design, this seat could neither discover and read `.tasks/active/T-3298-*.md` (to check the Agent criteria, Verification section, and restored `## Decisions` heading) nor execute the bats and syntax verification commands at revision `78f5670f4a6d70a93e8f1b35e3d2c94b5ba9cc31`, so AC1 cannot be evaluated here.
Guidance: Reassign to a reviewer seat that can list/read `.tasks/active/T-3298-*.md` (or include the task file path in the brief) and run `bats tests/unit/t3298_audit_lock_integrity.bats`, `bats tests/unit/audit.bats`, `bats tests/unit/audit_flock.bats`, and `bash -n agents/audit/audit.sh` on revision `78f5670f4a6d70a93e8f1b35e3d2c94b5ba9cc31`.

## Counter-search
Searched: agents/audit/audit.sh (lines 1-950), tests/unit/t3298_audit_lock_integrity.bats, tests/unit/audit_flock.bats, tests/unit/audit.bats, tests/unit/t2930_audit_contention_exit_code.bats, .fabric/components/agents-audit-audit.yaml, lib/keylock.py, and 10 candidate `.tasks/active/T-3298-*.md` paths to see if the task file slug could be resolved or if any static defect existed in the lock/watchdog implementation
Found: no static defect in the lock/watchdog code or test files read, and no file-path reference resolving the exact slug of `.tasks/active/T-3298-*.md`; directory listing and command execution are unavailable in this seat

## Change-my-mind
Access to the exact `.tasks/active/T-3298-*.md` file (showing all Agent criteria, the `## Verification` section, and the restored `## Decisions` heading) together with live command execution results for `bats tests/unit/t3298_audit_lock_integrity.bats`, `bats tests/unit/audit.bats`, `bats tests/unit/audit_flock.bats`, and `bash -n agents/audit/audit.sh` on revision `78f5670f4a6d70a93e8f1b35e3d2c94b5ba9cc31`.
===END===

Summary: 0 green, 0 amber, 0 red, 0 escalate, 1 not-evaluated
```
