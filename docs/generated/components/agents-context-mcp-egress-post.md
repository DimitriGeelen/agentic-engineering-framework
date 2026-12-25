# mcp-egress-post

> mcp-egress-post — PostToolUseFailure hook (matcher `mcp__.*`): when an MCP tool refuses a call before doing anything, the operator's approval that call consumed is given back (T-5885).

**Type:** script | **Subsystem:** context-fabric | **Location:** `agents/context/mcp-egress-post.sh`

## What It Does

mcp-egress-post — PostToolUseFailure hook (matcher `mcp__.*`): when an MCP tool refuses a
call before doing anything, the operator's approval that call consumed is given back (T-5885).
Claude Code reports a failed MCP call on PostToolUseFailure, not on PostToolUse; the same
script accepts both events. The verdict lives in lib/mcp_egress.py (`post`). Not wired, or
in any doubt: the approval stays spent, exactly as before this hook existed.
Exit: always 0 (the call is over; there is nothing to block).

---
*Auto-generated from Component Fabric. Card: `agents-context-mcp-egress-post.yaml`*
*Last verified: 2026-12-24*
