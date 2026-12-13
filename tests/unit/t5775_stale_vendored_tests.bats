#!/usr/bin/env bats
# T-5775: a consumer's .agentic-framework/tests/ is not vendored and never refreshed by
# fw upgrade. The unit-suite runner must not grade it by default, must report into the
# project (not the vendored copy), and doctor/upgrade name the leftover.
# Origin: 150-skills-manager, be.119 — a March test tree failed against current code and
# its red blocked every push (47 commits).

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    PROJ="$TEST_TEMP_DIR/consumer"
    mkdir -p "$PROJ/.agentic-framework"
    echo "project_name: consumer" > "$PROJ/.framework.yaml"
    # The vendored copy: real code by symlink, so the runner resolves FRAMEWORK_ROOT to
    # <consumer>/.agentic-framework (logical path), exactly as in a vendored install.
    for d in agents lib bin; do ln -s "$FRAMEWORK_ROOT/$d" "$PROJ/.agentic-framework/$d"; done
    touch "$PROJ/.agentic-framework/FRAMEWORK.md"
    # The stale leftover tree.
    mkdir -p "$PROJ/.agentic-framework/tests/unit"
    printf '#!/usr/bin/env bats\n@test "stale" { [ -f .framework.yaml ]; }\n' \
        > "$PROJ/.agentic-framework/tests/unit/test_placeholder.bats"
    RUNNER="$PROJ/.agentic-framework/agents/audit/unit-suite.sh"
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

@test "consumer: the stale vendored tests are not graded by default (exit 3, NOT EVALUATED, no report)" {
    run env -u PROJECT_ROOT -u FW_UNIT_SUITE_DIR bash "$RUNNER"
    [ "$status" -eq 3 ]
    [[ "$output" == *"NOT EVALUATED"* ]]
    [[ "$output" == *"stale leftover"* ]]
    [[ "$output" == *"FW_UNIT_SUITE_DIR"* ]]
    [ ! -e "$PROJ/.context/audits/unit-suite/LATEST.yaml" ]
    [ ! -e "$PROJ/.agentic-framework/.context/audits/unit-suite/LATEST.yaml" ]
}

@test "consumer without a tests/ leftover: still NOT EVALUATED without FW_UNIT_SUITE_DIR" {
    rm -rf "$PROJ/.agentic-framework/tests"
    run env -u PROJECT_ROOT -u FW_UNIT_SUITE_DIR bash "$RUNNER"
    [ "$status" -eq 3 ]
    [[ "$output" == *"NOT EVALUATED"* ]]
    [[ "$output" != *"stale leftover"* ]]
}

@test "consumer with FW_UNIT_SUITE_DIR: runs that dir and reports into the PROJECT, not the vendored copy" {
    mkdir -p "$PROJ/tests/unit"
    printf '#!/usr/bin/env bats\n@test "own" { true; }\n' > "$PROJ/tests/unit/own.bats"
    run env -u PROJECT_ROOT FW_UNIT_SUITE_DIR="$PROJ/tests/unit" FW_UNIT_SUITE_TIMEOUT=300 \
        FW_UNIT_SUITE_PY_RESERVE=60 bash "$RUNNER"
    [ -f "$PROJ/.context/audits/unit-suite/LATEST.yaml" ]
    [ ! -e "$PROJ/.agentic-framework/.context/audits/unit-suite/LATEST.yaml" ]
    grep -q "own.bats\|files: 1" "$PROJ/.context/audits/unit-suite/LATEST.yaml"
}

@test "fw_stale_vendored_tests names the leftover in a consumer" {
    source "$FRAMEWORK_ROOT/lib/stale-vendored-tests.sh"
    run fw_stale_vendored_tests "$PROJ"
    [ "$status" -eq 0 ]
    [[ "$output" == *".agentic-framework/tests/ is a stale leftover"* ]]
    [[ "$output" == *"operator's call"* ]]
}

@test "fw_stale_vendored_tests is silent without the leftover, in the framework repo, and with no root" {
    source "$FRAMEWORK_ROOT/lib/stale-vendored-tests.sh"
    rm -rf "$PROJ/.agentic-framework/tests"
    run fw_stale_vendored_tests "$PROJ"
    [ "$status" -eq 1 ] && [ -z "$output" ]
    run fw_stale_vendored_tests "$FRAMEWORK_ROOT"
    [ "$status" -eq 1 ] && [ -z "$output" ]
    run fw_stale_vendored_tests ""
    [ "$status" -eq 1 ] && [ -z "$output" ]
}

@test "doctor and upgrade both call the one function" {
    grep -q 'fw_stale_vendored_tests "${PROJECT_ROOT:-}"' "$FRAMEWORK_ROOT/bin/fw"
    grep -q 'fw_stale_vendored_tests "$target_dir"' "$FRAMEWORK_ROOT/lib/upgrade.sh"
}
