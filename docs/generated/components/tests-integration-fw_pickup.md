# fw_pickup

> Integration tests for fw pickup subcommand

**Type:** script | **Subsystem:** tests | **Location:** `tests/integration/fw_pickup.bats`

## What It Does

Integration tests for fw pickup subcommand
Tests the full pickup pipeline through the fw CLI entry point.
Unit tests in tests/unit/lib_pickup.bats cover internal functions.

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [pickup](/docs/generated/lib-pickup) | tests | Cross-project pickup pipeline that validates, deduplicates, and processes incoming YAML envelopes into inception tasks |
| [fw](/docs/generated/bin-fw) | tests | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |

## Related

### Tasks
- T-793: Integration tests for fw upstream, fw build, and fw ask subcommands

---
*Auto-generated from Component Fabric. Card: `tests-integration-fw_pickup.yaml`*
*Last verified: 2026-03-30*
