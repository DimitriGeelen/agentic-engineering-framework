#!/usr/bin/env bats
# T-5102: mail_hub in .framework.yaml (TermLink format V-7, reader P-11).
# fw doctor WARNs and fw audit --section structure FAILs on a malformed value,
# naming the field; both are silent when it is absent or well-formed.
# fw config set-mail-hub / get mail_hub write and read it.

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"

setup() {
    TEST_DIR="$(mktemp -d "${BATS_TMPDIR:-/tmp}/t5102.XXXXXX")"
    mkdir -p "$TEST_DIR/.tasks/active" "$TEST_DIR/.tasks/completed" "$TEST_DIR/.tasks/templates"
    git -C "$TEST_DIR" init -q
    printf 'project_name: t5102\nversion: 1.0.0\n' > "$TEST_DIR/.framework.yaml"
    export PROJECT_ROOT="$TEST_DIR" FRAMEWORK_ROOT
}

teardown() { rm -rf "$TEST_DIR"; }

_cfg() {
    bash -c 'source "$FRAMEWORK_ROOT/lib/config.sh"; source "$FRAMEWORK_ROOT/lib/config-file.sh"; do_config "$@"' _ "$@"
}

_bad() { printf 'mail_hub:\n  id: ABC\n  address: hub\n' >> "$TEST_DIR/.framework.yaml"; }
_good() { printf 'mail_hub:\n  id: "0123456789abcdef"\n  address: hub.local:4001\n' >> "$TEST_DIR/.framework.yaml"; }

_audit() { timeout 300 "$FRAMEWORK_ROOT/agents/audit/audit.sh" --section structure 2>&1 || true; }

@test "audit structure FAILs on a malformed mail_hub, naming each field" {
    _bad
    out="$(_audit)"
    echo "$out" | grep -q '^\[FAIL\] .framework.yaml mail_hub.id:'
    echo "$out" | grep -q '^\[FAIL\] .framework.yaml mail_hub.address:'
}

@test "audit structure is silent on an absent or well-formed mail_hub" {
    out="$(_audit)"
    ! echo "$out" | grep -q 'mail_hub' || false
    _good
    out="$(_audit)"
    ! echo "$out" | grep -q 'mail_hub' || false
}

@test "fw doctor WARNs on a malformed mail_hub and is silent when well-formed" {
    _bad
    out="$(cd "$TEST_DIR" && timeout 300 "$FRAMEWORK_ROOT/bin/fw" doctor 2>&1 || true)"
    echo "$out" | grep -q 'WARN.*\.framework\.yaml mail_hub\.id:'
    echo "$out" | grep -q 'WARN.*\.framework\.yaml mail_hub\.address:'
    printf 'project_name: t5102\nversion: 1.0.0\n' > "$TEST_DIR/.framework.yaml"
    _good
    out="$(cd "$TEST_DIR" && timeout 300 "$FRAMEWORK_ROOT/bin/fw" doctor 2>&1 || true)"
    ! echo "$out" | grep -q 'mail_hub' || false
}

@test "fw config set-mail-hub writes it, get mail_hub reads it as JSON, rest of file unchanged" {
    before="$(cat "$TEST_DIR/.framework.yaml")"
    run _cfg set-mail-hub --id 0123456789abcdef --address hub.local:4001
    [ "$status" -eq 0 ]
    [[ "$(cat "$TEST_DIR/.framework.yaml")" == "$before"* ]]
    run _cfg get mail_hub
    [ "$status" -eq 0 ]
    [ "$output" = '{"address": "hub.local:4001", "id": "0123456789abcdef"}' ]
    run _cfg get mail_hub.id
    [ "$output" = "0123456789abcdef" ]
}

@test "fw config set-mail-hub refuses a malformed value with the check's message" {
    before="$(cat "$TEST_DIR/.framework.yaml")"
    run _cfg set-mail-hub --id ABC --address hub
    [ "$status" -ne 0 ]
    [[ "$output" == *"mail_hub.id:"* ]]
    [[ "$output" == *"mail_hub.address:"* ]]
    [ "$(cat "$TEST_DIR/.framework.yaml")" = "$before" ]
}

@test "fw config set mail_hub / mail_hub.id is refused and points at set-mail-hub" {
    run _cfg set mail_hub.id 0123456789abcdef
    [ "$status" -eq 1 ]
    [[ "$output" == *"set-mail-hub"* ]]
    run _cfg set mail_hub x --force
    [ "$status" -eq 1 ]
    ! grep -q mail_hub "$TEST_DIR/.framework.yaml" || false
}

@test "get mail_hub exits 1 when it is not set" {
    run _cfg get mail_hub
    [ "$status" -eq 1 ]
}
