# t5478_operator_pending_race_test

> T-5478: a task file that moves away between the listing and the read must not crash `fw operator pending`; the list completes and omits the task that is no longer active.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5478_operator_pending_race_test.py`

## What It Does

Driver: list the active tasks as the real code does, then close (move to completed/) the
named ones before any of them is read, exactly the window another worker's close hits.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5478_operator_pending_race_test.yaml`*
*Last verified: 2026-12-03*
