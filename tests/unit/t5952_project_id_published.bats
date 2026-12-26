#!/usr/bin/env bats
# T-5952 — the immutable project id is readable (`fw project id --json`) and is published as
# `pid=<id>` on every TermLink registration path. Sandbox only: termlink is a stub that logs
# its argv; no live session or hub is touched.

export CLAUDE_FW_NO_SIDECAR=1

PID_A="pid-0123456789abcdef"

setup() {
    ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    T="$(cd "$BATS_TEST_TMPDIR" && pwd -P)"
    P="$T/proj"; STUB="$T/stub"
    mkdir -p "$P/.context/working" "$STUB"
    printf 'project_name: demo\nproject_id: %s\n' "$PID_A" > "$P/.framework.yaml"
    cat > "$STUB/termlink" <<STUBEOF
#!/bin/bash
printf '%s\n' "\$*" >> "$T/calls"
case "\$1" in
    pty)
        [ "\$2" = "inject" ] && printf '%s\\n' "\$4" > "$T/inject.last"
        if [ "\$2" = "output" ]; then
            tok=\$(sed -E 's/.*__CLAUDE_FW_EXIT_([A-Za-z0-9]+)_%s__.*/\\1/' "$T/inject.last" 2>/dev/null)
            printf '__CLAUDE_FW_EXIT_%s_0__\n' "\$tok"
        fi ;;
    --version) echo "termlink stub" ;;
    agent) echo '{"fingerprint":"00ff"}' ;;
esac
exit 0
STUBEOF
    chmod +x "$STUB/termlink"
}

load_helpers() {
    eval "$(sed -n '/^_fw_project_tag() {/,/^}/p;/^_fw_project_name_tag() {/,/^}/p;/^_fw_project_pid_tag() {/,/^}/p;/^_cfw_project_tags() {/,/^}/p' "$ROOT/bin/claude-fw")"
}

# The smallest vendored consumer: .agentic-framework/ holding bin, lib and agents.
vendor_into() {
    mkdir -p "$1/.agentic-framework"
    cp -r "$ROOT/bin" "$ROOT/lib" "$ROOT/agents" "$ROOT/FRAMEWORK.md" "$ROOT/VERSION" "$1/.agentic-framework/"
}

field() { python3 -c 'import json,sys; print(json.load(sys.stdin)[sys.argv[1]])' "$1"; }

@test "vendored consumer: fw project id --json prints id and root, and writes nothing" {
    vendor_into "$P"
    before=$(sha256sum "$P/.framework.yaml")
    cd "$P"
    env -u PROJECT_ROOT -u FRAMEWORK_ROOT "$P/.agentic-framework/bin/fw" project id --json > "$T/out"
    [ "$(field project_id < "$T/out")" = "$PID_A" ]
    [ "$(field root < "$T/out")" = "$P" ]
    [ "$(sha256sum "$P/.framework.yaml")" = "$before" ]
    run env -u PROJECT_ROOT -u FRAMEWORK_ROOT "$P/.agentic-framework/bin/fw" project id
    [ "$status" -eq 0 ]
    [ "$output" = "$PID_A" ]
}

@test "vendored consumer without an id: exit 1, typed error, and no id is minted" {
    vendor_into "$P"
    echo "project_name: demo" > "$P/.framework.yaml"
    cd "$P"
    rc=0
    env -u PROJECT_ROOT -u FRAMEWORK_ROOT "$P/.agentic-framework/bin/fw" project id --json > "$T/out" 2> "$T/err" || rc=$?
    [ "$rc" -eq 1 ]
    [ "$(field project_id < "$T/out")" = "None" ]
    [ "$(field error < "$T/out")" = "no_project_id" ]
    grep -q "no_project_id" "$T/err"
    grep -q "whoami --register" "$T/err"
    [ "$(cat "$P/.framework.yaml")" = "project_name: demo" ]
}

@test "a malformed id is an error, never printed as an id nor published" {
    load_helpers
    echo "project_id: pid-XYZ" > "$P/.framework.yaml"
    run env PROJECT_ROOT="$P" python3 "$ROOT/lib/run_module.py" lib.aef_project_root id --json
    [ "$status" -eq 1 ]
    [[ "$output" == *'"error": "malformed_project_id"'* ]]
    [ -z "$(PROJECT_ROOT="$P" _fw_project_pid_tag)" ]
    source "$ROOT/lib/project_identity.sh"
    [ -z "$(fw_project_pid_tag "$P")" ]
}

@test "claude-fw, project_identity.sh and read_project_id agree on every spelling" {
    load_helpers
    source "$ROOT/lib/project_identity.sh"
    local line want py
    while IFS= read -r line; do
        printf '%s\n' "$line" > "$P/.framework.yaml"
        py=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from lib.aef_project_root import read_project_id as r; print(r(sys.argv[2]) or "")' "$ROOT" "$P")
        want="${py:+pid=$py}"
        echo "line=[$line] want=[$want]"
        [ "$(PROJECT_ROOT="$P" _fw_project_pid_tag)" = "$want" ]
        [ "$(fw_project_pid_tag "$P")" = "$want" ]
    done <<LINES
project_id: $PID_A
project_id: "$PID_A"
project_id: '$PID_A'
project_id: $PID_A   # minted once
project_id: pid-0123456789ABCDEF
project_id: pid-0123
project_name: demo
LINES
}

@test "claude-fw tag list keeps fw-project= and project=, and adds pid=" {
    load_helpers
    hash=$(printf '%s' "$P" | sha256sum | cut -c1-16)
    PROJECT_ROOT="$P" run _cfw_project_tags
    [ "$output" = "fw-project=$hash,project=proj,pid=$PID_A" ]
}

@test "real wrapper: the main session's spawn carries pid=" {
    cd "$P"
    run timeout 90 env PATH="$STUB:$PATH" FW_NO_STARTUP_BANNER=1 PROJECT_ROOT="$P" \
        bash "$ROOT/bin/claude-fw" --termlink --no-restart -p "hello"
    grep '^spawn ' "$T/calls" | grep -qE -- "--tags master,claude,framework,fw-project=[0-9a-f]{16},project=proj,pid=$PID_A "
}

@test "dispatch: the worker session carries the pid of the project it works in, not fw-project=" {
    other="$T/other"; mkdir -p "$other/.context"
    echo "project_id: pid-ffffffffffffffff" > "$other/.framework.yaml"
    run env -u TERMLINK_BIN PATH="$STUB:$PATH" FW_DISPATCH_DIR="$T/dispatch" FW_AGENT_SCOPE=0 PROJECT_ROOT="$P" \
        timeout 120 bash "$ROOT/agents/termlink/termlink.sh" dispatch --task T-5952 --name w1 --project "$other" --prompt noop
    echo "$output"; [ "$status" -eq 0 ]
    spawn=$(grep '^spawn ' "$T/calls")
    [[ "$spawn" == *"task:T-5952"*",pid=pid-ffffffffffffffff "* ]]
    [[ "$spawn" != *"fw-project="* ]]
    [[ "$spawn" == *"TERMLINK_IDENTITY_FILE=$T/dispatch/w1/w1.worker-identity.key"* ]]
}

@test "fw termlink spawn publishes this project's pid; a project without one spawns untagged" {
    run env -u TERMLINK_BIN PATH="$STUB:$PATH" FW_AGENT_SCOPE=0 FW_DISPATCH_DIR="$T/dispatch" PROJECT_ROOT="$P" \
        bash "$ROOT/agents/termlink/termlink.sh" spawn --name s1
    echo "$output"; [ "$status" -eq 0 ]
    grep '^spawn ' "$T/calls" | grep -q -- "pid=$PID_A "
    : > "$T/calls"; echo "project_name: demo" > "$P/.framework.yaml"
    run env -u TERMLINK_BIN PATH="$STUB:$PATH" FW_AGENT_SCOPE=0 FW_DISPATCH_DIR="$T/dispatch" PROJECT_ROOT="$P" \
        bash "$ROOT/agents/termlink/termlink.sh" spawn --name s2
    echo "$output"; [ "$status" -eq 0 ]
    run grep -c 'pid=' "$T/calls"
    [ "$output" = 0 ]
}
