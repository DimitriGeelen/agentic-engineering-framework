# init

> fw init - Bootstrap a new project with the Agentic Engineering Framework

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/init.sh`

## What It Does

fw init - Bootstrap a new project with the Agentic Engineering Framework
Creates the directory structure, config files, and git hooks needed
for a project to use the framework.

## Dependencies (17)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [git](/docs/generated/agents-git-git) | calls | Git Agent - Structural Enforcement for Git Operations |
| [validate-init](/docs/generated/lib-validate-init) | calls | Post-init validation — reads #@init: tags from init.sh and validates each creation unit exists and is correct. Called automatically at end of fw init and available as fw validate-init. — _Post-init validation at end of fw init_ |
| [preflight](/docs/generated/lib-preflight) | calls | fw preflight subcommand. Validates system prerequisites (bash version, git version, python3, PyYAML) before framework operations. |
| [context-dispatcher](/docs/generated/context-dispatcher) | calls | Central dispatcher for all context agent commands (init, focus, add-learning, add-pattern, add-decision, status, generate-episodic) |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [git-identity](/docs/generated/lib-git-identity) | calls | lib/git-identity.sh — one answer to "can this machine commit?" (T-2883) |
| [first-run](/docs/generated/lib-first-run) | calls | First-run experience walkthrough after fw init. Guides new users through governance cycle: create task, make commit, run audit. Auto-triggered when TTY detected. |
| [directives](/docs/generated/context-project-directives) | reads | Constitutional directives defining framework priorities: antifragility, reliability, usability, portability. |
| [designer-pin](/docs/generated/policy-designer-pin) | writes | Pinned Workflow Designer build record (T-2521): the AEF-832 integration contract naming the vendored release (tag, sha, artifact) of the 832-Workflow-designer single-file build. Bumped via pull-at-tag protocol, never edited in place. |
| [value-drivers](/docs/generated/policy-value-drivers) | writes | BVP value-driver registry (T-1918, arc-006): constitutional directives D1-D4 plus free drivers with weights, rubrics, and retire_when conditions. Drives BVP scoring, ranking, the estimator worker, and the audit retire_when advisory rail. |
| [practices](/docs/generated/context-project-practices) | reads | Graduated practices promoted from learnings. Codified ways of working that have proven effective across multiple tasks. |
| [decisions](/docs/generated/context-project-decisions) | reads | Decision log recording architectural and process decisions with rationale and rejected alternatives. |
| [patterns-data](/docs/generated/patterns-data) | reads | Stores failure, success, and workflow patterns discovered during project work. |
| [learnings-data](/docs/generated/learnings-data) | reads | Persistent store of all project learnings. Read by web UI and audit. Written by add-learning command. |
| [value-drivers](/docs/generated/policy-value-drivers) | reads | BVP value-driver registry (T-1918, arc-006): constitutional directives D1-D4 plus free drivers with weights, rubrics, and retire_when conditions. Drives BVP scoring, ranking, the estimator worker, and the audit retire_when advisory rail. |
| [assumptions](/docs/generated/context-project-assumptions) | reads | Project assumption register. Tracks assumptions made during inception and build tasks, with validation status and evidence. |
| [concerns](/docs/generated/context-project-concerns) | reads | Unified concerns register (gaps + risks) tracking spec-reality gaps, identified risks, severity, mitigation plans, and resolution status. Consolidated from gaps.yaml, issues.yaml, and risks.yaml by T-397. |

## Used By (24)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | called_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [settings_merge](/docs/generated/lib-settings_merge) | called_by | T-2710 — carry non-template config forward across a settings.json regenerate. |
| [setup](/docs/generated/lib-setup) | called_by | fw setup - Guided onboarding wizard for new projects |
| [worker_identity](/docs/generated/lib-worker_identity) | called_by | worker_identity — the git identity a dispatch-spawned worker commits under (T-2917). |
| [focus_drift_gate](/docs/generated/tests-unit-focus_drift_gate) | called_by | T-1730: Focus-target drift gate — unit tests |
| [hook_absolute_paths](/docs/generated/tests-unit-hook_absolute_paths) | called_by | Regression test — .claude/settings.json hook commands must emit absolute paths (canonicalized via cd && pwd at init/upgrade time), because Claude Code resolves hook commands against the session CWD. Relative paths cascade into tool-blocks when CWD drifts. |
| [hook_producer_site_parity](/docs/generated/tests-unit-hook_producer_site_parity) | called_by | Guards that lib/init.sh:generate_claude_code_config never diverges again from the framework repo's own .claude/settings.json (the cumulative record of every 'fw hook-enable' call) — name-keyed comparison plus an explicit framework-only allowlist and a negative control proving the comparator is non-vacuous. |
| [init_seed_guard](/docs/generated/tests-unit-init_seed_guard) | called_by | T-2712: fw init's "is this project fresh?" test must consider completed/ too. |
| [lib_init](/docs/generated/tests-unit-lib_init) | called_by | Unit tests for lib/init.sh |
| [t2912_upgrade_hook_regen_convergence](/docs/generated/tests-unit-t2912_upgrade_hook_regen_convergence) | called_by | End-to-end (real fw init'd consumer, env -i) proof that fw upgrade's hook-regeneration step reports its own verified effect instead of the pre-write trigger — a regen that cannot supply a detected-missing hook must report FAILED/PARTIAL, not UPDATED, on every run, and must not write a fresh .bak for a no-op. |
| [upstream](/docs/generated/lib-upstream) | read_by | Safe issue creation from field installations to framework upstream repo. Resolves upstream repo from .framework.yaml or git remotes. Supports dry-run, confirmation, fw doctor attachment, patch attachment, and sent-file tracking. |
| [validate-init](/docs/generated/lib-validate-init) | read_by | Post-init validation — reads #@init: tags from init.sh and validates each creation unit exists and is correct. Called automatically at end of fw init and available as fw validate-init. |
| [hook_producer_site_parity](/docs/generated/tests-unit-hook_producer_site_parity) | read_by | Guards that lib/init.sh:generate_claude_code_config never diverges again from the framework repo's own .claude/settings.json (the cumulative record of every 'fw hook-enable' call) — name-keyed comparison plus an explicit framework-only allowlist and a negative control proving the comparator is non-vacuous. |
| [test-onboarding](/docs/generated/agents-onboarding-test-test-onboarding) | tested_by | End-to-end onboarding flow test with 8 checkpoints: scaffold, hooks, first task, task gate, first commit, audit, self-audit, handover. Validates that fw init produces a working project. |
| [focus_drift_gate](/docs/generated/tests-unit-focus_drift_gate) | tested_by | T-1730: Focus-target drift gate — unit tests |
| [git_identity_check](/docs/generated/tests-unit-git_identity_check) | tested_by | T-2883 — "can this machine commit?" must be answered the way git answers it. |
| [hook_absolute_paths](/docs/generated/tests-unit-hook_absolute_paths) | tested_by | Regression test — .claude/settings.json hook commands must emit absolute paths (canonicalized via cd && pwd at init/upgrade time), because Claude Code resolves hook commands against the session CWD. Relative paths cascade into tool-blocks when CWD drifts. |
| [hook_enable_absolute_path](/docs/generated/tests-unit-hook_enable_absolute_path) | tested_by | T-1504: fw hook-enable must emit absolute hook commands. |
| [hook_producer_site_parity](/docs/generated/tests-unit-hook_producer_site_parity) | tested_by | Guards that lib/init.sh:generate_claude_code_config never diverges again from the framework repo's own .claude/settings.json (the cumulative record of every 'fw hook-enable' call) — name-keyed comparison plus an explicit framework-only allowlist and a negative control proving the comparator is non-vacuous. |
| [init_project_shape_detection](/docs/generated/tests-unit-init_project_shape_detection) | tested_by | T-2723 (arc-015) — project-shape detection guard for F-10. |
| [init_seed_guard](/docs/generated/tests-unit-init_seed_guard) | tested_by | T-2712: fw init's "is this project fresh?" test must consider completed/ too. |
| [init_strips_upstream_credentials](/docs/generated/tests-unit-init_strips_upstream_credentials) | tested_by | T-2817 — `fw init` must not persist a credential into the new project. |
| [lib_init](/docs/generated/tests-unit-lib_init) | tested_by | Unit tests for lib/init.sh |
| [t2912_upgrade_hook_regen_convergence](/docs/generated/tests-unit-t2912_upgrade_hook_regen_convergence) | tested_by | End-to-end (real fw init'd consumer, env -i) proof that fw upgrade's hook-regeneration step reports its own verified effect instead of the pre-write trigger — a regen that cannot supply a detected-missing hook must report FAILED/PARTIAL, not UPDATED, on every run, and must not write a fresh .bak for a no-op. |

## Related

### Tasks
- T-796: Fix remaining single-warning shellcheck issues in agent scripts
- T-797: Shellcheck cleanup: audit.sh and remaining framework scripts
- T-848: Sync vendored .agentic-framework/ with all recent fixes
- T-850: Fix session metrics — per-session deltas instead of cumulative transcript analysis
- T-855: Sync vendored .agentic-framework/ with T-849 through T-854 fixes

---
*Auto-generated from Component Fabric. Card: `lib-init.yaml`*
*Last verified: 2026-02-20*
