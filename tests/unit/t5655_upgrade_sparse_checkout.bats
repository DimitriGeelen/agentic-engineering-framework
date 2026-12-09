#!/usr/bin/env bats
# T-5655 (T-5648 F2, F4): fw upgrade's own clone checks out only the vendored paths.
#
# Fast unit leg: _upgrade_sparse_checkout (lib/upgrade.sh) against tiny fixture
# repos, and bin/fw's `vendor --print-includes` fast path from a tree holding
# only bin/fw and the designer pin. The end-to-end leg (real vendor and real
# upgrade through the clone) is tests/unit/t5655_upgrade_sparse_clone.bats.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export FRAMEWORK_ROOT
    export NO_COLOR=1
    source "$FRAMEWORK_ROOT/lib/colors.sh"
    source "$FRAMEWORK_ROOT/lib/upgrade.sh"
    unset FW_UPGRADE_SPARSE
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

# A tiny upstream: bin/fw is a printer stub naming keep/ and keep2.txt; skip/ is
# what a sparse checkout must leave out. $2 = printer body (default: good list).
make_tiny_upstream() {
    local up="$1" printer="${2:-printf '%s\n' keep keep2.txt  # --print-includes}"
    mkdir -p "$up/bin" "$up/policy" "$up/keep" "$up/skip"
    printf '#!/bin/bash\n%s\n' "$printer" > "$up/bin/fw"
    chmod +x "$up/bin/fw"
    echo 'vendored_path: ""' > "$up/policy/designer-pin.yaml"
    echo a > "$up/keep/a.txt"; echo b > "$up/keep2.txt"; echo big > "$up/skip/big.txt"
    git -C "$up" init -q
    git -C "$up" add -A
    git -C "$up" -c user.email=t@t -c user.name=t commit -q -m init
}

clone_nocheckout() {
    git clone -q --no-checkout "$1" "$2"
}

@test "T-5655: sparse checkout holds exactly the printed paths plus the bootstrap" {
    make_tiny_upstream "$TEST_TEMP_DIR/up"
    clone_nocheckout "$TEST_TEMP_DIR/up" "$TEST_TEMP_DIR/c"
    run _upgrade_sparse_checkout "$TEST_TEMP_DIR/c"
    [ "$status" -eq 0 ]
    [[ "$output" == *"Checkout: only the 2 paths"* ]]
    [[ "$output" != *"INFO"* ]]
    [ -f "$TEST_TEMP_DIR/c/keep/a.txt" ]
    [ -f "$TEST_TEMP_DIR/c/keep2.txt" ]
    [ -f "$TEST_TEMP_DIR/c/bin/fw" ]
    [ ! -e "$TEST_TEMP_DIR/c/skip" ]
}

@test "T-5655: an upstream without --print-includes gets the full checkout and one INFO line" {
    make_tiny_upstream "$TEST_TEMP_DIR/up" 'echo old-fw'
    clone_nocheckout "$TEST_TEMP_DIR/up" "$TEST_TEMP_DIR/c"
    run _upgrade_sparse_checkout "$TEST_TEMP_DIR/c"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'INFO' <<<"$output")" -eq 1 ]
    [[ "$output" == *"INFO  full checkout: the upstream predates fw vendor --print-includes"* ]]
    [ -f "$TEST_TEMP_DIR/c/skip/big.txt" ]
    [ -f "$TEST_TEMP_DIR/c/keep/a.txt" ]
    [ "$(git -C "$TEST_TEMP_DIR/c" config core.sparseCheckout)" = false ]
    [ -z "$(git -C "$TEST_TEMP_DIR/c" status --porcelain)" ]
}

@test "T-5655: git older than 2.25 gets the full checkout and one INFO line" {
    make_tiny_upstream "$TEST_TEMP_DIR/up"
    clone_nocheckout "$TEST_TEMP_DIR/up" "$TEST_TEMP_DIR/c"
    local real_git; real_git="$(command -v git)"
    mkdir -p "$TEST_TEMP_DIR/stub"
    printf '#!/bin/bash\nif [ "$1" = --version ]; then echo "git version 2.20.1"; exit 0; fi\nexec %q "$@"\n' "$real_git" > "$TEST_TEMP_DIR/stub/git"
    chmod +x "$TEST_TEMP_DIR/stub/git"
    PATH="$TEST_TEMP_DIR/stub:$PATH" run _upgrade_sparse_checkout "$TEST_TEMP_DIR/c"
    [ "$status" -eq 0 ]
    [ "$(grep -c 'INFO' <<<"$output")" -eq 1 ]
    [[ "$output" == *"INFO  full checkout: git 2.20 is older than 2.25"* ]]
    [ -f "$TEST_TEMP_DIR/c/skip/big.txt" ]
}

@test "T-5655: a printed path that climbs out of the clone is refused (full checkout)" {
    make_tiny_upstream "$TEST_TEMP_DIR/up" "printf '%s\n' keep ../etc # --print-includes"
    clone_nocheckout "$TEST_TEMP_DIR/up" "$TEST_TEMP_DIR/c"
    run _upgrade_sparse_checkout "$TEST_TEMP_DIR/c"
    [ "$status" -eq 0 ]
    [[ "$output" == *"INFO  full checkout: fw vendor --print-includes printed an unusable path"* ]]
    [ -f "$TEST_TEMP_DIR/c/skip/big.txt" ]
}

@test "T-5655: FW_UPGRADE_SPARSE=0 forces the full checkout" {
    make_tiny_upstream "$TEST_TEMP_DIR/up"
    clone_nocheckout "$TEST_TEMP_DIR/up" "$TEST_TEMP_DIR/c"
    FW_UPGRADE_SPARSE=0 run _upgrade_sparse_checkout "$TEST_TEMP_DIR/c"
    [ "$status" -eq 0 ]
    [[ "$output" == *"INFO  full checkout: FW_UPGRADE_SPARSE=0"* ]]
    [ -f "$TEST_TEMP_DIR/c/skip/big.txt" ]
}

@test "T-5655: bin/fw vendor --print-includes runs from a tree holding only bin/fw and the pin" {
    mkdir -p "$TEST_TEMP_DIR/x/bin" "$TEST_TEMP_DIR/x/policy"
    cp "$FRAMEWORK_ROOT/bin/fw" "$TEST_TEMP_DIR/x/bin/fw"
    printf 'vendored_path: "vendor/designer/d-1.html"  # c\nvalidator_path: "vendor/designer/v-1.py"\n' \
        > "$TEST_TEMP_DIR/x/policy/designer-pin.yaml"
    run env -i PATH=/usr/bin:/bin bash "$TEST_TEMP_DIR/x/bin/fw" vendor --print-includes
    [ "$status" -eq 0 ]
    grep -qx 'lib' <<<"$output"
    grep -qx '.tasks/templates' <<<"$output"
    grep -qx 'FRAMEWORK.md' <<<"$output"
    grep -qx 'vendor/designer/d-1.html' <<<"$output"
    grep -qx 'vendor/designer/v-1.py' <<<"$output"
    ! grep -qx '.claude/settings.json' <<<"$output" || false
    run env -i PATH=/usr/bin:/bin bash "$TEST_TEMP_DIR/x/bin/fw" vendor --print-includes --upgrade
    [ "$status" -eq 0 ]
    grep -qx '.claude/settings.json' <<<"$output"
    grep -qx 'VERSION' <<<"$output"
}

@test "T-5655: do_vendor's includes[] and --print-includes are one list" {
    # Every element do_vendor copies in its main loop comes from _fw_vendor_includes.
    grep -q 'mapfile -t includes < <(_fw_vendor_includes)' "$FRAMEWORK_ROOT/bin/fw"
    ! grep -qE '^[[:space:]]+local includes=\(' "$FRAMEWORK_ROOT/bin/fw" || false
    local printed
    printed=$(bash "$FRAMEWORK_ROOT/bin/fw" vendor --print-includes)
    while IFS= read -r inc; do
        grep -qxF -- "$inc" <<<"$printed"
    done < <(source <(sed -n '/^_fw_vendor_includes() {/,/^}/p' "$FRAMEWORK_ROOT/bin/fw"); _fw_vendor_includes)
}
