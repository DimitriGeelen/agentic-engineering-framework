# t5837_safe_flock

> T-5837 — the no-task allowlist must not admit `flock LOCKFILE <reader>`: flock opens LOCKFILE with O_CREAT, so the command creates a file. Found by the codex seat reviewing T-5836.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5837_safe_flock.bats`

## What It Does

T-5837 — the no-task allowlist must not admit `flock LOCKFILE <reader>`: flock opens LOCKFILE
with O_CREAT, so the command creates a file. Found by the codex seat reviewing T-5836.
Through the real hook with focus null (exit 0 = admitted, exit 2 = refused).

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5837_safe_flock.yaml`*
*Last verified: 2026-12-23*
