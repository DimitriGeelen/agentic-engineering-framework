# normalize

> fw fabric normalize / vocab-check — bring cards onto the declared vocabulary (T-5608).

**Type:** script | **Subsystem:** component-fabric | **Location:** `agents/fabric/lib/normalize.py`

## What It Does

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [vocabulary](/docs/generated/agents-fabric-lib-vocabulary) | imports | Fabric vocabulary — the one declared list of edge kinds and node types (T-5608). |

## Used By (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [fabric](/docs/generated/agents-fabric-fabric) | called_by | Fabric Agent - Component topology system for codebase self-awareness |
| [test_t5608_fabric_normalize](/docs/generated/tests-unit-test_t5608_fabric_normalize) | tested_by | T-5608 — `fw fabric normalize` and the vocabulary lint (T-5563 GO, slice 2). |

---
*Auto-generated from Component Fabric. Card: `agents-fabric-lib-normalize.yaml`*
*Last verified: 2026-12-07*
