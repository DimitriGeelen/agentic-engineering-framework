#!/usr/bin/env bats
# T-5618: the T-5578 security-analysis pre-push check binds the framework's own public repo
# (operator ruling D-1143). In a consumer project a finding, or a guard that cannot run, is a
# WARN and never blocks a push; in the framework repo (FRAMEWORK_ROOT = PROJECT_ROOT) both
# stay FAIL. Same class as T-5616.
#
# Behavioural: the block is extracted from audit.sh and run with stub reporters and a stub
# _audit_collect that returns the guard's exit code.

load ../test_helper

AUDIT_SCRIPT="$FRAMEWORK_ROOT/agents/audit/audit.sh"

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    REPO_ROOT="$FRAMEWORK_ROOT"
    awk '/^# T-5618: the ruling binds/{p=1} p{print} p && /^fi$/ && ++n==2{exit}' "$AUDIT_SCRIPT" > "$TEST_TEMP_DIR/block.sh"
    grep -q '_sag_report' "$TEST_TEMP_DIR/block.sh"
    mkdir -p "$TEST_TEMP_DIR/consumer/lib"
    : > "$TEST_TEMP_DIR/consumer/lib/security_analysis_guard.py"
}

teardown() {
    rm -rf "$TEST_TEMP_DIR"
}

_run_block() {
    # $1 PROJECT_ROOT, $2 FRAMEWORK_ROOT, $3 guard rc
    bash -c '
        pass() { echo "PASS: $1"; }
        warn() { echo "WARN: $1"; }
        fail() { echo "FAIL: $1"; }
        _audit_collect() { _PF_OUT=$'"'"'FAIL docs/threat-model.md\nSecurity analyses: 1 finding'"'"'; _PF_RC="$GUARD_RC"; }
        PROJECT_ROOT="$1"; FRAMEWORK_ROOT="$2"; GUARD_RC="$3"
        source "$4"
    ' _ "$1" "$2" "$3" "$TEST_TEMP_DIR/block.sh"
}

@test "T-5618: consumer — a finding is WARN, not FAIL" {
    run _run_block "$TEST_TEMP_DIR/consumer" "$REPO_ROOT" 2
    [[ "$output" == *"WARN:"* ]] || { echo "$output"; return 1; }
    [[ "$output" != *"FAIL:"* ]] || { echo "$output"; return 1; }
}

@test "T-5618: consumer — a guard that cannot run is WARN, not FAIL" {
    run _run_block "$TEST_TEMP_DIR/consumer" "$REPO_ROOT" 1
    [[ "$output" == *"WARN: Security analyses: check could not run"* ]] || { echo "$output"; return 1; }
    [[ "$output" != *"FAIL:"* ]] || { echo "$output"; return 1; }
}

@test "T-5618: framework repo layout — finding and unrunnable guard stay FAIL" {
    run _run_block "$TEST_TEMP_DIR/consumer" "$TEST_TEMP_DIR/consumer" 2
    [[ "$output" == *"FAIL:"* ]] || { echo "$output"; return 1; }
    run _run_block "$TEST_TEMP_DIR/consumer" "$TEST_TEMP_DIR/consumer" 1
    [[ "$output" == *"FAIL: Security analyses: check could not run"* ]] || { echo "$output"; return 1; }
}

@test "T-5618: a clean result passes in both layouts" {
    run _run_block "$TEST_TEMP_DIR/consumer" "$REPO_ROOT" 0
    [[ "$output" == *"PASS:"* ]] || { echo "$output"; return 1; }
    run _run_block "$TEST_TEMP_DIR/consumer" "$TEST_TEMP_DIR/consumer" 0
    [[ "$output" == *"PASS:"* ]] || { echo "$output"; return 1; }
}
