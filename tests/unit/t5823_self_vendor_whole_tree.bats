#!/usr/bin/env bats
# T-5823: `fw vendor self` syncs each subtree whole (what do_vendor ships), not an
# extension list. web/requirements.txt sat stale in .agentic-framework/ behind a green
# --check and a green audit because no list named *.txt.
#
# One small framework root per file: the working tree's bin/ and lib/ plus a few files,
# committed and brought in sync. (A full clone took over two minutes on a busy host.)
# Each test plants its own change; teardown resets the root.

load ../test_helper

_fw() { ( cd "$CL" && env -u PROJECT_ROOT -u FRAMEWORK_ROOT -u CLAUDE_PROJECT_DIR "$CL/bin/fw" "$@" ); }
_commit() { git -C "$CL" add -A && git -C "$CL" -c user.email=t@t -c user.name=t commit -qm "T-5823: $1" --allow-empty; }

setup_file() {
    export CL="$BATS_FILE_TMPDIR/fw"
    local d
    mkdir -p "$CL/agents/audit" "$CL/policy" "$CL/web"
    for d in bin lib agents web policy; do mkdir -p "$CL/.agentic-framework/$d"; done
    cp -r "$FRAMEWORK_ROOT/bin" "$CL/"
    tar -C "$FRAMEWORK_ROOT" --exclude=node_modules --exclude=__pycache__ -cf - lib | tar -C "$CL" -xf -
    cp "$FRAMEWORK_ROOT/FRAMEWORK.md" "$FRAMEWORK_ROOT/VERSION" "$CL/"
    cp "$FRAMEWORK_ROOT/agents/audit/audit.sh" "$CL/agents/audit/"
    git -C "$CL" init -q
    mkdir -p "$CL/web/t5823"
    echo "pkg>=1" > "$CL/web/t5823/list.txt"
    echo "a: 1" > "$CL/policy/t5823.yaml"
    _commit "fixture source"      # a real sync withholds uncommitted source (T-3165)
    FIRST_SYNC="$(_fw vendor self 2>&1)"; export FIRST_SYNC
    _commit "synced baseline"
}

setup() { cd "$CL"; V="$CL/.agentic-framework"; }

teardown() { git -C "$CL" reset -q --hard && git -C "$CL" clean -qfdx; }

# The real check_self_vendor_drift body on the clone (technique: t2244).
_audit_check() {
    local fn
    fn="$(awk '/^check_self_vendor_drift\(\) \{/,/^}/' "$CL/agents/audit/audit.sh")"
    [ -n "$fn" ] || { echo "check_self_vendor_drift() not found"; return 1; }
    FRAMEWORK_ROOT="$CL" PROJECT_ROOT="$CL" bash -c '
        pass() { echo "[PASS] $1"; }
        warn() { echo "[WARN] $1"; }
        fail() { echo "[FAIL] $1"; echo "  $2"; }
        _t3126_git_ok() { return 1; }
        eval "$1"; check_self_vendor_drift' _ "$fn"
}

@test "t5823 t1: vendor self synced a .txt under web/ and a .yaml under policy/" {
    [[ "$FIRST_SYNC" == *"web/ file(s)"* ]] || { echo "$FIRST_SYNC"; return 1; }
    cmp "$CL/web/t5823/list.txt" "$V/web/t5823/list.txt"
    cmp "$CL/policy/t5823.yaml" "$V/policy/t5823.yaml"
}

@test "t5823 t2: control: clean tree, --check exits 0 and the audit passes" {
    run _fw vendor self --check
    [ "$status" -eq 0 ] || { echo "$output"; return 1; }
    run _audit_check
    [[ "$output" == *"[PASS]"* ]] || { echo "$output"; return 1; }
    [[ "$output" != *"[FAIL]"* && "$output" != *"[WARN]"* ]] || { echo "$output"; return 1; }
}

@test "t5823 t3: file missing from the copy: --check exits 1, audit FAILs and names it" {
    rm "$V/web/t5823/list.txt"
    run _fw vendor self --check
    [ "$status" -eq 1 ] || { echo "$output"; return 1; }
    [[ "$output" == *"would sync 1 web/ file(s)"* ]] || { echo "$output"; return 1; }
    [ ! -e "$V/web/t5823/list.txt" ]
    run _audit_check
    [[ "$output" == *"[FAIL]"*"1 file(s)"*"web/t5823/list.txt"* ]] || { echo "$output"; return 1; }
}

@test "t5823 t4: altered copy: --check exits 1, audit FAILs and names it" {
    echo "a: 2" > "$V/policy/t5823.yaml"
    run _fw vendor self --check
    [ "$status" -eq 1 ] || { echo "$output"; return 1; }
    [[ "$output" == *"would sync 1 file(s) to .agentic-framework/policy/"* ]] || { echo "$output"; return 1; }
    run _audit_check
    [[ "$output" == *"[FAIL]"*"1 file(s)"*"policy/t5823.yaml"* ]] || { echo "$output"; return 1; }
}

@test "t5823 t5: gitignored and __pycache__ files are neither synced nor counted" {
    echo "web/t5823/local.txt" >> "$CL/.git/info/exclude"
    echo secret > "$CL/web/t5823/local.txt"
    mkdir -p "$CL/web/t5823/__pycache__"; echo c > "$CL/web/t5823/__pycache__/x.txt"
    git -C "$CL" check-ignore -q web/t5823/local.txt      # control: really ignored
    run _fw vendor self --check
    [ "$status" -eq 0 ] || { echo "$output"; return 1; }
    run _audit_check
    [[ "$output" != *"[FAIL]"* ]] || { echo "$output"; return 1; }
    FW_VENDOR_ALL=1 _fw vendor self
    [ ! -e "$V/web/t5823/local.txt" ]
    [ ! -e "$V/web/t5823/__pycache__" ]
}

@test "t5823 t6: outside a git repository nothing is treated as ignored" {
    local r="$BATS_TEST_TMPDIR/nogit"; mkdir -p "$r/web"; echo a > "$r/web/a.txt"
    source "$CL/lib/self-vendor-files.sh"
    run env GIT_CEILING_DIRECTORIES="$BATS_TEST_TMPDIR" bash -c \
        'source "$1"; _sv_source_files "$2" web' _ "$CL/lib/self-vendor-files.sh" "$r"
    [ "$status" -eq 0 ]
    [ "$output" = "$r/web/a.txt" ] || { echo "$output"; return 1; }
}

# If do_vendor gains an exclude, this fails until _sv_source_files honours it.
@test "t5823 t7: the enumeration honours every do_vendor exclude" {
    local r="$BATS_TEST_TMPDIR/ex" x n=0
    source "$CL/lib/self-vendor-files.sh"
    while IFS= read -r x; do
        case "$x" in .context/*) continue ;; esac     # not a subtree handled here
        n=$((n + 1))
        case "$x" in
            lib/*) x="$x" ;;
            *)     x="lib/sub/${x/\*/junk}" ;;
        esac
        # As a file, and as a directory holding a file.
        rm -rf "$r"; mkdir -p "$r/$(dirname "$x")"; echo k > "$r/lib/keep.sh"; echo e > "$r/$x"
        case "$x" in
            *__pycache__|*node_modules|lib/ts/src) rm "$r/$x"; mkdir "$r/$x"; echo e > "$r/$x/f.txt" ;;
        esac
        run _sv_source_files "$r" lib
        [ "$output" = "$r/lib/keep.sh" ] || { echo "exclude '$x' not honoured: $output"; return 1; }
    done < <(awk '/^    local excludes=\(/{f=1; next} f && /^    \)/{exit} f' "$CL/bin/fw" \
        | sed 's/^[[:space:]]*//; /^#/d; /^$/d; s/"//g')
    [ "$n" -ge 8 ] || { echo "parsed only $n excludes from do_vendor"; return 1; }
}
