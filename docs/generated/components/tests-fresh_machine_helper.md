# fresh_machine_helper

> Shared helpers for the fresh-machine simulation files (T-1635, T-3747): Split out because one file outgrew the unit runner's 900s per-file cap under full-suite load. Both files are the §Consumer-Facing Command Hygiene guard.

**Type:** script | **Subsystem:** tests | **Location:** `tests/fresh_machine_helper.bash`

## What It Does

Shared helpers for the fresh-machine simulation files (T-1635, T-3747):
tests/unit/upgrade_fresh_machine_simulation.bats
tests/unit/upgrade_fresh_machine_simulation_vendored.bats
tests/unit/t5962_upgrade_keeps_schedule.bats
Split out because one file outgrew the unit runner's 900s per-file cap under
full-suite load. Both files are the §Consumer-Facing Command Hygiene guard.

---
*Auto-generated from Component Fabric. Card: `tests-fresh_machine_helper.yaml`*
*Last verified: 2026-10-04*
