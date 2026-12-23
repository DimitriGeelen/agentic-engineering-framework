#!/usr/bin/env bats
# T-5837 — the no-task allowlist must not admit `flock LOCKFILE <reader>`: flock opens LOCKFILE
# with O_CREAT, so the command creates a file. Found by the codex seat reviewing T-5836.
# Through the real hook with focus null (exit 0 = admitted, exit 2 = refused).

setup() {
    export FW_TEST_SKIP_TASK_CONTEXT_GATE=1
    FRAMEWORK_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    HOOK="$FRAMEWORK_ROOT/agents/context/check-active-task.sh"
    TEST_ROOT="$(mktemp -d)"
    mkdir -p "$TEST_ROOT/.context/working" "$TEST_ROOT/.tasks/active"
    echo "session_id: S-test" > "$TEST_ROOT/.context/working/session.yaml"
    echo "version: test" > "$TEST_ROOT/.framework.yaml"
    echo "completed: 2026-01-01T00:00:00Z" > "$TEST_ROOT/.context/working/.onboarding-complete"
    printf 'current_task: null\nfocus_session: S-test\npriorities: []\n' > "$TEST_ROOT/.context/working/focus.yaml"
    git -C "$TEST_ROOT" init -q
    echo a > "$TEST_ROOT/f"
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

@test "T-5837: flock with a lock-file path around a reader is refused" {
    refused 'flock /tmp/t5837.lock cat f'
}

@test "T-5837: flock -n with a lock-file path is refused" {
    refused 'flock -n /tmp/t5837.lock cat f'
}

@test "T-5837: flock -w N with a lock-file path is refused" {
    refused 'flock -w 5 /tmp/t5837.lock cat f'
}

@test "T-5837: flock PATH -c 'reader' is refused" {
    refused "flock /tmp/t5837.lock -c 'cat f'"
}

@test "T-5837 control: the bare reader is admitted" {
    admitted 'cat f'
}

@test "T-5837 control: other wrappers still unwrap (timeout, nice)" {
    admitted 'timeout 5 cat f'
    admitted 'nice -n 5 cat f'
}

@test "T-5837: the hook never creates the lock file (it only judges text)" {
    run_hook 'flock /tmp/t5837-never.lock cat f'
    [ ! -e /tmp/t5837-never.lock ]
}
