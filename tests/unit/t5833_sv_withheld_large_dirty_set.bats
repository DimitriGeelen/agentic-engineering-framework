#!/usr/bin/env bats
# T-5833: the T-3165 withheld-file guard failed OPEN on a large dirty set.
# `printf '%s\n' "$_SV_DIRTY_SET" | grep -qxF -- "$rel" || return 1` under pipefail: grep -q
# exits on the first match, printf takes SIGPIPE, the pipeline exits 141, and `|| return 1`
# says "not withheld" — exactly when the file IS dirty (T-5823 worker: 200/200 misses at ~3,000
# dirty files). Same class as L-387 / T-4921. This drives the REAL function from lib/upgrade.sh
# under pipefail (bin/fw runs `set -euo pipefail`).

setup() {
    FRAMEWORK_SRC="${BATS_TEST_DIRNAME}/../.."
    REPO="$BATS_TEST_TMPDIR/repo"
    mkdir -p "$REPO/lib"
    git -C "$REPO" init -q
    echo clean > "$REPO/lib/clean.sh"
    FRAMEWORK_ROOT="$REPO"; export FRAMEWORK_ROOT
    YELLOW=''; NC=''
    # shellcheck disable=SC1090
    source "$FRAMEWORK_SRC/lib/upgrade.sh" 2>/dev/null || true
    unset FW_VENDOR_ALL FW_VENDOR_ONLY
    # A big dirty set with the target FIRST, so grep -q matches before printf is done.
    _SV_DIRTY_SET="lib/theirs.sh"$'\n'"$(seq -f 'lib/pad/file-%05g.sh' 1 4000)"
    _SV_GUARD_READY=true; _SV_WITHHELD=""; _SV_GUARD_BANNER=0
}

@test "T-5833: a dirty file is withheld in 50/50 runs with a 4,000-line dirty set under pipefail" {
    set -o pipefail
    local i miss=0
    for i in $(seq 1 50); do
        _SV_WITHHELD=""
        if ! _sv_is_withheld "$REPO/lib/theirs.sh" 2>/dev/null; then miss=$((miss + 1)); fi
    done
    [ "$miss" -eq 0 ] || { echo "dirty file NOT withheld in $miss of 50 runs (fail-open)"; return 1; }
}

@test "T-5833 control: a clean file is not withheld with the same big dirty set" {
    set -o pipefail
    run _sv_is_withheld "$REPO/lib/clean.sh"
    [ "$status" -eq 1 ]
}

@test "T-5833: a dirty file near the END of a big set is withheld too" {
    set -o pipefail
    _SV_DIRTY_SET="$(seq -f 'lib/pad/file-%05g.sh' 1 4000)"$'\n'"lib/theirs.sh"
    run _sv_is_withheld "$REPO/lib/theirs.sh"
    [ "$status" -eq 0 ]
}

# Static pins: the other multi-line detection sites the T-5833 sweep converted must not drift
# back to `printf|echo "$X" | grep -q`, which misses under pipefail on long values.
@test "T-5833: no multi-line membership test in lib/upgrade.sh or bin/fw pipes into grep -q" {
    local root="$FRAMEWORK_SRC" bad
    bad=$(grep -nE '(printf|echo)[^|]*"\$(_SV_DIRTY_SET|_SV_WITHHELD|result|_ir_out|_vs_out|hook_broken_lines|_qr_cmds|_prose_list|_bh_out)"[^|]*\| *grep -q' \
        "$root/lib/upgrade.sh" "$root/bin/fw" || true)
    [ -z "$bad" ] || { echo "pipe-into-grep -q on a multi-line value:"; echo "$bad"; return 1; }
}
