#!/usr/bin/env bats
# T-5516: the T-3850 local-file refusal names a third way out when a listed file
# is a local EDIT of a framework file: reverse the patch (upstream may carry it
# now) and re-run. Origin: aef-greenfield-test, 2026-12-04 — fw upgrade refused
# on the three files their HANDOVER_PUSH patch had edited, which T-5507 shipped
# upstream; the refusal offered only keep or lose.
#
# Wording only: the refusal and its exit code are unchanged (t3850, t4278).

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export NO_COLOR=1
    export REAL_HOME="$HOME"
    export HOME="$TEST_TEMP_DIR/home"
    mkdir -p "$HOME"
    PROJ="$TEST_TEMP_DIR/proj"
    mkdir -p "$PROJ"
    git -C "$PROJ" init -q
    git -C "$PROJ" -c user.email=t@example.invalid -c user.name=t commit -q --allow-empty -m init
    _fw vendor --target "$PROJ" >/dev/null 2>&1
    [ -f "$PROJ/.agentic-framework/.fw-vendor-stamp.json" ]
    local ver
    ver=$(grep -m1 '^version:' "$FRAMEWORK_ROOT/.framework.yaml" 2>/dev/null | sed 's/^version:[[:space:]]*//')
    printf 'project_name: proj\nversion: %s\n' "${ver:-1.0.0}" > "$PROJ/.framework.yaml"
}

teardown() {
    export HOME="$REAL_HOME"
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

_fw() {
    ( cd "$FRAMEWORK_ROOT" && env -u PROJECT_ROOT FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
        FW_UNDECIDABLE_VERSION_PROCEED=1 "$FRAMEWORK_ROOT/bin/fw" "$@" )
}

_edit_framework_file() {
    echo "# local HANDOVER_PUSH patch" >> "$PROJ/.agentic-framework/lib/update.sh"
}

@test "T-5516: fw upgrade refusal on an edited framework file names reverse-the-patch" {
    _edit_framework_file
    cp "$PROJ/.agentic-framework/lib/update.sh" "$TEST_TEMP_DIR/edited"
    run _fw upgrade "$PROJ"
    [ "$status" -ne 0 ]
    [[ "$output" == *"REFUSED"* ]]
    [[ "$output" == *"lib/update.sh"* ]]
    [[ "$output" == *"Reverse it"* ]]
    [[ "$output" == *"git checkout"* ]]
    [[ "$output" == *"git revert"* ]]
    [[ "$output" != *"[1/10]"* ]]
    cmp "$PROJ/.agentic-framework/lib/update.sh" "$TEST_TEMP_DIR/edited"
}

@test "T-5516: fw vendor real-run refusal on an edited framework file names reverse-the-patch" {
    _edit_framework_file
    run _fw vendor --target "$PROJ"
    [ "$status" -ne 0 ]
    [[ "$output" == *"REFUSED"* ]]
    [[ "$output" == *"Reverse it"* ]]
    [[ "$output" == *"git revert"* ]]
}

@test "T-5516: refusal on local-only files does not show the reverse hint" {
    echo "local blueprint" > "$PROJ/.agentic-framework/web/local_only.py"
    run _fw upgrade "$PROJ"
    [ "$status" -ne 0 ]
    [[ "$output" == *"REFUSED"* ]]
    [[ "$output" == *"local_only.py"* ]]
    [[ "$output" != *"Reverse it"* ]]
    run _fw vendor --target "$PROJ"
    [ "$status" -ne 0 ]
    [[ "$output" != *"Reverse it"* ]]
}
