# mirror

> lib/mirror.sh — Mirror cascade auto-recovery (T-1594, T-1591 Prevention #3).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/mirror.sh`

## What It Does

lib/mirror.sh — Mirror cascade auto-recovery (T-1594, T-1591 Prevention #3).
The cascade is: local → origin → every other remote (a mirror). Until
2026-11-03 origin was OneDev and GitHub its mirror (OneDev's PushRepository
job); since T-5044 origin is GitHub and OneDev (remote `onedev`) the mirror,
kept up to date only by this module. T-1592 added lag detection in
`fw doctor`. This module closes the loop: when the move is fast-forward
safe, push the lagging mirror up to origin's HEAD. Diverged state is
logged but never auto-recovered — that requires human decision.
Public functions (called from bin/fw dispatcher):
mirror_main <subcommand> [args...]

## Used By (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | called_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [test_mirror_stderr_capture](/docs/generated/tests-unit-test_mirror_stderr_capture) | called_by | T-1843 / T-1829 — lib/mirror.sh stderr capture on push-failed. |
| [test_mirror_sync](/docs/generated/tests-unit-test_mirror_sync) | called_by | T-1594: Mirror cascade auto-recovery (T-1591 Prevention #3) |
| [test_mirror_stderr_capture](/docs/generated/tests-unit-test_mirror_stderr_capture) | tested_by | T-1843 / T-1829 — lib/mirror.sh stderr capture on push-failed. |
| [test_mirror_sync](/docs/generated/tests-unit-test_mirror_sync) | tested_by | T-1594: Mirror cascade auto-recovery (T-1591 Prevention #3) |

---
*Auto-generated from Component Fabric. Card: `lib-mirror.yaml`*
*Last verified: 2026-04-28*
