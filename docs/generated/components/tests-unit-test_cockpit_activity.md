# test_cockpit_activity

> T-2020 (arc-007 S6d): cockpit live activity feed — recent commits via htmx poll.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_cockpit_activity.py`

## What It Does

chrome-less fragment (no <html>/<body> wrapper)

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [app](/docs/generated/web-app) | calls | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [__init__](/docs/generated/web-blueprints-__init__) | calls | Flask blueprint:   Init |
| [app](/docs/generated/web-app) | imports | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [__init__](/docs/generated/web-blueprints-__init__) | imports | Flask blueprint:   Init |

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_cockpit_activity.yaml`*
*Last verified: 2026-05-24*
