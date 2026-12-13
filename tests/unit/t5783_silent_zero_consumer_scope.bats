#!/usr/bin/env bats
# T-5783 (ring20, msg a36eca2e): in a consumer the silent-zero check graded the
# vendored .agentic-framework/ files, which the consumer cannot fix, so its WARN never
# cleared. The check now scans PROJECT_ROOT, whose scan skips the vendored tree.
# Harness: the check function is extracted from the shipped audit.sh.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    PROJ="$BATS_TEST_TMPDIR/proj"
    FW="$PROJ/.agentic-framework"
    mkdir -p "$FW/lib" "$PROJ/lib"
    cp "$REPO_ROOT/lib/silent_zero_scan.py" "$FW/lib/"
}

_plant() {   # <file>: a 2-space-pinned store grep, the fixed-indent-store-grep rule
    printf '#!/bin/bash\nx=$(grep "^  name:" "$CONTEXT_DIR/project/practices.yaml")\n' > "$1"
}

_run() {
    run env PROJ="$PROJ" FW="$FW" REPO_ROOT="$REPO_ROOT" bash -c '
        pass() { echo "PASS|$1"; }
        warn() { echo "WARN|$1|$2"; }
        eval "$(sed -n "/^check_silent_zero_store_greps() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        FRAMEWORK_ROOT="$FW"; PROJECT_ROOT="$PROJ"
        check_silent_zero_store_greps'
}

@test "consumer: a finding only in the vendored framework is not graded" {
    _plant "$FW/lib/vendored.sh"
    _run
    [[ "$output" == PASS\|* ]]
}

@test "consumer: a finding in the project's own lib/ is graded" {
    _plant "$FW/lib/vendored.sh"
    _plant "$PROJ/lib/own.sh"
    _run
    [[ "$output" == WARN\|*"1 grep(s)"* ]]
    [[ "$output" == *"lib/own.sh"* ]]
    [[ "$output" != *"vendored.sh"* ]]
}

@test "this repository scans clean" {
    run python3 "$REPO_ROOT/lib/silent_zero_scan.py" --root "$REPO_ROOT"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}
