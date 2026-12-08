# check-agent-dispatch

> Agent Dispatch Gate — PreToolUse hook for Agent tool. Tracks dispatches per session, blocks 3rd+ unless approved or TermLink not installed.

**Type:** script | **Subsystem:** context-fabric | **Location:** `agents/context/check-agent-dispatch.sh`

**Tags:** `enforcement`, `termlink`, `dispatch`

## What It Does

Agent Dispatch Gate — PreToolUse hook for Agent tool
Enforces TermLink-first rule for heavy parallel work (T-533)
CLAUDE.md §Sub-Agent Dispatch Protocol:
"If you're about to dispatch 3+ Task tool agents that will each produce
>1K tokens or edit files, use TermLink dispatch instead."
Enforcement:
1. Tracks ALLOWED Agent dispatches per session via counter file
(format "<count> <session-key>"; a different session key starts at 0;
blocked attempts are not counted — T-4729)
2. First 2 dispatches: allowed (lightweight use case)

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [dispatch](/docs/generated/lib-dispatch) | calls | fw dispatch subcommand: cross-machine SSH-based result dispatch. Serializes bus envelopes and pipes via SSH to remote fw bus receive. |
| [paths](/docs/generated/lib-paths) | calls | Centralized path resolution for the framework. Sets FRAMEWORK_ROOT, PROJECT_ROOT, TASKS_DIR, CONTEXT_DIR. Replaces the 3-line SCRIPT_DIR/FRAMEWORK_ROOT/PROJECT_ROOT pattern previously duplicated across 25+ agent scripts. Also sources lib/compat.sh for cross-platform helpers. |
| [config](/docs/generated/lib-config) | calls | Resolves framework configuration values using 3-tier precedence — explicit argument, FW_* environment variable, then hardcoded default |
| [check-dispatch-pre](/docs/generated/agents-context-check-dispatch-pre) | references | PreToolUse hook: gate agent dispatch count — blocks Agent tool when parallel limit reached (max 5). Prevents T-073-class context explosions. |

## Used By (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [hook-config](/docs/generated/hook-config) | called_by | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |
| [no-bare-fw-in-gate-scripts](/docs/generated/tests-lint-no-bare-fw-in-gate-scripts) | tested_by | Invariant: gate scripts must not emit bare 'fw' COMMANDS — use bin/fw, or the _emit_user_command/_fw_cmd helpers that resolve the right path per project. Origin: T-1146 GO / T-1203 — bare commands are not copy-pasteable and violate PL-007. |

## Related

### Tasks
- T-797: Shellcheck cleanup: audit.sh and remaining framework scripts
- T-819: Build lib/config.sh — 3-tier config resolution for framework settings
- T-821: Hook crash distinguishability — trap handlers + stderr headers for crash vs block

---
*Auto-generated from Component Fabric. Card: `agents-context-check-agent-dispatch.yaml`*
*Last verified: 2026-03-23*
