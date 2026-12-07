#!/usr/bin/env bats
# T-5609 (T-5563 GO, slice 3): fw upgrade runs the consumer's own vendored
# fabric normalize on .fabric/components once, after the vendor step succeeds.
#
# Same harness shape as t4821: do_upgrade against a synthetic consumer. do_vendor
# is stubbed to "deliver" the vendored normalize (normalize.py + vocabulary.py),
# so the step runs the consumer's copy, not the framework's.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export FRAMEWORK_ROOT
    export PROJECT_ROOT="$TEST_TEMP_DIR"
    export FW_VERSION="1.5.0"
    export NO_COLOR=1
    export REAL_HOME="$HOME"
    export HOME="$TEST_TEMP_DIR/home"
    mkdir -p "$HOME"
    source "$FRAMEWORK_ROOT/lib/colors.sh"
    source "$FRAMEWORK_ROOT/lib/upgrade.sh"

    PROJ="$TEST_TEMP_DIR/proj"
    mkdir -p "$PROJ/.agentic-framework/lib/templates"
    printf 'project_name: proj\nversion: 1.5.0\n' > "$PROJ/.framework.yaml"
    VENDOR_FAIL=0
    # The vendor step delivers the fabric normalizer into the consumer's copy.
    do_vendor() {
        local t="" dry=0 pre=0
        while [ $# -gt 0 ]; do
            case $1 in --target) t="$2"; shift 2 ;; --dry-run) dry=1; shift ;; --precheck) pre=1; shift ;; *) shift ;; esac
        done
        # VENDOR_FAIL=precheck: the upgrade refuses before any step writes.
        # VENDOR_FAIL=sync: the precheck passes, the vendor step itself fails.
        [ "$pre" = 1 ] && { [ "$VENDOR_FAIL" = precheck ] && return 1; return 0; }
        [ "$VENDOR_FAIL" = sync ] && return 1
        [ "$dry" = 1 ] && return 0
        mkdir -p "$t/.agentic-framework/agents/fabric/lib"
        cp "$FRAMEWORK_ROOT/agents/fabric/lib/normalize.py" \
           "$FRAMEWORK_ROOT/agents/fabric/lib/vocabulary.py" \
           "$t/.agentic-framework/agents/fabric/lib/"
        return 0
    }
}

teardown() {
    export HOME="$REAL_HOME"
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

# Two cards on the old vocabulary: `uses` / `uses_by`.
old_vocab_cards() {
    mkdir -p "$PROJ/.fabric/components"
    cat > "$PROJ/.fabric/components/a.yaml" <<'EOF'
id: a.py
name: a.py
type: script
location: a.py
depends_on:
- target: b.py
  type: uses
EOF
    cat > "$PROJ/.fabric/components/b.yaml" <<'EOF'
id: b.py
name: b.py
type: script
location: b.py
depended_by:
- target: a.py
  type: uses_by
EOF
}

unmapped_card() {
    cat > "$PROJ/.fabric/components/c.yaml" <<'EOF'
id: c.py
name: c.py
type: script
location: c.py
depends_on:
- target: a.py
  type: frobnicates
EOF
}

@test "T-5609: old-vocabulary cards are normalized and the operator is told to commit them" {
    old_vocab_cards
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    [[ "$output" == *"Component fabric vocabulary"* ]]
    [[ "$output" == *"2 cards changed"* ]]
    [[ "$output" == *"commit"* ]]
    grep -q 'type: imports' "$PROJ/.fabric/components/a.yaml"
    grep -q 'type: imported_by' "$PROJ/.fabric/components/b.yaml"
    ! grep -q 'type: uses' "$PROJ/.fabric/components/a.yaml"
}

@test "T-5609: a second upgrade changes no card" {
    old_vocab_cards
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    cp -r "$PROJ/.fabric/components" "$TEST_TEMP_DIR/after1"
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    [[ "$output" == *"0 cards changed"* ]]
    diff -r "$PROJ/.fabric/components" "$TEST_TEMP_DIR/after1"
}

@test "T-5609: a consumer without .fabric/components is skipped with one line" {
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'no .fabric/components' <<<"$output")" -eq 1 ]
    [ ! -e "$PROJ/.fabric" ]
}

@test "T-5609: unmapped kinds are reported with the inspect command and the upgrade still exits 0" {
    old_vocab_cards
    unmapped_card
    cp "$PROJ/.fabric/components/c.yaml" "$TEST_TEMP_DIR/c.before"
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    [[ "$output" == *"frobnicates"* ]]
    [[ "$output" == *".agentic-framework/bin/fw fabric normalize"* ]]
    cmp "$PROJ/.fabric/components/c.yaml" "$TEST_TEMP_DIR/c.before"
    grep -q 'type: imports' "$PROJ/.fabric/components/a.yaml"
}

@test "T-5613: nothing unmapped is stated as 'unmapped: 0', live and --dry-run" {
    old_vocab_cards
    run do_upgrade "$PROJ" --dry-run
    [ "$status" -eq 0 ]
    [[ "$output" == *"unmapped: 0"* ]]
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    [[ "$output" == *"2 cards changed"* ]]
    [[ "$output" == *"unmapped: 0"* ]]
    [[ "$output" != *"NOTE"*"unmapped edge kind"* ]]
}

@test "T-5613: with unmapped kinds, no 'unmapped: 0' line appears" {
    old_vocab_cards
    unmapped_card
    run do_upgrade "$PROJ"
    [ "$status" -eq 0 ]
    [[ "$output" != *"unmapped: 0"* ]]
    [[ "$output" == *"1 unmapped edge kind"* ]]
}

@test "T-5609: --dry-run previews and changes no card" {
    old_vocab_cards
    cp -r "$PROJ/.fabric/components" "$TEST_TEMP_DIR/before"
    run do_upgrade "$PROJ" --dry-run
    [ "$status" -eq 0 ]
    [[ "$output" == *"Component fabric vocabulary"* ]]
    [[ "$output" == *"would change 2"* ]]
    diff -r "$PROJ/.fabric/components" "$TEST_TEMP_DIR/before"
}

@test "T-5609: a failed vendor step does not run the normalizer" {
    old_vocab_cards
    cp -r "$PROJ/.fabric/components" "$TEST_TEMP_DIR/before"
    VENDOR_FAIL=sync
    run do_upgrade "$PROJ"
    [[ "$output" == *"vendor step did not succeed"* ]]
    diff -r "$PROJ/.fabric/components" "$TEST_TEMP_DIR/before"
}

@test "T-5609: a refused upgrade never reaches the normalizer" {
    old_vocab_cards
    cp -r "$PROJ/.fabric/components" "$TEST_TEMP_DIR/before"
    VENDOR_FAIL=precheck
    run do_upgrade "$PROJ"
    [ "$status" -ne 0 ]
    [[ "$output" == *"REFUSED"* ]]
    [[ "$output" != *"Component fabric vocabulary"* ]]
    diff -r "$PROJ/.fabric/components" "$TEST_TEMP_DIR/before"
}
