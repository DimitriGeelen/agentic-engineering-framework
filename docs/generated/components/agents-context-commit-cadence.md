# commit-cadence

> PostToolUse hook: monitor time since last commit — warns when commit cadence exceeds threshold (P-009 budget management).

**Type:** script | **Subsystem:** context-fabric | **Location:** `agents/context/commit-cadence.sh`

## What It Does

Commit Cadence Warning — PostToolUse hook for Write/Edit
Counts source file edits since last commit, warns when count is high.
Thresholds:
10 edits → soft warning (consider committing)
20 edits → strong warning (commit now, risk of context exhaustion)
Exempt paths (not counted):
.context/, .tasks/, .claude/, .agentic-framework/
Counter reset: post-commit git hook resets .edit-counter to 0
Exit code: always 0 (PostToolUse hooks are advisory, cannot block)
Output: JSON with additionalContext when warning threshold reached

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [checkpoint](/docs/generated/checkpoint) | reads | Post-tool budget monitoring. Warns at thresholds, auto-triggers handover at critical, detects compaction, manages inception checkpoints. |

## Used By (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [hook-config](/docs/generated/hook-config) | called_by | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |
| [checkpoint](/docs/generated/checkpoint) | referenced_by | Post-tool budget monitoring. Warns at thresholds, auto-triggers handover at critical, detects compaction, manages inception checkpoints. |

---
*Auto-generated from Component Fabric. Card: `agents-context-commit-cadence.yaml`*
*Last verified: 2026-03-27*
