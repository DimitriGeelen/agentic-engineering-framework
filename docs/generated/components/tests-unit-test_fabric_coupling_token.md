# test_fabric_coupling_token

> T-2028 (arc-007 S5b): fabric coupling-note uses --wt-danger; categorical map stays fixed.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_fabric_coupling_token.py`

## What It Does

A representative subset of the categorical type-colour map that MUST stay fixed.

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [app](/docs/generated/web-app) | calls | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [app](/docs/generated/web-app) | imports | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_fabric_coupling_token.yaml`*
*Last verified: 2026-05-24*
