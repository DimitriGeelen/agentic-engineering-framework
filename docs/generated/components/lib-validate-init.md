# validate-init

> Post-init validation — reads #@init: tags from init.sh and validates each creation unit exists and is correct. Called automatically at end of fw init and available as fw validate-init.

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/validate-init.sh`

**Tags:** `init`, `validation`, `governance`

## What It Does

fw validate-init — Verify fw init produced correct and complete output
Reads #@init: tags from lib/init.sh and validates each against target directory
Tag format in init.sh:
@init: <type>-<key> <path> [check_args] [?condition]
Human-readable description
Check types: dir, file, yaml, json, exec, hookpaths
Conditions: ?git (requires .git), ?claude,generic (provider match)

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [init](/docs/generated/lib-init) | reads | fw init - Bootstrap a new project with the Agentic Engineering Framework — _Parses #@init: tags to determine what to validate_ |
| [git-identity](/docs/generated/lib-git-identity) | calls | lib/git-identity.sh — one answer to "can this machine commit?" (T-2883) |
| [hook-config](/docs/generated/hook-config) | reads | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |

## Used By (6)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [init](/docs/generated/lib-init) | called_by | fw init - Bootstrap a new project with the Agentic Engineering Framework |
| [lib_validate_init](/docs/generated/tests-unit-lib_validate_init) | called_by | Unit tests for lib/validate-init.sh (7 tests) |
| [fw](/docs/generated/bin-fw) | dispatched_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [git_identity_check](/docs/generated/tests-unit-git_identity_check) | tested_by | T-2883 — "can this machine commit?" must be answered the way git answers it. |
| [lib_validate_init](/docs/generated/tests-unit-lib_validate_init) | tested_by | Unit tests for lib/validate-init.sh (7 tests) |
| [validate_init_hook_path_expansion](/docs/generated/tests-unit-validate_init_hook_path_expansion) | tested_by | T-2724 — lib/validate-init.sh must expand ${CLAUDE_PROJECT_DIR} before testing whether a hook script exists. |

## Related

### Tasks
- T-797: Shellcheck cleanup: audit.sh and remaining framework scripts
- T-848: Sync vendored .agentic-framework/ with all recent fixes

---
*Auto-generated from Component Fabric. Card: `lib-validate-init.yaml`*
*Last verified: 2026-03-08*
