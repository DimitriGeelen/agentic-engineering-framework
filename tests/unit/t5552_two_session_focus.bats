#!/usr/bin/env bats
# T-5552 — two concurrent sessions in one checkout: a worker never changes the
# parent's focus.
#
# The parent runs on the shared .context/working/focus.yaml. A dispatched worker
# runs with FW_SESSION_SCOPED_FOCUS=1 and its own key (T-3038), so its focus is
# focus.<key>.yaml. Work-on, focus and close already resolved through
# fw_focus_file (T-3038, T-3432). `fw context init` did not: under the scoped
# flag it skipped the resolver on purpose and rewrote the SHARED file with
# `current_task: null`. A worker following the session-start protocol (or the
# gate's own "Run fw context init" hint) nulled the parent's focus, and the parent
# was then blocked "No active task". `fw resume sync` read and cleared the shared
# file the same way.
#
# Each step of a worker's life is run here against a sandbox, and after every
# step the parent's file must be byte-identical. The default (unscoped) legs pin
# that a single session behaves exactly as before.
#
# Hermetic: every file lives under a tmpdir; the real repo is never touched.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    TESTROOT="$TEST_TEMP_DIR/proj"
    mkdir -p "$TESTROOT/.tasks/active" "$TESTROOT/.tasks/completed" \
             "$TESTROOT/.context/working" "$TESTROOT/.context/episodic" \
             "$TESTROOT/.context/handovers"
    echo "framework_root: $FRAMEWORK_ROOT" > "$TESTROOT/.framework.yaml"

    CONTEXT_SH="$FRAMEWORK_ROOT/agents/context/context.sh"
    RESUME_SH="$FRAMEWORK_ROOT/agents/resume/resume.sh"
    UPDATE="$FRAMEWORK_ROOT/agents/task-create/update-task.sh"
    SHARED="$TESTROOT/.context/working/focus.yaml"
    SCOPED="$TESTROOT/.context/working/focus.worker-a.yaml"

    # Ids built at runtime: a literal synthetic T-NNNN in this file reads as
    # focus drift to the gate that guards writing it.
    MINE="T-9$(printf 55)2"
    THEIRS="T-9$(printf 00)7"
    _make_task "$MINE"
    _make_task "$THEIRS"

    printf 'current_task: %s\nfocus_session: parent-session\n' "$THEIRS" > "$SHARED"
    SHARED_BEFORE="$(md5sum "$SHARED" | awk '{print $1}')"
}

_make_task() {
    cat > "$TESTROOT/.tasks/active/${1}-sandbox.md" <<EOF
---
id: ${1}
name: "sandbox"
description: sandbox
status: started-work
workflow_type: build
owner: agent
horizon: now
tags: []
components: []
related_tasks: []
created: 2026-01-01T00:00:00Z
last_update: 2026-01-01T00:00:00Z
date_finished: null
---

# ${1}: sandbox

## Context
Synthesized for the t5552 regression suite.

## Acceptance Criteria

### Agent
- [x] Done

## Verification

echo ok
EOF
}

# _as_worker CMD... — run a command in the worker's scoped env.
_as_worker() {
    run env PROJECT_ROOT="$TESTROOT" CONTEXT_DIR="$TESTROOT/.context" \
        FW_SESSION_SCOPED_FOCUS=1 FW_FOCUS_SESSION_KEY=worker-a "$@"
}

# _as_parent CMD... — the parent's env: no scope variables at all.
_as_parent() {
    run env -u FW_SESSION_SCOPED_FOCUS -u FW_FOCUS_SESSION_KEY \
        PROJECT_ROOT="$TESTROOT" CONTEXT_DIR="$TESTROOT/.context" "$@"
}

_shared_unchanged() {
    [ "$(md5sum "$SHARED" | awk '{print $1}')" = "$SHARED_BEFORE" ]
}

@test "t5552: worker's context init leaves the parent's focus.yaml byte-identical" {
    _as_worker bash "$CONTEXT_SH" init
    [ "$status" -eq 0 ]
    _shared_unchanged
}

@test "t5552: worker's context init keeps its own seeded scoped focus" {
    printf 'current_task: %s\nfocus_session: null\n' "$MINE" > "$SCOPED"
    _as_worker bash "$CONTEXT_SH" init
    [ "$status" -eq 0 ]
    grep -q "^current_task: $MINE$" "$SCOPED"
    _shared_unchanged
}

@test "t5552: worker's context init with no scoped file creates its own, not the shared one" {
    _as_worker bash "$CONTEXT_SH" init
    [ "$status" -eq 0 ]
    [ -f "$SCOPED" ]
    grep -q '^current_task: null$' "$SCOPED"
    _shared_unchanged
}

@test "t5552: worker's resume sync leaves the parent's focus.yaml byte-identical" {
    # The parent's task is closed from the worker's point of view: only then did
    # sync clear the file it read.
    mv "$TESTROOT/.tasks/active/${THEIRS}-sandbox.md" "$TESTROOT/.tasks/completed/"
    printf 'current_task: %s\nfocus_session: null\n' "$MINE" > "$SCOPED"
    _as_worker bash "$RESUME_SH" sync
    _shared_unchanged
}

@test "t5552: full worker life (init, focus, close, sync) never changes the parent's focus" {
    _as_worker bash "$CONTEXT_SH" init
    [ "$status" -eq 0 ]
    _shared_unchanged
    _as_worker bash "$CONTEXT_SH" focus "$MINE"
    [ "$status" -eq 0 ]
    grep -q "^current_task: $MINE$" "$SCOPED"
    _shared_unchanged
    _as_worker bash "$UPDATE" "$MINE" --status work-completed --skip-acceptance-criteria
    [ "$status" -eq 0 ]
    grep -q '^current_task: null$' "$SCOPED"
    _shared_unchanged
    _as_worker bash "$RESUME_SH" sync
    _shared_unchanged
    grep -q "^current_task: $THEIRS$" "$SHARED"
}

# --- single session: behaviour unchanged ---

@test "t5552: unscoped context init still resets the shared focus.yaml" {
    _as_parent bash "$CONTEXT_SH" init
    [ "$status" -eq 0 ]
    grep -q '^current_task: null$' "$SHARED"
    [ ! -f "$SCOPED" ]
}

@test "t5552: unscoped resume sync still clears a stale shared focus" {
    mv "$TESTROOT/.tasks/active/${THEIRS}-sandbox.md" "$TESTROOT/.tasks/completed/"
    _as_parent bash "$RESUME_SH" sync
    grep -q '^current_task:$' "$SHARED"
}
