# preflight

> fw preflight subcommand. Validates system prerequisites (bash version, git version, python3, PyYAML) before framework operations.

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/preflight.sh`

**Tags:** `lib`, `fw-subcommand`, `validation`

## What It Does

fw preflight — Validate OS dependencies before init
Sovereignty principle: detect silently, inform clearly, act only with consent.
Same pattern as Tier 0: detect → inform → ask → execute with approval.
Usage:
fw preflight              # Interactive: check + offer to install
fw preflight --check-only # Non-interactive: check only, exit code 0/1
Exit codes:
0 = all required deps present
1 = required dep(s) missing

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | invoked-by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [git-identity](/docs/generated/lib-git-identity) | calls | lib/git-identity.sh — one answer to "can this machine commit?" (T-2883) |

## Used By (6)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | called_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [init](/docs/generated/lib-init) | called_by | fw init - Bootstrap a new project with the Agentic Engineering Framework |
| [lib_preflight](/docs/generated/tests-unit-lib_preflight) | called-by | Unit tests for preflight (11 tests) |
| [lib_preflight](/docs/generated/tests-unit-lib_preflight) | called_by | Unit tests for preflight (11 tests) |
| [lib_preflight](/docs/generated/tests-unit-lib_preflight) | tests_by | Unit tests for preflight (11 tests) |
| [git_identity_check](/docs/generated/tests-unit-git_identity_check) | tests_by | T-2883 — "can this machine commit?" must be answered the way git answers it. |

---
*Auto-generated from Component Fabric. Card: `lib-preflight.yaml`*
*Last verified: 2026-03-04*
