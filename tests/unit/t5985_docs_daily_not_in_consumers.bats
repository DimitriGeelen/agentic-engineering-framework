#!/usr/bin/env bats
# T-5985: `fw docs --all` in a consumer regenerates the framework's own component docs
# into the tracked, vendored .agentic-framework/. No default or template may schedule it
# there, the generator refuses to write there, and doctor names a job left over.
# Temp dirs only; FW_CRON_INSTALL_DIR keeps the host's cron.d out of it.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"; export TEST_TEMP_DIR
    export CONSUMER="$TEST_TEMP_DIR/proj5985"
    export FW_CRON_INSTALL_DIR="$TEST_TEMP_DIR/cron.d"
    export FW_DOCTOR_SMOKE=0
    unset DOCGEN_OUTPUT_DIR
    VENDORED="$CONSUMER/.agentic-framework"
    REG="$CONSUMER/.context/cron-registry.yaml"
    mkdir -p "$CONSUMER/.context/cron" "$CONSUMER/.context/working" "$CONSUMER/.tasks/active" \
        "$CONSUMER/.tasks/completed" "$FW_CRON_INSTALL_DIR" "$VENDORED/bin"
    git -C "$CONSUMER" init -q
    printf 'framework_root: %s\n' "$FRAMEWORK_ROOT" > "$CONSUMER/.framework.yaml"
    # what cron_fw_path takes for the consumer's own fw
    printf '#!/bin/sh\nexit 0\n' > "$VENDORED/bin/fw"
    chmod +x "$VENDORED/bin/fw"
    source "$FRAMEWORK_ROOT/lib/cron-seed.sh"
}

teardown() { rm -rf "$TEST_TEMP_DIR"; }

MSG="writes the framework's own docs into the vendored"

# the generator, its library and one card, laid out as in <root>
make_docgen() {
    local root="$1"
    mkdir -p "$root/agents" "$root/.fabric/components"
    cp -r "$FRAMEWORK_ROOT/agents/docgen" "$root/agents/"
    cp -r "$FRAMEWORK_ROOT/lib" "$root/"
    printf 'id: a\nname: a\ntype: script\nsubsystem: x\nlocation: a.sh\npurpose: test\n' \
        > "$root/.fabric/components/a.yaml"
}

registry() {   # <command> [status]
    printf 'jobs:\n- id: docs-daily\n  name: docs\n  schedule: 15 8 * * *\n  command: %s\n  status: %s\n' \
        "$1" "${2:-active}" > "$REG"
}

doctor() { PROJECT_ROOT="$CONSUMER" run "$FRAMEWORK_ROOT/bin/fw" doctor; }

@test "fw init seeds no docs-daily" {
    mkdir -p "$TEST_TEMP_DIR/fresh"
    HOME="$TEST_TEMP_DIR/home" run "$FRAMEWORK_ROOT/bin/fw" init "$TEST_TEMP_DIR/fresh"
    [ "$status" -eq 0 ]
    grep -q 'id: full-daily' "$TEST_TEMP_DIR/fresh/.context/cron-registry.yaml"
    ! grep -qE 'id: docs-daily|docs --all' "$TEST_TEMP_DIR/fresh/.context/cron-registry.yaml"
}

@test "restore-defaults neither lists nor adds docs-daily" {
    printf 'jobs: []\n' > "$REG"
    PROJECT_ROOT="$CONSUMER" run "$FRAMEWORK_ROOT/bin/fw" cron restore-defaults
    [ "$status" -eq 0 ]
    [[ "$output" == *"MISSING full-daily"* ]]
    [[ "$output" != *docs-daily* ]]
    PROJECT_ROOT="$CONSUMER" run "$FRAMEWORK_ROOT/bin/fw" cron restore-defaults --apply
    [ "$status" -eq 0 ]
    grep -q 'id: full-daily' "$REG"
    run ! grep -qE 'docs-daily|docs --all' "$REG"
}

@test "audit.sh's schedule template has no docs job" {
    run bash "$FRAMEWORK_ROOT/tests/fixtures/t5962-old-crontab.sh" "$CONSUMER" current
    [ "$status" -eq 0 ]
    [[ "$output" == *"audit --cron"* ]]
    [[ "$output" != *"docs --all"* ]]
}

@test "upgrade's import keeps a consumer's old docs job, paused, and says why" {
    bash "$FRAMEWORK_ROOT/tests/fixtures/t5962-old-crontab.sh" "$CONSUMER" \
        > "$CONSUMER/.context/cron/agentic-audit.crontab"
    printf 'jobs: []\n' > "$REG"
    run cron_import_crontab "$REG" "$CONSUMER"
    [ "$status" -eq 0 ]
    [[ "$output" == *"IMPORTED docs-daily"* ]]
    [[ "$output" == *"imported PAUSED"*"$MSG"* ]]
    run python3 -c "import sys,yaml; print([j['id'] for j in yaml.safe_load(open(sys.argv[1]))['jobs'] if j['status']=='paused'])" "$REG"
    [ "$output" = "['docs-daily']" ]
}

@test "generator refuses to write under a vendored .agentic-framework/, --all and one card" {
    make_docgen "$VENDORED"
    for arg in --all a; do
        run "$VENDORED/agents/docgen/generate-component.sh" "$arg"
        [ "$status" -ne 0 ]
        [[ "$output" == *"DOCGEN_OUTPUT_DIR"* ]]
        [ ! -e "$VENDORED/docs" ]
    done
}

@test "generator: DOCGEN_OUTPUT_DIR elsewhere works, pointing back inside does not" {
    make_docgen "$VENDORED"
    DOCGEN_OUTPUT_DIR="$TEST_TEMP_DIR/out" run "$VENDORED/agents/docgen/generate-component.sh" --all
    [ "$status" -eq 0 ] || { echo "$output"; false; }
    [ -f "$TEST_TEMP_DIR/out/a.md" ]
    ln -s "$VENDORED" "$TEST_TEMP_DIR/link"
    for dir in "$VENDORED/other" "$TEST_TEMP_DIR/link/other"; do
        DOCGEN_OUTPUT_DIR="$dir" run "$VENDORED/agents/docgen/generate-component.sh" --all
        [ "$status" -ne 0 ]
        [ ! -e "$VENDORED/other" ]
    done
}

@test "control: in a framework repo the generator writes docs/generated as before" {
    make_docgen "$TEST_TEMP_DIR/fwrepo"
    run "$TEST_TEMP_DIR/fwrepo/agents/docgen/generate-component.sh" --all
    [ "$status" -eq 0 ] || { echo "$output"; false; }
    [ -f "$TEST_TEMP_DIR/fwrepo/docs/generated/components/a.md" ]
}

@test "doctor WARNs on a consumer's active docs job and names the pause command" {
    registry "flock -n /tmp/x.lock -c 'fw docs --all'"
    doctor
    [[ "$output" == *"docs-daily $MSG"* ]] || { echo "$output"; false; }
    [[ "$output" == *"cron pause docs-daily"* ]]
}

@test "doctor is silent when the job is paused or writes somewhere else" {
    registry "fw docs --all" paused
    doctor
    [[ "$output" == *"Cron registry"* ]]
    [[ "$output" != *"$MSG"* ]]
    registry "DOCGEN_OUTPUT_DIR=/tmp/docs fw docs --all"
    doctor
    [[ "$output" == *"Cron registry"* ]]
    [[ "$output" != *"$MSG"* ]]
}

@test "control: the framework repo keeps its docs-daily and is not warned about" {
    run python3 -c "import sys,yaml; print([j['status'] for j in yaml.safe_load(open(sys.argv[1]))['jobs'] if j['id']=='docs-daily'])" \
        "$FRAMEWORK_ROOT/.context/cron-registry.yaml"
    [ "$output" = "['active']" ]
    # it carries a vendored self-copy too, so the directory alone must not trigger
    [ -d "$FRAMEWORK_ROOT/.agentic-framework" ]
    run cron_docs_into_vendored "$FRAMEWORK_ROOT/.context/cron-registry.yaml" "$FRAMEWORK_ROOT"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}
