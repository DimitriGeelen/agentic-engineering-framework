#!/usr/bin/env bats
# T-5507 — HANDOVER_PUSH=0 (T-5051) holds on every automatic handover path.
#
# aef-greenfield-test (their T-494) reported automatic handovers pushing from a project
# whose data may only leave through the owner's own route. handover.sh's
# _push_to_remotes already honours the key (t5051_handover_push_optout.bats); this file
# pins the callers: pre-compact.sh, checkpoint.sh's budget-stop handover with its
# detached push retry (T-4004), and bin/claude-fw's restart handover.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export TEST_TEMP_DIR
    export NO_COLOR=1
    export FRAMEWORK_ROOT
    unset FW_HANDOVER_PUSH
    CHECKPOINT_SH="$FRAMEWORK_ROOT/agents/context/checkpoint.sh"
    HANDOVER_SH="$FRAMEWORK_ROOT/agents/handover/handover.sh"
    mkdir -p "$TEST_TEMP_DIR/proj"
    awk '/^_handover_push_enabled\(\) \{/,/^}/' "$CHECKPOINT_SH" > "$TEST_TEMP_DIR/fn.sh"
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

_enabled() {
    run env "$@" PROJECT_ROOT="$TEST_TEMP_DIR/proj" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" bash -c '
        source "$FRAMEWORK_ROOT/lib/config.sh"
        source "'"$TEST_TEMP_DIR"'/fn.sh"
        _handover_push_enabled'
}

@test "checkpoint _handover_push_enabled: default is push (T-5507)" {
    [ -s "$TEST_TEMP_DIR/fn.sh" ]
    _enabled
    [ "$status" -eq 0 ]
}

@test "checkpoint _handover_push_enabled: FW_HANDOVER_PUSH=0 turns it off (T-5507)" {
    _enabled FW_HANDOVER_PUSH=0
    [ "$status" -eq 1 ]
}

@test "checkpoint _handover_push_enabled: .framework.yaml HANDOVER_PUSH: 0 turns it off (T-5507)" {
    echo "HANDOVER_PUSH: 0" > "$TEST_TEMP_DIR/proj/.framework.yaml"
    _enabled
    [ "$status" -eq 1 ]
}

@test "checkpoint's detached push retry is guarded by the setting, with no push advice (T-5507)" {
    local body
    body=$(awk '/^_auto_handover_at_critical\(\) \{/,/^}/' "$CHECKPOINT_SH")
    # The guard comes before the only detached push in the function.
    local guard_ln push_ln
    guard_ln=$(grep -n 'if ! _handover_push_enabled; then' <<<"$body" | head -1 | cut -d: -f1)
    push_ln=$(grep -n 'timeout 1800 "\$1" push' <<<"$body" | head -1 | cut -d: -f1)
    [ -n "$guard_ln" ] && [ -n "$push_ln" ]
    [ "$guard_ln" -lt "$push_ln" ]
    [ "$(grep -c 'timeout 1800 "\$1" push' <<<"$body")" -eq 1 ]
    # The opted-out note says the commit stays local and does not advise a push.
    local note
    note=$(sed -n "$((guard_ln + 1))p" <<<"$body")
    [[ "$note" == *"HANDOVER_PUSH=0, project setting"* ]]
    [[ "$note" == *"stays local"* ]]
    [[ "$note" != *"fw push"* && "$note" != *"git push"* ]]
}

@test "pre-compact.sh pushes only through handover.sh --commit (T-5507)" {
    local pc="$FRAMEWORK_ROOT/agents/context/pre-compact.sh"
    grep -q 'bash "\$FRAMEWORK_ROOT/agents/handover/handover.sh" --commit' "$pc"
    [ "$(grep -vE '^\s*#' "$pc" | grep -cE 'git( -C [^ ]+)? push|fw[" ]+ push')" -eq 0 ]
}

@test "bin/claude-fw pushes only through 'fw handover --commit' and honours the setting in its note (T-5507)" {
    local cf="$FRAMEWORK_ROOT/bin/claude-fw"
    grep -q 'bash "\$fwbin" handover --commit' "$cf"
    grep -q 'config get HANDOVER_PUSH' "$cf"
    [ "$(grep -vE '^\s*#' "$cf" | grep -cE 'git( -C [^ ]+)? push')" -eq 0 ]
}

@test "--no-push is unchanged: named as --no-push, logged, nothing pushed (T-4196 control)" {
    git init -q --bare "$TEST_TEMP_DIR/remote.git"
    git init -q "$TEST_TEMP_DIR/repo"
    git -C "$TEST_TEMP_DIR/repo" config user.email t@example.invalid
    git -C "$TEST_TEMP_DIR/repo" config user.name t
    git -C "$TEST_TEMP_DIR/repo" config core.hooksPath /dev/null
    echo a > "$TEST_TEMP_DIR/repo/a.txt"
    git -C "$TEST_TEMP_DIR/repo" add a.txt
    git -C "$TEST_TEMP_DIR/repo" commit -q -m "T-0000: seed"
    git -C "$TEST_TEMP_DIR/repo" remote add origin "$TEST_TEMP_DIR/remote.git"
    awk '/^_push_summary\(\) \{/,/^}/' "$HANDOVER_SH" > "$TEST_TEMP_DIR/fns.sh"
    awk '/^_push_to_remotes\(\) \{/,/^}/' "$HANDOVER_SH" >> "$TEST_TEMP_DIR/fns.sh"
    run env PROJECT_ROOT="$TEST_TEMP_DIR/repo" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
        FW_HANDOVER_PUSH_TIMEOUT=30 NO_PUSH=true bash -c '
            source "$FRAMEWORK_ROOT/lib/config.sh"
            source "'"$TEST_TEMP_DIR"'/fns.sh"
            _push_to_remotes'
    [ "$status" -eq 0 ]
    [[ "$output" == *"Not pushing (--no-push)"* ]]
    grep -q "flag: '--no-push'" "$TEST_TEMP_DIR/repo/.context/working/.gate-bypass-log.yaml"
    [ "$(git -C "$TEST_TEMP_DIR/remote.git" for-each-ref refs/heads | wc -l)" -eq 0 ]
}
