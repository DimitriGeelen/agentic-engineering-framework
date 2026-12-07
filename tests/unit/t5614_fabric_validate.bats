#!/usr/bin/env bats
# T-5614: fw fabric validate must run real checks and exit non-zero on a problem.
#
# 832 be.101: do_validate printed "checking..." per card, ran nothing and
# returned 0. It now runs the edge-shape predicate (edge_shape.py) and the
# vocabulary lint (normalize.py lint, as vocab-check) via validate.py.

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"

setup() {
    TMP_PROJECT=$(mktemp -d)
    export TMP_PROJECT
    mkdir -p "$TMP_PROJECT/.fabric/components" "$TMP_PROJECT/lib" "$TMP_PROJECT/tests/unit" \
        "$TMP_PROJECT/.context/working" "$TMP_PROJECT/.tasks/active"
    touch "$TMP_PROJECT/lib/a.sh" "$TMP_PROJECT/lib/b.sh"
    printf 'patterns: []\n' > "$TMP_PROJECT/.fabric/watch-patterns.yaml"
    export PROJECT_ROOT="$TMP_PROJECT"
    export FW_DEV=1
    C="$TMP_PROJECT/.fabric/components"
    cat > "$C/lib-a.yaml" <<'EOF'
id: lib/a.sh
name: a
type: script
location: lib/a.sh
depends_on:
- target: lib/b.sh
  type: calls
EOF
    cat > "$C/lib-b.yaml" <<'EOF'
id: lib/b.sh
name: b
type: script
location: lib/b.sh
depended_by:
- target: lib/a.sh
  type: called_by
EOF
}

teardown() {
    [ -d "${TMP_PROJECT:-}" ] && rm -rf "$TMP_PROJECT"
}

_run_validate() {
    cd "$TMP_PROJECT"
    run "$FRAMEWORK_ROOT/bin/fw" fabric validate "$@"
}

@test "T-5614-A: clean corpus exits 0, no 'not yet implemented'" {
    _run_validate
    [ "$status" -eq 0 ]
    [[ "$output" != *"not yet implemented"* ]]
    [[ "$output" == *"2 card(s)"* ]]
}

@test "T-5614-B: malformed edge makes validate exit non-zero and names it" {
    printf -- '- lib/b.sh\n' >> "$C/lib-a.yaml"
    _run_validate
    [ "$status" -ne 0 ]
    [[ "$output" == *"lib-a.yaml"* ]]
    [[ "$output" == *"plain string"* ]]
}

@test "T-5614-C: undeclared edge kind makes validate exit non-zero" {
    sed -i 's/type: calls/type: invokes/' "$C/lib-a.yaml"
    _run_validate
    [ "$status" -ne 0 ]
    [[ "$output" == *"edge kind 'invokes'"* ]]
}

@test "T-5614-D: named component is checked alone" {
    cat > "$C/lib-c.yaml" <<'EOF'
id: lib/c.sh
name: c
type: bogus
location: lib/c.sh
EOF
    _run_validate lib/a.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"1 card(s)"* ]]
    _run_validate lib/c.sh
    [ "$status" -ne 0 ]
    [[ "$output" == *"node type 'bogus'"* ]]
    # also resolvable by card file stem
    _run_validate lib-c
    [ "$status" -ne 0 ]
}

@test "T-5614-E: unknown component exits non-zero" {
    _run_validate lib/nope.sh
    [ "$status" -ne 0 ]
    [[ "$output" == *"no component"* ]]
}

@test "T-5614-F: unreadable card is a finding, not a skip" {
    printf 'id: [unclosed\n' > "$C/broken.yaml"
    _run_validate
    [ "$status" -ne 0 ]
    [[ "$output" == *"broken.yaml"* ]]
}
