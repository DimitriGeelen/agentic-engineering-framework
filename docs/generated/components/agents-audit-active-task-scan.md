# active-task-scan

> Single-pass scan of active task files that checks compliance, quality, research artifacts, ownership, and review queue status in one efficient pass

**Type:** script | **Subsystem:** audit | **Location:** `agents/audit/active-task-scan.py`

## What It Does

T-3061: the unclosed-but-satisfied rule lives in lib/task_satisfaction.py — the
one definition, and the one with tests (tests/unit/test_task_satisfaction.py).
`parents[2]` is the framework root in both layouts: agents/audit/x.py in the
framework repo, and .agentic-framework/agents/audit/x.py in a vendored consumer.

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [task-audit](/docs/generated/lib-task-audit) | calls | Scans task files for literal placeholder content that should have been replaced during authoring, blocking review and inception decisions until resolved |
| [task_satisfaction](/docs/generated/lib-task_satisfaction) | calls | Find active tasks whose acceptance criteria are all satisfied but which were never closed (T-3061). |

## Used By (11)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [task_satisfaction](/docs/generated/lib-task_satisfaction) | called_by | Find active tasks whose acceptance criteria are all satisfied but which were never closed (T-3061). |
| [audit_ctl028_completed_status_consistency](/docs/generated/tests-unit-audit_ctl028_completed_status_consistency) | called_by | T-1870 / CTL-028: completed/ frontmatter status consistency |
| [audit_ctl030_completed_horizon_drift](/docs/generated/tests-unit-audit_ctl030_completed_horizon_drift) | called_by | T-2162 / CTL-030: completed/ stored-horizon drift detection |
| [audit_scan](/docs/generated/tests-unit-audit_scan) | called_by | Unit tests for audit scan scripts (T-961) |
| [t3073_c001_recommendation_bearing_inceptions](/docs/generated/tests-unit-t3073_c001_recommendation_bearing_inceptions) | called_by | T-3073: C-001 research-artefact rail covers inceptions being DECIDED, not only inceptions being WORKED. |
| [audit_ctl028_completed_status_consistency](/docs/generated/tests-unit-audit_ctl028_completed_status_consistency) | tested_by | T-1870 / CTL-028: completed/ frontmatter status consistency |
| [audit_ctl030_completed_horizon_drift](/docs/generated/tests-unit-audit_ctl030_completed_horizon_drift) | tested_by | T-2162 / CTL-030: completed/ stored-horizon drift detection |
| [audit_scan](/docs/generated/tests-unit-audit_scan) | tested_by | Unit tests for audit scan scripts (T-961) |
| [t3073_c001_recommendation_bearing_inceptions](/docs/generated/tests-unit-t3073_c001_recommendation_bearing_inceptions) | tested_by | T-3073: C-001 research-artefact rail covers inceptions being DECIDED, not only inceptions being WORKED. |

## Related

### Tasks
- T-955: Audit loop merge — combine 10 loops into 3 passes (T-860 Phase 1)
- T-956: Audit Loop 2 noise fix — recalibrate quality thresholds or escalate differently (T-860 Phase 2)

---
*Auto-generated from Component Fabric. Card: `agents-audit-active-task-scan.yaml`*
*Last verified: 2026-04-06*
