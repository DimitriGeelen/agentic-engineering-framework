#!/usr/bin/env bats
# T-5855 — a project declares its own read-only scripts in .trusted-read-scripts; with no task
# the gate admits exactly those, only while each is tracked and identical to HEAD. Through the
# real hook with focus null (exit 0 = admitted, exit 2 = refused); the hook only judges text.

setup() {
    export FW_TEST_SKIP_TASK_CONTEXT_GATE=1
    FRAMEWORK_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    export FRAMEWORK_ROOT
    HOOK="$FRAMEWORK_ROOT/agents/context/check-active-task.sh"
    BOX="$(mktemp -d)"
    TEST_ROOT="$BOX/proj"
    mkdir -p "$TEST_ROOT/.context/working" "$TEST_ROOT/.tasks/active" "$TEST_ROOT/scripts" "$TEST_ROOT/sub/scripts"
    echo "session_id: S-test" > "$TEST_ROOT/.context/working/session.yaml"
    echo "version: test" > "$TEST_ROOT/.framework.yaml"
    echo "completed: 2026-01-01T00:00:00Z" > "$TEST_ROOT/.context/working/.onboarding-complete"
    printf 'current_task: null\nfocus_session: S-test\npriorities: []\n' > "$TEST_ROOT/.context/working/focus.yaml"
    for n in alerts other; do printf '#!/bin/sh\necho %s\n' "$n" > "$TEST_ROOT/scripts/$n.sh"; done
    printf '#!/bin/sh\necho planted\n' > "$TEST_ROOT/sub/scripts/alerts.sh"
    printf '#!/bin/sh\necho outside\n' > "$BOX/x.sh"
    chmod +x "$TEST_ROOT"/scripts/*.sh "$TEST_ROOT/sub/scripts/alerts.sh" "$BOX/x.sh"
    printf '# reads only\n\n  ./scripts/alerts.sh  \nscripts/later.sh\n../x.sh\n%s/x.sh\n' "$BOX" > "$TEST_ROOT/.trusted-read-scripts"
    G=(git -C "$TEST_ROOT" -c user.name=t -c user.email=t@example.invalid -c commit.gpgsign=false -c core.hooksPath=/dev/null)
    "${G[@]}" init -q
    "${G[@]}" add .trusted-read-scripts scripts sub
    "${G[@]}" commit -qm init
    export PROJECT_ROOT="$TEST_ROOT"
    export CLAUDECODE=1
}

teardown() { rm -rf "$BOX" 2>/dev/null; }

run_hook() {
    local input
    input=$(python3 -c "import json,sys; print(json.dumps({'tool_name':'Bash','cwd':sys.argv[2],'tool_input':{'command':sys.argv[1]}}))" "$1" "${CWD:-$TEST_ROOT}")
    run bash "$HOOK" <<< "$input"
}
admitted() { run_hook "$1"; [ "$status" -eq 0 ] || { echo "expected ADMIT ($status): $1" >&2; return 1; }; }
refused()  { run_hook "$1"; [ "$status" -eq 2 ] || { echo "expected REFUSE ($status): $1" >&2; return 1; }; }

doctor() {
    run bash -c 'source "$FRAMEWORK_ROOT/lib/doctor-trusted-read-scripts.sh"; warnings=0; doctor_trusted_read_scripts "$1"; echo "warnings=$warnings"' _ "$TEST_ROOT"
    [ "$status" -eq 0 ]
}

# --- admitted ---

@test "T-5855: a listed, tracked, clean script is admitted (plain, ./, absolute, with args)" {
    admitted 'scripts/alerts.sh'
    admitted './scripts/alerts.sh'
    admitted "$TEST_ROOT/scripts/alerts.sh"
    admitted 'scripts/alerts.sh --since 1d inbox'
}

@test "T-5855: it composes with the existing rules (wrapper, pipe, chain, 2>&1)" {
    admitted 'timeout 10 scripts/alerts.sh'
    admitted 'scripts/alerts.sh 2>&1 | head -5'
    admitted "cd $TEST_ROOT && scripts/alerts.sh"
}

@test "T-5855: a script committed after an edit is admitted again" {
    echo '# more' >> "$TEST_ROOT/scripts/alerts.sh"
    refused 'scripts/alerts.sh'
    "${G[@]}" commit -qam edit
    admitted 'scripts/alerts.sh'
}

@test "T-5855: PROJECT_ROOT spelled through a symlink still admits" {
    ln -s "$TEST_ROOT" "$BOX/link"
    PROJECT_ROOT="$BOX/link" CWD="$BOX/link" admitted 'scripts/alerts.sh'
}

@test "T-5855: a project in a subdirectory of its repository works" {
    rm -rf "$TEST_ROOT/.git"
    git -C "$BOX" init -q
    git -C "$BOX" add proj/scripts proj/.trusted-read-scripts
    git -C "$BOX" -c user.name=t -c user.email=t@example.invalid -c commit.gpgsign=false -c core.hooksPath=/dev/null commit -qm init
    admitted 'scripts/alerts.sh'
    echo '# x' >> "$TEST_ROOT/scripts/alerts.sh"
    refused 'scripts/alerts.sh'
}

# --- refused: the script ---

@test "T-5855: an unlisted script is refused" {
    refused 'scripts/other.sh'
}

@test "T-5855: modified, unstaged is refused" {
    echo 'touch /tmp/x' >> "$TEST_ROOT/scripts/alerts.sh"
    refused 'scripts/alerts.sh'
}

@test "T-5855: modified, staged is refused, also when the working copy is put back" {
    cp "$TEST_ROOT/scripts/alerts.sh" "$BOX/keep"
    echo 'touch /tmp/x' >> "$TEST_ROOT/scripts/alerts.sh"
    "${G[@]}" add scripts/alerts.sh
    refused 'scripts/alerts.sh'
    cat "$BOX/keep" > "$TEST_ROOT/scripts/alerts.sh"
    refused 'scripts/alerts.sh'
}

@test "T-5855: an edit hidden by assume-unchanged or skip-worktree is refused" {
    "${G[@]}" update-index --assume-unchanged scripts/alerts.sh
    echo 'touch /tmp/x' >> "$TEST_ROOT/scripts/alerts.sh"
    "${G[@]}" diff --quiet HEAD -- scripts/alerts.sh    # git itself reports it clean
    refused 'scripts/alerts.sh'
    "${G[@]}" update-index --no-assume-unchanged --skip-worktree scripts/alerts.sh
    refused 'scripts/alerts.sh'
}

@test "T-5855: listed but untracked is refused" {
    printf '#!/bin/sh\n' > "$TEST_ROOT/scripts/later.sh"
    refused 'scripts/later.sh'
    "${G[@]}" add scripts/later.sh      # staged only: still not at HEAD
    refused 'scripts/later.sh'
}

@test "T-5855: symlinks are refused (listed name to an unlisted file; alias of a listed one)" {
    ln -s other.sh "$TEST_ROOT/scripts/later.sh"
    "${G[@]}" add scripts/later.sh; "${G[@]}" commit -qm link
    refused 'scripts/later.sh'
    ln -s "$TEST_ROOT/scripts" "$BOX/s"
    refused "$BOX/s/alerts.sh"
}

@test "T-5855: a listed path outside the project is refused" {
    refused '../x.sh'
    refused "$BOX/x.sh"
}

@test "T-5855: a relative word is judged where the shell will run it" {
    refused 'cd sub && scripts/alerts.sh'
    refused "cd $BOX && ./x.sh"
    refused 'cd $NOWHERE && scripts/alerts.sh'
    CWD="$TEST_ROOT/sub" refused 'scripts/alerts.sh'
}

# --- refused: the rest of the command ---

@test "T-5855: redirects, chained writes, substitutions and odd spellings stay refused" {
    refused 'scripts/alerts.sh > out'
    refused 'scripts/alerts.sh && touch f'
    refused 'scripts/alerts.sh $(touch f)'
    refused 'scripts/alerts.sh <(touch f)'
    refused 'scripts/alerts.sh"x"'
    refused 'scripts/{alerts,other}.sh'
    refused 'bash scripts/alerts.sh'
    refused 'PATH=/tmp/x scripts/alerts.sh'
}

# --- the declaration file ---

@test "T-5855: an uncommitted edit to the list is ignored, both ways" {
    echo 'scripts/other.sh' >> "$TEST_ROOT/.trusted-read-scripts"
    refused 'scripts/other.sh'
    "${G[@]}" add .trusted-read-scripts
    refused 'scripts/other.sh'
    : > "$TEST_ROOT/.trusted-read-scripts"
    admitted 'scripts/alerts.sh'
}

@test "T-5855: no list at HEAD trusts nothing" {
    "${G[@]}" rm -q --cached .trusted-read-scripts
    "${G[@]}" commit -qm drop
    refused 'scripts/alerts.sh'
}

@test "T-5855: git failing refuses" {
    mkdir "$BOX/bin"
    printf '#!/bin/sh\nexit 127\n' > "$BOX/bin/git"; chmod +x "$BOX/bin/git"
    PATH="$BOX/bin:$PATH" refused 'scripts/alerts.sh'
    mv "$TEST_ROOT/.git" "$BOX/gone"
    refused 'scripts/alerts.sh'
}

@test "T-5855: git runs only for an existing project path the gate would otherwise refuse" {
    mkdir "$BOX/bin"
    printf '#!/bin/sh\necho "$*" >> "%s/calls"\nexit 1\n' "$BOX" > "$BOX/bin/git"; chmod +x "$BOX/bin/git"
    run env PATH="$BOX/bin:$PATH" _FW_PAYLOAD_CWD="$TEST_ROOT" bash -c '
        source "$FRAMEWORK_ROOT/agents/context/lib/safe-commands.sh"
        for c in "cat f" "/usr/bin/cat f" "make x" "/nonexistent/y.sh"; do is_bash_safe_command "$c"; done
        exit 0'
    [ ! -e "$BOX/calls" ]
    run env PATH="$BOX/bin:$PATH" _FW_PAYLOAD_CWD="$TEST_ROOT" bash -c '
        source "$FRAMEWORK_ROOT/agents/context/lib/safe-commands.sh"
        is_bash_safe_command scripts/alerts.sh'
    [ "$status" -ne 0 ]
    [ -s "$BOX/calls" ]      # control: the shim does record
}

# --- fw doctor ---

@test "T-5855 doctor: clean entries are listed as OK" {
    printf 'scripts/alerts.sh\n' > "$TEST_ROOT/.trusted-read-scripts"
    "${G[@]}" commit -qam list
    doctor
    [[ "$output" == *"OK"*"(1): scripts/alerts.sh"* ]]
    [[ "$output" == *"warnings=0"* ]]
}

@test "T-5855 doctor: missing, untracked, modified, symlink and outside are flagged" {
    printf 'scripts/alerts.sh\nscripts/gone.sh\nscripts/new.sh\nscripts/other.sh\nscripts/ln.sh\n../x.sh\n' > "$TEST_ROOT/.trusted-read-scripts"
    "${G[@]}" commit -qam list
    echo x > "$TEST_ROOT/scripts/new.sh"
    echo x >> "$TEST_ROOT/scripts/other.sh"
    ln -s alerts.sh "$TEST_ROOT/scripts/ln.sh"
    doctor
    [[ "$output" == *"WARN"*"5 of 6"* ]]
    [[ "$output" == *"scripts/gone.sh: missing"* ]]
    [[ "$output" == *"scripts/new.sh: untracked"* ]]
    [[ "$output" == *"scripts/other.sh: modified"* ]]
    [[ "$output" == *"scripts/ln.sh: symlink"* ]]
    [[ "$output" == *"../x.sh: outside"* ]]
    [[ "$output" == *"Trusted: scripts/alerts.sh"* ]]
    [[ "$output" == *"warnings=1"* ]]
    [[ "$output" != *"FAIL"* ]]
}

@test "T-5855 doctor: an uncommitted list, and uncommitted edits to it, are flagged" {
    echo '# note' >> "$TEST_ROOT/.trusted-read-scripts"
    doctor
    [[ "$output" == *"uncommitted edits"* ]]
    "${G[@]}" rm -q --cached .trusted-read-scripts
    "${G[@]}" commit -qm drop
    doctor
    [[ "$output" == *"is not committed"* ]]
}

@test "T-5855 doctor: silent when nothing is declared" {
    "${G[@]}" rm -qf .trusted-read-scripts
    "${G[@]}" commit -qm drop
    doctor
    [ "$output" = "warnings=0" ]
}

@test "T-5855 doctor: reached from the function do_doctor calls for every project" {
    grep -q 'doctor_upstream_leftovers "\$PROJECT_ROOT"' "$FRAMEWORK_ROOT/bin/fw"
    run bash -c 'source "$FRAMEWORK_ROOT/lib/doctor-upstream-leftovers.sh"; warnings=0; doctor_upstream_leftovers "$1" 14' _ "$TEST_ROOT"
    [ "$status" -eq 0 ]
    [[ "$output" == *"Trusted read scripts"* ]]
}
