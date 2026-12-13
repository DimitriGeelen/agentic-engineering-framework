# t5775_stale_vendored_tests

> T-5775: a consumer's .agentic-framework/tests/ is not vendored and never refreshed by fw upgrade.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5775_stale_vendored_tests.bats`

## What It Does

T-5775: a consumer's .agentic-framework/tests/ is not vendored and never refreshed by
fw upgrade. The unit-suite runner must not grade it by default, must report into the
project (not the vendored copy), and doctor/upgrade name the leftover.
Origin: 150-skills-manager, be.119 — a March test tree failed against current code and
its red blocked every push (47 commits).

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5775_stale_vendored_tests.yaml`*
*Last verified: 2026-12-13*
