#!/usr/bin/env bats
# T-5652 — the operator raised CONTEXT_WINDOW 800000 -> 900000 after the session hit
# Stop, and the PreToolUse gate kept blocking ("85% of the 900000-token budget cap",
# ~765K used). By lib/budget_ladder.py 765K at W=900K is Amber (Stop starts at 850K).
# Cause: the gate acted on the cached `level`, which was computed under the old window.
# The band must be re-derived from the cached tokens and the CURRENT window; a real
# Stop at the new window must still block.
#
# Fixtures only: tmp PROJECT_ROOT, tmp HOME, synthetic transcripts and caches.

load ../test_helper

BUDGET_GATE="$FRAMEWORK_ROOT/agents/context/budget-gate.sh"
ME="33333333-cccc-4ccc-8ccc-000000005652"

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    PROJ="$TEST_TEMP_DIR/proj"
    mkdir -p "$PROJ/.context/working"
    echo "session_id: S-TEST-5652" > "$PROJ/.context/working/session.yaml"
    TRANSCRIPT="$TEST_TEMP_DIR/$ME.jsonl"
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

_transcript() {
    local i
    : > "$TRANSCRIPT"
    for i in 1 2; do
        printf '{"message":{"model":"claude-opus-5","usage":{"input_tokens":%s,"cache_read_input_tokens":0,"cache_creation_input_tokens":0}}}\n' "$1" >> "$TRANSCRIPT"
    done
}

# _cache LEVEL TOKENS AGE_SECONDS WINDOW — written by this session, as the gate
# writes it, stamped with the window the level was computed under.
_cache() {
    printf '{"level": "%s", "tokens": %s, "timestamp": %d, "session_id": "S-TEST-5652", "claude_session_id": "%s", "source": "budget-gate", "window": %s}' \
        "$1" "$2" "$(( $(date +%s) - $3 ))" "$ME" "$4" > "$PROJ/.context/working/.budget-status"
}

# _gate WINDOW [PYTHON_DEAD] — a non-wrap-up Bash call from session $ME.
_gate() {
    echo 2 > "$PROJ/.context/working/.budget-gate-counter"
    local input="{\"hook_event_name\":\"PreToolUse\",\"session_id\":\"$ME\",\"transcript_path\":\"$TRANSCRIPT\",\"tool_name\":\"Bash\",\"tool_input\":{\"command\":\"make build\"}}"
    local pathpre=""
    if [ -n "${2:-}" ]; then
        # python3 that prints nothing: drives the T-4005 parser-dead fallback.
        mkdir -p "$TEST_TEMP_DIR/deadbin"
        printf '#!/bin/sh\nexit 1\n' > "$TEST_TEMP_DIR/deadbin/python3"
        chmod +x "$TEST_TEMP_DIR/deadbin/python3"
        pathpre="PATH='$TEST_TEMP_DIR/deadbin':\$PATH"
    fi
    run bash -c "printf '%s' '$input' | $pathpre PROJECT_ROOT='$PROJ' CONTEXT_DIR='$PROJ/.context' HOME='$TEST_TEMP_DIR/home' FW_CONTEXT_WINDOW=$1 FW_CHECKPOINT_SH=/bin/true bash '$BUDGET_GATE'"
}

@test "T-5652 (1): 765K blocks at W=800K (control: a real Stop)" {
    _transcript 765000
    _cache critical 765000 5 800000
    _gate 800000
    [ "$status" -eq 2 ]
    [[ "$output" == *"SESSION WRAPPING UP"* ]]
}

@test "T-5652 (2): fresh critical cache from W=800K, gate at W=900K, same tokens -> allowed (Amber)" {
    _transcript 765000
    _cache critical 765000 5 800000
    _gate 900000
    [ "$status" -eq 0 ]
    [[ "$output" != *"SESSION WRAPPING UP"* ]]
    [[ "$output" == *"900000-token budget cap"* ]]
}

@test "T-5652 (3): a real Stop at the new window still blocks (860K at W=900K)" {
    _transcript 860000
    _cache critical 860000 5 800000
    _gate 900000
    [ "$status" -eq 2 ]
    [[ "$output" == *"SESSION WRAPPING UP"* ]]
}

@test "T-5652 (4): window lowered 1000000 -> 900000: an ok cache whose tokens are Stop now blocks" {
    _transcript 860000
    _cache ok 860000 5 1000000
    _gate 900000
    [ "$status" -eq 2 ]
    [[ "$output" == *"SESSION WRAPPING UP"* ]]
}

@test "T-5652 (5): python dead, critical cache well below the new window's Stop -> allowed" {
    _transcript 765000
    _cache critical 765000 5 800000
    _gate 900000 dead
    [ "$status" -eq 0 ]
    [[ "$output" != *"BUDGET PARSER FAILED"* ]]
}

@test "T-5652 (6): python dead, critical cache near the new window's cap still blocks" {
    _transcript 860000
    _cache critical 860000 5 800000
    _gate 900000 dead
    [ "$status" -eq 2 ]
    [[ "$output" == *"BUDGET PARSER FAILED"* ]]
}

@test "T-5652 (7): the gate stamps the window it computed the level under" {
    _transcript 100000
    _cache ok 1000 400 800000   # stale: forces a transcript re-read and a fresh write
    _gate 900000
    [ "$status" -eq 0 ]
    grep -q '"window": 900000' "$PROJ/.context/working/.budget-status"
}

@test "T-5652 (8): a legacy cache with no window keeps the cached level (unchanged behaviour)" {
    _transcript 765000
    printf '{"level": "critical", "tokens": 765000, "timestamp": %d, "session_id": "S-TEST-5652", "claude_session_id": "%s", "source": "budget-gate"}' \
        "$(date +%s)" "$ME" > "$PROJ/.context/working/.budget-status"
    _gate 900000
    [ "$status" -eq 2 ]
}
