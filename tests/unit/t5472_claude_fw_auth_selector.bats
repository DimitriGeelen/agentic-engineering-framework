#!/usr/bin/env bats
# T-5472 (T-5455 GO, Ring20 msg ae84fa8b): claude-fw drops an inherited login selector at
# relaunch when a newer /login exists; fw doctor names one. The helpers are lifted out of
# bin/claude-fw and bin/fw themselves, so editing the wrapper moves these assertions.
#
# Safeguards under test: dummy values only; ~/.claude is never touched (CLAUDE_CONFIG_DIR
# points at a temp dir); no output may contain a value.

export CLAUDE_FW_NO_SIDECAR=1

setup() {
    REPO="${BATS_TEST_DIRNAME}/../.."
    TMP=$(mktemp -d)
    export CLAUDE_CONFIG_DIR="$TMP/cfg"
    mkdir -p "$CLAUDE_CONFIG_DIR"
    : > "$CLAUDE_CONFIG_DIR/.credentials.json"   # dummy, empty: only its mtime matters
    unset CLAUDE_CODE_OAUTH_TOKEN ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN FW_CFW_KEEP_AUTH_ENV
    HELPERS=$(sed -n '/^_CFW_AUTH_SELECTORS=/p; /^_cfw_login_mtime() {/,/^}/p; /^_cfw_newer_login() {/,/^}/p; /^_cfw_keep_auth_env() {/,/^}/p; /^_cfw_auth_drop_line() {/,/^}/p; /^_cfw_auth_keep_line() {/,/^}/p; /^_cfw_drop_stale_auth_env() {/,/^}/p; /^_tl_auth_env_prefix() {/,/^}/p' "$REPO/bin/claude-fw")
    NOW=$(date +%s)
    OLD=$((NOW - 3600))
}

teardown() { rm -rf "$TMP"; }

# Login file newer than the mark: mtime now, mark an hour ago.
newer_login() { touch -d "@$NOW" "$CLAUDE_CONFIG_DIR/.credentials.json"; SINCE=$OLD; }
# Login file older than the mark.
older_login() { touch -d "@$OLD" "$CLAUDE_CONFIG_DIR/.credentials.json"; SINCE=$NOW; }

# Plain mode: run the drop, then report which selectors the would-be child sees (presence only).
run_plain() {
    run bash -c "$HELPERS"$'\n''_cfw_drop_stale_auth_env "$1"; for v in CLAUDE_CODE_OAUTH_TOKEN ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN; do [ -n "${!v+x}" ] && echo "CHILD-HAS $v"; done; true' _ "$SINCE"
}

@test "helpers lift out of bin/claude-fw" {
    [[ "$HELPERS" == *"_cfw_drop_stale_auth_env()"* ]]
    [[ "$HELPERS" == *"_tl_auth_env_prefix()"* ]]
    [[ "$HELPERS" == *"_CFW_AUTH_SELECTORS="* ]]
}

@test "plain: newer login → selector dropped from the child, one line names it" {
    newer_login
    export CLAUDE_CODE_OAUTH_TOKEN=dummy-a
    run_plain
    [ "$status" -eq 0 ]
    [[ "$output" != *"CHILD-HAS CLAUDE_CODE_OAUTH_TOKEN"* ]]
    [ "$(grep -c 'relaunching without inherited CLAUDE_CODE_OAUTH_TOKEN: a newer /login exists (FW_CFW_KEEP_AUTH_ENV=1 keeps it) (T-5472)' <<<"$output")" -eq 1 ]
    [[ "$output" != *dummy-a* ]]
}

@test "plain: all three selectors are dropped, each with its own line" {
    newer_login
    export CLAUDE_CODE_OAUTH_TOKEN=dummy-a ANTHROPIC_API_KEY=dummy-b ANTHROPIC_AUTH_TOKEN=dummy-c
    run_plain
    [[ "$output" != *"CHILD-HAS"* ]]
    [ "$(grep -c 'relaunching without inherited' <<<"$output")" -eq 3 ]
    [[ "$output" != *dummy-* ]]
}

@test "plain: an empty-valued selector is still a selector (presence, not value)" {
    newer_login
    export ANTHROPIC_API_KEY=""
    run_plain
    [[ "$output" != *"CHILD-HAS ANTHROPIC_API_KEY"* ]]
    [[ "$output" == *"without inherited ANTHROPIC_API_KEY"* ]]
}

@test "plain: FW_CFW_KEEP_AUTH_ENV=1 keeps it and says so in one line" {
    newer_login
    export CLAUDE_CODE_OAUTH_TOKEN=dummy-a FW_CFW_KEEP_AUTH_ENV=1
    run_plain
    [[ "$output" == *"CHILD-HAS CLAUDE_CODE_OAUTH_TOKEN"* ]]
    [ "$(grep -c 'keeping inherited CLAUDE_CODE_OAUTH_TOKEN although a newer /login exists (FW_CFW_KEEP_AUTH_ENV=1) (T-5472)' <<<"$output")" -eq 1 ]
    [[ "$output" != *"relaunching without"* ]]
    [[ "$output" != *dummy-a* ]]
}

@test "plain: no newer login → kept, silent (deliberate env-token sessions untouched)" {
    older_login
    export CLAUDE_CODE_OAUTH_TOKEN=dummy-a
    run_plain
    [ "$output" = "CHILD-HAS CLAUDE_CODE_OAUTH_TOKEN" ]
}

@test "plain: no stored login at all → kept, silent" {
    rm -f "$CLAUDE_CONFIG_DIR/.credentials.json"; SINCE=$OLD
    export CLAUDE_CODE_OAUTH_TOKEN=dummy-a
    run_plain
    [ "$output" = "CHILD-HAS CLAUDE_CODE_OAUTH_TOKEN" ]
}

@test "plain: HOME/.claude is the default location when CLAUDE_CONFIG_DIR is unset" {
    mkdir -p "$TMP/home/.claude"; touch -d "@$NOW" "$TMP/home/.claude/.credentials.json"; SINCE=$OLD
    export CLAUDE_CODE_OAUTH_TOKEN=dummy-a
    run env -u CLAUDE_CONFIG_DIR HOME="$TMP/home" bash -c "$HELPERS"$'\n''_cfw_drop_stale_auth_env "$1"; [ -n "${CLAUDE_CODE_OAUTH_TOKEN+x}" ] && echo CHILD-HAS; true' _ "$SINCE"
    [[ "$output" != *CHILD-HAS* ]]
    [[ "$output" == *"without inherited CLAUDE_CODE_OAUTH_TOKEN"* ]]
}

@test "termlink: prefix carries the unset only when a newer login exists" {
    older_login
    run bash -c "$HELPERS"$'\n''_tl_auth_env_prefix "$1"' _ "$SINCE"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
    newer_login
    run bash -c "$HELPERS"$'\n''_tl_auth_env_prefix "$1"' _ "$SINCE"
    [[ "$output" == *"unset CLAUDE_CODE_OAUTH_TOKEN"* ]]
    [[ "$output" == *"unset ANTHROPIC_API_KEY"* ]]
    [[ "$output" == *"unset ANTHROPIC_AUTH_TOKEN"* ]]
}

@test "termlink: the PTY shell drops a present selector and prints one line; absent ones stay silent" {
    newer_login
    prefix=$(bash -c "$HELPERS"$'\n''_tl_auth_env_prefix "$1"' _ "$SINCE")
    # The wrapper itself carries no selector here: the token lives only in the PTY shell.
    run env CLAUDE_CODE_OAUTH_TOKEN=dummy-a sh -c "${prefix}"'[ -n "${CLAUDE_CODE_OAUTH_TOKEN+x}" ] && echo SHELL-HAS; true'
    [[ "$output" != *SHELL-HAS* ]]
    [ "$(grep -c 'relaunching without inherited' <<<"$output")" -eq 1 ]
    [[ "$output" == *"without inherited CLAUDE_CODE_OAUTH_TOKEN"* ]]
    [[ "$output" != *dummy-a* ]]
}

@test "termlink: FW_CFW_KEEP_AUTH_ENV=1 → no unset, the shell keeps it and says so" {
    newer_login
    prefix=$(FW_CFW_KEEP_AUTH_ENV=1 bash -c "$HELPERS"$'\n''_tl_auth_env_prefix "$1"' _ "$SINCE")
    [[ "$prefix" != *unset* ]]
    run env CLAUDE_CODE_OAUTH_TOKEN=dummy-a sh -c "${prefix}"'[ -n "${CLAUDE_CODE_OAUTH_TOKEN+x}" ] && echo SHELL-HAS; true'
    [[ "$output" == *SHELL-HAS* ]]
    [[ "$output" == *"keeping inherited CLAUDE_CODE_OAUTH_TOKEN"* ]]
    [[ "$output" != *dummy-a* ]]
}

@test "wiring: both relaunch paths call the helpers with the previous-launch mark" {
    W="$REPO/bin/claude-fw"
    grep -q '_cfw_auth_due_since="\$_CFW_AUTH_SINCE"; _CFW_AUTH_SINCE="\$run_start_epoch"' "$W"
    grep -q '_tl_pin="\${_tl_pin}\$(_tl_auth_env_prefix "\$_cfw_auth_due_since")"' "$W"
    # plain: the drop sits directly before the child launch
    grep -B1 '^        command claude "\${CLAUDE_ARGS\[@\]}"' "$W" | grep -q '_cfw_drop_stale_auth_env "\$_cfw_auth_due_since"'
    # T-4118 re-exec carries the mark
    grep -q 'FW_CFW_REEXEC_AUTH_SINCE="\$_CFW_AUTH_SINCE"' "$W"
}

value_expansions() {
    # A selector's value would be reached by ${!v} / ${!_v} indirection or a $NAME / ${NAME}
    # expansion; ${NAME+x} (presence) and bare names (unset, messages) are allowed.
    grep -nE '\$\{!_?v\}|\$\{?(CLAUDE_CODE_OAUTH_TOKEN|ANTHROPIC_API_KEY|ANTHROPIC_AUTH_TOKEN)([^+A-Z_]|$)' <<<"$1" | grep -v '+x' || true
}

@test "safeguard: the helpers never expand a selector's value, nor read the credentials file" {
    [ -z "$(value_expansions "$HELPERS")" ]
    [ -z "$(grep -nE '(cat|read |<|jq|python|sha|md5).*credentials' <<<"$HELPERS" || true)" ]
}

@test "safeguard check bites: a mutated helper that expands a value is caught" {
    [ -n "$(value_expansions 'echo "${!_v}"')" ]
    [ -n "$(value_expansions 'echo $CLAUDE_CODE_OAUTH_TOKEN')" ]
    [ -z "$(value_expansions 'if [ -n "${CLAUDE_CODE_OAUTH_TOKEN+x}" ]; then unset CLAUDE_CODE_OAUTH_TOKEN; fi')" ]
}

# --- fw doctor -------------------------------------------------------------------------

doctor_check() {
    DOC=$(sed -n '/^_doctor_auth_selector_check() {/,/^}/p' "$REPO/bin/fw")
    run bash -c 'YELLOW=; NC=; '"$DOC"$'\n''_doctor_auth_selector_check; echo "rc=$?"'
}

@test "doctor: WARN names an inherited selector, never its value" {
    export CLAUDE_CODE_OAUTH_TOKEN=dummy-a
    doctor_check
    [[ "$output" == *"WARN"*"CLAUDE_CODE_OAUTH_TOKEN"* ]]
    [[ "$output" == *"until a newer /login exists or the wrapper restarts"* ]]
    [[ "$output" == *"rc=0"* ]]
    [[ "$output" != *dummy-a* ]]
}

@test "doctor: silent without a selector" {
    doctor_check
    [ "$output" = "rc=1" ]
}

@test "doctor: do_doctor counts the check as a warning" {
    grep -q 'if _doctor_auth_selector_check; then warnings=\$((warnings + 1)); fi' "$REPO/bin/fw"
}

# --- the mark across a T-4118 re-exec ---------------------------------------------------

mark_block() { sed -n '/^_CFW_AUTH_SINCE=\$(date +%s)$/,/^fi$/p' "$REPO/bin/claude-fw"; }

@test "mark: a fresh wrapper starts the mark now" {
    run bash -c '_CFW_RESUMED=0; '"$(mark_block)"$'\n''echo "$_CFW_AUTH_SINCE"'
    [ "$output" -ge "$NOW" ]
}

@test "mark: a re-exec keeps the handed-over mark" {
    run bash -c '_CFW_RESUMED=1; _CFW_R_AUTH_SINCE=12345; '"$(mark_block)"$'\n''echo "$_CFW_AUTH_SINCE"'
    [ "$output" = 12345 ]
}

@test "mark: a re-exec from a pre-T-5472 wrapper (no mark) uses the process start, not now" {
    run bash -c 'sleep 2; _CFW_RESUMED=1; _CFW_R_AUTH_SINCE=; '"$(mark_block)"$'\n''echo "$_CFW_AUTH_SINCE"'
    [ "$output" -le $(( $(date +%s) - 2 )) ]
}
