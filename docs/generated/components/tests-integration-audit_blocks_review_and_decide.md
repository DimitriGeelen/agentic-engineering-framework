# audit_blocks_review_and_decide

> Integration tests for the placeholder audit chokepoint (T-1111/T-1113).

**Type:** script | **Subsystem:** tests | **Location:** `tests/integration/audit_blocks_review_and_decide.bats`

## What It Does

Integration tests for the placeholder audit chokepoint (T-1111/T-1113).
Verifies that `fw task review` and `fw inception decide` both refuse
to proceed when a task file contains literal template placeholders.

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [self-audit](/docs/generated/agents-audit-self-audit) | tests | Standalone framework integrity check (Layers 1-4) that does not depend on fw CLI. Verifies foundation files, directory structure, Claude Code hooks, and git hooks. |
| [task-audit](/docs/generated/lib-task-audit) | tests | Scans task files for literal placeholder content that should have been replaced during authoring, blocking review and inception decisions until resolved |
| [fw](/docs/generated/bin-fw) | tests | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |

---
*Auto-generated from Component Fabric. Card: `tests-integration-audit_blocks_review_and_decide.yaml`*
*Last verified: 2026-04-11*
