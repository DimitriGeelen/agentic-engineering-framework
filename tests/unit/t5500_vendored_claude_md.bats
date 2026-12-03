#!/usr/bin/env bats
#
# T-5500 — `fw vendor` / `fw upgrade` never refreshed .agentic-framework/CLAUDE.md
# (not in do_vendor's includes), so 150-skills-manager kept a v1.3.0 copy that
# documented a 200K window and an absolute budget ladder, and an agent there read
# it as current governance. The vendor now replaces a framework-shipped copy with a
# pointer, moves a possibly-edited copy aside (named in the output), and leaves a
# preserved one alone.
#
# FIXTURES ONLY: a tiny git-tracked framework source and a synthetic consumer.

setup() {
    FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    TMP="$(mktemp -d)"
    SRC="$TMP/src"
    PROJ="$TMP/proj"
    AF="$PROJ/.agentic-framework"

    mkdir -p "$SRC/bin" "$SRC/lib"
    printf '#!/bin/sh\necho stub\n' > "$SRC/bin/fw"; chmod +x "$SRC/bin/fw"
    echo "# framework" > "$SRC/FRAMEWORK.md"
    echo "a v1" > "$SRC/lib/a.sh"
    # An old framework CLAUDE.md, committed then superseded — as v1.3.0's was.
    printf '# CLAUDE.md\nContext window 200K. Ladder 150K/170K/190K.\n' > "$SRC/CLAUDE.md"
    _commit v1
    cp "$SRC/CLAUDE.md" "$TMP/old-claude.md"
    printf '# CLAUDE.md\nR-ladder, default 800000.\n' > "$SRC/CLAUDE.md"
    _commit v2

    mkdir -p "$PROJ"
    git -C "$PROJ" init -q
    _vendor >/dev/null
    [ -f "$AF/FRAMEWORK.md" ]
}

teardown() { rm -rf "$TMP"; }

_commit() {
    git -C "$SRC" init -q 2>/dev/null || true
    git -C "$SRC" -c user.email=t@example.invalid -c user.name=t add -A
    git -C "$SRC" -c user.email=t@example.invalid -c user.name=t commit -qm "$1"
}

_vendor() {
    ( cd "$PROJ" && env FRAMEWORK_ROOT="$FRAMEWORK_ROOT" PROJECT_ROOT="$PROJ" \
        "$FRAMEWORK_ROOT/bin/fw" vendor --target "$PROJ" --source "$SRC" "$@" 2>&1 )
}

@test "vendor never creates a CLAUDE.md when the consumer has none" {
    [ ! -e "$AF/CLAUDE.md" ]
    run _vendor
    [ "$status" -eq 0 ]
    [ ! -e "$AF/CLAUDE.md" ]
}

@test "a stale framework-shipped copy is replaced by the pointer" {
    cp "$TMP/old-claude.md" "$AF/CLAUDE.md"
    run _vendor
    [ "$status" -eq 0 ]
    [[ "$output" == *"REPLACE .agentic-framework/CLAUDE.md"* ]]
    grep -q "fw-vendor-stub: T-5500" "$AF/CLAUDE.md"
    ! grep -q "200K" "$AF/CLAUDE.md" || false
    ! compgen -G "$AF/CLAUDE.md.local-*" >/dev/null || false
    # Idempotent: a second vendor leaves the pointer alone and says nothing.
    run _vendor
    [ "$status" -eq 0 ]
    [[ "$output" != *"CLAUDE.md"* ]]
}

@test "a consumer-edited copy is moved aside and reported, not silently overwritten" {
    printf '# CLAUDE.md\nOur own notes.\n' > "$AF/CLAUDE.md"
    run _vendor
    [ "$status" -eq 0 ]
    [[ "$output" == *"WARN .agentic-framework/CLAUDE.md differs from every framework version"* ]]
    backup=$(ls "$AF"/CLAUDE.md.local-* )
    grep -q "Our own notes." "$backup"
    [[ "$output" == *"$(basename "$backup")"* ]]
    grep -q "fw-vendor-stub: T-5500" "$AF/CLAUDE.md"
}

@test "a copy listed in .fwvendor-preserve.yaml is left untouched" {
    printf '# CLAUDE.md\nOur own notes.\n' > "$AF/CLAUDE.md"
    printf 'files:\n  - path: .agentic-framework/CLAUDE.md\n    reason: ours\n' > "$PROJ/.fwvendor-preserve.yaml"
    run _vendor
    [ "$status" -eq 0 ]
    [[ "$output" == *"listed in .fwvendor-preserve.yaml"* ]]
    grep -q "Our own notes." "$AF/CLAUDE.md"
    ! compgen -G "$AF/CLAUDE.md.local-*" >/dev/null || false
}

@test "--dry-run reports the action and writes nothing" {
    cp "$TMP/old-claude.md" "$AF/CLAUDE.md"
    run _vendor --dry-run
    [ "$status" -eq 0 ]
    [[ "$output" == *"WOULD REPLACE .agentic-framework/CLAUDE.md"* ]]
    cmp -s "$TMP/old-claude.md" "$AF/CLAUDE.md"
}

@test "an older pointer text is rewritten to the current one" {
    printf '<!-- fw-vendor-stub: T-5500 -->\nold pointer\n' > "$AF/CLAUDE.md"
    run _vendor
    [ "$status" -eq 0 ]
    [[ "$output" == *"older pointer text"* ]]
    grep -q "checkpoint.sh budget" "$AF/CLAUDE.md"
}
