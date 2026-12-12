===VERDICT===
format: verdict/1
task: T-2410
reviewer: reviewer-judge-t-2410-r5-claude-code-26ec0c01ed7f:claude-code
round: 3
vote: red
failed: [1]

## AC1 Close-readiness: Agent criteria met and Verification passes
Vote: red
Evidence: "tests/integration/check_active_task.bats rc=0 ok=20 notok=0 skip=0"
Location: command: for f in tests/unit/check_active_task_fp_fix.bats tests/unit/check_active_task_memory_exempt.bats tests/unit/check_active_task_switch_focus.bats tests/integration/check_active_task.bats; do timeout 900 bats $f; done
Evidence: "rc=0 :: timeout 60 bin/fw task update T-1200 --status work-completed :: "
Location: command: printf '{"tool_name":"Bash","tool_input":{"command":"timeout 60 bin/fw task update T-1200 --status work-completed"}}' | PROJECT_ROOT=<tmp root, focus T-1100, T-1100 and T-1200 started-work with context and ACs> CLAUDECODE=1 bash agents/context/check-active-task.sh
Evidence: "rc=0 :: if true; then bin/fw task update T-1200 --status x; fi :: "
Location: command: same harness, current hook at 8527edf43
Evidence: "rc=0 :: { bin/fw task update T-1200 --status x; } :: "
Location: command: same harness, current hook at 8527edf43
Evidence: "rc=0 :: timeout 60 git commit -m 'T-1200: x' :: "
Location: command: same harness, current hook at 8527edf43
Evidence: "rc=2 :: timeout 60 bin/fw task update T-1200 --status work-completed :: Action targets a different task"
Location: command: same harness against git archive 34a24ed11~1 (hook before T-5722)
Evidence: "The arguments of any other command are data and are not read."
Location: lib/drift_target.py:19
Rule: criterion: "the work meets its Agent criteria" — Agent AC#1 "check-active-task matches task IDs only in target-arg positions, not in free-text args", which requires a real target id to still be matched, and the criterion's own evidence that real cross-task commands "still refuse"
Conclusion: The four verification suites pass, but the T-5722/T-5745 remediation recorded under this criterion now lets real cross-task mutations through when they sit under `timeout`, `xargs`, `stdbuf`, `find -exec`, `if … then` or `{ … }`, which the pre-T-5722 hook refused, so task ids in real target positions are no longer matched and Agent AC#1 is not met.
Guidance: Fix lib/drift_target.py so it fails closed, not open. Treat shell reserved words (if/then/elif/else/while/until/do/!/{) as prefixes rather than commands. Add timeout (duration plus -s/-k values), xargs, stdbuf, nohup-style runners and find -exec/-execdir to the wrapper model. Safer still: when the old regex matches and the parser reports no target, refuse unless every matched occurrence sits inside a quoted or data span. Pin `timeout 60 bin/fw task update T-OTHER …`, `if true; then bin/fw task update T-OTHER …; fi`, `{ bin/fw task update T-OTHER …; }`, `xargs bin/fw task update T-OTHER` and `timeout 60 git commit -m 'T-OTHER: x'` as refusing CONTROL cases in tests/unit/t5722_focus_drift_executed_words.bats, then re-run bin/fw reviewer judge T-2410.

## Counter-search
Searched: re-ran all four Verification suites plus t5722_focus_drift_executed_words.bats (32 ok); re-ran both codex probes from attempts 1 and 2, the --rationale case and the upstream --help/status/list/pin cases; probed env/sudo/nohup/time/VAR=, bash -c, sh -c, `;`, `&&`, `$( )`, a second -m and --task mentioned inside prose; ran the hook from before T-5722 on the same inputs
Found: every verification suite passes with 0 skip; every codex probe and the --rationale case exit 0; upstream read verbs exit 0 and `upstream pin` refuses; modelled wrappers and `bash -c` still refuse; only unmodelled runners and compound-command keywords fail open, and the old hook refused all of them

## Change-my-mind
The five commands listed in Guidance each exit 2 with "Action targets a different task" under a T-1100 focus with a started-work T-1200, while the four Verification suites still pass.
===END===

Notes (free):
- Probe harness: temp PROJECT_ROOT (/tmp/t2410probe.*) with .framework.yaml pointing at this repo, focus.yaml current_task T-1100,
  T-1100 and T-1200 stubs at status started-work with full Context and a real Agent AC (otherwise G-020/context gates mask the drift gate),
  T-9999 at work-completed for the case-2 probes. Hook driven with {"tool_name":"Bash","tool_input":{"command":...}} on stdin, CLAUDECODE=1.
- Also fails open: `stdbuf -oL bin/fw task update T-1200 …` and `find . -maxdepth 0 -exec bin/fw task update T-1200 … \;`.
- Residual false positive, deliberate and documented: a heredoc body that mentions `fw task update T-OTHER` is refused because heredocs fall back to the old regex
  (lib/drift_target.py:22-24, FAIL-CLOSED test). That is acceptable fail-closed behaviour and is not why this vote is red.
- The focus-drift gate is governance, not a hard security boundary (an agent can re-focus), but this run is rung 5 (security), and the remediation
  loosened the gate past what the criterion's evidence claims ("Real cross-task commands still refuse").
- The Recommendation's line refs (check-active-task.sh:69-79, safe-commands.sh:100-114) are stale; the code now sits at :242-275 and :2031. Not part of the criterion.
