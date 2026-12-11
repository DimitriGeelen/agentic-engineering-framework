# Reviewer evidence — T-1542 AC#1

- dispatch: `judge-t-1542-r5-codex-ffe9afd0e145`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `82c4d7435220f3babae7661ab780a1be50a1adce`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `61abdeacba42b838cdaa0d80503c56eeae041317864f673d796b6ad9ecc02b76`
- result.md sha256: `e20021703980babf088b60f88b30f19078663896c627280acf00ffd4fbe7dbf3`

## The worker's verdict block

```
## AC1 Close-readiness
Vote: not-evaluated
Evidence: "ok 1 upgrade: bare-from-consumer invocation fails fast with copy-pasteable command"
Location: command: cd "$TMPDIR/run" && bats tests/unit/test_upgrade_self_target_guard.bats
Evidence: "ok 4 upgrade: normal invocation (framework repo → external consumer) still works"
Location: command: cd "$TMPDIR/run" && bats tests/unit/test_upgrade_self_target_guard.bats
Evidence: "out=$(bin/fw upgrade --help 2>&1); echo \"$out\" | grep -q \"Sync framework improvements to consumer project\""
Location: .tasks/active/T-1542-fw-upgrade-run-from-inside-a-consumer-pr.md:224
Rule: Close-readiness requires the Agent criteria to be met and the Verification section to pass.
Conclusion: All four regression tests passed in the scratch copy, but I cannot verify the entire Verification section because this review brief explicitly prohibits running fw.
Guidance: Route to a reviewer permitted to execute the remaining bin/fw upgrade --help assertion in an isolated copy and complete the close-readiness evaluation; this is an evaluation limitation, not a finding that the implementation fails.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-1542
reviewer: codex
round: 1
vote: not-evaluated
failed: [1]

## AC1 Close-readiness
Vote: not-evaluated
Evidence: "ok 1 upgrade: bare-from-consumer invocation fails fast with copy-pasteable command"
Location: command: cd "$TMPDIR/run" && bats tests/unit/test_upgrade_self_target_guard.bats
Evidence: "ok 4 upgrade: normal invocation (framework repo → external consumer) still works"
Location: command: cd "$TMPDIR/run" && bats tests/unit/test_upgrade_self_target_guard.bats
Evidence: "out=$(bin/fw upgrade --help 2>&1); echo \"$out\" | grep -q \"Sync framework improvements to consumer project\""
Location: .tasks/active/T-1542-fw-upgrade-run-from-inside-a-consumer-pr.md:224
Rule: Close-readiness requires the Agent criteria to be met and the Verification section to pass.
Conclusion: All four regression tests passed in the scratch copy, but I cannot verify the entire Verification section because this review brief explicitly prohibits running fw.
Guidance: Route to a reviewer permitted to execute the remaining bin/fw upgrade --help assertion in an isolated copy and complete the close-readiness evaluation; this is an evaluation limitation, not a finding that the implementation fails.

## Counter-search
Searched: The task's Verification section, current upgrade implementation, regression test assertions, vendor guard, and initialization guard.
Found: The regression suite passed all four tests, the early collapse guard remains present, and the expected help string exists in source; source presence does not establish that the prohibited CLI invocation passes.

## Change-my-mind
A permitted execution of the exact remaining CLI verification assertion at this revision, together with completion of the Agent-criteria review, would allow a substantive close-readiness verdict.
===END===
```
