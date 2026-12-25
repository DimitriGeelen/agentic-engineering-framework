# practices

> Graduated practices promoted from learnings. Codified ways of working that have proven effective across multiple tasks.

**Type:** data | **Subsystem:** context-fabric | **Location:** `.context/project/practices.yaml`

**Tags:** `context`, `project-memory`

## What It Does

## Used By (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [fw](/docs/generated/bin-fw) | read_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [init](/docs/generated/lib-init) | read_by | fw init - Bootstrap a new project with the Agentic Engineering Framework |
| [promote](/docs/generated/lib-promote) | read_by | Graduation Pipeline — fw promote |

---
*Auto-generated from Component Fabric. Card: `context-project-practices.yaml`*
*Last verified: 2026-03-04*
