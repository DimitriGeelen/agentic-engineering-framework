# learnings-data

> Persistent store of all project learnings. Read by web UI and audit. Written by add-learning command.

**Type:** data | **Subsystem:** learnings-pipeline | **Location:** `.context/project/learnings.yaml`

**Tags:** `learning`, `memory`, `project-memory`, `yaml`

## What It Does

Project Learnings - Knowledge gained during development
Added via: fw context add-learning "description" --task T-XXX

## Used By (15)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [consolidate](/docs/generated/agents-context-consolidate) | called_by | Memory consolidation engine for the Agentic Engineering Framework. |
| [memory-recall](/docs/generated/agents-context-lib-memory-recall) | called_by | Memory recall — query project knowledge for relevant prior learnings, patterns, and decisions. |
| [generate_article](/docs/generated/agents-docgen-generate_article) | called_by | Python implementation for AI-assisted subsystem article generation from fabric cards |
| [generate_component](/docs/generated/agents-docgen-generate_component) | called_by | Python implementation for component reference documentation generation from fabric cards |
| [test_api_context_capture](/docs/generated/tests-playwright-test_api_context_capture) | called_by | Playwright tests for context capture API endpoints (T-1030). |
| [learnings-route](/docs/generated/learnings-route) | read_by | Serve the /learnings page showing all project learnings, patterns, and practices. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [add-learning](/docs/generated/add-learning) | written_by | Add a learning entry to project memory (learnings.yaml). Assigns next L-XXX ID, formats YAML, inserts before candidates section. |
| [add-learning](/docs/generated/add-learning) | read_by | Add a learning entry to project memory (learnings.yaml). Assigns next L-XXX ID, formats YAML, inserts before candidates section. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [learning](/docs/generated/agents-context-lib-learning) | read_by | Context Agent - add-learning command Add a learning to project memory |
| [resolve](/docs/generated/agents-healing-lib-resolve) | read_by | Healing Agent - resolve command |
| [update-task](/docs/generated/agents-task-create-update-task) | read_by | Task Update Agent - Status transitions with auto-triggers |
| [fw](/docs/generated/bin-fw) | read_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [init](/docs/generated/lib-init) | read_by | fw init - Bootstrap a new project with the Agentic Engineering Framework |

## Related

### Tasks
- T-937: Commit pending handover checkpoints

---
*Auto-generated from Component Fabric. Card: `learnings-data.yaml`*
*Last verified: 2026-02-20*
