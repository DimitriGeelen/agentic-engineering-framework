#!/usr/bin/env bats
# T-5631: between be-tags, show the nearest earlier be-tag and the commit
# distance (`git describe --tags --match 'v*-be.*'`), e.g.
#   Build:     1.8.15+3881.g29830a042 (v1.8.16-be.105 + 3 commits)
# Exactly on a tag the T-5615 output is unchanged; with no reachable be-tag
# nothing extra is shown. FW_VERSION and every version comparison are untouched.

REAL="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"

_fw_tree() {
    local d="$1" e
    mkdir -p "$d"
    cp -r "$REAL/bin" "$d/bin"
    for e in lib agents policy FRAMEWORK.md status-transitions.yaml; do
        ln -s "$REAL/$e" "$d/$e"
    done
}

_commit() { git -C "$SRC" -c user.email=t@t -c user.name=t commit -q --allow-empty -m "$1"; }

_src_repo() {
    SRC="$TMP/src"
    mkdir -p "$SRC"
    git -C "$SRC" init -q
    _commit one
    git -C "$SRC" tag v1.8.15
    _commit two
}

setup() {
    TMP="$(mktemp -d)"
    # shellcheck source=/dev/null
    source "$REAL/lib/version-tag.sh"
    unset PROJECT_ROOT TASKS_DIR CONTEXT_DIR _FW_PATHS_DERIVED_BY CLAUDE_PROJECT_DIR FRAMEWORK_ROOT
}

teardown() { rm -rf "$TMP"; }

@test "T-5631: record writes nearest be-tag and distance when HEAD is after a be-tag" {
    _src_repo
    git -C "$SRC" tag v1.8.16-be.105
    _commit a; _commit b; _commit c
    printf 'version: 1.8.15+4.gabc\nversion_sha: x\n' > "$TMP/fw.yaml"
    fw_record_version_tag "$TMP/fw.yaml" "$SRC"
    grep -qx "version_tag: v1.8.16-be.105" "$TMP/fw.yaml"
    grep -qx "version_tag_distance: 3" "$TMP/fw.yaml"
    grep -qx "version: 1.8.15+4.gabc" "$TMP/fw.yaml"
    grep -qx "version_sha: x" "$TMP/fw.yaml"
}

@test "T-5631: record updates an existing distance and tag in place" {
    _src_repo
    git -C "$SRC" tag v1.8.16-be.105
    _commit a
    printf 'version: 1\nversion_tag: v1.8.16-be.99\nversion_tag_distance: 7\nlast_upgrade: z\n' > "$TMP/fw.yaml"
    fw_record_version_tag "$TMP/fw.yaml" "$SRC"
    grep -qx "version_tag: v1.8.16-be.105" "$TMP/fw.yaml"
    grep -qx "version_tag_distance: 1" "$TMP/fw.yaml"
    [ "$(grep -c '^version_tag' "$TMP/fw.yaml")" -eq 2 ]
    grep -qx "last_upgrade: z" "$TMP/fw.yaml"
}

@test "T-5631: exactly on a be-tag a stale distance is dropped (T-5615 shape)" {
    _src_repo
    git -C "$SRC" tag v1.8.16-be.106
    printf 'version: 1\nversion_tag: v1.8.16-be.105\nversion_tag_distance: 3\n' > "$TMP/fw.yaml"
    fw_record_version_tag "$TMP/fw.yaml" "$SRC"
    grep -qx "version_tag: v1.8.16-be.106" "$TMP/fw.yaml"
    ! grep -q "^version_tag_distance:" "$TMP/fw.yaml" || false
}

@test "T-5631: no reachable be-tag removes both fields" {
    _src_repo
    printf 'version: 1\nversion_tag: v1.8.16-be.105\nversion_tag_distance: 3\n' > "$TMP/fw.yaml"
    fw_record_version_tag "$TMP/fw.yaml" "$SRC"
    ! grep -q "^version_tag" "$TMP/fw.yaml" || false
}

@test "T-5631: a release tag nearer than the be-tag does not count" {
    _src_repo
    git -C "$SRC" tag v1.8.16-be.105
    _commit a
    git -C "$SRC" tag v1.8.16
    _commit b
    printf 'version: 1\n' > "$TMP/fw.yaml"
    fw_record_version_tag "$TMP/fw.yaml" "$SRC"
    grep -qx "version_tag: v1.8.16-be.105" "$TMP/fw.yaml"
    grep -qx "version_tag_distance: 2" "$TMP/fw.yaml"
}

@test "T-5631: fw_version_tag in a git checkout answers live with the distance" {
    _src_repo
    git -C "$SRC" tag v1.8.16-be.105
    _commit a; _commit b; _commit c
    [ "$(fw_version_tag "$SRC" "$TMP/none" whatever)" = "v1.8.16-be.105 + 3 commits" ]
    _commit d
    git -C "$SRC" tag v1.8.16-be.106
    [ "$(fw_version_tag "$SRC" "$TMP/none" whatever)" = "v1.8.16-be.106" ]
}

@test "T-5631: one commit after reads singular" {
    _src_repo
    git -C "$SRC" tag v1.8.16-be.105
    _commit a
    [ "$(fw_version_tag "$SRC" "$TMP/none" whatever)" = "v1.8.16-be.105 + 1 commit" ]
}

@test "T-5631: git checkout with no be-tag shows nothing" {
    _src_repo
    [ -z "$(fw_version_tag "$SRC" "$TMP/none" whatever)" ]
}

@test "T-5631: vendored consumer — fw version Build line shows tag + distance, line 1 unchanged" {
    C="$TMP/consumer"
    mkdir -p "$C/.tasks/active" "$C/.context/working"
    printf 'project_name: consumer\nversion: 1.8.15+3881.g29830a042\nversion_sha: 29830a042\nversion_tag: v1.8.16-be.105\nversion_tag_distance: 3\n' > "$C/.framework.yaml"
    _fw_tree "$C/.agentic-framework"
    : > "$C/.agentic-framework/.fw-not-a-project"
    echo "1.8.15+3881.g29830a042" > "$C/.agentic-framework/VERSION"
    run bash -c "cd '$C' && FRAMEWORK_ROOT='$C/.agentic-framework' .agentic-framework/bin/fw version 2>&1"
    [ "$status" -eq 0 ]
    [ "${lines[0]}" = "fw v1.8.15+3881.g29830a042" ]
    grep -qx "Build:     1.8.15+3881.g29830a042 (v1.8.16-be.105 + 3 commits)" <<<"$output"
}

@test "T-5631: vendored consumer — distance recorded for another version is not shown" {
    C="$TMP/consumer"
    mkdir -p "$C/.tasks/active" "$C/.context/working"
    printf 'project_name: consumer\nversion: 1.8.15+3000.gaaaaaaa\nversion_tag: v1.8.16-be.90\nversion_tag_distance: 4\n' > "$C/.framework.yaml"
    _fw_tree "$C/.agentic-framework"
    : > "$C/.agentic-framework/.fw-not-a-project"
    echo "1.8.15+3881.g29830a042" > "$C/.agentic-framework/VERSION"
    run bash -c "cd '$C' && FRAMEWORK_ROOT='$C/.agentic-framework' .agentic-framework/bin/fw version 2>&1"
    [ "$status" -eq 0 ]
    grep -qx "Build:     1.8.15+3881.g29830a042" <<<"$output"
    [[ "$output" != *"be.90"* ]]
}

@test "T-5631: upgrade prints a build line beside the version update" {
    grep -q 'fw_version_tag "\$FRAMEWORK_ROOT"' "$REAL/lib/upgrade.sh"
}

@test "T-5631: version-tag.sh's describe matches only be-tags" {
    lines_with_tags="$(grep -nE 'git .*describe[^|;]*--tags' "$REAL/lib/version-tag.sh" | grep -vE '^[0-9]+:[[:space:]]*#')"
    [ -n "$lines_with_tags" ]
    ! grep -vq -- "--match 'v\[0-9\]\*-be\.\*'" <<<"$lines_with_tags" || false
}

@test "T-5631: no version comparison reads version_tag_distance" {
    ! grep -n "version_tag" "$REAL/lib/version-relation.sh" "$REAL/lib/release-tags.sh" || false
    ! grep -n "version_tag_distance" "$REAL/bin/fw" || false
}
