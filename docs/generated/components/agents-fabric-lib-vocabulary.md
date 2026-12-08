# vocabulary

> Fabric vocabulary — the one declared list of edge kinds and node types (T-5608).

**Type:** script | **Subsystem:** component-fabric | **Location:** `agents/fabric/lib/vocabulary.py`

## What It Does

The 13 forward edge kinds, each with its generated inverse name.

## Used By (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [enrich](/docs/generated/agents-fabric-lib-enrich) | imported_by | Fabric enrichment engine — auto-detect dependency edges from source analysis. |
| [normalize](/docs/generated/agents-fabric-lib-normalize) | imported_by | fw fabric normalize / vocab-check — bring cards onto the declared vocabulary (T-5608). |
| [test_t5608_fabric_normalize](/docs/generated/tests-unit-test_t5608_fabric_normalize) | tested_by | T-5608 — `fw fabric normalize` and the vocabulary lint (T-5563 GO, slice 2). |

---
*Auto-generated from Component Fabric. Card: `agents-fabric-lib-vocabulary.yaml`*
*Last verified: 2026-12-07*
