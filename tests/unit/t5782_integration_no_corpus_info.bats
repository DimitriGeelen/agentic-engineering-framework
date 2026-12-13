#!/usr/bin/env bats
# T-5782 (ring20, msg ccfe7661): a project that declares no integration corpus — no
# integration-suite-nightly registry entry, no report, no test files under its own
# tests/integration — gets INFO, not a WARN it can never clear. Any one of the three
# brings the grader back. Harness as t4634: the functions are extracted from audit.sh.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    PROJ="$BATS_TEST_TMPDIR/proj"
    mkdir -p "$PROJ/.context"
}

_run() {
    run env PROJ="$PROJ" REPO_ROOT="$REPO_ROOT" bash -c '
        pass() { echo "PASS|$1"; }
        info() { echo "INFO|$1"; }
        warn() { echo "WARN|$1"; }
        fail() { echo "FAIL|$1"; }
        for f in pass_over warn_unenumerable _audit_is_prepush_scope check_unit_suite_report check_integration_suite_report; do
            eval "$(sed -n "/^$f() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        done
        PROJECT_ROOT="$PROJ"; CONTEXT_DIR="$PROJ/.context"; SECTIONS=""
        check_integration_suite_report
    '
}

@test "no entry, no report, no tests/integration: INFO, no WARN" {
    _run
    [[ "$output" == *"INFO|Integration suite: no integration corpus declared"* ]]
    [[ "$output" != *"WARN|"* ]]
}

@test "an integration-suite-nightly registry entry brings the WARN back" {
    printf 'jobs:\n- id: integration-suite-nightly\n  command: x\n' > "$PROJ/.context/cron-registry.yaml"
    _run
    [[ "$output" == *"WARN|Integration suite NOT CHECKED"* ]]
}

@test "test files under the project's tests/integration bring the WARN back" {
    mkdir -p "$PROJ/tests/integration"; : > "$PROJ/tests/integration/test_x.py"
    _run
    [[ "$output" == *"WARN|Integration suite NOT CHECKED"* ]]
}

@test "an unrelated registry entry does not count" {
    printf 'jobs:\n- id: integration-suite-nightly-old-x\n  command: x\n' > "$PROJ/.context/cron-registry.yaml"
    _run
    [[ "$output" == *"INFO|Integration suite: no integration corpus declared"* ]]
}

@test "the framework repo itself still has a corpus to grade" {
    find "$REPO_ROOT/tests/integration" -maxdepth 2 -type f \( -name '*.bats' -o -name 'test_*.py' \) | grep -q .
}
