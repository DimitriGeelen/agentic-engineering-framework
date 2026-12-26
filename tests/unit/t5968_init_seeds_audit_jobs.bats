#!/usr/bin/env bats
load ../git_fence  # T-3610: git discovery must not escape a fixture into a repo above the temp dir
# T-5968: fw init adds the default audit jobs to the cron registry it creates;
# an existing registry is never touched.

setup() {
    FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    TEST_TEMP_DIR="$(mktemp -d)"
}

teardown() {
    rm -rf "$TEST_TEMP_DIR"
}

@test "a fresh fw init registry schedules the default audit jobs" {
    local proj="$TEST_TEMP_DIR/proj"
    mkdir -p "$proj"
    HOME="$TEST_TEMP_DIR/home" run "$FRAMEWORK_ROOT/bin/fw" init "$proj"
    [ "$status" -eq 0 ]
    [ -f "$proj/.context/cron-registry.yaml" ]
    # cron_defaults_any_audit prints the default ids only when NO audit is scheduled.
    run bash -c "source '$FRAMEWORK_ROOT/lib/cron-seed.sh' && cron_defaults_any_audit '$proj/.context/cron-registry.yaml' '$proj'"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "cron_defaults_restore is called only where init creates the registry" {
    # The call sits inside the `if [ ! -f .../cron-registry.yaml ]` branch, after the
    # framework-job seed, so an existing registry is left as it was.
    run awk '/if \[ ! -f "\$target_dir\/\.context\/cron-registry\.yaml" \]; then/{f=1} f&&/cron_defaults_restore/{print "in-branch"; exit} f&&/^    fi$/{exit}' "$FRAMEWORK_ROOT/lib/init.sh"
    [ "$output" = "in-branch" ]
}
