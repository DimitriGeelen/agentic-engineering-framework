# patterns-data

> Stores failure, success, and workflow patterns discovered during project work.

**Type:** data | **Subsystem:** learnings-pipeline | **Location:** `.context/project/patterns.yaml`

**Tags:** `patterns`, `data`, `context`, `learnings`

## What It Does

Project Memory - Patterns
Accumulated patterns from working on this project.
Grows over time as we learn from tasks.

## Used By (13)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [learnings-route](/docs/generated/learnings-route) | called_by | Serve the /learnings page showing all project learnings, patterns, and practices. |
| [consolidate](/docs/generated/agents-context-consolidate) | called_by | Memory consolidation engine for the Agentic Engineering Framework. |
| [memory-recall](/docs/generated/agents-context-lib-memory-recall) | called_by | Memory recall — query project knowledge for relevant prior learnings, patterns, and decisions. |
| [resolver](/docs/generated/lib-resolver) | called_by | Resolver — workflow lookup, prompt assembly, variant selection, telemetry. |
| [discovery_blueprint](/docs/generated/web-blueprints-discovery) | called_by | Watchtower discovery page — decisions, learnings, gaps, search, graduation |
| [learnings-route](/docs/generated/learnings-route) | read_by | Serve the /learnings page showing all project learnings, patterns, and practices. |
| `learnings-route` | read_by | Web UI reads patterns for /learnings page |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [pattern](/docs/generated/agents-context-lib-pattern) | read_by | Context Agent - add-pattern command |
| [healing](/docs/generated/agents-healing-healing) | read_by | Healing Agent - Antifragile error recovery and pattern learning |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [fw](/docs/generated/bin-fw) | read_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [init](/docs/generated/lib-init) | read_by | fw init - Bootstrap a new project with the Agentic Engineering Framework |

---
*Auto-generated from Component Fabric. Card: `patterns-data.yaml`*
*Last verified: 2026-02-21*
