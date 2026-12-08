#!/usr/bin/env bats
# T-5637: fw doctor reports the Watchtower terminal setting — INFO when off
# (the default), WARN and a counted warning when on.

setup() {
    FW_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    TMP_PROJ="$(mktemp -d)"
    unset FW_TERMINAL_ENABLED
}

teardown() {
    rm -rf "$TMP_PROJ"
}

_run_check() {
    run bash -c '
        export PROJECT_ROOT="$1" FRAMEWORK_ROOT="$2"
        cd "$1"
        source "$2/lib/config.sh"
        source "$2/lib/fw-command.sh"
        source "$2/lib/doctor-terminal.sh"
        YELLOW="" CYAN="" NC="" warnings=0
        doctor_check_terminal_setting
        echo "warnings=$warnings"
    ' _ "$TMP_PROJ" "$FW_ROOT"
}

@test "default (no setting): INFO terminal disabled, no warning" {
    _run_check
    [ "$status" -eq 0 ]
    [[ "$output" == *"INFO  Watchtower terminal disabled"* ]]
    [[ "$output" == *"warnings=0"* ]]
}

@test "TERMINAL_ENABLED: 1 in .framework.yaml: WARN and one warning" {
    printf 'TERMINAL_ENABLED: 1\n' > "$TMP_PROJ/.framework.yaml"
    _run_check
    [ "$status" -eq 0 ]
    [[ "$output" == *"WARN  Watchtower terminal enabled"* ]]
    [[ "$output" == *"T-5635"* ]]
    [[ "$output" == *"config set TERMINAL_ENABLED 0"* ]]
    [[ "$output" == *"warnings=1"* ]]
}

@test "FW_TERMINAL_ENABLED=1 env: WARN" {
    FW_TERMINAL_ENABLED=1 _run_check
    [[ "$output" == *"WARN  Watchtower terminal enabled"* ]]
}
