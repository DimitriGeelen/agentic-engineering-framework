# test_pins

> T-2010 (arc-007 S2c): pinned-pages model contract.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_pins.py`

## What It Does

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [app](/docs/generated/web-app) | calls | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [__init__](/docs/generated/web-blueprints-__init__) | calls | Flask blueprint:   Init |
| [app](/docs/generated/web-app) | imports | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [__init__](/docs/generated/web-blueprints-__init__) | imports | Flask blueprint:   Init |

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_pins.yaml`*
*Last verified: 2026-05-23*
