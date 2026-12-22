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

# T-5797 (step-6 review of PR #118, both seats): nothing failed if the cap itself was
# dropped. The mcp line in a requirements file must equal the server's own
# MCP_REQUIREMENT, and that requirement must exclude mcp 2.x.
_cap_holds() {   # _cap_holds <requirements file>: exit 0 when the cap is in place
    python3 - "$SERVER_PY" "$1" <<'PY'
import ast, re, sys
tree = ast.parse(open(sys.argv[1]).read())
req = next(n.value.value for n in ast.walk(tree)
           if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "MCP_REQUIREMENT" for t in n.targets))
lines = [l.split("#", 1)[0].strip() for l in open(sys.argv[2]) if re.match(r"\s*mcp\b", l)]
ok = len(lines) == 1 and lines[0].replace(" ", "") == req.replace(" ", "") and re.search(r",<\s*2(\b|\.0\b)", req)
print(f"requirements: {lines}  server MCP_REQUIREMENT: {req!r}")
sys.exit(0 if ok else 1)
PY
}

@test "T-5797: web/requirements.txt declares exactly the server's MCP_REQUIREMENT, which excludes mcp 2.x" {
    run _cap_holds "$REPO_ROOT/web/requirements.txt"
    [ "$status" -eq 0 ]
}

@test "T-5797 control: an uncapped mcp>=1.0 requirements file fails the cap check" {
    sed 's/^mcp>=1\.0,<2/mcp>=1.0/' "$REPO_ROOT/web/requirements.txt" > "$STUB/requirements.txt"
    grep -q '^mcp>=1.0 ' "$STUB/requirements.txt"
    run _cap_holds "$STUB/requirements.txt"
    [ "$status" -ne 0 ]
}
