# value-drivers

> BVP value-driver registry (T-1918, arc-006): constitutional directives D1-D4 plus free drivers with weights, rubrics, and retire_when conditions. Drives BVP scoring, ranking, the estimator worker, and the audit retire_when advisory rail.

**Type:** config | **Subsystem:** governance | **Location:** `policy/value-drivers.yaml`

**Tags:** `policy`, `bvp`, `arc-006`

## What It Does

policy/value-drivers.yaml
Business Value Point (BVP) drivers for AEF task & arc prioritisation.
Two layers:
- protected drivers (D1-D4) == the Constitutional Directives. Fixed meaning,
mutable weight, NEVER removable. They are the chassis.
- free drivers          == temporary, focus-setting axes. Add/drop deliberately.
They are the steering wheel: you add one BECAUSE it is the focus this period,
and retire it once the focus passes. Cap of 5 free (9 total); add-one-drop-one
when full. The cap is a forcing function for focus, not a budget to ration.
Distinction that earns a free driver its slot:

## Used By (15)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [estimator](/docs/generated/agents-termlink-bvp-estimator-estimator) | called_by | BVP estimator worker implementation (T-1922, v1-heuristic, deterministic): applies a rubric-based classifier to task bodies and writes bvp_scores_proposed under M3 v2-delta semantics. |
| [resolver](/docs/generated/lib-resolver) | called_by | Resolver — workflow lookup, prompt assembly, variant selection, telemetry. |
| [bvp](/docs/generated/web-blueprints-bvp) | called_by | BVP scatter blueprint — T-1928 (arc-006, value-prioritisation, T-NEW-12a). |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [estimator](/docs/generated/agents-termlink-bvp-estimator-estimator) | read_by | BVP estimator worker implementation (T-1922, v1-heuristic, deterministic): applies a rubric-based classifier to task bodies and writes bvp_scores_proposed under M3 v2-delta semantics. |
| [bvp](/docs/generated/lib-bvp) | read_by | lib/bvp.sh — Business Value Points (BVP) read-only CLI |
| [resolver](/docs/generated/lib-resolver) | read_by | Resolver — workflow lookup, prompt assembly, variant selection, telemetry. |
| [bvp](/docs/generated/web-blueprints-bvp) | read_by | BVP scatter blueprint — T-1928 (arc-006, value-prioritisation, T-NEW-12a). |
| [init](/docs/generated/lib-init) | written_by | fw init - Bootstrap a new project with the Agentic Engineering Framework |
| [upgrade](/docs/generated/lib-upgrade) | written_by | fw upgrade - Sync framework improvements to a consumer project |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [fw](/docs/generated/bin-fw) | read_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [bvp-scorability](/docs/generated/lib-bvp-scorability) | read_by | lib/bvp-scorability.sh — T-3428 (OBS-463 leg 3), arc-006. |
| [init](/docs/generated/lib-init) | read_by | fw init - Bootstrap a new project with the Agentic Engineering Framework |
| [upgrade](/docs/generated/lib-upgrade) | read_by | fw upgrade - Sync framework improvements to a consumer project |

---
*Auto-generated from Component Fabric. Card: `policy-value-drivers.yaml`*
*Last verified: 2026-09-08*
