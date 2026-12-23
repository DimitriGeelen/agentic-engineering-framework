#!/usr/bin/env bats
# T-5845: an ssh remote command is a drift target. ssh joins the words after the host and runs
# them in the remote shell exactly as `sh -c` runs its string; the host can be this machine or a
# pool worker on the same repo. Reported by 832-Workflow-designer (msg 9a1d1c13, their T-1906).
# Before: `ssh host "cd /x && fw task update T-B …"` gave no target (one word, never parsed) and
# the hook admitted it. Through the REAL hook, FRAMEWORK_ROOT pinned to this tree.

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

@test "T-5845: ssh host \"cd /x && fw task update T-other\" is refused" {
    run_hook 'ssh pool-w2 "cd /opt/x && fw task update T-9999 --status started-work"'
    refuses
}

@test "T-5845: ssh with -p and -i before the host, unquoted remote fw task update, is refused" {
    run_hook 'ssh -p 22 -i key pool-w2 fw task update T-9999 --status started-work'
    refuses
}

@test "T-5845: ssh -o opt host \"fw context add-learning … --task T-other\" is refused" {
    run_hook "ssh -o BatchMode=yes pool-w2 \"fw context add-learning 'x' --task T-9999\""
    refuses
}

@test "T-5845: ssh host \"git commit -m 'T-other: x'\" is refused" {
    run_hook "ssh pool-w2 \"git commit -m 'T-9999: x'\""
    refuses
}

@test "T-5845: joined option form ssh -p22 host \"fw task update T-other\" is refused" {
    run_hook 'ssh -p22 pool-w2 "fw task update T-9999 --status started-work"'
    refuses
}

@test "T-5845 control: ssh host uptime passes" {
    run_hook 'ssh pool-w2 uptime'
    passes
}

@test "T-5845 control: bare ssh host passes" {
    run_hook 'ssh pool-w2'
    passes
}

@test "T-5845 control: an echoed mention of an ssh command passes" {
    run_hook 'echo "ssh pool-w2 \"fw task update T-9999 --status started-work\""'
    passes
}

@test "T-5845 control: ssh for the focused task passes" {
    run_hook 'ssh pool-w2 "cd /opt/x && fw task update T-1001 --status started-work"'
    passes
}
