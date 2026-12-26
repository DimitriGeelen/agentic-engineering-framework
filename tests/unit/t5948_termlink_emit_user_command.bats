#!/usr/bin/env bats
# T-5948: agents/termlink/termlink.sh prints commands with _emit_user_command,
# which lives in lib/fw-command.sh; functions are not inherited from bin/fw.

ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"

@test "termlink.sh sources the printed-command builder" {
    grep -q 'source "$FRAMEWORK_ROOT/lib/fw-command.sh"' "$ROOT/agents/termlink/termlink.sh"
}

@test "every _emit_user_command caller in agents/termlink defines or sources it" {
    for f in "$ROOT"/agents/termlink/*.sh; do
        if grep -q '_emit_user_command' "$f"; then
            grep -qE 'fw-command\.sh|_emit_user_command\(\)' "$f" || { echo "missing in $f"; return 1; }
        fi
    done
}

@test "the builder resolves in a fresh shell after sourcing as termlink.sh does" {
    run env -i PATH=/usr/bin:/bin bash -c "FRAMEWORK_ROOT='$ROOT'; declare -F _emit_user_command >/dev/null 2>&1 || source \"\$FRAMEWORK_ROOT/lib/fw-command.sh\"; _emit_user_command 'termlink result w1'"
    [ "$status" -eq 0 ]
    [[ "$output" == *"termlink result w1"* ]]
    [[ "$output" != *"command not found"* ]]
}
