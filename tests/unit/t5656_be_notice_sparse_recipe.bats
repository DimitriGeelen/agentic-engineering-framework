#!/usr/bin/env bats
# T-5656 (T-5648 F3): the field-project notice `fw release be-tag` prints is the
# partial + sparse hand-clone recipe, with the path list from the same source
# fw upgrade's own clone uses (`fw vendor --print-includes --upgrade`, T-5655).
# The out-of-date "shallow clone is refused as foreign-source" line is gone.

ROOT="${BATS_TEST_DIRNAME}/../.."

notice() { ( source "$ROOT/lib/release-tags.sh"; release_be_upgrade_notice "$1" ); }

@test "T-5656: notice prints the partial + sparse clone recipe for the tag" {
    run notice v1.8.16-be.200
    [ "$status" -eq 0 ]
    grep -qF 'git clone --filter=blob:none --no-checkout --branch v1.8.16-be.200 <framework repo URL> <dir>' <<<"$output"
    grep -qF 'git -C <dir> sparse-checkout set --no-cone ' <<<"$output"
    grep -qF 'git -C <dir> checkout && <dir>/bin/fw upgrade /path/to/project' <<<"$output"
}

@test "T-5656: the sparse list is exactly fw vendor --print-includes --upgrade" {
    run notice v1.8.16-be.200
    [ "$status" -eq 0 ]
    local line printed want
    line=$(grep -F 'git -C <dir> sparse-checkout set --no-cone /' <<<"$output")
    printed=$(sed 's/.*sparse-checkout set --no-cone //' <<<"$line" | tr ' ' '\n' | sed '/^$/d')
    want=$(bash "$ROOT/bin/fw" vendor --print-includes --upgrade | sed 's|^|/|')
    [ -n "$want" ]
    [ "$printed" = "$want" ]
}

@test "T-5656: --depth is 'not needed'; no foreign-source or unshallow line; no hostname" {
    run notice v1.8.16-be.200
    [ "$status" -eq 0 ]
    grep -qi 'no --depth needed' <<<"$output"
    ! grep -q 'foreign-source' <<<"$output" || false
    ! grep -q 'fetch --unshallow' <<<"$output" || false
    ! grep -q 'NON-SHALLOW' <<<"$output" || false
    ! grep -qE 'https?://|github\.com|@[a-z0-9.-]+:' <<<"$output" || false
}

@test "T-5856: the notice names the designer pin for a project that builds the list itself" {
    run notice v1.8.16-be.200
    [ "$status" -eq 0 ]
    grep -qF 'First check out /bin/ and /policy/designer-pin.yaml.' <<<"$output"
}

@test "T-5856: no notice when the path list cannot be built" {
    local t="$BATS_TEST_TMPDIR/fwroot"
    mkdir -p "$t/bin" "$t/lib"
    cp "$ROOT/bin/fw" "$t/bin/fw"; cp "$ROOT/lib/release-tags.sh" "$t/lib/"
    run bash -c 'source "$1/lib/release-tags.sh"; release_be_upgrade_notice v1.8.16-be.200' _ "$t"
    [ "$status" -ne 0 ]
    grep -qF 'no field-test notice for v1.8.16-be.200' <<<"$output"
    ! grep -qF 'sparse-checkout set --no-cone' <<<"$output" || false
}

@test "T-5856: the notice tells a project reusing an earlier tag's clone to re-run the sparse-checkout line" {
    run notice v1.8.16-be.200
    [ "$status" -eq 0 ]
    grep -qF 'Reusing a clone from an earlier tag? Check out v1.8.16-be.200, then run the sparse-checkout line above again' <<<"$output"
}

@test "T-5974: the notice prints the --stdin route with the same patterns, one per line" {
    run notice v1.8.16-be.200
    [ "$status" -eq 0 ]
    grep -qF 'git -C <dir> sparse-checkout set --no-cone --stdin < <file>' <<<"$output"
    local one stdin
    one=$(grep -F 'git -C <dir> sparse-checkout set --no-cone /' <<<"$output" \
          | sed 's/.*sparse-checkout set --no-cone //' | tr ' ' '\n' | sed '/^$/d')
    stdin=$(awk '/--stdin < <file>/{f=1; next} f && /^      \//{sub(/^ +/, ""); print; next} f{exit}' <<<"$output")
    [ -n "$stdin" ]
    [ "$stdin" = "$one" ]
}
