# Reviewer evidence — T-3298 AC#1

- dispatch: `judge-t-3298-r5-codex-3eb04264babf`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `6a15a8496aaf3c3a1674f98c0d18d49c445ee608`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `22f87c7164d98689e30eaf672954e6ad9cc78bd48506b68baef4f1d650a2dbbf`
- result.md sha256: `e826df5b743b672d3918f2e4cdf447b8b3b6dd613b5f75d503aa03e35ec7c81a`

## The worker's verdict block

```
## AC1 Close-readiness
Vote: not-evaluated
Evidence: "bash: line 1: /tmp/.t3298-bats.out: Read-only file system"
Location: command: timeout 300 bats tests/unit/t3298_audit_lock_integrity.bats > /tmp/.t3298-bats.out 2>&1 && ! grep -q "^not ok" /tmp/.t3298-bats.out
Evidence: "ok 3 t3298: old bug shape — stale-mtime lock HELD by a live audit is not swept: contender exits 75, no double-hold"
Location: command: cat "$TMPDIR/reviewer-tests.out"
Evidence: "ok 6 t3298: no watchdog sleep survives a normal audit exit"
Location: command: cat "$TMPDIR/reviewer-tests.out"
Evidence: "ok 38 T-3328 control: stubbed exit 0 passes"
Location: command: cat "$TMPDIR/reviewer-tests.out"
Evidence: (no output)
Location: command: cd "$TMPDIR/run" && bash -n agents/audit/audit.sh
Rule: Close-readiness requires the Agent criteria to be met and the Verification section to pass; sandbox inability requires not-evaluated.
Conclusion: All 38 tests across the three relevant suites passed without skips in the scratch copy, but the literal Verification section could not complete because its hardcoded output path is read-only.
Guidance: Re-run all five Verification lines from task lines 346–350 in an environment permitting writes to /tmp/.t3298-bats.out and /tmp/.t3298-flock.out; no implementation failure was observed.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-3298
reviewer: codex
round: 1
vote: not-evaluated
failed: [1]

## AC1 Close-readiness
Vote: not-evaluated
Evidence: "bash: line 1: /tmp/.t3298-bats.out: Read-only file system"
Location: command: timeout 300 bats tests/unit/t3298_audit_lock_integrity.bats > /tmp/.t3298-bats.out 2>&1 && ! grep -q "^not ok" /tmp/.t3298-bats.out
Evidence: "ok 3 t3298: old bug shape — stale-mtime lock HELD by a live audit is not swept: contender exits 75, no double-hold"
Location: command: cat "$TMPDIR/reviewer-tests.out"
Evidence: "ok 6 t3298: no watchdog sleep survives a normal audit exit"
Location: command: cat "$TMPDIR/reviewer-tests.out"
Evidence: "ok 38 T-3328 control: stubbed exit 0 passes"
Location: command: cat "$TMPDIR/reviewer-tests.out"
Evidence: (no output)
Location: command: cd "$TMPDIR/run" && bash -n agents/audit/audit.sh
Rule: Close-readiness requires the Agent criteria to be met and the Verification section to pass; sandbox inability requires not-evaluated.
Conclusion: All 38 tests across the three relevant suites passed without skips in the scratch copy, but the literal Verification section could not complete because its hardcoded output path is read-only.
Guidance: Re-run all five Verification lines from task lines 346–350 in an environment permitting writes to /tmp/.t3298-bats.out and /tmp/.t3298-flock.out; no implementation failure was observed.

## Counter-search
Searched: Lock-file removal sites, flock and fallback branches, watchdog signal handling, regression-test negative controls, recorded Decisions, and the general audit suite.
Found: Lock removal is confined to the fallback branch; the watchdog kills its active sleep child; focused and general suites completed successfully, but the literal verification command encountered a sandbox restriction.

## Change-my-mind
All five literal Verification lines exiting zero in a writable verification environment, together with the observed passing suites, would support green.
===END===
```
