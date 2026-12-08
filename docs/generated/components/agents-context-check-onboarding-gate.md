# check-onboarding-gate

> T-2815 PreToolUse Write/Edit hook — refuses adding an agent-unresolvable task (owner != human but agent-unresolvable: inception workflow_type or an unticked ### Human AC) to the T-532 gated onboarding set. Bash wrapper exec's the real logic in check-onboarding-gate.py.


**Type:** script | **Subsystem:** context-fabric | **Location:** `agents/context/check-onboarding-gate.sh`

## What It Does

T-2815: agent-unresolvable onboarding-task invariant hook (bash wrapper for Python).
The fw hook dispatcher (bin/fw:5489) loads .sh files; the actual logic
lives in check-onboarding-gate.py to keep parsing clean.

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [check-onboarding-gate](/docs/generated/agents-context-check-onboarding-gate-py) | calls | T-2815: refuse Write/Edit that adds an agent-unresolvable task to the gated onboarding set (T-532's check-active-task.sh onboarding block). |
| [check-active-task](/docs/generated/agents-context-check-active-task) | reads | Task-First Enforcement Hook — PreToolUse gate for Write/Edit tools |

## Used By (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [hook-config](/docs/generated/hook-config) | called_by | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |
| `tests/unit/check_onboarding_gate.bats` | read_by | — |

---
*Auto-generated from Component Fabric. Card: `agents-context-check-onboarding-gate.yaml`*
*Last verified: 2026-08-05*
