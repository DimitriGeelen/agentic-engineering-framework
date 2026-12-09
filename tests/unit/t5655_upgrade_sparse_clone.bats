#!/usr/bin/env bats
# T-5655 (T-5648 F2, F4): end-to-end leg. A path fw vendor copies that the sparse
# set lacks must fail here, not ship; and an upgrade through the clone path must
# vendor exactly what the full checkout vendored before.
#
# The upstream is a local fixture (no network): a --no-checkout clone of this repo
# with the working copies of bin/fw and lib/upgrade.sh committed on top, so the
# clone carries the code under test. Every clone made here is under TEST_TEMP_DIR.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export FRAMEWORK_ROOT
    mkdir -p "$TEST_TEMP_DIR/home"
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

# Commit the working bin/fw and lib/upgrade.sh onto a no-checkout clone (index only).
make_fixture_upstream() {
    local up="$1" f blob
    git clone -q --shared --no-checkout "$FRAMEWORK_ROOT" "$up"
    git -C "$up" read-tree HEAD
    for f in bin/fw lib/upgrade.sh; do
        blob=$(git -C "$up" hash-object -w "$FRAMEWORK_ROOT/$f")
        git -C "$up" update-index --cacheinfo "100755,$blob,$f"
    done
    git -C "$up" -c user.email=t@t -c user.name=t commit -q -m "T-5655 fixture" --allow-empty
}

# Sorted "sha256  path" for every file under DIR, minus files written per run.
tree_manifest() {
    (cd "$1" && find . -type f ! -name '.fw-vendor-stamp.json' ! -path './.upstream' ! -path '*/__pycache__/*' ! -name '*.pyc' -print0 \
        | sort -z | xargs -0 sha256sum)
}

@test "T-5655: vendoring from a sparse checkout of --print-includes copies every tracked file the full source does" {
    local up="$TEST_TEMP_DIR/up" sp="$TEST_TEMP_DIR/sparse-src"
    make_fixture_upstream "$up"
    git clone -q --no-checkout "$up" "$sp"
    git -C "$sp" config core.sparseCheckout true
    bash "$FRAMEWORK_ROOT/bin/fw" vendor --print-includes | sed 's|^|/|' > "$(git -C "$sp" rev-parse --absolute-git-dir)/info/sparse-checkout"
    git -C "$sp" checkout -q
    [ ! -d "$sp/.context/reviews" ]      # the bulk of the tree stays out

    "$FRAMEWORK_ROOT/bin/fw" vendor --target "$TEST_TEMP_DIR/p-full" --source "$FRAMEWORK_ROOT" >/dev/null 2>&1
    "$FRAMEWORK_ROOT/bin/fw" vendor --target "$TEST_TEMP_DIR/p-sparse" --source "$sp" >/dev/null 2>&1

    # Files the full-source vendor copied that are tracked at the fixture commit
    # (untracked working-tree files cannot be in any clone) must all be present.
    git -C "$up" ls-tree -r --name-only HEAD | sort > "$TEST_TEMP_DIR/lst-tracked"
    (cd "$TEST_TEMP_DIR/p-full/.agentic-framework" && find . -type f | sed 's|^\./||' | sort) > "$TEST_TEMP_DIR/lst-full"
    (cd "$TEST_TEMP_DIR/p-sparse/.agentic-framework" && find . -type f | sed 's|^\./||' | sort) > "$TEST_TEMP_DIR/lst-sparse"
    comm -12 "$TEST_TEMP_DIR/lst-full" "$TEST_TEMP_DIR/lst-tracked" > "$TEST_TEMP_DIR/lst-need"
    [ "$(wc -l < "$TEST_TEMP_DIR/lst-need")" -gt 1000 ]
    run comm -23 "$TEST_TEMP_DIR/lst-need" "$TEST_TEMP_DIR/lst-sparse"
    echo "missing from the sparse source: $output"
    [ -z "$output" ]
}

@test "T-5655: fw upgrade through its own clone vendors the same files sparse as full" {
    local up="$TEST_TEMP_DIR/up" mode proj
    make_fixture_upstream "$up"
    for mode in sparse full; do
        proj="$TEST_TEMP_DIR/proj-$mode"
        "$FRAMEWORK_ROOT/bin/fw" vendor --target "$proj" --source "$FRAMEWORK_ROOT" >/dev/null 2>&1
        cat > "$proj/.framework.yaml" <<YAML
project_name: proj
version: $(tr -d '\n' < "$proj/.agentic-framework/VERSION")
provider: claude
upstream_repo: file://$up
YAML
        local sparse_env=1
        [ "$mode" = full ] && sparse_env=0
        run env -C "$proj" -i PATH="/usr/local/bin:/usr/bin:/bin" HOME="$TEST_TEMP_DIR/home" FW_VERB_TELEMETRY=0 \
            FW_UPGRADE_SPARSE="$sparse_env" "$proj/.agentic-framework/bin/fw" upgrade "$proj"
        echo "$output" > "$TEST_TEMP_DIR/out-$mode"
        [ "$status" -eq 0 ]
    done
    grep -q "Checkout: only the" "$TEST_TEMP_DIR/out-sparse"
    ! grep -q "INFO  full checkout" "$TEST_TEMP_DIR/out-sparse" || false
    grep -q "INFO  full checkout: FW_UPGRADE_SPARSE=0" "$TEST_TEMP_DIR/out-full"

    tree_manifest "$TEST_TEMP_DIR/proj-full/.agentic-framework" > "$TEST_TEMP_DIR/m-full"
    tree_manifest "$TEST_TEMP_DIR/proj-sparse/.agentic-framework" > "$TEST_TEMP_DIR/m-sparse"
    [ "$(wc -l < "$TEST_TEMP_DIR/m-full")" -gt 1000 ]
    run diff "$TEST_TEMP_DIR/m-full" "$TEST_TEMP_DIR/m-sparse"
    echo "$output"
    [ "$status" -eq 0 ]

    # The hooks written from the clone's .claude/settings.json are the same too.
    sed "s|$TEST_TEMP_DIR/proj-full|PROJ|g" "$TEST_TEMP_DIR/proj-full/.claude/settings.json" > "$TEST_TEMP_DIR/s-full"
    sed "s|$TEST_TEMP_DIR/proj-sparse|PROJ|g" "$TEST_TEMP_DIR/proj-sparse/.claude/settings.json" > "$TEST_TEMP_DIR/s-sparse"
    run diff "$TEST_TEMP_DIR/s-full" "$TEST_TEMP_DIR/s-sparse"
    echo "$output"
    [ "$status" -eq 0 ]
}
