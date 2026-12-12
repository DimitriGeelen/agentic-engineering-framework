===VERDICT===
format: verdict/1
task: T-2410
reviewer: claude-code
round: 1
vote: green
failed: []

## AC1 Close-readiness: Agent criteria met and Verification passes
Vote: green
Evidence: "== tests/unit/check_active_task_fp_fix.bats rc=0 ok=7 notok=0 skip=0"
Location: command: for t in <4 Verification suites + t5722>; do out=$(timeout 900 bats $t 2>&1); echo "== $t rc=$? ok=... notok=... skip=..."; done
Evidence: "== tests/unit/check_active_task_memory_exempt.bats rc=0 ok=6 notok=0 skip=0"
Location: command: timeout 900 bats tests/unit/check_active_task_memory_exempt.bats
Evidence: "== tests/unit/check_active_task_switch_focus.bats rc=0 ok=9 notok=0 skip=0"
Location: command: timeout 900 bats tests/unit/check_active_task_switch_focus.bats
Evidence: "== tests/integration/check_active_task.bats rc=0 ok=20 notok=0 skip=0"
Location: command: timeout 900 bats tests/integration/check_active_task.bats
Evidence: "== tests/unit/t5722_focus_drift_executed_words.bats rc=0 ok=22 notok=0 skip=0"
Location: command: timeout 900 bats tests/unit/t5722_focus_drift_executed_words.bats
Evidence: "rc=0"
Location: command: bash -n agents/context/check-active-task.sh; echo rc=$?; bash -n agents/context/lib/safe-commands.sh; echo rc=$?
Evidence: "rc=0 :: echo \"example fw task update T-1200 --status started-work\""
Location: command: hook probe (temp project, focus T-9999 work-completed, CLAUDECODE=1) piping {"tool_name":"Bash",...} into agents/context/check-active-task.sh
Evidence: "rc=2 :: fw task update T-1200 --status started-work"
Location: command: same hook probe
Evidence: "rc=2 :: fw upstream pin x"
Location: command: same hook probe
Evidence: "rc=0 :: fw upstream status"
Location: command: same hook probe
Evidence: "rc=2 :: echo x > /tmp/zz --help"
Location: command: same hook probe
Evidence: "if [[ \"$BASH_CMD\" =~ (^|[[:space:]])(--help|--version)([[:space:]]|$) ]]; then"
Location: agents/context/check-active-task.sh:267
Rule: criterion: "the work meets its Agent criteria and the Verification section passes"
Conclusion: All six Verification lines pass at e3a4c6a68 with 0 not-ok and 0 skip (7 + 35 existing = 6+9+20), and live probes confirm each Agent criterion (rationale-id not a target, upstream read verbs and --help exempt, mutating upstream pin and real writes still refused) plus the closure of codex's prior red, so the task is close-ready.

## Counter-search
Searched: codex's prior red probe (quoted `fw task update` inside echo); --help leak paths (write redirect plus --help, quoted --help in git commit, `fw task update T-1200 --status work-completed --help`); update-task.sh and bin/fw for whether --help could still execute a mutation
Found: codex probe now exits 0 while the real cross-task update exits 2; write+--help and quoted --help are refused (T-3231 narrowing at check-active-task.sh:267-274); `fw task update ... --help` is exempt but update-task.sh:2145 prints usage and exits 0 and bin/fw:1514 treats any -h/--help as a non-mutating help query, so no mutation runs

## Change-my-mind
Any Verification suite reporting a `not ok` or `# skip` at this revision, or a command that the hook exempts via --help/upstream that actually mutates task state or files.
===END===

Notes: probe temp project left at /tmp/t2410probe.* (outside repo; removal blocked by sandbox safety check). Residual, out of scope: a non-fw command with no write pattern that writes internally (e.g. a script) can still be exempted by appending --help; that is T-3231's surface, not this task's criterion.
