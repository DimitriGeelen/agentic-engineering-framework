# outside_commits

> Outside-commit alarm (T-5049, requirement R-58).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/outside_commits.py`

## What It Does

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| `policy/internal-identities.yaml` | reads | — |
| [commit_records](/docs/generated/lib-commit_records) | calls | lib/commit_records.py — commits read from git so that no content can change the framing (T-5892). |

## Used By (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [fw](/docs/generated/bin-fw) | called_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| `lib/operator_pending.py` | called_by | — |

---
*Auto-generated from Component Fabric. Card: `lib-outside_commits.yaml`*
*Last verified: 2026-11-03*
