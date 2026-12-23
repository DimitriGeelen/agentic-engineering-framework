#!/usr/bin/env bats
# T-5839: the focus-drift gate failed OPEN for the fw spelling of a cross-task commit.
# Reported by 832-Workflow-designer (msg 3bb80c22): with focus T-A, `git commit -m "T-B: x"`
# was refused, but `fw git commit -m "T-B: x"` (the form our own guidance prints) was admitted.
# lib/drift_target.py:_commit_target only read commands whose first word was `git`; the hook
# trusted the helper's empty answer and skipped the regexes that would have matched.
#
# Through the REAL hook, FRAMEWORK_ROOT pinned to this tree (832's note: a test that lifts the
# hook's functions out and inherits a wrong FRAMEWORK_ROOT falls back to the regexes and stays
# green on the bug).

setup() {
    export FW_TEST_SKIP_TASK_CONTEXT_GATE=1
    FRAMEWORK_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    export FRAMEWORK_ROOT
    HOOK="$FRAMEWORK_ROOT/agents/context/check-active-task.sh"
    TEST_ROOT="$(mktemp -d)"
    mkdir -p "$TEST_ROOT/.context/working" "$TEST_ROOT/.tasks/active"
    echo "session_id: S-test" > "$TEST_ROOT/.context/working/session.yaml"
    echo "version: test" > "$TEST_ROOT/.framework.yaml"
    echo "completed: 2026-01-01T00:00:00Z" > "$TEST_ROOT/.context/working/.onboarding-complete"
    printf 'current_task: T-1001\nfocus_session: S-test\npriorities: []\nblockers: []\n' > "$TEST_ROOT/.context/working/focus.yaml"
    for id in T-1001 T-9999; do
        printf -- '---\nid: %s\nname: "test"\nstatus: started-work\nworkflow_type: build\nowner: agent\nhorizon: now\ntags: []\n---\n# %s\n\n## Acceptance Criteria\n### Agent\n- [ ] Real AC one\n' \
            "$id" "$id" > "$TEST_ROOT/.tasks/active/${id}-test.md"
    done
    export PROJECT_ROOT="$TEST_ROOT"
    export CLAUDECODE=1
}

teardown() {
    rm -rf "$TEST_ROOT" 2>/dev/null
}

run_hook() {
    local input
    input=$(python3 -c "import json,sys; print(json.dumps({'tool_name':'Bash','tool_input':{'command':sys.argv[1]}}))" "$1")
    run bash "$HOOK" <<< "$input"
}

passes()  { [ "$status" -eq 0 ] && [[ "$output" != *"FOCUS-DRIFT"* ]]; }
refuses() { [ "$status" -eq 2 ] && [[ "$output" == *"FOCUS-DRIFT"* ]] && [[ "$output" == *"T-9999"* ]]; }

@test "T-5839 control: plain git commit for another task is refused" {
    run_hook 'git commit -m "T-9999: x"'
    refuses
}

@test "T-5839: fw git commit for another task is refused" {
    run_hook 'fw git commit -m "T-9999: x"'
    refuses
}

@test "T-5839: bin/fw git commit for another task is refused" {
    run_hook 'bin/fw git commit -m "T-9999: x"'
    refuses
}

@test "T-5839: .agentic-framework/bin/fw git commit for another task is refused" {
    run_hook '.agentic-framework/bin/fw git commit -m "T-9999: x"'
    refuses
}

@test "T-5839: fw git commit with a git global option for another task is refused" {
    run_hook 'fw git -C . commit -m "T-9999: x"'
    refuses
}

@test "T-5839: cd-prefixed bin/fw git commit for another task is refused" {
    run_hook 'cd /tmp && bin/fw git commit -m "T-9999: x"'
    refuses
}

@test "T-5839 control: fw git commit for the focused task passes" {
    run_hook 'fw git commit -m "T-1001: x"'
    passes
}

@test "T-5839 control: FW_SWITCH_FOCUS=1 fw git commit for another task passes (logged bypass)" {
    run_hook 'FW_SWITCH_FOCUS=1 fw git commit -m "T-9999: x"'
    passes
}

@test "T-5839 control: a mention of fw git commit is data, not a target" {
    run_hook 'echo "fw git commit -m \"T-9999: x\""'
    passes
}

@test "T-5839 control: fw git status (not a commit) passes" {
    run_hook 'fw git status'
    passes
}
