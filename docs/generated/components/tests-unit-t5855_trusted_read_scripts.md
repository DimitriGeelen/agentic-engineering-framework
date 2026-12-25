# t5855_trusted_read_scripts

> T-5855 — a project declares its own read-only scripts in .trusted-read-scripts; with no task the gate admits exactly those, only while each is tracked and identical to HEAD.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5855_trusted_read_scripts.bats`

## What It Does

T-5855 — a project declares its own read-only scripts in .trusted-read-scripts; with no task
the gate admits exactly those, only while each is tracked and identical to HEAD. Through the
real hook with focus null (exit 0 = admitted, exit 2 = refused); the hook only judges text.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5855_trusted_read_scripts.yaml`*
*Last verified: 2026-12-24*
