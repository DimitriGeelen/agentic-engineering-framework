#!/usr/bin/env bats
# T-4500: pre-release notices tell field projects how to clone a -be tag.
# T-5656 (T-5648 F3): the be-tag notice now prints the partial + sparse recipe and
# says --depth is not needed (fw upgrade unshallows itself), so its old
# "NON-SHALLOW / foreign-source / fetch --unshallow" wording is gone; the full
# recipe is pinned in t5656_be_notice_sparse_recipe.bats. The issue comment
# (lib/issues.py) still carries the non-shallow wording and is pinned below.
# Temp repos only — nothing here tags or pushes the framework repo.

ROOT="${BATS_TEST_DIRNAME}/../.."

setup() {
    TMP="$(mktemp -d)"
    REPO="$TMP/repo"
    mkdir -p "$REPO"
    git -C "$REPO" init -q -b bleeding-edge
    git -C "$REPO" config user.email t@t; git -C "$REPO" config user.name t
    echo a > "$REPO/f"; git -C "$REPO" add f; git -C "$REPO" commit -qm a
    git -C "$REPO" tag -a v1.8.13 -m r
    echo b >> "$REPO/f"; git -C "$REPO" commit -qam b
    export PROJECT_ROOT="$REPO"
    unset FW_DEV_BRANCH FW_RELEASE_BRANCH FW_RELEASE_TAG_PATTERN
}
teardown() { rm -rf "$TMP"; }

rel() { ( cd "$REPO"; source "$ROOT/lib/release.sh"; "$@" ); }

render_testing() {
    python3 -c 'import sys, argparse; sys.path.insert(0, sys.argv[1]); import issues
a = argparse.Namespace(stage="available-for-testing", task=["T-1"], text="", version=sys.argv[2], test_cmd="")
sys.stdout.write(issues.render(a, "2026-10-20"))' "$ROOT/lib" "$1"
}

@test "be-tag notice prints the partial clone recipe for the new tag and says --depth is not needed" {
    run rel release_be_tag
    [ "$status" -eq 0 ]
    [[ "$output" == *"Tagged"*"v1.8.14-be.1"* ]]
    [[ "$output" == *"git clone --filter=blob:none --no-checkout --branch v1.8.14-be.1"* ]]
    [[ "$output" == *"No --depth needed"* ]]
    [[ "$output" != *"foreign-source"* ]]
    [[ "$output" != *"--depth 1"* ]]
}

@test "be-tag on an already-tagged HEAD repeats the notice" {
    rel release_be_tag >/dev/null
    run rel release_be_tag
    [ "$status" -eq 0 ]
    [[ "$output" == *"already tagged v1.8.14-be.1"* ]]
    [[ "$output" == *"--no-checkout --branch v1.8.14-be.1"* ]]
    [[ "$output" == *"sparse-checkout set --no-cone"* ]]
}

@test "available-for-testing comment for a -be version carries the non-shallow wording" {
    run render_testing v1.8.15-be.1
    [ "$status" -eq 0 ]
    [[ "$output" == *"non-shallow clone"* ]]
    [[ "$output" == *"fetch --unshallow"* ]]
    [[ "$output" == *"foreign-source"* ]]
}

@test "available-for-testing comment for a plain release version has no clone note" {
    run render_testing v1.8.15
    [ "$status" -eq 0 ]
    [[ "$output" != *"non-shallow"* ]]
    [[ "$output" == *"available for testing in **v1.8.15**"* ]]
}
