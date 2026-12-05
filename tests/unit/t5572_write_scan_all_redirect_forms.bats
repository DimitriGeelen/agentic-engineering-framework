#!/usr/bin/env bats
# T-5572 (found by T-5571, item 4 of 010-termlink's divergences):
# has_bash_write_pattern classified `ls >& out.log`, `ls >&out.log` and
# `echo hi 1>&out.log` as reads. Bash reads `>&WORD`, WORD not a number or `-`,
# as `&>WORD` and writes the file. With focus null the bootstrap branch of
# check-active-task.sh consults only this scan, so `fw inception status >& f`
# was admitted while `fw inception status &> f` was blocked.
#
# The table below enumerates the output-redirect operators from the bash
# manual (REDIRECTION): `[n]>word`, `[n]>|word`, `[n]>>word`, `&>word`,
# `>&word`, `&>>word`, `[n]>&word` (word not digits or `-`), `[n]<>word`, plus
# a redirect at the very start of the line. Each must count as a write. The
# negative controls are fd duplication/close (`[n]>&digit`, `[n]>&-`,
# `[n]>&digit-`), input redirects and here-strings, and /dev/null targets.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export FRAMEWORK_ROOT
    source "$FRAMEWORK_ROOT/agents/context/lib/safe-commands.sh"
}

WRITES=(
    'ls > f'
    'ls >f'
    'ls 1>f'
    'ls 3>f'
    'ls 12>f'
    'ls >> f'
    'ls 1>>f'
    'ls 2>>f'
    'ls >| f'
    'ls 1>|f'
    'ls 2>|f'
    'ls &>f'
    'ls &> f'
    'ls &>>f'
    'ls >&f'
    'ls >& f'
    'ls >& out.log'
    'echo hi 1>&out.log'
    'ls 1>& f'
    'ls 3>&f'
    'ls 2>&f'
    'ls >&"f"'
    "ls >&'f'"
    'ls >&$X'
    'ls >&${OUT}'
    'ls >&1f'
    'ls >&-f'
    'ls >&./1'
    'ls >&/tmp/x'
    'ls 2>&1 >&f'
    'ls >&2 >&f'
    'ls <>f'
    'ls 3<>f'
    '>f ls'
    '>>f ls'
    '>&f ls'
    'true {fd}>f'
    'true {fd}>&f'
    'ls >&/dev/nullx'
    'fw inception status >& out.log'
    'bin/fw context focus T-1 >&out.log'
    'fw task create --name x 1>&out.log'
)

READS=(
    'ls 2>&1'
    'ls >&2'
    'ls 1>&2'
    'ls 3>&1'
    'ls 12>&1'
    'ls >&-'
    'ls 2>&-'
    'ls 4>&1-'
    'ls >& 2'
    'ls 2>&1 | cat'
    'ls 2>&1 >&2'
    'cat <f'
    'cat < f'
    'cat 0<f'
    'cat <&3'
    'grep -q x <<<"$o"'
    'grep -q x <<< "$o"'
    'ls >/dev/null'
    'ls 2>/dev/null'
    'ls &>/dev/null'
    'ls >/dev/null 2>&1'
    'ls >&/dev/null'
    'ls >& /dev/null'
    'ls 1>&/dev/null'
    'ls >&/dev/stderr'
    '[ 1 -gt 0 ]'
    'git log --oneline -5'
)

@test "T-5572: every bash output-redirect form is a write" {
    local c bad=()
    for c in "${WRITES[@]}"; do
        if ! has_bash_write_pattern "$c"; then bad+=("$c"); fi
    done
    [ "${#bad[@]}" -eq 0 ] || { printf 'expected WRITE: %s\n' "${bad[@]}"; return 1; }
}

@test "T-5572: fd duplication/close, input redirects, here-strings and /dev/null stay reads" {
    local c bad=()
    for c in "${READS[@]}"; do
        if has_bash_write_pattern "$c"; then bad+=("$c"); fi
    done
    [ "${#bad[@]}" -eq 0 ] || { printf 'expected read: %s\n' "${bad[@]}"; return 1; }
}

@test "T-5572: quoted >& text in an inert argument stays a read (T-5092 unchanged)" {
    run has_bash_write_pattern "grep -n '>&f' notes.md"
    [ "$status" -eq 1 ]
}

# ── The gate itself: bootstrap branch with focus null, fixture project ───────

_gate() {
    local proj="$BATS_TEST_TMPDIR/proj"
    mkdir -p "$proj/.context/working" "$proj/.tasks/active"
    printf 'current_task: null\npriorities: []\n' > "$proj/.context/working/focus.yaml"
    touch "$proj/.framework.yaml"
    python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$1" \
        | PROJECT_ROOT="$proj" CLAUDE_PROJECT_DIR="$proj" bash "$FRAMEWORK_ROOT/agents/context/check-active-task.sh" >/dev/null 2>&1
}

@test "T-5572: bootstrap verbs with a >&FILE redirect are blocked with focus null" {
    local c
    for c in 'fw inception status >& out.log' 'bin/fw context focus T-1 >&out.log' \
             'fw task create --name x 1>&out.log' 'fw inception status &> out.log'; do
        run _gate "$c"
        [ "$status" -eq 2 ] || { echo "expected BLOCK (2), got $status: $c"; return 1; }
    done
}

@test "T-5572: bootstrap verbs with fd duplication only are still admitted" {
    local c
    for c in 'fw inception status 2>&1' 'fw inception status >&2' 'bin/fw work-on "x" 2>/dev/null'; do
        run _gate "$c"
        [ "$status" -eq 0 ] || { echo "expected ALLOW (0), got $status: $c"; return 1; }
    done
}
