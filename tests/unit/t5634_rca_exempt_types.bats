#!/usr/bin/env bats
# T-5634 — the RCA gate's exempt workflow-type list names only declared types.
#
# check_rca_for_bugfix (agents/task-create/update-task.sh) used to exempt
# request|feature|enhancement, which are not workflow types (lib/enums.sh,
# status-transitions.yaml) and cannot be set by fw task create. The tag rule
# and title-phrase stripping (T-2132) carry the "feature request" wording;
# the type list must not pretend those types exist.

load ../test_helper

UPDATE_TASK="$FRAMEWORK_ROOT/agents/task-create/update-task.sh"

# Types in the `case "$task_type" in` exempt branch of check_rca_for_bugfix.
_exempt_types() {
    awk '/^check_rca_for_bugfix\(\)/{f=1} f && /case "\$task_type" in/{getline; print; exit}' "$UPDATE_TASK" \
        | sed -E 's/^[[:space:]]*//; s/\).*//' | tr '|' '\n' | sort
}

# Declared workflow types minus the ones that ARE gated (build, test, refactor).
_declared_non_bug_types() {
    ( unset _FW_ENUMS_LOADED; source "$FRAMEWORK_ROOT/lib/enums.sh"; echo "$VALID_TYPES" ) \
        | tr ' ' '\n' | grep -vxE 'build|test|refactor' | grep -v '^$' | sort
}

setup() {
    unset CLAUDECODE  # T-3586: fixtures exercise the operator's bypass path
    TEST_TEMP_DIR="$(mktemp -d)"
    export PROJECT_ROOT="$TEST_TEMP_DIR"
    guard_project_root
    export CONTEXT_DIR="$PROJECT_ROOT/.context"
    mkdir -p "$PROJECT_ROOT/.tasks/active" "$PROJECT_ROOT/.tasks/completed" \
             "$CONTEXT_DIR/working" "$CONTEXT_DIR/project"
    echo "framework_root: $FRAMEWORK_ROOT" > "$PROJECT_ROOT/.framework.yaml"
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

_make_task() {
    local task_id="$1" title="$2" workflow_type="$3" tags="$4"
    cat > "$PROJECT_ROOT/.tasks/active/${task_id}-test.md" <<EOF
---
id: ${task_id}
name: "${title}"
description: test
status: started-work
workflow_type: ${workflow_type}
owner: agent
horizon: now
tags: ${tags}
components: []
related_tasks: []
created: 2026-12-08T00:00:00Z
last_update: 2026-12-08T00:00:00Z
date_finished: null
---

# ${task_id}: ${title}

## Context
test.

## Acceptance Criteria

### Agent
- [x] Done

## Verification

echo ok

## Recommendation
**Recommendation:** GO
**Rationale:** test
**Evidence:** test
EOF
}

@test "exempt type list is non-empty (extraction works)" {
    run _exempt_types
    [ "$status" -eq 0 ]
    [ -n "$output" ]
    [[ "$output" == *inception* ]]
}

@test "every exempt type is a declared workflow type" {
    local declared
    declared=$( ( unset _FW_ENUMS_LOADED; source "$FRAMEWORK_ROOT/lib/enums.sh"; echo "$VALID_TYPES" ) )
    [ -n "$declared" ]
    local t
    while read -r t; do
        [[ " $declared " == *" $t "* ]] || { echo "undeclared exempt type: $t"; return 1; }
    done < <(_exempt_types)
}

@test "exempt type list equals the declared non-bug types" {
    run diff <(_exempt_types) <(_declared_non_bug_types)
    echo "$output"
    [ "$status" -eq 0 ]
}

@test "tags [feature] build task with bug title still skips the RCA gate" {
    cd "$PROJECT_ROOT"
    _make_task "T-9101" "Fix the broken widget" "build" "[feature]"
    run "$UPDATE_TASK" T-9101 --status work-completed \
        --skip-acceptance-criteria --reason "T-5634 fixture: operator bypass"
    [ "$status" -eq 0 ]
    [[ "$output" != *"## RCA section is"* ]]
}

@test "build task titled 'fix request ...' still skips the RCA gate" {
    cd "$PROJECT_ROOT"
    _make_task "T-9102" "fix request: add widget option" "build" "[]"
    run "$UPDATE_TASK" T-9102 --status work-completed \
        --skip-acceptance-criteria --reason "T-5634 fixture: operator bypass"
    [ "$status" -eq 0 ]
    [[ "$output" != *"## RCA section is"* ]]
}
