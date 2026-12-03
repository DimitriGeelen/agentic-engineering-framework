#!/usr/bin/env bats
# T-5499 — the critical block names WHERE the budget cap came from (the
# FW_CONTEXT_WINDOW env, .framework.yaml, or the default 800000) and hands the
# OPERATOR the command to change it, built by lib/fw-command.sh: bin/fw in a
# framework repo, .agentic-framework/bin/fw in a consumer. Origin: 150-skills-manager
# msg 7d5f48ba (their T-447).
#
# Both critical paths are driven through the real hook: the fast path (fresh cached
# critical) and the slow path (a transcript re-read at critical).

BUDGET_GATE="$BATS_TEST_DIRNAME/../../agents/context/budget-gate.sh"
ME="55555555-cccc-4ccc-8ccc-000000005499"

setup() {
    TMP="$(mktemp -d)"
    PROJ="$TMP/proj"
    mkdir -p "$PROJ/.context/working" "$TMP/home"
    echo "session_id: S-TEST-5499" > "$PROJ/.context/working/session.yaml"
}

teardown() { [ -d "${TMP:-}" ] && rm -rf "$TMP"; }

_framework_repo() {   # make PROJ look like the framework repo to _fw_cmd
    mkdir -p "$PROJ/bin"
    : > "$PROJ/FRAMEWORK.md"
    printf '#!/bin/bash\n' > "$PROJ/bin/fw"
}

# Fast path: fresh cached critical. Extra env assignments come as arguments.
_fast() {
    printf '{"level":"critical","tokens":790000,"timestamp":%s,"source":"test"}' "$(date +%s)" \
        > "$PROJ/.context/working/.budget-status"
    printf '%s' '{"tool_name":"Bash","tool_input":{"command":"make build"}}' > "$TMP/in.json"
    run env -u FW_CONTEXT_WINDOW "$@" PROJECT_ROOT="$PROJ" CONTEXT_DIR="$PROJ/.context" \
        HOME="$TMP/home" FW_CHECKPOINT_SH=/bin/true bash "$BUDGET_GATE" < "$TMP/in.json"
}

# Slow path: a foreign-session cache forces a transcript re-read (t3598 / t3989).
_slow() {
    local big="$TMP/$ME.jsonl"
    local line='{"message":{"model":"claude-opus-5","usage":{"input_tokens":295000,"cache_read_input_tokens":0,"cache_creation_input_tokens":0}}}'
    printf '%s\n%s\n' "$line" "$line" > "$big"
    echo 2 > "$PROJ/.context/working/.budget-gate-counter"
    printf '{"level": "ok", "tokens": 0, "timestamp": %d, "session_id": "S-TEST-5499", "claude_session_id": "other", "source": "budget-gate"}' "$(date +%s)" \
        > "$PROJ/.context/working/.budget-status"
    printf '{"hook_event_name":"PreToolUse","session_id":"%s","transcript_path":"%s","tool_name":"Bash","tool_input":{"command":"make build"}}' "$ME" "$big" > "$TMP/in.json"
    run env -u FW_CONTEXT_WINDOW "$@" PROJECT_ROOT="$PROJ" CONTEXT_DIR="$PROJ/.context" \
        HOME="$TMP/home" FW_CHECKPOINT_SH=/bin/true bash "$BUDGET_GATE" < "$TMP/in.json"
}

@test "t5499: default source is named, consumer fw path in the operator command" {
    _fast
    [ "$status" -eq 2 ]
    [[ "$output" == *"Cap: 800000 tokens, from the default 800000"* ]]
    [[ "$output" == *"Operator: to change the cap, run: cd $PROJ && .agentic-framework/bin/fw config set CONTEXT_WINDOW <n>"* ]]
    [[ "$output" == *"config get CONTEXT_WINDOW' but not change it"* ]]
}

@test "t5499: .framework.yaml source is named, framework-repo fw path in the command" {
    _framework_repo
    echo "CONTEXT_WINDOW: 900000" > "$PROJ/.framework.yaml"
    _fast
    [ "$status" -eq 2 ]
    [[ "$output" == *"Cap: 900000 tokens, from $PROJ/.framework.yaml (fw config)"* ]]
    [[ "$output" == *"Operator: to change the cap, run: cd $PROJ && bin/fw config set CONTEXT_WINDOW <n>"* ]]
    [[ "$output" != *".agentic-framework/bin/fw config set"* ]]
}

@test "t5499: env source is named, and the message says it overrides .framework.yaml" {
    echo "CONTEXT_WINDOW: 900000" > "$PROJ/.framework.yaml"
    _fast FW_CONTEXT_WINDOW=850000
    [ "$status" -eq 2 ]
    [[ "$output" == *"Cap: 850000 tokens, from the FW_CONTEXT_WINDOW environment variable (overrides .framework.yaml)"* ]]
    [[ "$output" == *"unset FW_CONTEXT_WINDOW"* ]]
}

@test "t5499: an invalid configured value is reported as falling back to the default" {
    echo "CONTEXT_WINDOW: lots" > "$PROJ/.framework.yaml"
    _fast
    [ "$status" -eq 2 ]
    [[ "$output" == *"Cap: 800000 tokens, from the default 800000 (the value 'lots' from $PROJ/.framework.yaml (fw config) is not an integer and was ignored)"* ]]
}

@test "t5499: the slow (transcript) critical path prints the same notice" {
    _framework_repo
    _slow FW_CONTEXT_WINDOW=300000
    [ "$status" -eq 2 ]
    [[ "$output" == *"SESSION WRAPPING UP (295000 tokens)"* ]]
    [[ "$output" == *"Cap: 300000 tokens, from the FW_CONTEXT_WINDOW environment variable"* ]]
    [[ "$output" == *"Operator: to change the cap, run: cd $PROJ && bin/fw config set CONTEXT_WINDOW <n>"* ]]
}

@test "t5499: an allowed wrap-up call at critical prints no notice" {
    printf '{"level":"critical","tokens":790000,"timestamp":%s,"source":"test"}' "$(date +%s)" \
        > "$PROJ/.context/working/.budget-status"
    printf '%s' '{"tool_name":"Bash","tool_input":{"command":"git commit -m x"}}' > "$TMP/in.json"
    run env -u FW_CONTEXT_WINDOW PROJECT_ROOT="$PROJ" CONTEXT_DIR="$PROJ/.context" \
        HOME="$TMP/home" FW_CHECKPOINT_SH=/bin/true bash "$BUDGET_GATE" < "$TMP/in.json"
    [ "$status" -eq 0 ]
    [[ "$output" != *"Operator: to change the cap"* ]]
}

@test "t5499: fw_config and fw_config_source share one resolution (lib/config.sh)" {
    run bash -c "source '$BATS_TEST_DIRNAME/../../lib/config.sh'
        cd '$PROJ'; export PROJECT_ROOT='$PROJ'; unset FW_CONTEXT_WINDOW
        echo \"\$(fw_config_source CONTEXT_WINDOW 1):\$(fw_config CONTEXT_WINDOW 1)\"
        echo 'CONTEXT_WINDOW: 7' > .framework.yaml
        echo \"\$(fw_config_source CONTEXT_WINDOW 1):\$(fw_config CONTEXT_WINDOW 1)\"
        echo \"\$(FW_CONTEXT_WINDOW=9 fw_config_source CONTEXT_WINDOW 1):\$(FW_CONTEXT_WINDOW=9 fw_config CONTEXT_WINDOW 1)\"
        echo \"\$(fw_config_source CONTEXT_WINDOW 1 5):\$(fw_config CONTEXT_WINDOW 1 5)\""
    [ "$status" -eq 0 ]
    [ "$output" = "default:1
file:7
env:9
explicit:5" ]
}
