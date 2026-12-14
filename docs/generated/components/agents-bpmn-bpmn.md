# bpmn

> fw bpmn agent: BPMN process diagram to AEF task compiler (Child-2 forward bridge); thin wrapper routing compile/promote to tools/bpmn_to_tasks.py and tools/bpmn_promote.py.

**Type:** script | **Subsystem:** governance | **Location:** `agents/bpmn/bpmn.sh`

## What It Does

fw bpmn — BPMN process diagram → AEF task compiler (Child-2 forward bridge).
Thin wrapper: routes `compile` to tools/bpmn_to_tasks.py. See agents/bpmn/AGENT.md.

## Used By (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | dispatched_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |

---
*Auto-generated from Component Fabric. Card: `agents-bpmn-bpmn.yaml`*
*Last verified: 2026-07-12*
