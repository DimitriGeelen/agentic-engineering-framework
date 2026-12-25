# verify-acs

> Scans work-completed tasks with unchecked Human ACs and runs automated evidence collection where programmatic verification is possible

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/verify-acs.sh`

## What It Does

lib/verify-acs.sh — Automated Human AC evidence collection (T-824)
Scans work-completed tasks with unchecked Human ACs, runs automated checks
where possible, and reports results for human batch approval.
Usage:
source "$FRAMEWORK_ROOT/lib/verify-acs.sh"
do_verify_acs [--verbose] [T-XXX]
Origin: T-823 GO decision — 63% of Human ACs can be verified programmatically.

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [verify-acs](/docs/generated/lib-verify-acs) | calls | Scans work-completed tasks with unchecked Human ACs and runs automated evidence collection where programmatic verification is possible |
| [config](/docs/generated/lib-config) | calls | Resolves framework configuration values using 3-tier precedence — explicit argument, FW_* environment variable, then hardcoded default |
| [watchtower](/docs/generated/lib-watchtower) | calls | Detects the running Watchtower instance URL and provides browser-open helpers for scripts that need to link to the web UI |
| [anti-patterns](/docs/generated/policy-anti-patterns) | reads | Anti-pattern catalogue for the reviewer agent (T-1443): per-pattern detection_confidence and lie_severity axes (L-261) consumed by the static-scan reviewer and the Layer-3 audit re-scan. |

## Used By (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [verify-acs](/docs/generated/lib-verify-acs) | called_by | Scans work-completed tasks with unchecked Human ACs and runs automated evidence collection where programmatic verification is possible |
| [verify_acs](/docs/generated/tests-unit-verify_acs) | called_by | Unit tests for verify acs (6 tests) |
| [fw](/docs/generated/bin-fw) | dispatched_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [verify_acs](/docs/generated/tests-unit-verify_acs) | tested_by | Unit tests for verify acs (6 tests) |

## Related

### Tasks
- T-824: fw verify-acs CLI — automated Human AC evidence collection for stale tasks
- T-840: verify-acs --auto-check — programmatic RUBBER-STAMP AC verification and auto-check

---
*Auto-generated from Component Fabric. Card: `lib-verify-acs.yaml`*
*Last verified: 2026-04-03*
