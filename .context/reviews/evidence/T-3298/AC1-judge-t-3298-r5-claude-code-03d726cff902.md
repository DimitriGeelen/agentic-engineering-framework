===VERDICT===
format: verdict/1
task: T-3298
reviewer: claude-code
round: 1
vote: green
failed: []

## AC1 Close-readiness: Agent criteria met and Verification passes
Vote: green
Evidence: "ok 3 t3298: old bug shape — stale-mtime lock HELD by a live audit is not swept: contender exits 75, no double-hold"
Location: command: timeout 300 bats tests/unit/t3298_audit_lock_integrity.bats
Evidence: "ok 6 t3298: no watchdog sleep survives a normal audit exit"
Location: command: timeout 300 bats tests/unit/t3298_audit_lock_integrity.bats
Evidence: "ok 4 audit.sh: foreground collision exits 75 with stderr message when lock held"
Location: command: timeout 300 bats tests/unit/audit_flock.bats
Evidence: "1..20"
Location: command: timeout 900 bats tests/unit/audit.bats
Evidence: "trap 'kill $! 2>/dev/null; exit 0' TERM"
Location: agents/audit/audit.sh:778
Evidence: "    exec 200>\"$AUDIT_LOCK_FILE\""
Location: agents/audit/audit.sh:707
Evidence: "## Decisions"
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:479
Rule: criterion: "the work meets its Agent criteria and the Verification section passes"
Conclusion: At revision 78f5670f4 all five Verification lines exit 0 under gate semantics (13/13 and 5/5 ok, 0 skips, bash -n clean), audit.bats is 20 ok / 0 not ok / 0 skip, the flock arm never unlinks the lock file, the watchdog kills its own sleep child, and the decision is recorded under ## Decisions, so A1-A5 and the Verification section hold.

## Counter-search
Searched: every rm -f, trap and flock line in agents/audit/audit.sh for an unlink of $AUDIT_LOCK_FILE in the flock arm (lines 699-739 and the body arm 740-871); the fallback arm 873-895; the bats output of all three suites for not ok or # skip; the task headings for the ## Decisions section opencode flagged in attempt 1
Found: the only rm of $AUDIT_LOCK_FILE is in the no-flock fallback arm (stale sweep at line 885, EXIT trap at line 895), which A1 allows; the flock arm removes only the holder record and in-flight markers; no not ok or skip in any suite; ## Decisions is present at line 479 above both decision entries

## Change-my-mind
A run of any Verification line or of tests/unit/audit.bats at 78f5670f4 that prints a not ok or a # skip, or a code path in the flock arm that runs rm on $AUDIT_LOCK_FILE.
===END===

Notes (not part of the vote):
- Verification lines were run with the output paths moved to /tmp/rv3298/ so the producer's /tmp files were left alone: V1-V5 all rc=0.
- The flock arm has been refactored since this task (T-4397 holder/body split, T-4545 $!-based watchdog trap, T-4840). The T-3298 invariants survive: no unlink of the lock path, and the watchdog subshell kills its live sleep tick on TERM.
- Minor, non-blocking: the Recommendation's evidence bullets are stale. They say "audit.bats 10/11" and "0/0 Human ACs", but there are now 20/20 and one reviewer-judged Human AC. The A3 prose says "10 tests" and the suite now has 13. None of this changes the criterion.
