#!/usr/bin/env bats
# T-5856: a sparse clone made at an earlier be-tag and reused at a later one keeps
# the earlier sparse patterns. The designer files carry their version in the name,
# so after a pin bump the new ones are in HEAD but not on disk, and fw vendor said
# "absent at source" (832, be.121). do_vendor now checks the pinned file out of the
# source's HEAD; it moves no HEAD and touches no other path.
#
# t1-t8 vendor from small fixture repos; t9 is the end-to-end leg: the announced
# recipe on an upstream carrying this checkout's code, then the clone's own fw upgrade.
# t10-t12 are 832's confirmed route (msg 5477b900): a FRESH clone per run whose first
# sparse phase is /bin/ and /lib/ only. The pin is then not on disk, and --print-includes
# left both designer files out of its list and exited 0.
# Everything is local (file://) and under BATS_TEST_TMPDIR, which bats removes itself.

load ../test_helper

OLD_H=vendor/designer/aef-workflow-designer-0.1.0.html
OLD_V=vendor/designer/validate-workflow-0.1.0.py
NEW_H=vendor/designer/aef-workflow-designer-0.2.0.html
NEW_V=vendor/designer/validate-workflow-0.2.0.py

setup() {
    T="$BATS_TEST_TMPDIR"
    export NO_COLOR=1 GIT_TERMINAL_PROMPT=0
    export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
    UP="$T/up"; SRC="$T/src"; PROJ="$T/proj"
    mkdir -p "$PROJ" "$T/home" "$T/aside"
}

teardown() { :; }

_pin() {  # <root> <version>
    mkdir -p "$1/policy" "$1/vendor/designer"
    printf 'BUILD-%s\n' "$2" > "$1/vendor/designer/aef-workflow-designer-$2.html"
    printf '# validator %s\n' "$2" > "$1/vendor/designer/validate-workflow-$2.py"
    cat > "$1/policy/designer-pin.yaml" <<YAML
version: "$2"
vendored_path: "vendor/designer/aef-workflow-designer-$2.html"
validator_path: "vendor/designer/validate-workflow-$2.py"
YAML
}

# Upstream: tag A pins 0.1.0, tag B pins 0.2.0. Another build and a big file exist in both.
_small_upstream() {
    git init -q -b main "$UP"
    git -C "$UP" config uploadpack.allowFilter true
    git -C "$UP" config uploadpack.allowAnySHA1InWant true
    mkdir -p "$UP/lib" "$UP/other"
    echo fw > "$UP/FRAMEWORK.md"; echo x > "$UP/lib/x.sh"; echo big > "$UP/other/big"
    _pin "$UP" 0.0.9; _pin "$UP" 0.1.0
    git -C "$UP" add -A; git -C "$UP" commit -qm A; git -C "$UP" tag A
    git -C "$UP" rm -q "$OLD_H" "$OLD_V"
    _pin "$UP" 0.2.0
    git -C "$UP" add -A; git -C "$UP" commit -qm B; git -C "$UP" tag B
}

# The recipe at A, then the job's next run: B checked out, sparse line not re-run.
_reused_clone() {
    git clone -q --filter=blob:none --no-checkout --branch A "file://$UP" "$SRC" 2>/dev/null
    git -C "$SRC" sparse-checkout set --no-cone /lib /policy /FRAMEWORK.md "/$OLD_H" "/$OLD_V"
    git -C "$SRC" checkout -q 2>/dev/null
    git -C "$SRC" checkout -q B 2>/dev/null
}

# A source tree whose pin names files it does not hold.
_plain_source() {  # <dir>
    mkdir -p "$1"
    cp -r "$UP/FRAMEWORK.md" "$UP/lib" "$UP/policy" "$1/"
}

_vendor() {
    run env -u PROJECT_ROOT -u FRAMEWORK_ROOT "$FRAMEWORK_ROOT/bin/fw" vendor --target "$PROJ" --source "$SRC" "$@"
}

@test "t1 reused sparse partial clone: the pinned files are in HEAD, not on disk, and get vendored" {
    _small_upstream; _reused_clone
    # the reproduced state
    [ ! -e "$SRC/$NEW_H" ]; [ ! -e "$SRC/$NEW_V" ]
    [ "$(git -C "$SRC" ls-tree --name-only HEAD -- "$NEW_H")" = "$NEW_H" ]
    grep -q '0.2.0' "$SRC/policy/designer-pin.yaml"
    local head; head="$(git -C "$SRC" rev-parse HEAD)"

    _vendor
    echo "$output"
    [ "$status" -eq 0 ]
    [[ "$output" != *"absent at source"* ]]
    [ "$(grep -c "checked out $NEW_H " <<<"$output")" -eq 1 ]
    [ "$(grep -c "checked out $NEW_V " <<<"$output")" -eq 1 ]
    cmp "$UP/$NEW_H" "$PROJ/.agentic-framework/$NEW_H"
    cmp "$UP/$NEW_V" "$PROJ/.agentic-framework/$NEW_V"

    # nothing else in the source moved
    [ "$(git -C "$SRC" rev-parse HEAD)" = "$head" ]
    [ -z "$(git -C "$SRC" status --porcelain)" ]
    [ ! -e "$SRC/other" ]
    [ ! -e "$SRC/vendor/designer/aef-workflow-designer-0.0.9.html" ]
    # and the path stays when git re-applies the sparse patterns
    git -C "$SRC" sparse-checkout reapply
    [ -f "$SRC/$NEW_H" ]

    # second vendor: already there, no line, no duplicate pattern
    _vendor
    [ "$status" -eq 0 ]
    [[ "$output" != *"checked out $NEW_H"* ]]
    [ "$(grep -cxF "/$NEW_H" "$SRC/.git/info/sparse-checkout")" -eq 1 ]
}

@test "t2 files outside the sparse patterns that are on disk stay on disk" {
    _small_upstream; _reused_clone
    mkdir -p "$SRC/other"; cp "$UP/other/big" "$SRC/other/big"
    _vendor
    [ "$status" -eq 0 ]
    [ -f "$SRC/other/big" ]
    [ -f "$PROJ/.agentic-framework/$NEW_H" ]
}

@test "t3 cone-mode clone: only the pinned files appear and the cone patterns are not edited" {
    _small_upstream
    git clone -q --no-checkout "$UP" "$SRC"
    git -C "$SRC" sparse-checkout set --cone lib policy
    git -C "$SRC" checkout -q B
    [ ! -e "$SRC/$NEW_H" ]
    cp "$SRC/.git/info/sparse-checkout" "$T/cone"
    _vendor
    echo "$output"
    [ "$status" -eq 0 ]
    [ -f "$PROJ/.agentic-framework/$NEW_H" ]
    [ -f "$PROJ/.agentic-framework/$NEW_V" ]
    [ ! -e "$SRC/vendor/designer/aef-workflow-designer-0.0.9.html" ]
    cmp "$T/cone" "$SRC/.git/info/sparse-checkout"
    [ -z "$(git -C "$SRC" status --porcelain)" ]
}

@test "t4 the blob cannot be fetched: today's line, vendor still succeeds, source stays clean" {
    _small_upstream; _reused_clone
    mv "$UP" "$T/aside/up"
    _vendor
    echo "$output"
    [ "$status" -eq 0 ]
    [[ "$output" == *"$NEW_H (pinned designer build absent at source — run: "*"designer sync --from-tag"* ]]
    [[ "$output" == *"$NEW_V (pinned designer validator absent at source — run: "* ]]
    [[ "$output" != *"checked out $NEW_H"* ]]
    [ -z "$(git -C "$SRC" status --porcelain)" ]
}

@test "t5 non-git source without the files: absent at source, as before" {
    _small_upstream; _plain_source "$SRC"
    _vendor
    [ "$status" -eq 0 ]
    [ "$(grep -c 'absent at source' <<<"$output")" -eq 2 ]
}

@test "t6 non-git source inside another git repo never writes into that repo" {
    # e.g. --source <project>/.agentic-framework: HEAD:<path> would name the project's own file
    _small_upstream
    git clone -q "$UP" "$T/outer"
    git -C "$T/outer" config remote.origin.promisor true
    SRC="$T/outer/nested"; _plain_source "$SRC"
    mv "$T/outer/$NEW_H" "$T/aside/"
    _vendor
    [ "$status" -eq 0 ]
    [ "$(grep -c 'absent at source' <<<"$output")" -eq 2 ]
    [ ! -e "$T/outer/$NEW_H" ]
}

@test "t7 full clone: vendors as before; a deleted file is not brought back" {
    _small_upstream
    git clone -q "$UP" "$SRC"
    _vendor
    [ "$status" -eq 0 ]
    [[ "$output" != *"checked out $NEW_H"* ]]
    [ -f "$PROJ/.agentic-framework/$NEW_H" ]
    mv "$SRC/$NEW_H" "$T/aside/"
    _vendor
    [ "$status" -eq 0 ]
    [[ "$output" == *"$NEW_H (pinned designer build absent at source"* ]]
    [ ! -e "$SRC/$NEW_H" ]
}

@test "t8 --dry-run names the file and writes nothing to the source" {
    _small_upstream; _reused_clone
    _vendor --dry-run
    echo "$output"
    [ "$status" -eq 0 ]
    [[ "$output" == *"$NEW_H (pinned designer file; not checked out at source"* ]]
    [ ! -e "$SRC/$NEW_H" ]
    ! grep -qxF "/$NEW_H" "$SRC/.git/info/sparse-checkout" || false
}

# ── end to end ───────────────────────────────────────────────────────────────

# Two parentless commits over this repo's tree with the working code on top:
# tag v0.0.1-be.1 pins 0.0.1 files, v0.0.1-be.2 is the real pin.
_real_upstream() {
    local f blob tree
    REL_H="$(sed -n 's/^vendored_path: *"\(.*\)".*/\1/p' "$FRAMEWORK_ROOT/policy/designer-pin.yaml")"
    REL_V="$(sed -n 's/^validator_path: *"\(.*\)".*/\1/p' "$FRAMEWORK_ROOT/policy/designer-pin.yaml")"
    [ -n "$REL_H" ] && [ -n "$REL_V" ]
    git clone -q --shared --no-checkout --no-tags "$FRAMEWORK_ROOT" "$UP"
    git -C "$UP" config uploadpack.allowFilter true
    git -C "$UP" config uploadpack.allowAnySHA1InWant true
    git -C "$UP" read-tree HEAD
    for f in bin/fw lib/upgrade.sh lib/release-tags.sh; do
        blob=$(git -C "$UP" hash-object -w "$FRAMEWORK_ROOT/$f")
        git -C "$UP" update-index --cacheinfo "100755,$blob,$f"
    done
    tree=$(git -C "$UP" write-tree)
    git -C "$UP" tag v0.0.1-be.2 "$(git -C "$UP" commit-tree "$tree" -m B)"
    sed -e "s|^vendored_path:.*|vendored_path: \"vendor/designer/aef-workflow-designer-0.0.1.html\"|" \
        -e "s|^validator_path:.*|validator_path: \"vendor/designer/validate-workflow-0.0.1.py\"|" \
        "$FRAMEWORK_ROOT/policy/designer-pin.yaml" > "$T/pinA"
    blob=$(git -C "$UP" hash-object -w "$T/pinA")
    git -C "$UP" update-index --cacheinfo "100644,$blob,policy/designer-pin.yaml"
    for f in aef-workflow-designer-0.0.1.html validate-workflow-0.0.1.py; do
        blob=$(echo "old $f" | git -C "$UP" hash-object -w --stdin)
        git -C "$UP" update-index --add --cacheinfo "100644,$blob,vendor/designer/$f"
    done
    git -C "$UP" update-index --force-remove "$REL_H" "$REL_V"
    tree=$(git -C "$UP" write-tree)
    git -C "$UP" tag v0.0.1-be.1 "$(git -C "$UP" commit-tree "$tree" -m A)"
}

_upgrade_from_src() {
    run env -C "$PROJ" -i PATH="/usr/local/bin:/usr/bin:/bin" HOME="$T/home" NO_COLOR=1 \
        FW_VERB_TELEMETRY=0 "$SRC/bin/fw" upgrade "$PROJ"
    echo "$output" > "$T/out"
}

@test "t9 announced recipe reused across a pin bump: fw upgrade installs the new designer; if it cannot, the last line says so" {
    _real_upstream
    git clone -q --filter=blob:none --no-checkout --branch v0.0.1-be.1 "file://$UP" "$SRC" 2>/dev/null
    git -C "$SRC" sparse-checkout set --no-cone /bin /policy
    git -C "$SRC" checkout -q 2>/dev/null
    git -C "$SRC" sparse-checkout set --no-cone $(bash "$SRC/bin/fw" vendor --print-includes --upgrade | sed 's|^|/|')
    [ -f "$SRC/vendor/designer/aef-workflow-designer-0.0.1.html" ]
    git -C "$SRC" checkout -q v0.0.1-be.2 2>/dev/null
    [ ! -e "$SRC/$REL_H" ]; [ ! -e "$SRC/$REL_V" ]

    # A consumer vendored at the earlier tag, with the earlier designer installed.
    git clone -q --no-checkout --branch v0.0.1-be.1 "$UP" "$T/srcA" 2>/dev/null
    cp "$SRC/.git/info/sparse-checkout" "$T/srcA/.git/info/sparse-checkout"
    git -C "$T/srcA" config core.sparseCheckout true
    git -C "$T/srcA" checkout -q 2>/dev/null
    env -u PROJECT_ROOT -u FRAMEWORK_ROOT "$T/srcA/bin/fw" vendor --target "$PROJ" --source "$T/srcA" >/dev/null 2>&1
    [ -f "$PROJ/.agentic-framework/vendor/designer/aef-workflow-designer-0.0.1.html" ]
    mkdir -p "$PROJ/vendor/designer"
    cp "$PROJ/.agentic-framework/vendor/designer/aef-workflow-designer-0.0.1.html" "$PROJ/vendor/designer/"
    printf 'project_name: proj\nversion: 0.0.1\nprovider: claude\n' > "$PROJ/.framework.yaml"
    cp -a "$PROJ" "$T/proj2"; cp -a "$SRC" "$T/src2"

    _upgrade_from_src
    tail -60 "$T/out"
    [ "$status" -eq 0 ]
    ! grep -q "absent at source" "$T/out" || false
    ! grep -q "designer sync --from-tag" "$T/out" || false
    cmp "$FRAMEWORK_ROOT/$REL_H" "$PROJ/.agentic-framework/$REL_H"
    cmp "$FRAMEWORK_ROOT/$REL_V" "$PROJ/.agentic-framework/$REL_V"
    cmp "$FRAMEWORK_ROOT/$REL_H" "$PROJ/$REL_H"

    # Same consumer, upstream unreachable: the closing lines name the files and the command.
    PROJ="$T/proj2"; SRC="$T/src2"; mv "$UP" "$T/aside/up"
    _upgrade_from_src
    grep -n -i "designer" "$T/out" | cut -c1-300; tail -8 "$T/out"
    [ "$status" -eq 0 ]
    tail -4 "$T/out" > "$T/last"
    grep -qF "$REL_H" "$T/last"
    grep -qF "$REL_V" "$T/last"
    [[ "$(tail -1 "$T/out")" == *"cd $PROJ && .agentic-framework/bin/fw designer sync --from-tag"* ]]
}

# ── 832's sequence: fresh clone, first phase without the pin ─────────────────

_print_to_files() {  # <fw> [args...] — stdout and stderr apart; sets $rc
    local fw="$1"; shift
    rc=0
    env -i PATH=/usr/bin:/bin HOME="$T/home" bash "$fw" vendor --print-includes "$@" >"$T/pi.out" 2>"$T/pi.err" || rc=$?
}

@test "t10 fresh partial clone, first phase /bin/ /lib/: the list has both designer files and fw upgrade installs them" {
    _real_upstream
    git clone -q --filter=blob:none --no-checkout --branch v0.0.1-be.2 "file://$UP" "$SRC" 2>/dev/null
    git -C "$SRC" sparse-checkout set --no-cone /bin/ /lib/
    git -C "$SRC" checkout -q 2>/dev/null
    [ ! -e "$SRC/policy/designer-pin.yaml" ]

    _print_to_files "$SRC/bin/fw" --upgrade
    cat "$T/pi.out" "$T/pi.err"
    [ "$rc" -eq 0 ]
    [ "$(grep -cxF "$REL_H" "$T/pi.out")" -eq 1 ]
    [ "$(grep -cxF "$REL_V" "$T/pi.out")" -eq 1 ]
    # the same list, in the same order, as from a tree with the pin on disk
    bash "$FRAMEWORK_ROOT/bin/fw" vendor --print-includes --upgrade > "$T/pi.full"
    diff "$T/pi.full" "$T/pi.out"
    _print_to_files "$SRC/bin/fw"
    [ "$rc" -eq 0 ]
    bash "$FRAMEWORK_ROOT/bin/fw" vendor --print-includes | diff - "$T/pi.out"

    # second phase exactly as 832 runs it (no leading slashes), then the upgrade
    git -C "$SRC" sparse-checkout set --no-cone $(cat "$T/pi.full")
    git -C "$SRC" checkout -q 2>/dev/null
    [ -f "$SRC/$REL_H" ]; [ -f "$SRC/$REL_V" ]
    env -u PROJECT_ROOT -u FRAMEWORK_ROOT "$SRC/bin/fw" vendor --target "$PROJ" --source "$SRC" >/dev/null 2>&1
    rm -f "$PROJ/.agentic-framework/$REL_H" "$PROJ/.agentic-framework/$REL_V"
    printf 'project_name: proj\nversion: 0.0.1\nprovider: claude\n' > "$PROJ/.framework.yaml"
    _upgrade_from_src
    tail -30 "$T/out"
    [ "$status" -eq 0 ]
    ! grep -q "absent at source" "$T/out" || false
    cmp "$FRAMEWORK_ROOT/$REL_H" "$PROJ/.agentic-framework/$REL_H"
    cmp "$FRAMEWORK_ROOT/$REL_V" "$PROJ/.agentic-framework/$REL_V"
}

@test "t11 the pin is neither on disk nor fetchable: --print-includes prints no path and exits non-zero" {
    _small_upstream
    git clone -q --filter=blob:none --no-checkout --branch B "file://$UP" "$SRC" 2>/dev/null
    mkdir -p "$SRC/bin"; cp "$FRAMEWORK_ROOT/bin/fw" "$SRC/bin/fw"
    mv "$UP" "$T/aside/up"
    local a
    for a in "" --upgrade; do
        _print_to_files "$SRC/bin/fw" $a
        cat "$T/pi.err"
        [ "$rc" -ne 0 ]
        [ ! -s "$T/pi.out" ]
        grep -qF 'cannot read policy/designer-pin.yaml' "$T/pi.err"
    done
    # no git at all: the same
    mkdir -p "$T/bare/bin"; cp "$FRAMEWORK_ROOT/bin/fw" "$T/bare/bin/fw"
    _print_to_files "$T/bare/bin/fw" --upgrade
    [ "$rc" -ne 0 ]
    [ ! -s "$T/pi.out" ]
}

@test "t12 a tree without the pin nested in another repo never reads that repo's pin" {
    _small_upstream
    git clone -q "$UP" "$T/outer"
    [ -f "$T/outer/policy/designer-pin.yaml" ]
    mkdir -p "$T/outer/nested/bin"; cp "$FRAMEWORK_ROOT/bin/fw" "$T/outer/nested/bin/fw"
    _print_to_files "$T/outer/nested/bin/fw" --upgrade
    [ "$rc" -ne 0 ]
    [ ! -s "$T/pi.out" ]
}
