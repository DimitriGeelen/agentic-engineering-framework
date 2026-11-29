#!/usr/bin/env bats
# T-5440: `fw init`'s bootstrap commit adds ~4.7K loose objects, right on git's
# `gc --auto` threshold. When the sampled bucket crossed it, gc daemonized and
# kept repacking the consumer's .git after init returned, so the t4259 teardown
# `rm -rf` failed intermittently with ".git: Directory not empty".
# The test forces the threshold low (inherited config, as an operator's global
# gc.auto would be) so the race is deterministic instead of ~2% per run.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"; export TEST_TEMP_DIR
    export CONSUMER="$TEST_TEMP_DIR/proj5440"
    mkdir -p "$CONSUMER"
    git -C "$CONSUMER" init -q
    export FW_CRON_INSTALL_DIR="$TEST_TEMP_DIR/cron.d"
    mkdir -p "$FW_CRON_INSTALL_DIR"
}

teardown() {
    rm -rf "$TEST_TEMP_DIR"
}

_procs_under_consumer() {
    local p c
    for p in /proc/[0-9]*; do
        c=$(readlink "$p/cwd" 2>/dev/null) || continue
        case "$c" in "$CONSUMER"|"$CONSUMER"/*) echo "${p#/proc/} $(tr '\0' ' ' < "$p/cmdline" 2>/dev/null)" ;; esac
    done
}

@test "T-5440: fw init leaves no background git gc running in the consumer" {
    [ -d /proc/self ] || skip "needs /proc to list processes by cwd"
    run env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=gc.auto GIT_CONFIG_VALUE_0=100 \
        timeout 180 "$FRAMEWORK_ROOT/bin/fw" init "$CONSUMER" --no-first-run
    [ "$status" -eq 0 ]
    git -C "$CONSUMER" rev-parse -q --verify HEAD >/dev/null
    [ ! -e "$CONSUMER/.git/gc.pid" ]
    left=$(_procs_under_consumer)
    [ -z "$left" ] || { echo "still running under consumer: $left"; false; }
}

@test "T-5440: the bootstrap commit disables auto gc and auto maintenance" {
    grep -q 'commit.*gc.auto=0\|gc.auto=0.*commit' "$FRAMEWORK_ROOT/lib/init.sh"
    grep -q -- '-c gc.auto=0 -c maintenance.auto=false commit' "$FRAMEWORK_ROOT/lib/init.sh"
}
