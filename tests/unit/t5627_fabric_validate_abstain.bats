#!/usr/bin/env bats
# T-5627: `fw fabric validate` passes validate.py's exit 2 (cannot judge)
# through fabric.sh/drift.sh unchanged — an empty fabric is never a pass.

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"

setup() {
    TMP_PROJECT=$(mktemp -d)
    mkdir -p "$TMP_PROJECT/.fabric/components" "$TMP_PROJECT/.context/working" "$TMP_PROJECT/.tasks/active"
    printf 'patterns: []\n' > "$TMP_PROJECT/.fabric/watch-patterns.yaml"
    export PROJECT_ROOT="$TMP_PROJECT"
    export FW_DEV=1
}

teardown() {
    [ -d "${TMP_PROJECT:-}" ] && rm -rf "$TMP_PROJECT"
}

@test "T-5627-A: zero cards exits 2 through fw fabric validate" {
    cd "$TMP_PROJECT"
    run "$FRAMEWORK_ROOT/bin/fw" fabric validate
    [ "$status" -eq 2 ]
    [[ "$output" == *"cannot judge"* ]]
}

@test "T-5627-B: duplicate id exits 1 through fw fabric validate" {
    for f in a b; do
        printf 'id: lib/x.sh\nname: %s\ntype: script\nlocation: lib/%s.sh\n' "$f" "$f" \
            > "$TMP_PROJECT/.fabric/components/lib-$f.yaml"
    done
    cd "$TMP_PROJECT"
    run "$FRAMEWORK_ROOT/bin/fw" fabric validate
    [ "$status" -eq 1 ]
    [[ "$output" == *"duplicate id 'lib/x.sh'"* ]]
}
