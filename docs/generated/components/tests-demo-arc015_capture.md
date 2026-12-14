# arc015_capture

> arc-015 (onboarding-shape-detection) — capture the headline mechanic firing.

**Type:** script | **Subsystem:** tests | **Location:** `tests/demo/arc015_capture.sh`

## What It Does

arc-015 (onboarding-shape-detection) — capture the headline mechanic firing.
Regenerates docs/reports/arc-015-demo-evidence.md from a live run. This is a DEMO
CAPTURE, not a test: it exists so `fw arc close --demo` has a wire-level artefact to
point at. The guard that keeps the mechanic working is
tests/unit/init_project_shape_detection.bats — this script reports that suite's result
but does not replace it.
Two disciplines this script must not lose, both learned the hard way:
1. FRESH DIRECTORY PER ECOSYSTEM. `fw init` skips the seeding block entirely on a
directory it has already initialised, so re-using one produces NO evidence line
and no mode line. Read carelessly that looks exactly like "the feature is not

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [hook-config](/docs/generated/hook-config) | reads | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |

---
*Auto-generated from Component Fabric. Card: `tests-demo-arc015_capture.yaml`*
*Last verified: 2026-08-10*
