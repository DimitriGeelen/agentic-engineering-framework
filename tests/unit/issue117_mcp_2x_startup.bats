#!/usr/bin/env bats
# #117: web/requirements.txt declared `mcp>=1.0` with no upper bound, so a fresh install
# got mcp 2.x. Its low-level Server has no list_tools/call_tool decorators, and the `fw`
# MCP server stopped at startup with an AttributeError traceback. The requirement is now
# capped, and an `mcp` without the 1.x API is named with its version and the range to install.
#
# Stub packages on PYTHONPATH stand in for the real ones, so the tests need no network and
# do not depend on the mcp version installed on this host.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    SERVER_PY="$REPO_ROOT/agents/mcp/framework_mcp_server.py"
    STUB="$(mktemp -d)"
}

teardown() { [ -n "${STUB:-}" ] && rm -rf "$STUB"; return 0; }

# _stub_mcp <version> — an importable `mcp` package carrying that version's metadata.
_stub_mcp() {
    mkdir -p "$STUB/mcp/server" "$STUB/mcp-$1.dist-info"
    printf 'Metadata-Version: 2.1\nName: mcp\nVersion: %s\n' "$1" > "$STUB/mcp-$1.dist-info/METADATA"
    touch "$STUB/mcp/__init__.py" "$STUB/mcp/server/__init__.py"
    echo 'stdio_server = None' > "$STUB/mcp/server/stdio.py"
    echo 'TextContent = Tool = None' > "$STUB/mcp/types.py"
}

_start_server() { run env PYTHONPATH="$STUB" python3 "$SERVER_PY" </dev/null; }

_assert_names_version_and_range() {
    [ "$status" -eq 3 ]
    [[ "$output" == *"'mcp' $1 lacks the API this server uses"* ]]
    [[ "$output" == *"supported: mcp>=1.0,<2"* ]]
    [[ "$output" == *"-m pip install --upgrade 'mcp>=1.0,<2'"* ]]
    [[ "$output" != *"is missing"* ]]
    [[ "$output" != *"Traceback"* ]]
}

@test "#117: mcp 2.x (no list_tools/call_tool on Server) is named, with the supported range" {
    _stub_mcp 2.3.0
    echo 'class Server: pass' > "$STUB/mcp/server/lowlevel.py"
    _start_server
    _assert_names_version_and_range 2.3.0
    [[ "$output" == *"Server has no list_tools, call_tool"* ]]
}

@test "#117: an mcp without mcp.server.lowlevel is reported as installed, not as missing" {
    _stub_mcp 1.0.0
    _start_server
    _assert_names_version_and_range 1.0.0
}
