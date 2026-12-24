# t5842_runme_read_allowlist

> T-5842 — `fw runme pending` (the session-start check for operator runs nobody is watching) and `fw runme path NAME` pass the no-task gate; the writing verbs stay gated.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5842_runme_read_allowlist.bats`

## What It Does

T-5842 — `fw runme pending` (the session-start check for operator runs nobody is watching)
and `fw runme path NAME` pass the no-task gate; the writing verbs stay gated.
Through the real hook with focus null (exit 0 = admitted, exit 2 = refused).

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5842_runme_read_allowlist.yaml`*
*Last verified: 2026-12-23*
