# hook-telemetry

> lib/hook-telemetry.sh — per-hook fire / failure counters (T-1628, B-2 of T-1626).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/hook-telemetry.sh`

## What It Does

lib/hook-telemetry.sh — per-hook fire / failure counters (T-1628, B-2 of T-1626).
Records every Claude Code hook invocation to flat `name=count` files so the
threshold-escalation work in B-3 (T-1629) and `fw doctor` have observable
signal that "non-blocking" hook failures are happening. Without this, hook
breakage is invisible — see T-1626 inception (witness: ring20-dashboard
2026-04-30, dozens of `PostToolUse:Edit hook error / .agentic-framework/bin/fw:
not found` flowed past while every framework health surface reported clean).
Files (in $PROJECT_ROOT/.context/working/):
.hook-counter            — per-hook fire count, one `<hookname>=<count>` line
.hook-failure-counter    — per-hook failing-exit count (non-zero, not 2), same format

## Used By (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | called_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [hook-threshold](/docs/generated/lib-hook-threshold) | called_by | T-1631 (B-3b of T-1626) — hook-failure threshold rule. |
| [hook_telemetry](/docs/generated/tests-unit-hook_telemetry) | called_by | T-1628 (B-2 of T-1626) — per-hook fire / failure counters. |
| [hook_telemetry](/docs/generated/tests-unit-hook_telemetry) | tested_by | T-1628 (B-2 of T-1626) — per-hook fire / failure counters. |

---
*Auto-generated from Component Fabric. Card: `lib-hook-telemetry.yaml`*
*Last verified: 2026-05-01*
