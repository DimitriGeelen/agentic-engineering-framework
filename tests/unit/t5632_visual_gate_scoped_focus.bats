#!/usr/bin/env bats
# T-5632 — check-visual-verification resolves focus the way the other gates do
# (lib/paths.sh fw_focus_file, T-3038): a dispatched worker's own focus.<key>.yaml
# first, the shared focus.yaml second. Before the fix the gate read the shared file
# only, so a worker's render commit was judged against the parent's task.
#
# Setup: T-9001 has Visual Verification evidence, T-9002 has none. A .css file is
# staged, so checks 1-2 (section + image reference) decide the verdict.

HOOK="$BATS_TEST_DIRNAME/../../agents/context/check-visual-verification.sh"

setup() {
    PROJ="$BATS_TEST_TMPDIR/proj"
    mkdir -p "$PROJ/.context/working" "$PROJ/.tasks/active" "$PROJ/assets"
    git -C "$PROJ" init -q
    printf -- '---\nid: T-9001\n---\n\n# T-9001\n\n## Visual Verification\n\n- shot.png ok\n' \
        > "$PROJ/.tasks/active/T-9001-with-evidence.md"
    printf -- '---\nid: T-9002\n---\n\n# T-9002\n\n## Verification\n\ntrue\n' \
        > "$PROJ/.tasks/active/T-9002-no-evidence.md"
    echo "body{}" > "$PROJ/assets/app.css"
    git -C "$PROJ" add assets/app.css
}

shared_focus() { echo "current_task: $1" > "$PROJ/.context/working/focus.yaml"; }
worker_focus() { echo "current_task: $1" > "$PROJ/.context/working/focus.w1.yaml"; }

# run_hook [scoped]: run the gate as a `git commit` PreToolUse call from $PROJ.
run_hook() {
    local payload scoped="${1:-0}"
    payload=$(printf '{"tool_name":"Bash","tool_input":{"command":"git commit -m \\"T-9001: x\\""},"cwd":"%s"}' "$PROJ")
    run env -u CONTEXT_DIR -u TASKS_DIR PROJECT_ROOT="$PROJ" \
        FW_SESSION_SCOPED_FOCUS="$scoped" FW_FOCUS_SESSION_KEY=w1 bash "$HOOK" <<< "$payload"
}

@test "T-5632: worker focus names the task WITH evidence, shared names one without -> allowed" {
    shared_focus T-9002
    worker_focus T-9001
    run_hook 1
    [ "$status" -eq 0 ]
}

@test "T-5632: worker focus names the task WITHOUT evidence, shared names one with -> refused, names worker's task" {
    shared_focus T-9001
    worker_focus T-9002
    run_hook 1
    [ "$status" -eq 2 ]
    [[ "$output" == *"Active task: T-9002"* ]]
}

@test "T-5632: scoped session with no worker file falls back to the shared focus (as check-active-task)" {
    shared_focus T-9002
    run_hook 1
    [ "$status" -eq 2 ]
    [[ "$output" == *"Active task: T-9002"* ]]
}

@test "T-5632: unscoped session ignores a stray worker file and uses the shared focus" {
    shared_focus T-9002
    worker_focus T-9001
    run_hook 0
    [ "$status" -eq 2 ]
    [[ "$output" == *"Active task: T-9002"* ]]
}

@test "T-5632: no focus file at all -> allowed exactly as before" {
    run_hook 1
    [ "$status" -eq 0 ]
    run_hook 0
    [ "$status" -eq 0 ]
}

# No new way through: a worker file that names no task must not turn a refusal the
# shared focus produced into an allow — the gate falls back to the shared file.
@test "T-5632: unreadable or null worker focus falls back to the shared focus (no new way through)" {
    shared_focus T-9002
    echo "garbage: [" > "$PROJ/.context/working/focus.w1.yaml"
    run_hook 1
    [ "$status" -eq 2 ]
    [[ "$output" == *"Active task: T-9002"* ]]
    echo "current_task: null" > "$PROJ/.context/working/focus.w1.yaml"
    run_hook 1
    [ "$status" -eq 2 ]
    [[ "$output" == *"Active task: T-9002"* ]]
}

@test "T-5632: unreadable worker focus and no shared focus -> allowed exactly as before" {
    echo "garbage: [" > "$PROJ/.context/working/focus.w1.yaml"
    run_hook 1
    [ "$status" -eq 0 ]
}
