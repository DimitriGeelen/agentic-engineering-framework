#!/usr/bin/env bats
# #58: the doc-drift check of `fw doctor` read $FRAMEWORK_ROOT/CLAUDE.md. In a vendored
# project that is the framework's copy under .agentic-framework/ (a short pointer file since
# T-5500), not the project's own CLAUDE.md, so the WARN measured the wrong document and the
# project could not fix it. The check now runs only in the framework repo; a consumer gets
# a SKIP line that says why.
#
# A full `fw doctor` is slow and reads the host (see t2452_doctor_quick.bats), so these
# tests run the real block, cut out of do_doctor, against small fixture trees.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    TEST_TEMP_DIR="$(mktemp -d)"
    sed -n '/^    # Doc-drift check: /,/^    # T-1278: /p' "$REPO_ROOT/bin/fw" > "$TEST_TEMP_DIR/block"
}

teardown() { [ -n "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"; return 0; }

# _framework_tree <dir> <verb documented in CLAUDE.md> — a bin/fw that routes alpha and beta.
_framework_tree() {
    mkdir -p "$1/bin"
    printf 'case "$cmd" in\n    alpha)\n        ;;\n    beta)\n        ;;\nesac\n' > "$1/bin/fw"
    printf '| Action | `fw %s` |\n' "$2" > "$1/CLAUDE.md"
}

# _run_check <FRAMEWORK_ROOT> <PROJECT_ROOT> — prints the check's lines, then the warning count.
_run_check() {
    run bash -c '
        FRAMEWORK_ROOT="$1" PROJECT_ROOT="$2" RED= GREEN= YELLOW= CYAN= NC= warnings=0
        eval "check() {
$(cat "$3")
}"
        check
        echo "warnings=$warnings"
    ' _ "$1" "$2" "$TEST_TEMP_DIR/block"
    [ "$status" -eq 0 ]
}

@test "#58: the doc-drift block is found in bin/fw (anchor for the tests below)" {
    grep -q 'Quick Reference coverage' "$TEST_TEMP_DIR/block"
    grep -q '^    # T-1278: ' "$TEST_TEMP_DIR/block"
}

@test "#58: in a consumer the check prints a SKIP line and no warning" {
    _framework_tree "$TEST_TEMP_DIR/project/.agentic-framework" alpha
    _run_check "$TEST_TEMP_DIR/project/.agentic-framework" "$TEST_TEMP_DIR/project"
    [[ "$output" == *"SKIP  Doc drift (consumer project"* ]]
    [[ "$output" != *"WARN"* ]]
    [[ "$output" == *"warnings=0"* ]]
}

@test "#58: a consumer whose vendored copy has no CLAUDE.md gets the same SKIP line" {
    _framework_tree "$TEST_TEMP_DIR/project/.agentic-framework" alpha
    rm "$TEST_TEMP_DIR/project/.agentic-framework/CLAUDE.md"
    _run_check "$TEST_TEMP_DIR/project/.agentic-framework" "$TEST_TEMP_DIR/project"
    [[ "$output" == *"SKIP  Doc drift (consumer project"* ]]
}

@test "#58: in the framework repo an undocumented verb is still reported" {
    _framework_tree "$TEST_TEMP_DIR/framework" alpha
    _run_check "$TEST_TEMP_DIR/framework" "$TEST_TEMP_DIR/framework"
    [[ "$output" == *"WARN  Doc drift: 1 fw subcommand(s) missing"* ]]
    [[ "$output" == *"Missing: beta"* ]]
    [[ "$output" == *"warnings=1"* ]]
}
