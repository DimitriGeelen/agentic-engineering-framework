# test_sidecar_delivery

> T-3404 — arc-011 sidecar uniform delivery transport (T-3397 Amendment 5, slice 2).

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_sidecar_delivery.py`

## What It Does

T-3887: since T-3855 a row with a remote hub always carries a full
circuit (addressing.resolve). A bare name + remote hub is the legacy
pre-1.8.2 shape, refused by deliver — tests that want it ask explicitly.

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [outbox](/docs/generated/lib-sidecar-outbox) | imports | arc-011 sidecar — same-host outbox message/flag/ack substrate. |
| [delivery](/docs/generated/lib-sidecar-delivery) | imports | arc-011 sidecar — uniform delivery transport for the outbox. |

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_sidecar_delivery.yaml`*
*Last verified: 2026-09-21*
