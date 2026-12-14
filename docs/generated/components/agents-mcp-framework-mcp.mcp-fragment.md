# framework-mcp.mcp-fragment

> .mcp.json fragment registering the framework MCP server for consumer projects (arc-010 Slice 2).

**Type:** config | **Subsystem:** framework-core | **Location:** `agents/mcp/framework-mcp.mcp-fragment.json`

## What It Does

## Used By (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | read_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |

---
*Auto-generated from Component Fabric. Card: `agents-mcp-framework-mcp.mcp-fragment.yaml`*
*Last verified: 2026-06-08*
