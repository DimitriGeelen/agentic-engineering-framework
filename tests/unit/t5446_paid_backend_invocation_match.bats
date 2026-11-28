#!/usr/bin/env bats
# T-5446 — check-paid-backend's DEFAULT match (no `match:` in the registry) fires on an
# INVOCATION of the backend, not on any mention of its id. Origin: 150-skills-manager msg
# e09212dd — an approval-required backend's id in an `ls` path or a sidecar message body
# blocked the command. Both directions are pinned: mentions pass, invocations still block.
#
# The sandbox gets its own copy of policy/review-backends.yaml; the live one is untouched.

load ../test_helper

HOOK="$FRAMEWORK_ROOT/agents/context/check-paid-backend.sh"

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export TEST_TEMP_DIR
    export PROJECT_ROOT="$TEST_TEMP_DIR"
    guard_project_root
    unset CLAUDECODE FW_SESSION_SCOPED_FOCUS
    mkdir -p "$PROJECT_ROOT/policy" "$PROJECT_ROOT/.context/working" "$PROJECT_ROOT/.tasks/active"
    cp "$FRAMEWORK_ROOT/policy/review-backends.yaml" "$PROJECT_ROOT/policy/"
    echo "framework_root: $FRAMEWORK_ROOT" > "$PROJECT_ROOT/.framework.yaml"
    POLICY="$PROJECT_ROOT/policy/review-backends.yaml"
    # An approval-required backend with a binary and NO match: block — the default applies.
    {
        printf '\n  - id: gatedseat\n    name: "Fake gated seat"\n    harness_class: subscription\n'
        printf '    cost_class: internal\n    approval_required: true\n'
        printf '    cost_estimate_method: unmetered\n    description: "fixture"\n'
        printf '    worker_kind: gatedseat\n    vendor: fakevendor\n    binary: /home/u/.local/bin/gsbin\n'
    } >> "$POLICY"
    printf 'current_task: T-100\n' > "$PROJECT_ROOT/.context/working/focus.yaml"
    cd "$PROJECT_ROOT"
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

hook_json() { python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$1"; }
hook() { run bash -c "$(printf '%q' "$HOOK") <<< $(printf '%q' "$(hook_json "$1")")"; }

@test "mentions of an approval-required backend's id pass" {
    for c in \
        "ls /tmp/tl-dispatch/judge-T-1-gatedseat-abc123/" \
        "grep gatedseat .context/costs/reviews.jsonl" \
        "grep -rn gsbin lib/" \
        "fw sidecar send --to peer --body 'gatedseat refused; gsbin -p was not run'" \
        "cat /tmp/x | grep \"gatedseat\"" \
        "git log --oneline -- policy/gatedseat.md"; do
        hook "$c"
        [ "$status" -eq 0 ] || { echo "blocked a mention: $c -> $output"; false; }
    done
}

@test "invocations of an approval-required backend block without a proposal" {
    for c in \
        "/home/u/.local/bin/gsbin -p x" \
        "sudo -n -u u -H gsbin -p x" \
        "sudo -nu u /home/u/.local/bin/gsbin -p x" \
        "cd /tmp && gsbin -p x" \
        "FOO=1 env -i HOME=/x gsbin -p x" \
        "timeout 60 gsbin -p x" \
        "bash -c 'gsbin -p x'" \
        "echo \$(gsbin -p x)" \
        "gatedseat --prompt x" \
        "fw termlink dispatch --worker-kind gatedseat --prompt x" \
        "fw termlink dispatch --worker-kind=gatedseat --prompt x"; do
        hook "$c"
        [ "$status" -eq 2 ] || { echo "let through: $c -> $output"; false; }
        [[ "$output" == *"gatedseat"* ]]
    done
}

@test "unparseable text falls back to the whole-word match (fail closed)" {
    hook "echo 'unbalanced gatedseat"
    [ "$status" -eq 2 ]
}

@test "openrouter (pinned paid, explicit match:) still blocks without a proposal" {
    hook "curl -s https://""openrouter.ai/api/v1/chat/completions -d x"
    [ "$status" -eq 2 ]
    [[ "$output" == *"openrouter"* ]]
}

@test "an explicit match: pattern keeps working as written" {
    sed -i 's|^    binary: /home/u/.local/bin/gsbin$|    binary: /home/u/.local/bin/gsbin\n    match:\n      - "gatedseat-notes"|' "$POLICY"
    hook "cat gatedseat-notes.md"       # explicit pattern: a mention it names blocks
    [ "$status" -eq 2 ]
    hook "gsbin -p x"                   # the default no longer applies once match: is set
    [ "$status" -eq 0 ]
}
