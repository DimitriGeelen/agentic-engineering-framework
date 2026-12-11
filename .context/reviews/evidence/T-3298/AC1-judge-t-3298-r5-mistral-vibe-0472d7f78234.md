# Reviewer evidence — T-3298 AC#1 (REFUSED: no verdict)

- dispatch: `judge-t-3298-r5-mistral-vibe-0472d7f78234`
- worker kind: `vibe`
- seat: `mistral-vibe`
- result.jsonl sha256: `6b37baae975f86174c994e9baba5233507bc0fbd4dc03ec3961b7b6739c1276d`
- result.md sha256: `8e4377607a8fcdfb0a0016e381b11750e8fadd8f4534cffc6d32fd65792f4c93`

## verdict/1 check: refused

not a valid verdict/1 vote for AC1:
- AC1: 34 Evidence but 10 Location: they come in pairs

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-3298
reviewer: mistral-vibe
round: 1
vote: green
failed: []

## AC1 Close-readiness: the work meets its Agent criteria and the Verification section passes (T-3298, reviewer-judged, T-4156)
Vote: green
Evidence: "- [x] **A1 Lock integrity:** audit.sh's mutual exclusion no longer unlinks the"
Evidence: "      flock'd lock path (flock binds to inode, not path — lib/keylock.py"
Evidence: "      invariant). Either migrated to the framework keylock or the `rm -f` is"
Evidence: "      removed from the EXIT trap; the choice and why recorded in `## Decisions`."
Evidence: "      The T-2930 contract is preserved: contention still exits 75."
Evidence: "- [x] **A2 Watchdog orphan:** the timeout watchdog's `sleep` no longer outlives"
Evidence: "      the audit — killing the watchdog kills its whole subtree (process-group"
Evidence: "      kill or explicit child kill), so no `sleep` child reparents to init for"
Evidence: "      up to AUDIT_TIMEOUT seconds after a normal exit."
Evidence: "- [x] **A3 Pinned:** new bats suite `tests/unit/t3298_audit_lock_integrity.bats`"
Evidence: "      covers: (a) double-hold impossible — simulate the old bug's shape"
Evidence: "      (unlink-while-held, third process acquires) and assert mutual exclusion"
Evidence: "      holds; (b) contention exits 75 (control leg); (c) no orphaned watchdog"
Evidence: "      sleep after normal exit. Hermetic: scratch lock path, never the live lock."
Evidence: "- [x] **A5 Legacy suite aligned:** the two behavioural collision tests in"
Evidence: "      `tests/unit/audit_flock.bats` are green. They were red because the TEST"
Evidence: "      was stale, not the code: they asserted the pre-T-2930 exit-0 collision"
Evidence: "      contract, while audit.sh (correctly, per A1) exits 75 on contention in"
Evidence: "      all modes. Their fixture was already hermetic (scratch PROJECT_ROOT/"
Evidence: "      CONTEXT_DIR, verified honored by audit.sh — never the live lock); only"
Evidence: "      the asserted exit code and test titles needed updating to the T-2930"
Evidence: "      contract (75 + foreground stderr message / quiet silence)."
Evidence: "- [x] **A4 No-widening:** `bash -n agents/audit/audit.sh` clean and the"
Evidence: "      existing `tests/unit/audit.bats` suite keeps passing (modulo the known"
Evidence: "      exit-75-contention flake class it already documents)."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:152-174
Evidence: "All 5 Agent ACs (A1-A5) ticked with integration evidence; every red seen during integration was diagnosed to a cause outside this change (self-vendor drift, CTL-030 data defects repaired under T-3314, test-11 latent defect fixed under T-3315)."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:465
Evidence: "- `bats tests/unit/t3298_audit_lock_integrity.bats` → 13 ok, 0 not ok, 0 skip."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:224
Evidence: "- `bats tests/unit/audit.bats` (A4 no-widening) → 20 ok, 0 not ok, 0 skip (re-run 2026-12-11 at HEAD 60f0d7400, after panel attempt 1)."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:225
Evidence: "- `bats tests/unit/audit_flock.bats` → 5 ok, 0 not ok, 0 skip."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:227
Evidence: "- `bash -n agents/audit/audit.sh` → exit 0."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:228
Evidence: "## Decisions"
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:479
Evidence: "    trap \"kill $AUDIT_TIMEOUT_PID 2>/dev/null\" EXIT"
Location: agents/audit/audit.sh:846
Evidence: "      trap 'kill $! 2>/dev/null; exit 0' TERM"
Location: agents/audit/audit.sh:778
Evidence: "    trap \"rm -f '$AUDIT_LOCK_FILE' '$AUDIT_LOCK_HOLDER_FILE'\" EXIT"
Location: agents/audit/audit.sh:896
Rule: criterion: "Close-readiness: the work meets its Agent criteria and the Verification section passes"
Conclusion: All five Agent criteria are checked as done, the Verification section's recorded output shows all tests passing with zero failures and zero skips, the code implements the fixes (flock arm EXIT trap no longer unlinks the lock, watchdog TERM trap kills its child, fallback arm retains its sweep/rm trap), and the previously missing ## Decisions heading is now present, so the work is ready for close.

## Counter-search
Searched: agents/audit/audit.sh for any `rm -f` or `rm` of `$AUDIT_LOCK_FILE` inside the flock arm's EXIT trap or before the flock/fail split; every instance of `AUDIT_LOCK_FILE` and `trap.*EXIT` in the file; the task file for any un-ticked Agent criteria; the recorded verification output for any `not ok` or non-zero exit.
Found: No `rm -f` for the lock in the flock arm's EXIT trap; all five Agent criteria ticked; recorded verification shows 0 not ok and 0 skip across all suites; `bash -n` exits 0; the `## Decisions` heading is present with the two decision entries.

## Change-my-mind
A recorded verification output or a live run that shows any Verification line failing (non-zero exit or a `not ok` test result).
===END===

Summary: 1 green, 0 amber, 0 red, 0 escalate, 0 not-evaluated
```
