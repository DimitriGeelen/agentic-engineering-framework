#!/bin/bash
# mcp-egress-post — PostToolUseFailure hook (matcher `mcp__.*`): when an MCP tool refuses a
# call before doing anything, the operator's approval that call consumed is given back (T-5885).
#
# Claude Code reports a failed MCP call on PostToolUseFailure, not on PostToolUse; the same
# script accepts both events. The verdict lives in lib/mcp_egress.py (`post`). Not wired, or
# in any doubt: the approval stays spent, exactly as before this hook existed.
#
# Exit: always 0 (the call is over; there is nothing to block).

FRAMEWORK_ROOT="${FRAMEWORK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
PROJECT_ROOT="${PROJECT_ROOT:-${CLAUDE_PROJECT_DIR:-$(pwd)}}"

command -v python3 >/dev/null 2>&1 && [ -f "$FRAMEWORK_ROOT/lib/mcp_egress.py" ] || exit 0

PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
    python3 "$FRAMEWORK_ROOT/lib/mcp_egress.py" post
exit 0
