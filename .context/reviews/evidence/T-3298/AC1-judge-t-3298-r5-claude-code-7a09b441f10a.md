===VERDICT===
format: verdict/1
task: T-3298
reviewer: reviewer-judge-t-3298-r5-claude-code-7a09b441f10a:claude-code
round: 1
vote: green
failed: []

## AC1 Close-readiness: Agent criteria met and Verification passes
Vote: green
Evidence: "ok 3 t3298: old bug shape — stale-mtime lock HELD by a live audit is not swept: contender exits 75, no double-hold"
Location: command: timeout 300 bats tests/unit/t3298_audit_lock_integrity.bats
Evidence: "ok 6 t3298: no watchdog sleep survives a normal audit exit"
Location: command: timeout 300 bats tests/unit/t3298_audit_lock_integrity.bats
Evidence: "ok 5 audit.sh: cron-mode (--quiet) collision exits 75 silently when lock held"
Location: command: timeout 300 bats tests/unit/audit_flock.bats
Evidence: "ok 20 T-3328 control: stubbed exit 0 passes"
Location: command: timeout 900 bats tests/unit/audit.bats
Evidence: "# T-3298 / OBS-308: the flock arm must NEVER unlink $AUDIT_LOCK_FILE. flock"
Location: agents/audit/audit.sh:650
Evidence: "trap 'kill $! 2>/dev/null; exit 0' TERM"
Location: agents/audit/audit.sh:778
Evidence: "trap \"kill $AUDIT_TIMEOUT_PID 2>/dev/null\" EXIT"
Location: agents/audit/audit.sh:846
Evidence: "### 2026-09-06 — Lock fix shape: no-unlink in place, not keylock.sh migration"
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:486
Rule: criterion: "the work meets its Agent criteria and the Verification section passes"
Conclusion: At revision 6a15a8496 every Verification line passes when re-run by this reviewer (13/13 and 5/5 ok with 0 skips, bash -n exit 0), the flock arm's EXIT trap only reaps the watchdog and never unlinks the lock, the watchdog kills its live sleep child, the decision is recorded with Chose/Why/Rejected, and audit.bats passes 20/20, so A1-A5 and the Verification section are met.

## Counter-search
Searched: every flock/trap/rm/sleep line in agents/audit/audit.sh for an unlink route left in the flock arm; the skip count in both bats outputs; audit.bats (A4) re-run on its now-hermetic fixtures; the task file for the Decisions record that A1 requires
Found: the only rm of the lock file is in the no-flock fallback arm (lines 885, 896), where unlink is the release mechanism; 0 skips; audit.bats 20/20 ok; the decision entries sit under the Recommendation section rather than a separate "## Decisions" heading (cosmetic, the content A1 asks for is there)

## Change-my-mind
A re-run of the Verification lines at 6a15a8496 that gives a "not ok" or "# skip", or an rm of $AUDIT_LOCK_FILE reachable from the flock arm (lines 699-870) of agents/audit/audit.sh.
===END===

Notes: the dispatch header said T-3580, but the brief's criteria, paths and commands are all T-3298, so I reviewed T-3298.
The Prevention text says "(10 tests)" for the new suite, but it now has 13 tests. That number is stale prose and does not affect the verdict.
