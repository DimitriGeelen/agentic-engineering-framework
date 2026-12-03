#!/usr/bin/env bats
# T-5475: `fw upgrade` prunes superseded Workflow Designer builds AND validators
# from a consumer's root vendor/designer/ when they are provably the published
# bytes of an older version, even when AEF no longer ships that file.
#
# 010 be.82 report (msg ee63bc06): 0.43.0, 0.46.0, 0.49.0, 0.52.0 and
# validate-workflow 0.41.0 … 0.52.0 stayed next to 0.54.0. The T-4736 rule only
# deleted a file byte-identical to a same-named copy in AEF's vendor/designer/,
# which keeps only the current build, and never looked at validators.
#
# Rule under test: remove only when the name matches the vendored pattern, the
# version is older than the pin (semver, lib/designer-version.sh), and the
# sha256 is published for that kind and version (policy/designer-published-shas.tsv,
# the pin itself, or AEF's same-named file). Everything else is kept and named.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d -t fw-t5475-XXXXXX)"
    REAL_FW="$FRAMEWORK_ROOT"
    export NO_COLOR=1
    source "$REAL_FW/lib/colors.sh"
    source "$REAL_FW/lib/upgrade.sh"
    source "$REAL_FW/lib/init.sh"

    PROJ="$TEST_TEMP_DIR/proj"
    SRC="$TEST_TEMP_DIR/src-fw"
    # AEF ships ONLY the pinned 0.54.0 build and validator, like the real repo.
    mkdir -p "$SRC/policy" "$SRC/vendor/designer" "$PROJ/vendor/designer"
    printf 'BUILD-0.54.0' > "$SRC/vendor/designer/aef-workflow-designer-0.54.0.html"
    printf 'VALID-0.54.0' > "$SRC/vendor/designer/validate-workflow-0.54.0.py"
    cat > "$SRC/policy/designer-pin.yaml" <<EOF
version: "0.54.0"
sha256: "$(_sha 'BUILD-0.54.0')"
vendored_path: "vendor/designer/aef-workflow-designer-0.54.0.html"
validator_sha256: "$(_sha 'VALID-0.54.0')"
validator_path: "vendor/designer/validate-workflow-0.54.0.py"
EOF
    {
        echo "# fixture table"
        for v in 0.43.0 0.46.0 0.49.0 0.52.0 0.55.0; do
            printf 'designer\t%s\t%s\n' "$v" "$(_sha "BUILD-$v")"
        done
        for v in 0.41.0 0.43.0 0.52.0; do
            printf 'validator\t%s\t%s\n' "$v" "$(_sha "VALID-$v")"
        done
    } > "$SRC/policy/designer-published-shas.tsv"
    git -C "$PROJ" init -q
    git -C "$PROJ" config user.email t@t
    git -C "$PROJ" config user.name t
    # Current pinned build and validator, installed.
    _root aef-workflow-designer-0.54.0.html 'BUILD-0.54.0'
    _root validate-workflow-0.54.0.py 'VALID-0.54.0'
    FRAMEWORK_ROOT="$SRC"
}

teardown() {
    FRAMEWORK_ROOT="$REAL_FW"
    [ -d "${TEST_TEMP_DIR:-}" ] && chmod -R u+w "$TEST_TEMP_DIR" 2>/dev/null
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
    return 0
}

_sha() { printf '%s' "$1" | sha256sum | cut -d' ' -f1; }
_root() { printf '%s' "$2" > "$PROJ/vendor/designer/$1"; chmod 0444 "$PROJ/vendor/designer/$1"; }
_prune() { _t4736_prune_root_designer "$PROJ" "vendor/designer/aef-workflow-designer-0.54.0.html" "$SRC" "${1:-false}"; }

@test "old published builds and validators AEF no longer ships are pruned (010 shape)" {
    for v in 0.43.0 0.46.0 0.49.0 0.52.0; do _root "aef-workflow-designer-$v.html" "BUILD-$v"; done
    for v in 0.41.0 0.43.0 0.52.0; do _root "validate-workflow-$v.py" "VALID-$v"; done
    run _prune
    [ "$status" -eq 0 ]
    for v in 0.43.0 0.46.0 0.49.0 0.52.0; do
        [ ! -e "$PROJ/vendor/designer/aef-workflow-designer-$v.html" ]
        [[ "$output" == *"PRUNED"*"aef-workflow-designer-$v.html"* ]]
    done
    for v in 0.41.0 0.43.0 0.52.0; do
        [ ! -e "$PROJ/vendor/designer/validate-workflow-$v.py" ]
        [[ "$output" == *"PRUNED"*"validate-workflow-$v.py"* ]]
    done
}

@test "the pinned build and validator are never removed" {
    _root aef-workflow-designer-0.43.0.html 'BUILD-0.43.0'
    run _prune
    [ "$status" -eq 0 ]
    [ -f "$PROJ/vendor/designer/aef-workflow-designer-0.54.0.html" ]
    [ -f "$PROJ/vendor/designer/validate-workflow-0.54.0.py" ]
    [[ "$output" != *"0.54.0"* ]]
}

@test "a modified old build is kept and named" {
    _root aef-workflow-designer-0.46.0.html 'BUILD-0.46.0 plus a local edit'
    _root validate-workflow-0.43.0.py 'VALID-0.43.0 edited'
    run _prune
    [ "$status" -eq 0 ]
    [ -f "$PROJ/vendor/designer/aef-workflow-designer-0.46.0.html" ]
    [ -f "$PROJ/vendor/designer/validate-workflow-0.43.0.py" ]
    [[ "$output" == *"KEPT"*"aef-workflow-designer-0.46.0.html"*"does not match any published AEF build"* ]]
    [[ "$output" == *"KEPT"*"validate-workflow-0.43.0.py"*"does not match"* ]]
}

@test "unknown files are kept: an unpublished version, and a name off the pattern" {
    _root aef-workflow-designer-0.40.0.html 'BUILD-0.40.0'      # not in the table
    _root aef-workflow-designer-0.43.0-mine.html 'BUILD-0.43.0' # off the pattern
    run _prune
    [ "$status" -eq 0 ]
    [ -f "$PROJ/vendor/designer/aef-workflow-designer-0.40.0.html" ]
    [ -f "$PROJ/vendor/designer/aef-workflow-designer-0.43.0-mine.html" ]
    [[ "$output" == *"KEPT"*"aef-workflow-designer-0.40.0.html"* ]]
    [[ "$output" == *"KEPT"*"aef-workflow-designer-0.43.0-mine.html"*"not a published designer or validator name"* ]]
}

@test "a newer published build is kept, even with a published sha" {
    _root aef-workflow-designer-0.55.0.html 'BUILD-0.55.0'
    run _prune
    [ "$status" -eq 0 ]
    [ -f "$PROJ/vendor/designer/aef-workflow-designer-0.55.0.html" ]
    [[ "$output" == *"KEPT"*"0.55.0 is not older than the pinned 0.54.0"* ]]
}

@test "a git-tracked old build with local changes is kept with the git rm command" {
    _root aef-workflow-designer-0.49.0.html 'BUILD-0.49.0'
    git -C "$PROJ" add vendor/designer/aef-workflow-designer-0.49.0.html
    git -C "$PROJ" commit -qm "track old designer"
    chmod u+w "$PROJ/vendor/designer/aef-workflow-designer-0.49.0.html"
    printf 'edit' >> "$PROJ/vendor/designer/aef-workflow-designer-0.49.0.html"
    run _prune
    [ "$status" -eq 0 ]
    [ -f "$PROJ/vendor/designer/aef-workflow-designer-0.49.0.html" ]
    [[ "$output" == *"KEPT"*"aef-workflow-designer-0.49.0.html is tracked in git"*"git rm vendor/designer/aef-workflow-designer-0.49.0.html"* ]]
}

@test "a git-tracked unknown file is kept" {
    _root validate-workflow-0.40.0.py 'my validator'
    git -C "$PROJ" add vendor/designer/validate-workflow-0.40.0.py
    git -C "$PROJ" commit -qm "track"
    run _prune
    [ "$status" -eq 0 ]
    [ -f "$PROJ/vendor/designer/validate-workflow-0.40.0.py" ]
    [[ "$output" == *"KEPT"*"validate-workflow-0.40.0.py is tracked in git"* ]]
}

@test "--dry-run names what it would prune and deletes nothing" {
    _root aef-workflow-designer-0.43.0.html 'BUILD-0.43.0'
    _root validate-workflow-0.41.0.py 'VALID-0.41.0'
    run _prune true
    [ "$status" -eq 0 ]
    [[ "$output" == *"WOULD PRUNE"*"aef-workflow-designer-0.43.0.html"* ]]
    [[ "$output" == *"WOULD PRUNE"*"validate-workflow-0.41.0.py"* ]]
    [ -f "$PROJ/vendor/designer/aef-workflow-designer-0.43.0.html" ]
    [ -f "$PROJ/vendor/designer/validate-workflow-0.41.0.py" ]
}

@test "the committed table covers the current pin (regenerate after a re-pin)" {
    local pin="$REAL_FW/policy/designer-pin.yaml" tsv="$REAL_FW/policy/designer-published-shas.tsv"
    local v s vs vp
    v="$(_designer_pin_path "$pin" version)"; s="$(_designer_pin_path "$pin" sha256)"
    vs="$(_designer_pin_path "$pin" validator_sha256)"
    vp="$(basename "$(_designer_pin_path "$pin" validator_path)" .py)"; vp="${vp#validate-workflow-}"
    grep -qP "^designer\t\Q$v\E\t$s$" "$tsv"
    grep -qP "^validator\t\Q$vp\E\t$vs$" "$tsv"
}
