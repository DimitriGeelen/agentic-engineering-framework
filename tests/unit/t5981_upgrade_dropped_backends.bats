#!/usr/bin/env bats
# T-5981: fw upgrade tells a consumer which review backends its ledgers name that the
# registry it is left with does not have (T-3773 moved an estate's own out of the shipped
# file). Harness shape as t5609: do_upgrade on a synthetic consumer, do_vendor stubbed.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export FRAMEWORK_ROOT
    export PROJECT_ROOT="$TEST_TEMP_DIR"
    export FW_VERSION="1.5.0"
    export NO_COLOR=1
    export REAL_HOME="$HOME"
    export HOME="$TEST_TEMP_DIR/home"
    unset FW_ESTATE
    mkdir -p "$HOME"
    source "$FRAMEWORK_ROOT/lib/colors.sh"
    source "$FRAMEWORK_ROOT/lib/upgrade.sh"
    PROJ="$TEST_TEMP_DIR/proj"
    mkdir -p "$PROJ/.agentic-framework/lib/templates" "$PROJ/.context/costs"
    printf 'project_name: proj\nversion: 1.5.0\n' > "$PROJ/.framework.yaml"
    do_vendor() { return 0; }
}

teardown() {
    export HOME="$REAL_HOME"
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

ledger() { printf '{"backend": "%s"}\n' "$@" > "$PROJ/.context/costs/reviews.jsonl"; }

@test "T-5981: upgrade names the dropped backends and the migration, and declares nothing itself" {
    ledger codex opencode claude-code
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    [[ "$output" == *"WARN"*"no longer has: codex, opencode "* ]]
    [[ "$output" == *"cd $PROJ && .agentic-framework/bin/fw config set ESTATE <id>"* ]]
    [[ "$output" == *"review backend add --estate"* ]]
    [ ! -e "$PROJ/.context/estate" ]
    run grep -n ESTATE "$PROJ/.framework.yaml"
    [ "$status" -ne 0 ]
}

@test "T-5981: --dry-run prints the same warning" {
    ledger codex
    run do_upgrade "$PROJ" --dry-run
    [ "$status" -eq 0 ]
    [[ "$output" == *"WARN"*"no longer has: codex "* ]]
    [ ! -e "$PROJ/.context/estate" ]
}

@test "T-5981: silent when the ledgers name only registered backends, or there are none" {
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    [[ "$output" != *"no longer has"* ]]
    ledger claude-code openrouter
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    [[ "$output" != *"no longer has"* ]]
    [[ "$output" != *"could not check"* ]]
}
