# assumption

> fw assumption - Assumption tracking

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/assumption.sh`

## What It Does

fw assumption - Assumption tracking
Manages project assumptions: register, validate, invalidate, list

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [assumptions](/docs/generated/context-project-assumptions) | reads | Project assumption register. Tracks assumptions made during inception and build tasks, with validation status and evidence. |

## Used By (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [lib_assumption](/docs/generated/tests-unit-lib_assumption) | called_by | Unit tests for assumption (11 tests) |
| [fw](/docs/generated/bin-fw) | dispatched_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [lib_assumption](/docs/generated/tests-unit-lib_assumption) | tested_by | Unit tests for assumption (11 tests) |

---
*Auto-generated from Component Fabric. Card: `lib-assumption.yaml`*
*Last verified: 2026-02-20*
