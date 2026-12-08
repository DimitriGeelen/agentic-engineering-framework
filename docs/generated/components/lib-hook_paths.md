# hook_paths

> Python-side hook project-root resolver — parity with lib/paths.sh:fw_reanchor_from_cwd.

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/hook_paths.py`

## What It Does

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [paths](/docs/generated/lib-paths) | calls | Centralized path resolution for the framework. Sets FRAMEWORK_ROOT, PROJECT_ROOT, TASKS_DIR, CONTEXT_DIR. Replaces the 3-line SCRIPT_DIR/FRAMEWORK_ROOT/PROJECT_ROOT pattern previously duplicated across 25+ agent scripts. Also sources lib/compat.sh for cross-platform helpers. |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |

## Used By (12)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [check-active-completed-dup](/docs/generated/agents-context-check-active-completed-dup) | called_by | PreToolUse Write\|Edit\|MultiEdit guard (T-2121 prong 1) that blocks creating .tasks/completed/T-N while .tasks/active/T-N already exists (or vice-versa) — the T-2091 active/completed divergence class. Fires only on genuine file creation; git-mv completion path never reaches it. Blocks under agent control; override FW_ALLOW_ACTIVE_COMPLETED_DUP=1 (Tier-2 logged). |
| [check-arc-id](/docs/generated/agents-context-check-arc-id-py) | called_by | T-1849: arc_id task-frontmatter validation hook (T-NEW-2). |
| [check-inception-decisions](/docs/generated/agents-context-check-inception-decisions-py) | called_by | T-1984: inception_decisions task-frontmatter validation hook. |
| [check-inception-recommendation](/docs/generated/agents-context-check-inception-recommendation-py) | called_by | T-2205 (T-2204 Slice B): PreToolUse Write/Edit hook — refuse save when an inception task has a template-only `## Recommendation` block under |
| [check-inception-schema](/docs/generated/agents-context-check-inception-schema-py) | called_by | T-2188: PreToolUse hook validating inception frontmatter schema. |
| [check-onboarding-gate](/docs/generated/agents-context-check-onboarding-gate-py) | called_by | T-2815: refuse Write/Edit that adds an agent-unresolvable task to the gated onboarding set (T-532's check-active-task.sh onboarding block). |
| [check-active-completed-dup](/docs/generated/agents-context-check-active-completed-dup) | imported_by | PreToolUse Write\|Edit\|MultiEdit guard (T-2121 prong 1) that blocks creating .tasks/completed/T-N while .tasks/active/T-N already exists (or vice-versa) — the T-2091 active/completed divergence class. Fires only on genuine file creation; git-mv completion path never reaches it. Blocks under agent control; override FW_ALLOW_ACTIVE_COMPLETED_DUP=1 (Tier-2 logged). |
| [check-arc-id](/docs/generated/agents-context-check-arc-id-py) | imported_by | T-1849: arc_id task-frontmatter validation hook (T-NEW-2). |
| [check-inception-decisions](/docs/generated/agents-context-check-inception-decisions-py) | imported_by | T-1984: inception_decisions task-frontmatter validation hook. |
| [check-inception-recommendation](/docs/generated/agents-context-check-inception-recommendation-py) | imported_by | T-2205 (T-2204 Slice B): PreToolUse Write/Edit hook — refuse save when an inception task has a template-only `## Recommendation` block under |
| [check-inception-schema](/docs/generated/agents-context-check-inception-schema-py) | imported_by | T-2188: PreToolUse hook validating inception frontmatter schema. |
| [check-onboarding-gate](/docs/generated/agents-context-check-onboarding-gate-py) | imported_by | T-2815: refuse Write/Edit that adds an agent-unresolvable task to the gated onboarding set (T-532's check-active-task.sh onboarding block). |

---
*Auto-generated from Component Fabric. Card: `lib-hook_paths.yaml`*
*Last verified: 2026-07-07*
