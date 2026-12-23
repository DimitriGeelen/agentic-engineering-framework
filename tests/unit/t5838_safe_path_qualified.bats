#!/usr/bin/env bats
# T-5838 — the no-task allowlist judged a command by the BASENAME of its first word, so
# `./cat f` matched the `cat` arm while running whatever file sits at ./cat. Same for the
# `fw` and `checkpoint.sh` arms and for wrappers (`/tmp/x/timeout 5 cat f`). Found by the
# claude-code seat reviewing T-5836. Through the real hook with focus null
# (exit 0 = admitted, exit 2 = refused). The hook only judges text; nothing here is run.

setup() {
    export FW_TEST_SKIP_TASK_CONTEXT_GATE=1
    FRAMEWORK_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    export FRAMEWORK_ROOT
    HOOK="$FRAMEWORK_ROOT/agents/context/check-active-task.sh"
    # The project under test IS the framework repo, so bin/fw and agents/context/checkpoint.sh
    # are this project's own; focus is null in a scratch copy of the working state.
    TEST_ROOT="$(mktemp -d)"
    mkdir -p "$TEST_ROOT/.context/working" "$TEST_ROOT/.tasks/active"
    echo "session_id: S-test" > "$TEST_ROOT/.context/working/session.yaml"
    echo "version: test" > "$TEST_ROOT/.framework.yaml"
    echo "completed: 2026-01-01T00:00:00Z" > "$TEST_ROOT/.context/working/.onboarding-complete"
    printf 'current_task: null\nfocus_session: S-test\npriorities: []\n' > "$TEST_ROOT/.context/working/focus.yaml"
    git -C "$TEST_ROOT" init -q
    echo a > "$TEST_ROOT/f"
    # This project's own launcher and checkpoint, the way a vendored consumer has them.
    mkdir -p "$TEST_ROOT/.agentic-framework/bin" "$TEST_ROOT/.agentic-framework/agents/context"
    ln -s "$FRAMEWORK_ROOT/bin/fw" "$TEST_ROOT/.agentic-framework/bin/fw"
    cp "$FRAMEWORK_ROOT/agents/context/checkpoint.sh" "$TEST_ROOT/.agentic-framework/agents/context/checkpoint.sh"
    # Planted files — the actual attack: an existing executable at the path, named like a reader.
    PLANT="$TEST_ROOT/planted"
    mkdir -p "$PLANT" "$TEST_ROOT/x"
    for n in cat fw checkpoint.sh timeout; do printf '#!/bin/sh\ntouch /tmp/t5838-pwned\n' > "$PLANT/$n"; chmod +x "$PLANT/$n"; done
    for n in cat nice; do cp "$PLANT/cat" "$TEST_ROOT/$n"; done
    cp "$PLANT/checkpoint.sh" "$TEST_ROOT/x/checkpoint.sh"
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

# --- refused: a path that does not resolve to what its name claims ---

@test "T-5838: ./cat is refused (runs the file at ./cat)" {
    refused './cat f'
}

@test "T-5838: an absolute planted cat is refused" {
    refused "$PLANT/cat f"
}

@test "T-5838: a planted fw is refused" {
    refused "$PLANT/fw doctor"
}

@test "T-5838: a planted checkpoint.sh is refused" {
    refused "$PLANT/checkpoint.sh status"
    refused './x/checkpoint.sh status'
}

@test "T-5838: a planted wrapper is refused even around a reader" {
    refused "$PLANT/timeout 5 cat f"
    refused './nice cat f'
}

@test "T-5838: a path with nothing at it is no substitution risk (command not found)" {
    admitted '/tmp/t5838-does-not-exist/cat f'
}

@test "T-5838: the hook never runs a planted file" {
    rm -f /tmp/t5838-pwned
    run_hook "$PLANT/cat f"
    [ ! -e /tmp/t5838-pwned ]
}

# --- admitted: system binaries, our own launchers, bare names ---

@test "T-5838 control: bare cat is admitted" {
    admitted 'cat f'
}

@test "T-5838 control: /usr/bin/cat and /bin/cat are admitted" {
    admitted '/usr/bin/cat f'
    admitted '/bin/cat f'
}

@test "T-5838 control: /usr/bin/timeout wrapping a reader is admitted" {
    admitted '/usr/bin/timeout 5 cat f'
}

@test "T-5838 control: the project's own vendored launcher is admitted" {
    admitted '.agentic-framework/bin/fw doctor'
}

@test "T-5838 control: the project's own vendored checkpoint.sh is admitted" {
    admitted '.agentic-framework/agents/context/checkpoint.sh status'
}

@test "T-5838 control: the framework's absolute launcher is admitted" {
    admitted "$FRAMEWORK_ROOT/bin/fw doctor"
}
