# t5856_pinned_designer_reused_sparse_clone

> T-5856: a sparse clone made at an earlier be-tag and reused at a later one keeps the earlier sparse patterns.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5856_pinned_designer_reused_sparse_clone.bats`

## What It Does

T-5856: a sparse clone made at an earlier be-tag and reused at a later one keeps
the earlier sparse patterns. The designer files carry their version in the name,
so after a pin bump the new ones are in HEAD but not on disk, and fw vendor said
"absent at source" (832, be.121). do_vendor now checks the pinned file out of the
source's HEAD; it moves no HEAD and touches no other path.
t1-t8 vendor from small fixture repos; t9 is the end-to-end leg: the announced
recipe on an upstream carrying this checkout's code, then the clone's own fw upgrade.
t10-t12 are 832's confirmed route (msg 5477b900): a FRESH clone per run whose first
sparse phase is /bin/ and /lib/ only. The pin is then not on disk, and --print-includes
left both designer files out of its list and exited 0.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5856_pinned_designer_reused_sparse_clone.yaml`*
*Last verified: 2026-12-24*
