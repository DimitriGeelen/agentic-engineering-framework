# pause

> Thin shim — routes `fw pause` to lib/pause_cli.py. Origin: T-1809 (dispatch-safety slice 5).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/pause.sh`

## What It Does

Thin shim — routes `fw pause` to lib/pause_cli.py.
Origin: T-1809 (dispatch-safety slice 5).

## Used By (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [enrich](/docs/generated/agents-fabric-lib-enrich) | called_by | Fabric enrichment engine — auto-detect dependency edges from source analysis. |
| [fw](/docs/generated/bin-fw) | dispatched_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |

---
*Auto-generated from Component Fabric. Card: `lib-pause.yaml`*
*Last verified: 2026-05-13*
