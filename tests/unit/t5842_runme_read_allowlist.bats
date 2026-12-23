#!/usr/bin/env bats
# T-5842 — `fw runme pending` (the session-start check for operator runs nobody is watching)
# and `fw runme path NAME` pass the no-task gate; the writing verbs stay gated.
# Through the real hook with focus null (exit 0 = admitted, exit 2 = refused).

setup() {
    export FW_TEST_SKIP_TASK_CONTEXT_GATE=1
    FRAMEWORK_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    export FRAMEWORK_ROOT
    HOOK="$FRAMEWORK_ROOT/agents/context/check-active-task.sh"
    TEST_ROOT="$(mktemp -d)"
    mkdir -p "$TEST_ROOT/.context/working" "$TEST_ROOT/.tasks/active" "$TEST_ROOT/.agentic-framework/bin"
    echo "session_id: S-test" > "$TEST_ROOT/.context/working/session.yaml"
    echo "version: test" > "$TEST_ROOT/.framework.yaml"
    echo "completed: 2026-01-01T00:00:00Z" > "$TEST_ROOT/.context/working/.onboarding-complete"
    printf 'current_task: null\nfocus_session: S-test\npriorities: []\n' > "$TEST_ROOT/.context/working/focus.yaml"
    git -C "$TEST_ROOT" init -q
    ln -s "$FRAMEWORK_ROOT/bin/fw" "$TEST_ROOT/.agentic-framework/bin/fw"
    export PROJECT_ROOT="$TEST_ROOT"
    export CLAUDECODE=1
}

teardown() {
    rm -rf "$TEST_ROOT" 2>/dev/null
}

run_hook() {
    local input
    input=$(python3 -c "import json,sys; print(json.dumps({'tool_name':'Bash','cwd':sys.argv[2],'tool_input':{'command':sys.argv[1]}}))" "$1" "$TEST_ROOT")
    run bash "$HOOK" <<< "$input"
}

admitted() { run_hook "$1"; [ "$status" -eq 0 ] || { echo "expected ADMIT ($status): $1" >&2; return 1; }; }
refused()  { run_hook "$1"; [ "$status" -eq 2 ] || { echo "expected REFUSE ($status): $1" >&2; return 1; }; }

@test "T-5842: bin/fw runme pending is admitted with no task" {
    admitted 'bin/fw runme pending'
}

@test "T-5842: the vendored launcher's runme pending is admitted with no task" {
    admitted '.agentic-framework/bin/fw runme pending'
}

@test "T-5842: runme path NAME is admitted (prints a path)" {
    admitted 'bin/fw runme path mything'
}

@test "T-5842: runme new stays refused (writes a script)" {
    refused "bin/fw runme new x --desc 'why' -- 'echo hi'"
}

@test "T-5842: runme watch stays refused (starts a watcher)" {
    refused 'bin/fw runme watch x'
}

@test "T-5842: runme job and queue stay refused" {
    refused 'bin/fw runme job add x'
    refused 'bin/fw runme queue run'
}
