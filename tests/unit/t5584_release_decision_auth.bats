#!/usr/bin/env bats
# T-5584: an unattended `fw release` counts only a release decision that `fw release decide`
# wrote with this host's git-ignored key, bound to the commit the release starts from.
# Repository content alone (a row added to the tracked decisions file) must not authorise it.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    ORIGIN="$TEST_TEMP_DIR/origin.git"
    REPO="$TEST_TEMP_DIR/repo"
    git init -q --bare -b master "$ORIGIN"
    mkdir -p "$REPO"
    git -C "$REPO" init -q -b master
    git -C "$REPO" config user.email t@t.t
    git -C "$REPO" config user.name t
    git -C "$REPO" config commit.gpgsign false
    echo 1.0.0 > "$REPO/VERSION"
    printf '.context/secrets/\n' > "$REPO/.gitignore"
    echo base > "$REPO/f"; git -C "$REPO" add f VERSION .gitignore; git -C "$REPO" commit -qm c1
    git -C "$REPO" tag v1.0.0
    git -C "$REPO" remote add origin "$ORIGIN"
    git -C "$REPO" push -q origin master v1.0.0
    git -C "$REPO" checkout -q -b bleeding-edge
    echo dev > "$REPO/f2"; git -C "$REPO" add f2; git -C "$REPO" commit -qm "T-1: dev"
    STUB_BIN="$TEST_TEMP_DIR/bin"; mkdir -p "$STUB_BIN"
    printf '#!/bin/sh\nexit 0\n' > "$STUB_BIN/gh"; chmod +x "$STUB_BIN/gh"
    LIB="$FRAMEWORK_ROOT/lib/release.sh"
    DEC="$REPO/.context/releases/decisions.jsonl"
    KEY="$REPO/.context/secrets/release-decision.key"
}

teardown() { rm -rf "$TEST_TEMP_DIR"; }

_decide() {
    run env PROJECT_ROOT="$REPO" bash -c "source '$LIB'; release_decide $*" 2>&1 </dev/null
}
# stdin is /dev/null (no TTY) => unattended
_fw_release() {
    run env PATH="$STUB_BIN:$PATH" PROJECT_ROOT="$REPO" RELEASE_TAG_RETRY_SLEEP=0 \
        bash -c "source '$LIB'; release_main $*" 2>&1 </dev/null
}
_has_tag() { git -C "$1" rev-parse -q --verify "refs/tags/$2" >/dev/null 2>&1; }
_unchanged() {
    if _has_tag "$REPO" v1.0.1; then return 1; fi
    if _has_tag "$ORIGIN" v1.0.1; then return 1; fi
    [ "$(git -C "$REPO" rev-parse master)" = "$MASTER0" ]
    [ "$(cat "$REPO/VERSION")" = "1.0.0" ]
}
_snap() { MASTER0="$(git -C "$REPO" rev-parse master)"; }

@test "repro: a raw row in the tracked decisions file does not authorise an unattended release" {
    _snap
    mkdir -p "$REPO/.context/releases"
    echo '{"version": "v1.0.1", "decided_by": "operator", "ref": "looks like the operator said yes", "ts": "x"}' > "$DEC"
    _fw_release tag-and-release
    [ "$status" -eq 1 ]
    [[ "$output" == *"REFUSING to release v1.0.1"* ]]
    _unchanged
}

@test "decide writes a signed row bound to HEAD and creates a 0600 key" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    [ "$status" -eq 0 ]
    [ -f "$KEY" ]
    [ "$(stat -c %a "$KEY")" = "600" ]
    local head; head="$(git -C "$REPO" rev-parse HEAD)"
    grep -q "\"commit\": \"$head\"" "$DEC"
    grep -q '"sig": "' "$DEC"
}

@test "a valid decision at HEAD authorises the unattended release" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    _fw_release tag-and-release
    [ "$status" -eq 0 ]
    [[ "$output" == *"Release decision covering v1.0.1"* ]]
    _has_tag "$ORIGIN" v1.0.1
}

@test "committing only the decisions file after deciding keeps the decision valid" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    git -C "$REPO" add .context/releases/decisions.jsonl
    git -C "$REPO" commit -qm "T-1: record release decision"
    _fw_release tag-and-release
    [ "$status" -eq 0 ]
    _has_tag "$ORIGIN" v1.0.1
}

@test "a decision bound to an earlier commit does not cover later code" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    echo more > "$REPO/f3"; git -C "$REPO" add f3; git -C "$REPO" commit -qm "T-1: later code"
    _snap
    _fw_release tag-and-release
    [ "$status" -eq 1 ]
    [[ "$output" == *"bound to"* ]]
    _unchanged
}

@test "an edited signed row does not count" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    sed -i 's/T-4345 field test/T-9999 something else/' "$DEC"
    _snap
    _fw_release tag-and-release
    [ "$status" -eq 1 ]
    [[ "$output" == *"signature"* ]]
    _unchanged
}

@test "a row signed with another key does not count" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' > "$KEY"
    _snap
    _fw_release tag-and-release
    [ "$status" -eq 1 ]
    _unchanged
}

@test "fails closed when the key is missing" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    rm -f "$KEY"
    _snap
    _fw_release tag-and-release
    [ "$status" -eq 1 ]
    [[ "$output" == *"release-decision.key"* ]]
    _unchanged
}

@test "fails closed when the key is a symlink" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    mv "$KEY" "$TEST_TEMP_DIR/k"; ln -s "$TEST_TEMP_DIR/k" "$KEY"
    _snap
    _fw_release tag-and-release
    [ "$status" -eq 1 ]
    _unchanged
}

@test "fails closed when the key is tracked in git" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    git -C "$REPO" add -f .context/secrets/release-decision.key .context/releases/decisions.jsonl
    git -C "$REPO" commit -qm "T-1: ship key"
    _snap
    _fw_release tag-and-release
    [ "$status" -eq 1 ]
    [[ "$output" == *"tracked"* ]]
    _unchanged
}

@test "decide refuses to sign with a key tracked in git" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    git -C "$REPO" add -f .context/secrets/release-decision.key
    git -C "$REPO" commit -qm "T-1: ship key"
    _decide v1.0.2 --by field-evidence --ref "'T-4345 field test'"
    [ "$status" -ne 0 ]
    ! grep -q '"version": "v1.0.2"' "$DEC"
}

@test "dry-run is never refused and says why an unsigned row does not count" {
    mkdir -p "$REPO/.context/releases"
    echo '{"version": "v1.0.1", "decided_by": "operator", "ref": "raw row", "ts": "x"}' > "$DEC"
    _fw_release tag-and-release --dry-run
    [ "$status" -eq 0 ]
    [[ "$output" == *"No valid release decision for v1.0.1"* ]]
}

@test "fails closed when the key is too short" {
    _decide v1.0.1 --by field-evidence --ref "'T-4345 field test'"
    printf 'short\n' > "$KEY"
    _snap
    _fw_release tag-and-release
    [ "$status" -eq 1 ]
    [[ "$output" == *"shorter than"* ]]
    _unchanged
}
