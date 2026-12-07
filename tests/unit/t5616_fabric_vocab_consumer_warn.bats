#!/usr/bin/env bats
# T-5616: check_fabric_vocabulary (T-5608) runs in the audit STRUCTURE section, which
# pre-push runs. In a consumer with its own domain vocabulary (ring20: ct, vm, host,
# mesh-uplink; msg 3725cec2) an undeclared kind must be a WARN, never a FAIL that
# blocks every push. In the framework repo (FRAMEWORK_ROOT = PROJECT_ROOT) it stays FAIL.
#
# Behavioural: the function is extracted from audit.sh and run with stub reporters
# against a fixture card whose node type and edge kind are outside the core vocabulary.

load ../test_helper

AUDIT_SCRIPT="$FRAMEWORK_ROOT/agents/audit/audit.sh"

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    REPO_ROOT="$FRAMEWORK_ROOT"
    awk '/^check_fabric_vocabulary\(\) \{/,/^}/' "$AUDIT_SCRIPT" > "$TEST_TEMP_DIR/fn.sh"
    [ -s "$TEST_TEMP_DIR/fn.sh" ]
    mkdir -p "$TEST_TEMP_DIR/consumer/.fabric/components"
    cat > "$TEST_TEMP_DIR/consumer/.fabric/components/host-a.yaml" <<'EOF'
id: host-a
name: host-a
type: host
location: hosts/a
depends_on:
- target: switch-b
  type: mesh-uplink
EOF
}

teardown() {
    rm -rf "$TEST_TEMP_DIR"
}

_run_check() {
    # $1 = PROJECT_ROOT, $2 = FRAMEWORK_ROOT seen by the check
    bash -c '
        pass() { echo "PASS: $1"; }
        warn() { echo "WARN: $1"; }
        fail() { echo "FAIL: $1"; }
        _emit_user_command() { echo "fw $*"; }
        PROJECT_ROOT="$1"; FRAMEWORK_ROOT="$2"
        source "$3"
        check_fabric_vocabulary
    ' _ "$1" "$2" "$TEST_TEMP_DIR/fn.sh"
}

@test "T-5616: consumer with its own domain vocabulary gets WARN, not FAIL" {
    run _run_check "$TEST_TEMP_DIR/consumer" "$REPO_ROOT"
    [ "$status" -eq 0 ]
    [[ "$output" == *"WARN: Fabric:"*"vocabulary finding"* ]] || { echo "$output"; return 1; }
    [[ "$output" != *"FAIL:"* ]] || { echo "$output"; return 1; }
}

@test "T-5616: framework repo layout (FRAMEWORK_ROOT = PROJECT_ROOT) still FAILs" {
    # Same fixture, presented as the framework repo: the check reads the scanner from
    # FRAMEWORK_ROOT, so give the fixture the real scanner and vocabulary module.
    mkdir -p "$TEST_TEMP_DIR/consumer/agents/fabric/lib"
    cp "$REPO_ROOT"/agents/fabric/lib/*.py "$TEST_TEMP_DIR/consumer/agents/fabric/lib/"
    run _run_check "$TEST_TEMP_DIR/consumer" "$TEST_TEMP_DIR/consumer"
    [[ "$output" == *"FAIL: Fabric:"*"vocabulary finding"* ]] || { echo "$output"; return 1; }
}

@test "T-5616: a clean corpus still PASSes in a consumer" {
    rm -f "$TEST_TEMP_DIR/consumer/.fabric/components/host-a.yaml"
    cat > "$TEST_TEMP_DIR/consumer/.fabric/components/lib-a.yaml" <<'EOF'
id: lib-a
name: lib-a
type: library
location: lib/a.py
EOF
    run _run_check "$TEST_TEMP_DIR/consumer" "$REPO_ROOT"
    [[ "$output" == *"PASS: Fabric:"* ]] || { echo "$output"; return 1; }
}
