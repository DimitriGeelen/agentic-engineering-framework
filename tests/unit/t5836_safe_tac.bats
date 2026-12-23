#!/usr/bin/env bats
# T-5836 — the no-task read allowlist: `tac` is admitted like `cat`; three reads 832 listed
# (msg 1db5bc39) stay refused on purpose, and /resume's step 5 uses a line the gate admits.
#
# Every case goes through the real hook (agents/context/check-active-task.sh) with focus
# null — the state where only is_bash_safe_command lets a Bash command through.
#   exit 0 = admitted, exit 2 = refused (no active task).

setup() {
    export FW_TEST_SKIP_TASK_CONTEXT_GATE=1
    FRAMEWORK_ROOT="${FRAMEWORK_ROOT:-$(cd "$BATS_TEST_DIRNAME/../.." && pwd)}"
    HOOK="$FRAMEWORK_ROOT/agents/context/check-active-task.sh"
    [ -f "$HOOK" ] || { echo "hook script not found: $HOOK" >&2; return 1; }

    TEST_ROOT="$(mktemp -d)"
    mkdir -p "$TEST_ROOT/.context/working" "$TEST_ROOT/.tasks/active"
    echo "session_id: S-test" > "$TEST_ROOT/.context/working/session.yaml"
    echo "version: test" > "$TEST_ROOT/.framework.yaml"
    echo "completed: 2026-01-01T00:00:00Z" > "$TEST_ROOT/.context/working/.onboarding-complete"
    printf 'current_task: null\nfocus_session: S-test\npriorities: []\n' > "$TEST_ROOT/.context/working/focus.yaml"
    git -C "$TEST_ROOT" init -q
    printf 'a\nb\n' > "$TEST_ROOT/notes.txt"
    export PROJECT_ROOT="$TEST_ROOT"
    export CLAUDECODE=1
}

teardown() {
    rm -rf "$TEST_ROOT" 2>/dev/null
}

run_hook() {
    local input
    input=$(python3 -c "import json,sys; print(json.dumps({'tool_name':'Bash','cwd':sys.argv[2],'tool_input':{'command':sys.argv[1]}}))" "$1" "$TEST_ROOT")
    run bash "$HOOK" <<< "$input"
}

admitted() { run_hook "$1"; [ "$status" -eq 0 ] || { echo "expected ADMIT ($status): $1" >&2; echo "$output" | tail -5 >&2; return 1; }; }
refused()  { run_hook "$1"; [ "$status" -eq 2 ] || { echo "expected REFUSE ($status): $1" >&2; echo "$output" | tail -5 >&2; return 1; }; }

# --- tac is a reader, like cat ---

@test "T-5836: tac FILE is admitted" {
    admitted 'tac notes.txt'
}

@test "T-5836: git log | tac is admitted" {
    admitted 'git log --oneline -5 | tac'
}

@test "T-5836: tac with its split options is admitted" {
    admitted 'tac -b -s , notes.txt'
}

@test "T-5836: control — cat FILE and git log | sort are admitted (same footing as tac)" {
    admitted 'cat notes.txt'
    admitted 'git log --oneline -5 | sort'
}

# --- tac does not carry a write or a run through ---

@test "T-5836: tac redirected into a file is refused" {
    refused 'tac notes.txt > out.txt'
}

@test "T-5836: tac piped into tee is refused" {
    refused 'tac notes.txt | tee out.txt'
}

@test "T-5836: tac over a command substitution is refused" {
    refused 'tac $(touch pwned)'
}

@test "T-5836: tac chained to a write is refused" {
    refused 'tac notes.txt && rm notes.txt'
}

# --- review round 1 (codex, 2026-12-23): tac gets exactly cat's treatment ---

@test "T-5836: appending, clobbering, read-write and both-stream redirects on tac are refused" {
    refused 'tac notes.txt >> out'
    refused 'tac notes.txt >| out'
    refused 'tac notes.txt &> out'
    refused 'tac notes.txt <> out'
}

@test "T-5836: backtick and process substitution with tac are refused" {
    refused 'tac `touch pwned`'
    refused 'tac <(touch pwned)'
    refused 'tac >(touch pwned)'
}

@test "T-5836: tac's long options and -- are admitted (none writes or runs a program)" {
    admitted 'tac --before --regex --separator=, notes.txt'
    admitted 'tac -- notes.txt'
}

@test "T-5836: tac in wrapper, env-prefix and subshell positions matches cat exactly" {
    local c
    for c in 'FOO=x %s notes.txt' 'env %s notes.txt' 'command %s notes.txt' '(%s notes.txt)' 'flock /tmp/t5836-lock %s notes.txt' \
             './%s notes.txt' '/tmp/x/%s notes.txt' '\%s notes.txt' "'%s' notes.txt" 'TMPDIR=/tmp %s notes.txt' \
             'LD_PRELOAD=/x.so %s notes.txt' 'nice -n 5 %s notes.txt' 'timeout 5 %s notes.txt'; do
        run_hook "$(printf "$c" cat)"; local cat_rc=$status
        run_hook "$(printf "$c" tac)"; local tac_rc=$status
        [ "$cat_rc" -eq "$tac_rc" ] || { echo "differs from cat: $c (cat=$cat_rc tac=$tac_rc)" >&2; return 1; }
    done
}

@test "T-5836: tac on a here-string is admitted, like sort (its temp file is internal scratch, as sort's is)" {
    admitted 'tac <<< payload'
    admitted 'sort <<< payload'
}

# --- review round 2 (claude-code, 2026-12-23): more write shapes and harmless forms ---

@test "T-5836: numbered, dup-to-file, leading and loop-level redirects on tac are refused" {
    refused 'tac notes.txt 1>out'
    refused 'tac notes.txt 2>out'
    refused 'tac notes.txt >&out'
    refused 'tac notes.txt 1>&out'
    refused '>out tac notes.txt'
    refused 'for f in notes.txt; do tac "$f"; done > out'
}

@test "T-5836: substitution in tac's separator, nested writes and chained writes are refused" {
    refused 'tac -s "$(touch x)" notes.txt'
    refused 'tac -s "`touch x`" notes.txt'
    refused 'X=$(tac notes.txt > out)'
    refused 'tac notes.txt; touch x'
}

@test "T-5836: harmless tac forms are admitted" {
    admitted 'tac --help'
    admitted 'tac --version'
    admitted 'tac --sep=, notes.txt'
    admitted 'tac notes.txt 2>/dev/null'
    admitted 'tac notes.txt 2>&1'
    admitted 'for f in notes.txt; do tac "$f"; done'
}

# --- the three reads that stay refused, pinned ---

@test "T-5836: python3 -c is refused (arbitrary code; text cannot prove it reads)" {
    refused 'python3 -c "print(1)"'
}

@test "T-5836: curl to a URL held in a variable is refused (target not visible)" {
    refused 'curl -sf "$WURL/"'
}

@test "T-5836: control — curl to a literal local URL is admitted" {
    admitted 'curl -sf http://localhost:3000/'
}

@test "T-5836: curl -o and curl --output-dir are refused (they write a file)" {
    refused 'curl -sf -o /tmp/x http://localhost:3000/'
    refused 'curl -sf --output-dir /tmp -O http://localhost:3000/x'
}

# --- /resume step 5 ---

@test "T-5836: the old /resume step-5 line is refused" {
    refused 'WURL=$(cat .context/working/watchtower.url 2>/dev/null || echo "http://localhost:3000"); curl -sf "$WURL/" > /dev/null && echo "running at $WURL" || echo "stopped"'
}

@test "T-5836: the shipped /resume step-5 line is admitted, and the skill carries no old line" {
    admitted '.agentic-framework/bin/fw watchtower reachable'
    admitted 'bin/fw watchtower reachable'
    grep -q 'fw watchtower reachable' "$FRAMEWORK_ROOT/.claude/commands/resume.md"
    ! grep -q 'WURL=$(cat .context/working/watchtower.url' "$FRAMEWORK_ROOT/.claude/commands/resume.md"
}
