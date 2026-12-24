# t5823_self_vendor_whole_tree

> T-5823: `fw vendor self` syncs each subtree whole (what do_vendor ships), not an extension list. web/requirements.txt sat stale in .agentic-framework/ behind a green --check and a green audit because no list named *.txt.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5823_self_vendor_whole_tree.bats`

## What It Does

T-5823: `fw vendor self` syncs each subtree whole (what do_vendor ships), not an
extension list. web/requirements.txt sat stale in .agentic-framework/ behind a green
--check and a green audit because no list named *.txt.
One small framework root per file: the working tree's bin/ and lib/ plus a few files,
committed and brought in sync. (A full clone took over two minutes on a busy host.)
Each test plants its own change; teardown resets the root.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5823_self_vendor_whole_tree.yaml`*
*Last verified: 2026-12-23*
