# concerns

> Unified concerns register (gaps + risks) tracking spec-reality gaps, identified risks, severity, mitigation plans, and resolution status. Consolidated from gaps.yaml, issues.yaml, and risks.yaml by T-397.

**Type:** data | **Subsystem:** context-fabric | **Location:** `.context/project/concerns.yaml`

**Tags:** `context`, `project-memory`, `governance`

## What It Does

## Used By (8)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [t3257-build-order-gate](/docs/generated/tools-t3257-build-order-gate) | called_by | T-3257 build-order gate: may real live-fire work proceed? |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [handover](/docs/generated/agents-handover-handover) | read_by | Handover Agent - Mechanical Operations |
| [risks](/docs/generated/web-blueprints-risks) | read_by | Flask blueprint 'risks' serving routes: /risks |
| [init](/docs/generated/agents-context-lib-init) | read_by | Context Agent - init command |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [fw](/docs/generated/bin-fw) | read_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [init](/docs/generated/lib-init) | read_by | fw init - Bootstrap a new project with the Agentic Engineering Framework |

---
*Auto-generated from Component Fabric. Card: `context-project-concerns.yaml`*
*Last verified: 2026-03-10*
