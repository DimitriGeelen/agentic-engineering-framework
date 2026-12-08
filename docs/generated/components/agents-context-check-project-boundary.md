# check-project-boundary

> PreToolUse hook that blocks Write/Edit/Bash operations targeting paths outside PROJECT_ROOT. Prevents cross-project edits. Part of the project boundary enforcement gate (T-559).

**Type:** script | **Subsystem:** hook-enforcement | **Location:** `agents/context/check-project-boundary.sh`

**Tags:** `hook`, `enforcement`, `tier0`, `boundary`

## What It Does

Project Boundary Enforcement Hook — PreToolUse gate for Write/Edit/Bash
Blocks file modifications and commands targeting paths outside PROJECT_ROOT.
Exit codes (Claude Code PreToolUse semantics):
0 — Allow tool execution
2 — Block tool execution (stderr shown to agent)
For Write/Edit: extracts file_path, blocks if outside PROJECT_ROOT.
For Bash: detects cd, write, fw-on-other-project, AND read-side outside-path
arguments (T-1702 / G-065 — read-blind hole closed 2026-05-03).
Allowed exceptions (Bash + Write):
/tmp/**                — Agent dispatch working files

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [check-tier0](/docs/generated/agents-context-check-tier0) | references | Tier 0 Enforcement Hook — PreToolUse gate for Bash tool |
| [check-active-task](/docs/generated/agents-context-check-active-task) | references | Task-First Enforcement Hook — PreToolUse gate for Write/Edit tools |
| [paths](/docs/generated/lib-paths) | calls | Centralized path resolution for the framework. Sets FRAMEWORK_ROOT, PROJECT_ROOT, TASKS_DIR, CONTEXT_DIR. Replaces the 3-line SCRIPT_DIR/FRAMEWORK_ROOT/PROJECT_ROOT pattern previously duplicated across 25+ agent scripts. Also sources lib/compat.sh for cross-platform helpers. |
| [config](/docs/generated/lib-config) | calls | Resolves framework configuration values using 3-tier precedence — explicit argument, FW_* environment variable, then hardcoded default |

## Used By (9)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [hook-config](/docs/generated/hook-config) | called_by | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |
| [t2920_boundary_heredoc_strip_order](/docs/generated/tests-unit-t2920_boundary_heredoc_strip_order) | called_by | T-2920 — the project-boundary hook must not read a heredoc BODY as a command. |
| [test_boundary_hook_arguments](/docs/generated/tests-unit-test_boundary_hook_arguments) | called_by | T-1702 / G-065 — Pattern 4 (read-side outside-path arguments). |
| [g065-readiness](/docs/generated/tools-g065-readiness) | called_by | G-065 closure-readiness gauge — wiring-presence check. |
| [no-bare-fw-in-gate-scripts](/docs/generated/tests-lint-no-bare-fw-in-gate-scripts) | tested_by | Invariant: gate scripts must not emit bare 'fw' COMMANDS — use bin/fw, or the _emit_user_command/_fw_cmd helpers that resolve the right path per project. Origin: T-1146 GO / T-1203 — bare commands are not copy-pasteable and violate PL-007. |
| [g065_readiness](/docs/generated/tests-unit-g065_readiness) | tested_by | T-2299: G-065 closure-readiness gauge — covers READY against live repo, NOT_READY when each wiring leg is absent, and --strict exit-code semantics. |
| [t2920_boundary_heredoc_strip_order](/docs/generated/tests-unit-t2920_boundary_heredoc_strip_order) | tested_by | T-2920 — the project-boundary hook must not read a heredoc BODY as a command. |
| [test_boundary_hook_arguments](/docs/generated/tests-unit-test_boundary_hook_arguments) | tested_by | T-1702 / G-065 — Pattern 4 (read-side outside-path arguments). |
| [hook-config](/docs/generated/hook-config) | triggered_by | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |

## Related

### Tasks
- T-821: Hook crash distinguishability — trap handlers + stderr headers for crash vs block

---
*Auto-generated from Component Fabric. Card: `agents-context-check-project-boundary.yaml`*
*Last verified: 2026-03-28*
