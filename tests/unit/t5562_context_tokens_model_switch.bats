#!/usr/bin/env bats
# T-5562 — after a mid-session /model switch the budget gauge froze: tokens and
# model name kept the OLD model's last reading for ~1.5 h. lib/context_tokens.py
# scoped usage to the model with the MOST entries since the last boundary
# (T-2885), and the old model keeps that majority long after the switch.
#
# Fix: the conversation's model is the newest model with two CONSECUTIVE usage
# entries. A real switch produces a run of turns under the new model; a foreign
# cache-priming call (T-2885) is a lone entry and still cannot win.

load ../test_helper

MODULE="$FRAMEWORK_ROOT/lib/context_tokens.py"
T2885_FIXTURE="$FRAMEWORK_ROOT/tests/fixtures/T-2885/poisoning-transcript.jsonl"

setup() {
    command -v python3 >/dev/null || skip "python3 unavailable"
    TEST_TEMP_DIR="$(mktemp -d)"
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

_entry() {  # model input_tokens
    printf '{"message":{"model":"%s","usage":{"input_tokens":%s,"cache_read_input_tokens":0,"cache_creation_input_tokens":0}}}\n' "$1" "$2"
}

# Ten old-model turns, then three turns under the new model (old still the majority).
_switch_fixture() {
    local f="$TEST_TEMP_DIR/switch.jsonl" i
    : > "$f"
    for i in 1 2 3 4 5 6 7 8 9 10; do _entry claude-opus-5-5 $((400000 + i * 7000)) >> "$f"; done
    _entry claude-fable-5-2 480000 >> "$f"
    _entry claude-fable-5-2 490000 >> "$f"
    _entry claude-fable-5-2 501234 >> "$f"
    echo "$f"
}

@test "model switch: reading and model follow the new model while the old one still has the majority" {
    f=$(_switch_fixture)
    run bash -c "python3 '$MODULE' '' --with-model < '$f'"
    [ "$status" -eq 0 ]
    [ "$output" = "$(printf '501234\tclaude-fable-5-2')" ]
}

@test "model switch: --with-status reports measured on the new model" {
    f=$(_switch_fixture)
    run bash -c "python3 '$MODULE' '' --with-status < '$f'"
    [ "$status" -eq 0 ]
    [ "$output" = "$(printf '501234\tclaude-fable-5-2\tmeasured\t501234')" ]
}

@test "model switch: a single turn under the new model does not switch yet (lone entry is not trusted)" {
    f="$TEST_TEMP_DIR/one.jsonl"
    : > "$f"
    for i in 1 2 3 4; do _entry claude-opus-5-5 $((100000 + i)) >> "$f"; done
    _entry claude-fable-5-2 300000 >> "$f"
    run bash -c "python3 '$MODULE' '' --with-model < '$f'"
    [ "$output" = "$(printf '100004\tclaude-opus-5-5')" ]
}

@test "T-2885 still holds: a lone foreign entry after a switch does not poison the reading" {
    f=$(_switch_fixture)
    _entry claude-opus-4-8 900000 >> "$f"
    run bash -c "python3 '$MODULE' '' --with-model < '$f'"
    [ "$output" = "$(printf '501234\tclaude-fable-5-2')" ]
}

@test "T-2885 still holds: the poisoning fixture returns the real 84629" {
    run bash -c "python3 '$MODULE' '' < '$T2885_FIXTURE'"
    [ "$output" = "84629" ]
}

@test "end-to-end: checkpoint.sh status shows the new model's tokens after a switch" {
    f=$(_switch_fixture)
    PROJECT_ROOT="$TEST_TEMP_DIR/proj"
    CONTEXT_DIR="$PROJECT_ROOT/.context"
    mkdir -p "$CONTEXT_DIR/working"
    run env PROJECT_ROOT="$PROJECT_ROOT" CONTEXT_DIR="$CONTEXT_DIR" FW_TRANSCRIPT_PATH="$f" \
        bash "$FRAMEWORK_ROOT/agents/context/checkpoint.sh" status
    [ "$status" -eq 0 ]
    [[ "$output" == *"Context tokens: 501234"* ]]
}
