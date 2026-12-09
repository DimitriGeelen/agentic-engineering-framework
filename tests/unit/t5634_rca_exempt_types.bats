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

# ── T-5649: the handover's bug-class marker uses the same exempt list ─────────
# agents/handover/handover.sh is_bug_class says "same rule as the RCA gate", but
# kept request|feature|enhancement after T-5634 changed only the gate's list.

HANDOVER="$FRAMEWORK_ROOT/agents/handover/handover.sh"

# Load is_bug_class from handover.sh's embedded python and call it.
_handover_is_bug() {
    python3 - "$HANDOVER" "$1" "$2" "$3" <<'PY'
import re, sys
src = open(sys.argv[1]).read()
m = re.search(r'^def is_bug_class\(.*?(?=^\S)', src, re.M | re.S)
assert m, "is_bug_class not found in handover.sh"
ns = {'re': re}
exec(m.group(0), ns)
print('bug' if ns['is_bug_class'](sys.argv[2], sys.argv[3], sys.argv[4]) else 'not-bug')
PY
}

# Workflow types in the handover's exempt tuple.
_handover_exempt_types() {
    python3 - "$HANDOVER" <<'PY'
import re, sys
src = open(sys.argv[1]).read()
m = re.search(r'^def is_bug_class\(.*?\n\s+if wf in \((.*?)\):', src, re.M | re.S)
assert m, "exempt tuple not found in handover.sh is_bug_class"
print('\n'.join(sorted(re.findall(r"'([^']+)'", m.group(1)))))
PY
}

@test "T-5649: handover exempt list equals the RCA gate exempt list" {
    run diff <(_exempt_types) <(_handover_exempt_types)
    echo "$output"
    [ "$status" -eq 0 ]
}

@test "T-5649: workflow_type feature with defect title is bug-class in handover" {
    run _handover_is_bug "Fix the broken widget" "feature" "[]"
    [ "$status" -eq 0 ]
    [ "$output" = "bug" ]
}

@test "T-5649: handover still exempts declared non-bug types and feature tags" {
    run _handover_is_bug "Fix the broken widget" "decommission" "[]"
    [ "$output" = "not-bug" ]
    run _handover_is_bug "Fix the broken widget" "build" "[feature]"
    [ "$output" = "not-bug" ]
    run _handover_is_bug "Fix the broken widget" "build" "[]"
    [ "$output" = "bug" ]
}
