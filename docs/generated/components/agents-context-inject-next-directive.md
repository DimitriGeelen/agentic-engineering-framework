# inject-next-directive

> T-2364/T-2365 (T-2158 S2+S3) — next-directive injector for post-compact resume.

**Type:** script | **Subsystem:** context-fabric | **Location:** `agents/context/inject-next-directive.py`

## What It Does

T-5373: framework root at sys.path[0] BEFORE any `lib` import. This script's
own directory (sys.path[0] under `python3 <script>`) has a lib/ subdirectory,
which would otherwise bind `lib` to a namespace portion first.

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [continuous-mode](/docs/generated/lib-continuous-mode) | calls | Continuous-run counters (T-3169, arc-012 S3). |

## Used By (7)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [post-compact-resume](/docs/generated/agents-context-post-compact-resume) | called_by | Session Resume Hook — Reinject structured context on session recovery |
| [continuous_loop](/docs/generated/tests-integration-continuous_loop) | called_by | T-2368 (arc-012 S-test): end-to-end continuous-loop integration test. |
| [test_inject_next_directive](/docs/generated/tests-unit-test_inject_next_directive) | called_by | T-2364/T-2365 (T-2158 S2+S3) — unit tests for inject-next-directive.py. |
| [continuous_loop](/docs/generated/tests-integration-continuous_loop) | tested_by | T-2368 (arc-012 S-test): end-to-end continuous-loop integration test. |
| [t3233_arm_bounds](/docs/generated/tests-unit-t3233_arm_bounds) | tested_by | T-3233 — `fw continuous arm` must not report a bound it does not enforce. |
| [t3253_preflight_brake](/docs/generated/tests-unit-t3253_preflight_brake) | tested_by | T-3253 AC3 — the breaching session is never launched. |
| [t3254_driver_refusals](/docs/generated/tests-unit-t3254_driver_refusals) | tested_by | T-3254 (arc-012) — the outside driver must refuse on every armed condition. |

---
*Auto-generated from Component Fabric. Card: `agents-context-inject-next-directive.yaml`*
*Last verified: 2026-06-13*
