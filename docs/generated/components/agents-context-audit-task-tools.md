# audit-task-tools

> PostToolUse hook detecting TodoWrite/TaskCreate bypass (T-1115/T-1118). Advisory — warns agent when banned task tools are used.

**Type:** script | **Subsystem:** context-fabric | **Location:** `agents/context/audit-task-tools.sh`

## What It Does

PostToolUse scanner: detect TodoWrite/TaskCreate usage (T-1115/T-1118)
Belt-and-braces detector. Even with PreToolUse block (T-1117), sub-agents
can bypass hooks (issue 45427 FM1). This scanner catches any successful
TodoWrite/TaskCreate call and warns the agent via additionalContext.
Exit code: always 0 (PostToolUse hooks are advisory, cannot block)
Output: JSON with additionalContext when banned tool detected, empty otherwise

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [hook-config](/docs/generated/hook-config) | reads | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |

## Used By (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [hook-config](/docs/generated/hook-config) | called_by | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |
| [audit_task_tools](/docs/generated/tests-unit-audit_task_tools) | called_by | Unit tests for agents/context/audit-task-tools.sh (T-1118) |
| [block-task-tools](/docs/generated/agents-context-block-task-tools) | referenced_by | PreToolUse hook that blocks Claude Code built-in task/todo tools to prevent bypassing framework task governance |
| [audit_task_tools](/docs/generated/tests-unit-audit_task_tools) | tested_by | Unit tests for agents/context/audit-task-tools.sh (T-1118) |

---
*Auto-generated from Component Fabric. Card: `agents-context-audit-task-tools.yaml`*
*Last verified: 2026-04-12*
