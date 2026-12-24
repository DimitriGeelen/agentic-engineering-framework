#!/usr/bin/env bats
# T-5889 — write_set: can be declared through `fw task create`, `fw task update`,
# `fw task create-batch` and arc templates; one validator and one setter (lib/write_set.py).
# Every test runs in a throwaway git repository with the frozen t5221 templates.

load ../git_fence

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
FIX="$FRAMEWORK_ROOT/tests/fixtures/t5221"
CREATE="$FRAMEWORK_ROOT/agents/task-create/create-task.sh"
BATCH="$FRAMEWORK_ROOT/agents/task-create/create-batch.sh"
UPDATE="$FRAMEWORK_ROOT/agents/task-create/update-task.sh"
FW="$FRAMEWORK_ROOT/bin/fw"

setup() {
    unset CLAUDECODE FW_ID_CHECK FW_ID_BLOCK_MAX FW_ID_QUARANTINE_GAP _FW_PATHS_DERIVED_BY
    unset FW_TASK_ORIGIN FW_SESSION_SCOPED_FOCUS FW_FOCUS_SESSION_KEY
    R="$(mktemp -d "${BATS_RUN_TMPDIR:-/tmp}/t5889.XXXXXX")"
    export PROJECT_ROOT="$R" TASKS_DIR="$R/.tasks" CONTEXT_DIR="$R/.context"
    mkdir -p "$R/.tasks/active" "$R/.tasks/completed" "$R/.tasks/templates" \
             "$R/.context/working" "$R/.context/locks" "$R/.context/arcs/templates"
    cp "$FIX/templates/"*.md "$R/.tasks/templates/"
    echo "framework_root: $FRAMEWORK_ROOT" > "$R/.framework.yaml"
    : > "$R/.tasks/active/.gitkeep"; : > "$R/.tasks/completed/.gitkeep"
    git -C "$R" init -q
    git -C "$R" add -A
    git -C "$R" -c user.email=t@t -c user.name=t commit -qm seed
    cd "$R"
}

teardown() { cd /; rm -rf "$R"; }

_create() { bash "$CREATE" --name "Subject task" --description d --type build --owner agent "$@" </dev/null; }
_task() { ls "$R/.tasks/active/"T-*.md | sed -n "${1:-1}p"; }
_id() { basename "$(_task "${1:-1}")" | grep -oE '^T-[0-9]+'; }
# _ws FILE — the parsed field as JSON, or "undeclared". Fails when the YAML does not parse.
_ws() {
    python3 - "$1" <<'PY'
import json, sys, yaml
fm = yaml.safe_load(open(sys.argv[1]).read().split('\n---\n')[0][4:])
print(json.dumps(fm['write_set']) if 'write_set' in fm else 'undeclared')
PY
}
_comment() { sed -n '/^# write_set:/,/^# arc_id:/p' "$1"; }

@test "t5889 create: a comma list becomes a YAML list above the untouched template comment" {
    run _create --write-set "lib/a.py, *.md,tests/unit/a_*"
    [ "$status" -eq 0 ]
    f="$(_task)"
    [ "$(_ws "$f")" = '["lib/a.py", "*.md", "tests/unit/a_*"]' ]
    [ "$(_comment "$f")" = "$(_comment "$FIX/templates/default.md")" ]
    [ -n "$(_comment "$f")" ]
    [[ "$(grep -A1 '^write_set:' "$f" | tail -1)" == "# write_set:"* ]]
}

@test "t5889 create: none declares an empty list; no option leaves the field undeclared" {
    _create --write-set none
    [ "$(_ws "$(_task)")" = '[]' ]
    _create
    [ "$(_ws "$(_task 2)")" = undeclared ]
}

@test "t5889 create: an inception takes the option too" {
    run _create --write-set "docs/reports/x.md" --type inception
    [ "$status" -eq 0 ]
    [ "$(_ws "$(_task)")" = '["docs/reports/x.md"]' ]
}

@test "t5889 create: invalid entries refuse naming entry and rule; no file, no id reserved" {
    local -a bad=("/etc/passwd" "../x" "lib/../../x" "" "lib/a.py,,b" "none,lib/a.py" "lib/{a,b}.py" "--start" "~/x")
    local -a say=("absolute" "'..'" "'..'" "is empty" "is empty" "declares an empty write set" "brace" "option" "absolute")
    for i in "${!bad[@]}"; do
        run _create --write-set "${bad[i]}"
        echo "[${bad[i]}] $status $output"
        [ "$status" -ne 0 ]
        [[ "$output" == *"${say[i]}"* ]]
    done
    run _create --write-set "lib/ok.py,/etc/passwd"
    [[ "$output" == *"entry 2 ('/etc/passwd')"* ]]
    run _create --write-set
    [ "$status" -ne 0 ]
    [[ "$output" == *"needs a value"* ]]
    [ -z "$(ls "$R/.tasks/active/")" ]
    [ ! -e "$R/.tasks/.id-highwater" ]
    [ ! -e "$R/.tasks/.id-ledger.jsonl" ]
}

@test "t5889 update: set, replace, empty, clear; only write_set and last_update change" {
    _create >/dev/null
    f="$(_task)" id="$(_id)"
    before="$(grep -v '^last_update:' "$f" | sed '/^## Updates/,$d')"
    run bash "$UPDATE" "$id" --write-set "lib/a.py,lib/b.py"
    [ "$status" -eq 0 ]
    [ "$(_ws "$f")" = '["lib/a.py", "lib/b.py"]' ]
    grep -qF 'write_set: → ["lib/a.py", "lib/b.py"]' "$f"
    bash "$UPDATE" "$id" --write-set "lib/c.py"
    [ "$(_ws "$f")" = '["lib/c.py"]' ]
    [ "$(grep -c '^write_set:' "$f")" -eq 1 ]
    bash "$UPDATE" "$id" --write-set none
    [ "$(_ws "$f")" = '[]' ]
    bash "$UPDATE" "$id" --clear-write-set
    [ "$(_ws "$f")" = undeclared ]
    [ "$before" = "$(grep -v '^last_update:' "$f" | sed '/^## Updates/,$d')" ]
}

@test "t5889 update: replaces hand-written block and wrapped flow lists whole" {
    _create >/dev/null
    f="$(_task)" id="$(_id)"
    for shape in $'write_set:\n  - lib/old1.py\n  - lib/old2.py' $'write_set:\n- lib/old1.py\n- lib/old2.py' \
                 $'write_set: [lib/old1.py,\n  lib/old2.py\n]' 'write_set:'; do
        SHAPE="$shape" python3 - "$f" <<'PY'
import os, re, sys
p = sys.argv[1]; t = open(p).read()
t = re.sub(r'(?m)^write_set:.*\n', '', t)
open(p, 'w').write(t.replace('\nrelated_tasks: []\n', '\nrelated_tasks: []\n' + os.environ['SHAPE'] + '\n', 1))
PY
        run bash "$UPDATE" "$id" --write-set "lib/new.py"
        echo "$output"
        [ "$status" -eq 0 ]
        [ "$(_ws "$f")" = '["lib/new.py"]' ]
        ! grep -q '^[^#]*lib/old' "$f" || false
        [ "$(_comment "$f")" = "$(_comment "$FIX/templates/default.md")" ]
    done
}

@test "t5889 update: an invalid entry, or set with clear, refuses with the file byte-identical" {
    _create --write-set "lib/a.py" >/dev/null
    f="$(_task)" id="$(_id)"
    sum="$(sha256sum < "$f")"
    run bash "$UPDATE" "$id" --add-tag x --happiness 3 --write-set "lib/ok.py,../up"
    [ "$status" -ne 0 ]
    [[ "$output" == *"entry 2 ('../up')"* ]]
    run bash "$UPDATE" "$id" --write-set "lib/b.py" --clear-write-set
    [ "$status" -ne 0 ]
    [[ "$output" == *"not both"* ]]
    [ "$sum" = "$(sha256sum < "$f")" ]
    [ ! -e "$R/.context/working/happiness.jsonl" ]
}

@test "t5889 create-batch: rows carry write_set (list, empty, omitted), with an arc_id too" {
    printf 'id: arc-001\nslug: demo\n' > "$R/.context/arcs/demo.yaml"
    cat > "$R/s.jsonl" <<'J'
{"name": "Row one", "description": "d", "type": "build", "owner": "agent", "write_set": ["lib/a.py", "*.md"], "arc_id": "demo"}
{"name": "Row two", "description": "d", "type": "build", "owner": "agent", "write_set": []}
{"name": "Row three", "description": "d", "type": "build", "owner": "agent"}
J
    run bash "$BATCH" --spec "$R/s.jsonl" --purpose t
    echo "$output"
    [ "$status" -eq 0 ]
    [ "$(_ws "$(_task 1)")" = '["lib/a.py", "*.md"]' ]
    grep -qx 'arc_id: demo' "$(_task 1)"
    [ "$(_ws "$(_task 2)")" = '[]' ]
    [ "$(_ws "$(_task 3)")" = undeclared ]
}

@test "t5889 create-batch: one invalid write_set refuses the whole batch before any id" {
    for ws in '["/abs"]' '["a/../b"]' '"lib/a.py"' '[1]' '[""]'; do
        printf '%s\n' '{"name": "Row one", "description": "d", "type": "build", "owner": "agent"}' \
            "{\"name\": \"Row two\", \"description\": \"d\", \"type\": \"build\", \"owner\": \"agent\", \"write_set\": $ws}" > "$R/s.jsonl"
        run bash "$BATCH" --spec "$R/s.jsonl" --purpose t
        echo "$ws: $output"
        [ "$status" -ne 0 ]
        [[ "$output" == *"entry 2 (line 2): write_set"* ]]
    done
    [ -z "$(ls "$R/.tasks/active/")" ]
    [ ! -e "$R/.tasks/.id-highwater" ]
}

@test "t5889 arc instantiate: a template task's write_set is substituted and carried; null stays undeclared" {
    cat > "$R/t.yaml" <<'Y'
params: [town]
arc: {id: "scan-{town}", name: "Scan {town}", headline_mechanic: "An analyst runs the scan and sees the published report with every source checked."}
tasks:
  - {name: "Collect {town}", description: d, type: build, owner: agent, write_set: ["scans/{town}/**"]}
  - {name: "Read {town}", description: d, type: build, owner: agent, write_set: []}
  - {name: "Later {town}", description: d, type: build, owner: agent, write_set: null}
Y
    sed 's|scans/{town}|../{town}|' "$R/t.yaml" > "$R/bad.yaml"
    run "$FW" arc instantiate "$R/bad.yaml" --param town=oslo
    echo "$output"
    [ "$status" -ne 0 ]
    [[ "$output" == *"'..'"* ]]
    [ -z "$(ls "$R/.tasks/active/")" ]
    [ ! -e "$R/.context/arcs/scan-oslo.yaml" ]
    run "$FW" arc instantiate "$R/t.yaml" --param town=oslo
    echo "$output"
    [ "$status" -eq 0 ]
    [ "$(_ws "$(_task 1)")" = '["scans/oslo/**"]' ]
    [ "$(_ws "$(_task 2)")" = '[]' ]
    [ "$(_ws "$(_task 3)")" = undeclared ]
}

@test "t5889 estimate-cost: a declared write_set is measured, an undeclared one is not" {
    _create >/dev/null
    _create --write-set "lib/a.py,lib/b.py" >/dev/null
    _create --write-set none >/dev/null
    run "$FW" bvp estimate-cost "$(_id 1)" --dry-run --json
    echo "$output"
    [[ "$output" == *UNMEASURED-not-zero* ]]
    run "$FW" bvp estimate-cost "$(_id 2)" --dry-run --json
    echo "$output"
    [ "$status" -eq 0 ]
    [[ "$output" != *UNMEASURED-not-zero* ]]
    [[ "$output" == *2-write-set-paths* ]]
    run "$FW" bvp estimate-cost "$(_id 3)" --dry-run --json
    echo "$output"
    [[ "$output" != *UNMEASURED-not-zero* ]]
    [[ "$output" == *empty-write-set-DECLARED* ]]
}
