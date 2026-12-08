# govd_policy

> govd_policy — proxy-policy emit / install / drift (arc-013 / T-2432, design §4c).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/govd_policy.py`

## What It Does

Default deployed location — RO to the agent uid in a real cage (Lock-1 Part 1).
Overridable so the check works in dev / test without a real install.

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [govd_relay](/docs/generated/lib-govd_relay) | calls | govd_relay — the governance mediation relay / proxy brain (arc-013 / T-2431). |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [capability-overlay-tool-set](/docs/generated/policy-capability-overlay-tool-set) | reads | Framework MCP tool catalogue (arc-010): source of truth for the capability overlay from which agents/mcp/manifest.py emits framework-mcp-manifest.json. Content drift vs the emitted manifest is gated by fw doctor and the T-2290 verification rule. |
| [proxy-policy](/docs/generated/policy-proxy-policy) | reads | Sovereign-authored proxy mediation policy (arc-013/T-2431): the relay reads it to allow or deny each tool_use the model emits; invariants are hard denies. RO to the agent uid in a deployed cage (Lock-1 Part 1). |

## Used By (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [enrich](/docs/generated/agents-fabric-lib-enrich) | called_by | Fabric enrichment engine — auto-detect dependency edges from source analysis. |
| [fw](/docs/generated/bin-fw) | called_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [test_govd_policy](/docs/generated/tests-unit-test_govd_policy) | called_by | T-2432 — pin proxy-policy emit/install/drift (arc-013, design §4c). |

---
*Auto-generated from Component Fabric. Card: `lib-govd_policy.yaml`*
*Last verified: 2026-06-18*
