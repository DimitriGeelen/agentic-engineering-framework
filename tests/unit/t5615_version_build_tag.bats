#!/usr/bin/env bats
# T-5615: `fw version` / `fw doctor` show the be-tag a build sits exactly on,
# beside the unchanged release-based version. A vendored consumer has no git
# tags, so `fw upgrade` records the tag as `version_tag:` in .framework.yaml
# (lib/version-tag.sh). FW_VERSION and line 1 of `fw version` stay byte-identical,
# and no version comparison reads the new field.

REAL="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"

# A framework tree at $1: real bin/ copied (bin/fw resolves itself via readlink -f),
# everything else symlinked to the real repo (same shape as t4369).
_fw_tree() {
    local d="$1" e
    mkdir -p "$d"
    cp -r "$REAL/bin" "$d/bin"
    for e in lib agents policy FRAMEWORK.md status-transitions.yaml; do
        ln -s "$REAL/$e" "$d/$e"
    done
}

# A tiny git repo standing in for the framework source at upgrade time.
_src_repo() {
    SRC="$TMP/src"
    mkdir -p "$SRC"
    git -C "$SRC" init -q
    git -C "$SRC" -c user.email=t@t -c user.name=t commit -q --allow-empty -m one
    git -C "$SRC" tag v1.8.15
    git -C "$SRC" -c user.email=t@t -c user.name=t commit -q --allow-empty -m two
}

setup() {
    TMP="$(mktemp -d)"
    # shellcheck source=/dev/null
    source "$REAL/lib/version-tag.sh"
    unset PROJECT_ROOT TASKS_DIR CONTEXT_DIR _FW_PATHS_DERIVED_BY CLAUDE_PROJECT_DIR FRAMEWORK_ROOT
}

teardown() { rm -rf "$TMP"; }

@test "T-5615: record writes version_tag when source HEAD is exactly on a be-tag" {
    _src_repo
    git -C "$SRC" tag v1.8.16-be.100
    printf 'version: 1.8.15+1.gabc\nversion_sha: x\n' > "$TMP/fw.yaml"
    fw_record_version_tag "$TMP/fw.yaml" "$SRC"
    grep -qx "version_tag: v1.8.16-be.100" "$TMP/fw.yaml"
    # existing fields untouched
    grep -qx "version: 1.8.15+1.gabc" "$TMP/fw.yaml"
    grep -qx "version_sha: x" "$TMP/fw.yaml"
}

@test "T-5615: record picks the highest be-tag when HEAD carries several" {
    _src_repo
    git -C "$SRC" tag v1.8.16-be.9
    git -C "$SRC" tag v1.8.16-be.10
    printf 'version: 1\n' > "$TMP/fw.yaml"
    fw_record_version_tag "$TMP/fw.yaml" "$SRC"
    grep -qx "version_tag: v1.8.16-be.10" "$TMP/fw.yaml"
}

@test "T-5615: record removes a stale version_tag when HEAD is on no be-tag" {
    _src_repo
    printf 'version: 1\nversion_tag: v1.8.16-be.99\nlast_upgrade: z\n' > "$TMP/fw.yaml"
    fw_record_version_tag "$TMP/fw.yaml" "$SRC"
    ! grep -q "^version_tag:" "$TMP/fw.yaml" || false
    grep -qx "last_upgrade: z" "$TMP/fw.yaml"
}

@test "T-5615: a release tag is not a be-tag (release version already names it)" {
    _src_repo
    git -C "$SRC" tag v1.8.16
    printf 'version: 1\n' > "$TMP/fw.yaml"
    fw_record_version_tag "$TMP/fw.yaml" "$SRC"
    ! grep -q "^version_tag:" "$TMP/fw.yaml"
}

@test "T-5615: record on a source without git leaves the file untouched" {
    mkdir -p "$TMP/nogit"
    printf 'version: 1\nversion_tag: v1.8.16-be.1\n' > "$TMP/fw.yaml"
    cp "$TMP/fw.yaml" "$TMP/before"
    fw_record_version_tag "$TMP/fw.yaml" "$TMP/nogit"
    cmp -s "$TMP/fw.yaml" "$TMP/before"
}

@test "T-5615: display appends the tag in parentheses, and nothing without one" {
    [ "$(fw_version_display 1.8.15+3777.g277042c72 v1.8.16-be.100)" = "1.8.15+3777.g277042c72 (v1.8.16-be.100)" ]
    [ "$(fw_version_display 1.8.15+3777.g277042c72 '')" = "1.8.15+3777.g277042c72" ]
}

@test "T-5615: vendored consumer — fw version shows the recorded tag on a Build line, line 1 unchanged" {
    C="$TMP/consumer"
    mkdir -p "$C/.tasks/active" "$C/.context/working"
    printf 'project_name: consumer\nversion: 1.8.15+3777.g277042c72\nversion_sha: 277042c72\nversion_tag: v1.8.16-be.100\n' > "$C/.framework.yaml"
    _fw_tree "$C/.agentic-framework"
    : > "$C/.agentic-framework/.fw-not-a-project"
    echo "1.8.15+3777.g277042c72" > "$C/.agentic-framework/VERSION"
    run bash -c "cd '$C' && FRAMEWORK_ROOT='$C/.agentic-framework' .agentic-framework/bin/fw version 2>&1"
    [ "$status" -eq 0 ]
    [ "${lines[0]}" = "fw v1.8.15+3777.g277042c72" ]
    grep -qx "Build:     1.8.15+3777.g277042c72 (v1.8.16-be.100)" <<<"$output"
}

@test "T-5615: vendored consumer — a tag recorded for a different version is not shown" {
    C="$TMP/consumer"
    mkdir -p "$C/.tasks/active" "$C/.context/working"
    printf 'project_name: consumer\nversion: 1.8.15+3000.gaaaaaaa\nversion_tag: v1.8.16-be.90\n' > "$C/.framework.yaml"
    _fw_tree "$C/.agentic-framework"
    : > "$C/.agentic-framework/.fw-not-a-project"
    echo "1.8.15+3777.g277042c72" > "$C/.agentic-framework/VERSION"
    run bash -c "cd '$C' && FRAMEWORK_ROOT='$C/.agentic-framework' .agentic-framework/bin/fw version 2>&1"
    [ "$status" -eq 0 ]
    grep -qx "Build:     1.8.15+3777.g277042c72" <<<"$output"
    [[ "$output" != *"be.90"* ]]
}

@test "T-5615: fw_version_tag reads live git tags in a git checkout" {
    _src_repo
    git -C "$SRC" tag v1.8.16-be.7
    [ "$(fw_version_tag "$SRC" "$TMP/none" whatever)" = "v1.8.16-be.7" ]
}

@test "T-5615: no version comparison reads version_tag" {
    # The relation/comparison code must stay release-based (T-4431).
    ! grep -n "version_tag" "$REAL/lib/version-relation.sh" "$REAL/lib/release-tags.sh" || false
    # bin/fw reads it only through lib/version-tag.sh helpers
    ! grep -n "version_tag:" "$REAL/bin/fw"
}
