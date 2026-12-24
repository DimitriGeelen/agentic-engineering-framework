#!/usr/bin/env bats
# T-5891 — the MCP egress uses ledger (mcp-egress-uses.jsonl) is an operator record like the
# approvals ledger: an agent's Write/Edit and Bash writes to it are refused, so a spent egress
# approval cannot be reopened by editing the ledger. The egress hook writes it from Python,
# which these text guards do not see. Hermetic: synthetic payloads against a temp project.

load ../test_helper

GUARD="$FRAMEWORK_ROOT/agents/context/check-human-ac-tick.py"

setup() {
    TEST_TEMP_DIR="$(mktemp -d -t fw-t5891-XXXXXX)"
    PROJ="$TEST_TEMP_DIR/proj"
    mkdir -p "$PROJ/.context/working"
    export TEST_TEMP_DIR FRAMEWORK_ROOT PROJ
}

teardown() {
    rm -rf "$TEST_TEMP_DIR"
}

_bash_payload() {
    python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$1"
}

@test "T-5891: Write and Edit to the uses ledger are refused" {
    run bash -c "printf '%s' '{\"tool_name\":\"Write\",\"tool_input\":{\"file_path\":\"$PROJ/.context/working/mcp-egress-uses.jsonl\",\"content\":\"{}\"}}' | CLAUDECODE=1 python3 '$GUARD'"
    [ "$status" -eq 2 ]
    [[ "$output" == *"operator-only record"* ]]
    run bash -c "printf '%s' '{\"tool_name\":\"Edit\",\"tool_input\":{\"file_path\":\"$PROJ/.context/working/mcp-egress-uses.jsonl\",\"old_string\":\"a\",\"new_string\":\"b\"}}' | CLAUDECODE=1 python3 '$GUARD'"
    [ "$status" -eq 2 ]
}

@test "T-5891: Bash writes to the uses ledger are refused (redirect, sed -i, python -c)" {
    for cmd in \
        "echo x >> .context/working/mcp-egress-uses.jsonl" \
        "sed -i '1d' .context/working/mcp-egress-uses.jsonl" \
        "python3 -c \"open('.context/working/mcp-egress-uses.jsonl','w').write('')\""; do
        run bash -c "_p=\$(python3 -c 'import json,sys; print(json.dumps({\"tool_name\":\"Bash\",\"tool_input\":{\"command\":sys.argv[1]}}))' \"\$1\"); printf '%s' \"\$_p\" | CLAUDECODE=1 python3 '$GUARD'" _ "$cmd"
        [ "$status" -eq 2 ] || { echo "not refused: $cmd ($output)"; return 1; }
    done
}

@test "T-5891: reading the uses ledger is allowed" {
    run bash -c "printf '%s' '{\"tool_name\":\"Bash\",\"tool_input\":{\"command\":\"cat .context/working/mcp-egress-uses.jsonl\"}}' | CLAUDECODE=1 python3 '$GUARD'"
    [ "$status" -eq 0 ]
}

@test "T-5891: the shell write scanner lists the uses ledger as an operator record" {
    run python3 -c "import sys; sys.path.insert(0, '$FRAMEWORK_ROOT/lib'); import shell_write_scan as s; assert 'mcp-egress-uses.jsonl' in s.LEDGER_NAMES, s.LEDGER_NAMES"
    [ "$status" -eq 0 ]
}
