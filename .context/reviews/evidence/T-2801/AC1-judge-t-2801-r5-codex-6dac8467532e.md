# Reviewer evidence — T-2801 AC#1

- dispatch: `judge-t-2801-r5-codex-6dac8467532e`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `dbd611eefcefb1d4dc3c6920b2b2caed6aaeff7f`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `8fad8d7bc756efb83747ee94184a658f81de0e16cb86c5400086a3e583fc2355`
- result.md sha256: `bd4ca4088df2cb1b78fdd878c2c3018381e5b1eb05458f7b68cb4f26f0c8ccca`

## The worker's verdict block

```
## AC1 Close-readiness
Vote: not-evaluated
Evidence: "ok 13 propagates the CLI's exit code"
Location: command: cd "$TMPDIR/run" && bats tests/unit/fw_router.bats
Evidence: "ok 1 router refuses to route into a vendor marked incomplete"
Location: command: cd "$TMPDIR/run" && bats --filter "router refuses|without the marker|incomplete vendor with no global" tests/unit/fw_init_atomic.bats
Evidence: (no output)
Location: command: cd "$TMPDIR/run" && bash -n lib/init.sh && bash -n bin/fw-router && cmp -s lib/init.sh .agentic-framework/lib/init.sh && cmp -s bin/fw-router .agentic-framework/bin/fw-router
Evidence: "    run \"$(FW)\" init \"$proj\" --provider claude --no-first-run"
Location: tests/unit/fw_init_atomic.bats:268
Rule: The work meets its Agent criteria and the Verification section passes; unavailable verification must receive not-evaluated.
Conclusion: All 13 router tests, three marker-routing tests, syntax checks and vendored parity passed independently, but full close-readiness remains unverified because the required end-to-end suites execute fw and bootstrap commits, which this review brief prohibits.
Guidance: Assign verification to a reviewer permitted to run the complete Verification section in an isolated copy, including interrupted-init recovery and clean-init tests; the producer's recorded results were not treated as independently verified evidence.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-2801
reviewer: codex
round: 1
vote: not-evaluated
failed: [1]

## AC1 Close-readiness
Vote: not-evaluated
Evidence: "ok 13 propagates the CLI's exit code"
Location: command: cd "$TMPDIR/run" && bats tests/unit/fw_router.bats
Evidence: "ok 1 router refuses to route into a vendor marked incomplete"
Location: command: cd "$TMPDIR/run" && bats --filter "router refuses|without the marker|incomplete vendor with no global" tests/unit/fw_init_atomic.bats
Evidence: (no output)
Location: command: cd "$TMPDIR/run" && bash -n lib/init.sh && bash -n bin/fw-router && cmp -s lib/init.sh .agentic-framework/lib/init.sh && cmp -s bin/fw-router .agentic-framework/bin/fw-router
Evidence: "    run \"$(FW)\" init \"$proj\" --provider claude --no-first-run"
Location: tests/unit/fw_init_atomic.bats:268
Rule: The work meets its Agent criteria and the Verification section passes; unavailable verification must receive not-evaluated.
Conclusion: All 13 router tests, three marker-routing tests, syntax checks and vendored parity passed independently, but full close-readiness remains unverified because the required end-to-end suites execute fw and bootstrap commits, which this review brief prohibits.
Guidance: Assign verification to a reviewer permitted to run the complete Verification section in an isolated copy, including interrupted-init recovery and clean-init tests; the producer's recorded results were not treated as independently verified evidence.

## Counter-search
Searched: Agent criteria, Verification commands, lib/init.sh marker creation and removal, initialized-project guard, router refusal logic, and interrupted-init regression tests.
Found: Both reported fixes are present in source, and permitted router checks passed; the remaining required suites invoke prohibited operations, and case 7 additionally uses pkill, also prohibited by this brief.

## Change-my-mind
An independent run of every Verification command against this revision in an authorized isolated environment, with successful end-to-end recovery and clean-init results, would permit a completed close-readiness judgment.
===END===
```
