# Reviewer evidence — T-2410 AC#1

- dispatch: `judge-t-2410-r5-codex-e9faae704ed8`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `3a8d93d3a2a010cec6c656a49771241a103782f7`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `460de58959da43d9feb8dfa8896645400d0be3cada8976492873e4c7455ddb0a`
- result.md sha256: `a9978d427e8c7bf58f24bf71a80c723c1e51104e1ab8bcf698e6b0d8605b9a42`

## The worker's verdict block

```
## AC1 Close-readiness
Vote: red
Evidence: "check-active-task matches task IDs only in target-arg positions, not in free-text args"
Location: .tasks/active/T-2410-check-active-task-hook-false-positives-b.md:281
Evidence: "if [[ \"$c\" =~ (^|[[:space:]])(bin/)?fw[[:space:]]+task[[:space:]]+update[[:space:]]+(T-[0-9]+) ]]; then"
Location: agents/context/check-active-task.sh:116
Evidence: "ok 42 blocked message references P-002 policy"
Location: command: cd "$TMPDIR/run" && bash -n agents/context/check-active-task.sh && bash -n agents/context/lib/safe-commands.sh && bats tests/unit/check_active_task_fp_fix.bats tests/unit/check_active_task_memory_exempt.bats tests/unit/check_active_task_switch_focus.bats tests/integration/check_active_task.bats
Rule: Close-readiness requires the work to meet its Agent criteria and pass Verification, including matching task IDs only in target arguments.
Conclusion: Both syntax checks and all 42 tests passed without skips, but an independent hook probe confirmed that a task ID inside quoted echo text still triggers focus-drift, violating the first Agent criterion.
Guidance: Make drift-target extraction distinguish executable command arguments from quoted prose, and add a regression covering echo "example fw task update T-1200 --status started-work" while focused on T-1100; this harmless command returned exit 2 with “Action target: T-1200”, whereas replacing T-1200 with OTHER returned exit 0.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-2410
reviewer: codex
round: 1
vote: red
failed: [1]

## AC1 Close-readiness
Vote: red
Evidence: "check-active-task matches task IDs only in target-arg positions, not in free-text args"
Location: .tasks/active/T-2410-check-active-task-hook-false-positives-b.md:281
Evidence: "if [[ \"$c\" =~ (^|[[:space:]])(bin/)?fw[[:space:]]+task[[:space:]]+update[[:space:]]+(T-[0-9]+) ]]; then"
Location: agents/context/check-active-task.sh:116
Evidence: "ok 42 blocked message references P-002 policy"
Location: command: cd "$TMPDIR/run" && bash -n agents/context/check-active-task.sh && bash -n agents/context/lib/safe-commands.sh && bats tests/unit/check_active_task_fp_fix.bats tests/unit/check_active_task_memory_exempt.bats tests/unit/check_active_task_switch_focus.bats tests/integration/check_active_task.bats
Rule: Close-readiness requires the work to meet its Agent criteria and pass Verification, including matching task IDs only in target arguments.
Conclusion: Both syntax checks and all 42 tests passed without skips, but an independent hook probe confirmed that a task ID inside quoted echo text still triggers focus-drift, violating the first Agent criterion.
Guidance: Make drift-target extraction distinguish executable command arguments from quoted prose, and add a regression covering echo "example fw task update T-1200 --status started-work" while focused on T-1100; this harmless command returned exit 2 with “Action target: T-1200”, whereas replacing T-1200 with OTHER returned exit 0.

## Counter-search
Searched: The four Verification suites, drift-target extraction, bootstrap exemptions, and paired hook probes in a scratch copy.
Found: All 42 tests passed; the original inception --rationale case also returned exit 0, but quoted command-shaped prose still produced a false target and blocked execution.

## Change-my-mind
The quoted echo probe returns exit 0, actual updates targeting another task still trigger focus-drift, and all four Verification suites continue passing without skips.
===END===
```
