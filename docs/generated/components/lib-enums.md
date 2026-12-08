# enums

> Single source of truth for framework enumerations — valid statuses, workflow types, horizons, and status transitions. Provides is_valid_status(), is_valid_type(), is_valid_horizon(), is_valid_transition() functions. Replaces hardcoded lists previously duplicated across 6+ files.

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/enums.sh`

**Tags:** `shell`, `enums`, `validation`, `core`

## What It Does

lib/enums.sh — Single source of truth for framework enumerations
Reads status-transitions.yaml and compiles to O(1) associative array lookup.
Falls back to inline definitions if YAML file or python3 unavailable.
Usage: source "$FRAMEWORK_ROOT/lib/enums.sh"

## Used By (10)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [create-task](/docs/generated/agents-task-create-create-task) | called_by | Task Creation Agent - Mechanical Operations |
| [update-task](/docs/generated/agents-task-create-update-task) | called_by | Task Update Agent - Status transitions with auto-triggers |
| [create_task_status_guard](/docs/generated/tests-unit-create_task_status_guard) | called_by | T-2675 — creation-side status invariant guard (companion to T-2674's owner leg; 832 rail-316: "two independent holes with separate root causes"). |
| [lib_enums](/docs/generated/tests-unit-lib_enums) | called_by | Unit tests for enums (23 tests) |
| [t2924_update_task_owner_gate](/docs/generated/tests-unit-t2924_update_task_owner_gate) | called_by | T-2924 — `fw task update --owner` must validate against the owner enum. |
| [corpus_conformance](/docs/generated/tools-corpus_conformance) | called_by | Map-conformance rail — corpus map assertions vs the enforced state machine. |
| [create_task_status_guard](/docs/generated/tests-unit-create_task_status_guard) | tested_by | T-2675 — creation-side status invariant guard (companion to T-2674's owner leg; 832 rail-316: "two independent holes with separate root causes"). |
| [lib_enums](/docs/generated/tests-unit-lib_enums) | tested_by | Unit tests for enums (23 tests) |
| [t2924_update_task_owner_gate](/docs/generated/tests-unit-t2924_update_task_owner_gate) | tested_by | T-2924 — `fw task update --owner` must validate against the owner enum. |
| [test_work_on_completed_task](/docs/generated/tests-unit-test_work_on_completed_task) | tested_by | T-2036 — Pin `fw work-on T-XXX` behaviour against the P-002 "completed before commit" deadlock. |

---
*Auto-generated from Component Fabric. Card: `lib-enums.yaml`*
*Last verified: 2026-03-10*
