# inception_recommendation

> Detection helper for the T-679 rule decay pattern (T-1715 meta-RCA, T-1716 implementation). Used by: - agents/audit/audit.sh — C-006 detective check - lib/inception.sh — Stream C sweep (do_inception_sweep --recommendation-fix)

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/inception_recommendation.sh`

## What It Does

lib/inception_recommendation.sh
Detection helper for the T-679 rule decay pattern (T-1715 meta-RCA,
T-1716 implementation). Used by:
- agents/audit/audit.sh    — C-006 detective check
- lib/inception.sh         — Stream C sweep (do_inception_sweep --recommendation-fix)
Public functions:
has_real_recommendation <task_file>
Returns 0 if file's `## Recommendation` body contains a real
`**Recommendation:** EXPLORING|GO|NO-GO|DEFER` line; 1 otherwise
(T-5226: EXPLORING counts as present, so the retrofit never re-stubs it).

## Used By (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [inception](/docs/generated/lib-inception) | called_by | fw inception - Inception phase workflow |
| [t2318_retrofit_injector_append_missing](/docs/generated/tests-unit-t2318_retrofit_injector_append_missing) | called_by | T-2318: retrofit injector must handle missing-Recommendation-section case (pre-T-1716 backlog inceptions). Pins detector↔corrector symmetry per RCA. |
| [t2318_retrofit_injector_append_missing](/docs/generated/tests-unit-t2318_retrofit_injector_append_missing) | tested_by | T-2318: retrofit injector must handle missing-Recommendation-section case (pre-T-1716 backlog inceptions). Pins detector↔corrector symmetry per RCA. |

---
*Auto-generated from Component Fabric. Card: `lib-inception_recommendation.yaml`*
*Last verified: 2026-05-04*
