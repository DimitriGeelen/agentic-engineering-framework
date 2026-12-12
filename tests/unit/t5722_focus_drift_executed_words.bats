#!/usr/bin/env bats
# T-5722: the focus-drift gate (T-1730) takes a target for patterns 1 and 2
# (`fw task update T-N`, `fw context add-* --task T-N`) only from commands bash
# would RUN, read by lib/drift_target.py. Text that merely mentions such a
# command (an echo, a grep pattern, printf) is data.
#
# Origin: codex seat, T-2410 rung-5 panel, 2026-12-11 — `echo "example fw task
# update T-1200 --status started-work"` was refused while focused on T-1100.
#
# The operator directed this task on the condition that a real cross-task command
# is still refused: the CONTROL cases below cover every executed position the
# helper reads, plus the fail-closed fallbacks (unparseable text, helper absent).

setup() {
    export FW_TEST_SKIP_TASK_CONTEXT_GATE=1  # fixture tasks carry no ## Context (T-4907)
    FRAMEWORK_ROOT="${FRAMEWORK_ROOT:-$(cd "$BATS_TEST_DIRNAME/../.." && pwd)}"
    HOOK="$FRAMEWORK_ROOT/agents/context/check-active-task.sh"
    TEST_ROOT="$(mktemp -d)"
    mkdir -p "$TEST_ROOT/.context/working" "$TEST_ROOT/.tasks/active"
    echo "session_id: S-test" > "$TEST_ROOT/.context/working/session.yaml"
    echo "version: test" > "$TEST_ROOT/.framework.yaml"
    echo "completed: 2026-01-01T00:00:00Z" > "$TEST_ROOT/.context/working/.onboarding-complete"
    cat > "$TEST_ROOT/.context/working/focus.yaml" <<YAML
current_task: T-1001
focus_session: S-test
priorities: []
blockers: []
YAML
    for id in T-1001 T-9999; do
        cat > "$TEST_ROOT/.tasks/active/${id}-test.md" <<MD
---
id: $id
name: "test"
status: started-work
workflow_type: build
owner: agent
horizon: now
tags: []
---
# $id

## Acceptance Criteria
### Agent
- [ ] Real AC one
MD
    done
    export PROJECT_ROOT="$TEST_ROOT"
    export CLAUDECODE=1
}

teardown() {
    rm -rf "$TEST_ROOT" 2>/dev/null
}

run_hook() {
    local input
    input=$(python3 -c "import json,sys; print(json.dumps({'tool_name':'Bash','tool_input':{'command':sys.argv[1]}}))" "$1")
    run bash "${2:-$HOOK}" <<< "$input"
}

passes()  { [ "$status" -eq 0 ] && [[ "$output" != *"FOCUS-DRIFT"* ]]; }
refuses() { [ "$status" -eq 2 ] && [[ "$output" == *"FOCUS-DRIFT"* ]] && [[ "$output" == *"T-9999"* ]]; }

# ── Data: mentions are not targets ──────────────────────────────────────────

@test "codex probe: echo of a cross-task 'fw task update' passes" {
    run_hook 'echo "example fw task update T-9999 --status started-work"'
    passes
}

@test "grep pattern naming a cross-task 'fw task update' passes" {
    run_hook "grep -rn 'fw task update T-9999' docs/"
    passes
}

@test "printf of a cross-task 'fw context add-learning --task' passes" {
    run_hook "printf '%s\n' 'fw context add-learning \"x\" --task T-9999'"
    passes
}

# ── CONTROL: every executed position still refuses ─────────────────────────

@test "CONTROL top level" {
    run_hook "bin/fw task update T-9999 --status issues"
    refuses
}

@test "CONTROL after cd &&" {
    run_hook "cd /tmp && bin/fw task update T-9999 --status issues"
    refuses
}

@test "CONTROL after ;" {
    run_hook "true; bin/fw task update T-9999 --status issues"
    refuses
}

@test "CONTROL behind VAR=1" {
    run_hook "FOO=1 bin/fw task update T-9999 --status issues"
    refuses
}

@test "CONTROL behind env" {
    run_hook "env FOO=1 bin/fw task update T-9999 --status issues"
    refuses
}

@test "CONTROL behind sudo -u USER" {
    run_hook "sudo -u someone bin/fw task update T-9999 --status issues"
    refuses
}

@test "CONTROL inside bash -c '…'" {
    run_hook "bash -c 'bin/fw task update T-9999 --status issues'"
    refuses
}

@test "CONTROL inside sh -c \"…\"" {
    run_hook 'sh -c "bin/fw task update T-9999 --status issues"'
    refuses
}

@test "CONTROL inside eval" {
    run_hook 'eval "bin/fw task update T-9999 --status issues"'
    refuses
}

@test "CONTROL in a \$(…) substitution" {
    run_hook 'x=$(bin/fw task update T-9999 --status issues)'
    refuses
}

@test "CONTROL in a \$(…) inside a double-quoted echo argument" {
    run_hook 'echo "done: $(bin/fw task update T-9999 --status issues)"'
    refuses
}

@test "CONTROL in a backtick substitution" {
    run_hook 'echo `bin/fw task update T-9999 --status issues`'
    refuses
}

@test "CONTROL inside a ( … ) subshell" {
    run_hook "( bin/fw task update T-9999 --status issues )"
    refuses
}

@test "CONTROL with the consumer path .agentic-framework/bin/fw" {
    run_hook ".agentic-framework/bin/fw task update T-9999 --status issues"
    refuses
}

@test "CONTROL fw context add-learning --task T-OTHER" {
    run_hook 'bin/fw context add-learning "x" --task T-9999'
    refuses
}

@test "CONTROL fw context add-learning --task=T-OTHER" {
    run_hook 'bin/fw context add-learning "x" --task=T-9999'
    refuses
}

# ── Pattern 3 unchanged ─────────────────────────────────────────────────────

@test "CONTROL pattern 3: git commit -m \"T-OTHER: …\" still refuses" {
    run_hook 'git commit -m "T-9999: x"'
    refuses
}

# ── Fail closed ─────────────────────────────────────────────────────────────

@test "FAIL-CLOSED: unparseable text (heredoc) with a real cross-task update refuses via the old regex" {
    run_hook "$(printf 'cat <<EOF >/dev/null\nx\nEOF\nbin/fw task update T-9999 --status issues')"
    refuses
}

@test "FAIL-CLOSED: helper absent → old regex runs (echo mention refuses as before)" {
    # A framework root whose lib/ lacks drift_target.py; agents/ is the real one,
    # so the hook resolves FRAMEWORK_ROOT to this directory (logical pwd).
    local fw="$TEST_ROOT/fw-nohelper"
    mkdir -p "$fw/lib"
    ln -s "$FRAMEWORK_ROOT/agents" "$fw/agents"
    ln -s "$FRAMEWORK_ROOT/bin" "$fw/bin"
    local f
    for f in "$FRAMEWORK_ROOT"/lib/*; do
        [ "$(basename "$f")" = "drift_target.py" ] && continue
        ln -s "$f" "$fw/lib/$(basename "$f")"
    done
    [ ! -e "$fw/lib/drift_target.py" ]
    run_hook 'echo "example fw task update T-9999 --status started-work"' "$fw/agents/context/check-active-task.sh"
    refuses
}

# ── T-5745: codex's two remaining false positives (T-2410 panel, 2026-12-12) ──

@test "T-5745 codex probe: env echo of a cross-task 'fw task update' passes" {
    run_hook "env echo fw task update T-9999 --status started-work"
    passes
}

@test "T-5745 codex probe: echo of a cross-task 'git commit -m \"T-N: …\"' passes" {
    run_hook "echo \"example git commit -m 'T-9999: docs'\""
    passes
}

@test "T-5745: sudo -u USER echo … is data" {
    run_hook "sudo -u someone echo fw task update T-9999"
    passes
}

@test "T-5745 CONTROL: env FOO=1 nice -n 5 bin/fw task update T-OTHER refuses" {
    run_hook "env FOO=1 nice -n 5 bin/fw task update T-9999 --status issues"
    refuses
}

@test "T-5745 CONTROL: env -S 'bin/fw task update T-OTHER' refuses" {
    run_hook "env -S 'bin/fw task update T-9999 --status issues'"
    refuses
}

@test "T-5745 CONTROL: cd x && git commit -m \"T-OTHER: x\" refuses" {
    run_hook 'cd /tmp && git commit -m "T-9999: x"'
    refuses
}

@test "T-5745 CONTROL: git commit -am \"T-OTHER: x\" refuses" {
    run_hook 'git commit -am "T-9999: x"'
    refuses
}

@test "T-5745 CONTROL: git commit --message=\"T-OTHER: x\" refuses" {
    run_hook 'git commit --message="T-9999: x"'
    refuses
}

@test "T-5745 CONTROL: bash -c 'git commit -m \"T-OTHER: x\"' refuses" {
    run_hook "bash -c 'git commit -m \"T-9999: x\"'"
    refuses
}

@test "T-5745 CONTROL: git -C DIR commit -m \"T-OTHER: x\" refuses (the old regex missed it)" {
    run_hook 'git -C /tmp commit -m "T-9999: x"'
    refuses
}

# ── T-5759: fail closed (claude-code seat, T-2410 panel, 2026-12-12) ─────────
# T-5722 read every unmodelled command's arguments as data, so these real cross-task
# commands passed; the hook before T-5722 refused them.

@test "T-5759 CONTROL: timeout 60 bin/fw task update T-OTHER refuses" {
    run_hook "timeout 60 bin/fw task update T-9999 --status work-completed"
    refuses
}

@test "T-5759 CONTROL: timeout -s KILL 60 bin/fw task update T-OTHER refuses" {
    run_hook "timeout -s KILL 60 bin/fw task update T-9999 --status issues"
    refuses
}

@test "T-5759 CONTROL: if true; then bin/fw task update T-OTHER; fi refuses" {
    run_hook "if true; then bin/fw task update T-9999 --status issues; fi"
    refuses
}

@test "T-5759 CONTROL: { bin/fw task update T-OTHER; } refuses" {
    run_hook "{ bin/fw task update T-9999 --status issues; }"
    refuses
}

@test "T-5759 CONTROL: ! bin/fw task update T-OTHER refuses" {
    run_hook "! bin/fw task update T-9999 --status issues"
    refuses
}

@test "T-5759 CONTROL: while …; do bin/fw task update T-OTHER; done refuses" {
    run_hook "while true; do bin/fw task update T-9999 --status issues; done"
    refuses
}

@test "T-5759 CONTROL: xargs bin/fw task update T-OTHER refuses" {
    run_hook "xargs bin/fw task update T-9999 --status issues"
    refuses
}

@test "T-5759 CONTROL: stdbuf -oL bin/fw task update T-OTHER refuses" {
    run_hook "stdbuf -oL bin/fw task update T-9999 --status issues"
    refuses
}

@test "T-5759 CONTROL: find -exec bin/fw task update T-OTHER refuses" {
    run_hook "find . -exec bin/fw task update T-9999 --status issues \\;"
    refuses
}

@test "T-5759 CONTROL: an unknown runner in front of bin/fw task update T-OTHER refuses" {
    run_hook "myrunner bin/fw task update T-9999 --status issues"
    refuses
}

@test "T-5759 CONTROL: timeout 60 git commit -m \"T-OTHER: x\" refuses" {
    run_hook 'timeout 60 git commit -m "T-9999: x"'
    refuses
}

@test "T-5759: a pipeline of data commands mentioning a cross-task update still passes" {
    run_hook "cat notes.md | grep 'fw task update T-9999'"
    passes
}
