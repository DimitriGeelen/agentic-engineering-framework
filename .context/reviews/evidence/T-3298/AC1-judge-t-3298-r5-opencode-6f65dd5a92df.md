# Reviewer evidence — T-3298 AC#1

- dispatch: `judge-t-3298-r5-opencode-6f65dd5a92df`
- worker kind: `opencode` (vendor `zai`, model `zai-coding-plan/glm-5.4`)
- seat: `opencode`
- reviewed revision: `85d49ead02517e90abf28a81f76c1c37472d2085`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `a84d824471dd28b9761006bad131be2565251afd15a37d299787faf8083044d9`
- result.md sha256: `7f528f0295c1f2a1c1638604c99423966e638e5898e3e419fb877047c3ff8f89`

## The worker's verdict block

```
## AC1 Close-readiness: the work meets its Agent criteria and the Verification section passes
Vote: amber
Evidence: "the choice and why recorded in `## Decisions`."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:155
Evidence: "## Recommendation"
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:433
Evidence: "<!-- Record decisions ONLY when choosing between alternatives."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:477
Evidence: "### 2026-09-06 — Lock fix shape: no-unlink in place, not keylock.sh migration"
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:486
Evidence: "## Decisions"
Location: .tasks/templates/default.md:329
Evidence: "bash -n exit=0"
Location: command: bash -n agents/audit/audit.sh; echo "bash -n exit=$?"
Evidence: "tests/unit/t3298_audit_lock_integrity.bats:13"
Location: command: grep -c '^@test' tests/unit/t3298_audit_lock_integrity.bats tests/unit/audit_flock.bats
Rule: criterion Close-readiness, first clause (the work meets its Agent criteria), applied to Agent AC A1's record clause (the choice and why recorded in ## Decisions)
Conclusion: A1 asks for the choice and why under `## Decisions`, but the task file has no such heading and both decision entries sit under `## Recommendation` at line 433, so the Agent criteria are not met as written and this criterion cannot be green.
Guidance: Needed before this can be green: (1) restore the `## Decisions` heading directly above the comment at task line 477, so the two entries (486 lock-fix shape, 504 watchdog-fix shape) sit under it as .tasks/templates/default.md:329 lays out. The choice and why are themselves recorded (Chose/Why/Rejected), so this is a one-line placement fix, not a missing record.
  (2) NOT ATTESTED BY THIS SEAT. Verification lines 1-4 (the two bats suites and their skip checks) were not executed: this session is read-only (plan mode, commands may only inspect), so the export could not be copied to $TMPDIR and bats could not run. A seat that can run bats must see `t3298_audit_lock_integrity.bats` and `audit_flock.bats` pass with 0 `not ok` and 0 `# skip`, and must confirm audit.bats for A4. This amber makes no claim either way on those lines and does not rely on the producer's recorded 13 ok / 5 ok.
  What this seat did see, all read-only: `bash -n agents/audit/audit.sh` exits 0 (Verification line 5); the suite files hold 13 and 5 @test blocks, matching the recorded counts; the assertions of the six source-level tests (t3298 tests 8, 9 and 13; audit_flock tests 1, 2 and 3) hold under my own greps; the only two rm -f of the lock path (audit.sh 885 and 896) are inside the no-flock fallback arm and the flock arm's EXIT trap (846) reaps only the watchdog (A1 code half); the watchdog TERM trap (778) kills $! after the no-op fork at 776 (A2, static only); the t3298 suite is hermetic (scratch $BATS_TEST_TMPDIR/proj, never the live lock) and covers a/b/c (A3).
  Not seen: the 12 behavioural tests (t3298 1-7 and 10-12, audit_flock 4-5) passing, and audit.bats passing.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-3298
reviewer: rung-5-panel:opencode
round: 1
vote: amber
failed: [1]

## AC1 Close-readiness: the work meets its Agent criteria and the Verification section passes
Vote: amber
Evidence: "the choice and why recorded in `## Decisions`."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:155
Evidence: "## Recommendation"
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:433
Evidence: "<!-- Record decisions ONLY when choosing between alternatives."
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:477
Evidence: "### 2026-09-06 — Lock fix shape: no-unlink in place, not keylock.sh migration"
Location: .tasks/active/T-3298-auditsh-unlinks-the-flockd-lock-file-in-.md:486
Evidence: "## Decisions"
Location: .tasks/templates/default.md:329
Evidence: "bash -n exit=0"
Location: command: bash -n agents/audit/audit.sh; echo "bash -n exit=$?"
Evidence: "tests/unit/t3298_audit_lock_integrity.bats:13"
Location: command: grep -c '^@test' tests/unit/t3298_audit_lock_integrity.bats tests/unit/audit_flock.bats
Rule: criterion Close-readiness, first clause (the work meets its Agent criteria), applied to Agent AC A1's record clause (the choice and why recorded in ## Decisions)
Conclusion: A1 asks for the choice and why under `## Decisions`, but the task file has no such heading and both decision entries sit under `## Recommendation` at line 433, so the Agent criteria are not met as written and this criterion cannot be green.
Guidance: Needed before this can be green: (1) restore the `## Decisions` heading directly above the comment at task line 477, so the two entries (486 lock-fix shape, 504 watchdog-fix shape) sit under it as .tasks/templates/default.md:329 lays out. The choice and why are themselves recorded (Chose/Why/Rejected), so this is a one-line placement fix, not a missing record.
  (2) NOT ATTESTED BY THIS SEAT. Verification lines 1-4 (the two bats suites and their skip checks) were not executed: this session is read-only (plan mode, commands may only inspect), so the export could not be copied to $TMPDIR and bats could not run. A seat that can run bats must see `t3298_audit_lock_integrity.bats` and `audit_flock.bats` pass with 0 `not ok` and 0 `# skip`, and must confirm audit.bats for A4. This amber makes no claim either way on those lines and does not rely on the producer's recorded 13 ok / 5 ok.
  What this seat did see, all read-only: `bash -n agents/audit/audit.sh` exits 0 (Verification line 5); the suite files hold 13 and 5 @test blocks, matching the recorded counts; the assertions of the six source-level tests (t3298 tests 8, 9 and 13; audit_flock tests 1, 2 and 3) hold under my own greps; the only two rm -f of the lock path (audit.sh 885 and 896) are inside the no-flock fallback arm and the flock arm's EXIT trap (846) reaps only the watchdog (A1 code half); the watchdog TERM trap (778) kills $! after the no-op fork at 776 (A2, static only); the t3298 suite is hermetic (scratch $BATS_TEST_TMPDIR/proj, never the live lock) and covers a/b/c (A3).
  Not seen: the 12 behavioural tests (t3298 1-7 and 10-12, audit_flock 4-5) passing, and audit.bats passing.

## Counter-search
Searched: the task file for any `## Decisions` heading (grep -n '^## ' gives Context 129, Acceptance Criteria 148, Verification 229, RCA 352, Evolution 409, Recommendation 433, Decision 517, Updates 527), the template for where that heading normally sits (default.md 329), and audit.sh for every rm of the lock path and for the flock arm's EXIT trap
Found: no `## Decisions` heading in the task file; both decision entries are inside the Recommendation section. The decision content is present and complete (486-515), which is why this is amber and not red. The code half of A1 holds as far as reading shows. The behavioural test runs could not be searched (bats not executable here). Outside this criterion's literal and not a basis for the vote: `## Evolution` (task file 409-431) is template-only for an arc-tagged build task, and the RCA still says the suite has 10 tests where it has 13.

## Change-my-mind
A `## Decisions` heading in the task file above line 477 (or the operator ruling that A1's record clause is met by the entries under `## Recommendation`), together with a run of the two bats suites showing 0 `not ok` and 0 `# skip`.
===END===
Summary: 0 green, 1 amber, 0 red, 0 escalate, 0 not-evaluated
```
