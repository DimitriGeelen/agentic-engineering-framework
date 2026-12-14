# pickup

> Cross-project pickup pipeline that validates, deduplicates, and processes incoming YAML envelopes into inception tasks

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/pickup.sh`

## What It Does

fw pickup — Cross-project pickup pipeline core
Functions:
pickup_ensure_dirs       Create pickup directories if needed
pickup_validate_envelope Validate YAML envelope has required fields
pickup_dedup_check       SHA256-based dedup with 7-day cooldown
pickup_next_id           Generate next P-NNN pickup ID
pickup_create_inception  Create inception task from pickup envelope
pickup_process_one       Process a single inbox envelope
do_pickup                Main entry point (subcommand router)

### Framework Reference

Pickup messages from other sessions are **PROPOSALS, not build instructions.** A detailed spec with file lists and implementation steps is a suggestion, not authorization.

Before acting on a pickup message:
1. **Assess scope** — if it describes >3 new files, a new subsystem, a new CLI route, or a new Watchtower page, create an **inception** task (not build)
2. **Write real ACs** before editing any source file — the build readiness gate (G-020) will block tasks with placeholder ACs
3. **Never treat detailed specs as authorization to skip scoping** — the more detailed a pickup message is, the m

*(truncated — see CLAUDE.md for full section)*

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [pickup-channel-bridge](/docs/generated/lib-pickup-channel-bridge) | calls | One-way bridge from shell pickup to T-1155 channel bus. Invoked by pickup_process_one (lib/pickup.sh) after an envelope moves to processed/. Mirrors the envelope to 'framework:pickup' topic so online bus subscribers observe pickups alongside shell consumers. Non-fatal (exits 0 on any error); capability-probing (prefers termlink channel post; falls back to event broadcast; silent no-op if neither present). T-1165/T-1214 GO Option B: federate, don't converge. |

## Used By (13)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [fw](/docs/generated/bin-fw) | dispatched_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [lib_pickup](/docs/generated/tests-unit-lib_pickup) | called_by | Unit tests for lib/pickup.sh |
| [pickup_send_remote_session](/docs/generated/tests-unit-pickup_send_remote_session) | called_by | T-1494: fw pickup send --remote requires --session Origin: 003-NTB-ATC-Plugin pickup envelope P-006 |
| [pickup_type_routing](/docs/generated/tests-unit-pickup_type_routing) | called_by | Unit tests for T-1465 — pickup envelope type → task workflow_type routing. Constrained Option A (T-1455 GO): bug-report → build feature-proposal → inception |
| [t3051_exec_bit_gates](/docs/generated/tests-unit-t3051_exec_bit_gates) | called_by | T-3051 — repo-tracked helper scripts must not be gated on their exec bit. |
| [t3052_pickup_id_collision](/docs/generated/tests-unit-t3052_pickup_id_collision) | called_by | T-3052 — a pickup id is a filename (lib/pickup.sh:566 builds `${pickup_id}-${type}.yaml`), so reissuing one aims two envelopes at one path. |
| [fw_pickup](/docs/generated/tests-integration-fw_pickup) | tested_by | Integration tests for fw pickup subcommand |
| [lib_pickup](/docs/generated/tests-unit-lib_pickup) | tested_by | Unit tests for lib/pickup.sh |
| [pickup_send_remote_session](/docs/generated/tests-unit-pickup_send_remote_session) | tested_by | T-1494: fw pickup send --remote requires --session Origin: 003-NTB-ATC-Plugin pickup envelope P-006 |
| [pickup_type_routing](/docs/generated/tests-unit-pickup_type_routing) | tested_by | Unit tests for T-1465 — pickup envelope type → task workflow_type routing. Constrained Option A (T-1455 GO): bug-report → build feature-proposal → inception |
| [t2457_fabric_atomic_card_write](/docs/generated/tests-unit-t2457_fabric_atomic_card_write) | tested_by | T-2457 / OBS-080: fabric card writes must be atomic. |
| [t3051_exec_bit_gates](/docs/generated/tests-unit-t3051_exec_bit_gates) | tested_by | T-3051 — repo-tracked helper scripts must not be gated on their exec bit. |
| [t3052_pickup_id_collision](/docs/generated/tests-unit-t3052_pickup_id_collision) | tested_by | T-3052 — a pickup id is a filename (lib/pickup.sh:566 builds `${pickup_id}-${type}.yaml`), so reissuing one aims two envelopes at one path. |

## Related

### Tasks
- T-848: Sync vendored .agentic-framework/ with all recent fixes

---
*Auto-generated from Component Fabric. Card: `lib-pickup.yaml`*
*Last verified: 2026-03-30*
