# test_t5915_map_state_changes

> T-5915: the status changes a map's steps declare are compared with the code's, both ways.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_t5915_map_state_changes.py`

## What It Does

(step, required, resulting): together exactly what status-transitions.yaml allows.

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [corpus_conformance](/docs/generated/tools-corpus_conformance) | calls | Map-conformance rail — corpus map assertions vs the enforced state machine. |
| [corpus_lint](/docs/generated/tools-corpus_lint) | calls | corpus_lint — per-map + cross-map lint for the designer corpus (T-2604). |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | calls | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| `status-transitions.yaml` | reads | — |

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_t5915_map_state_changes.yaml`*
*Last verified: 2026-12-25*
