# test_cockpit_knowledge_counts

> T-2022: Cockpit System Health Knowledge counts come from live helpers, not a missing scan key.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_cockpit_knowledge_counts.py`

## What It Does

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [app](/docs/generated/web-app) | calls | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [__init__](/docs/generated/web-blueprints-__init__) | calls | Flask blueprint:   Init |
| [app](/docs/generated/web-app) | imports | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [__init__](/docs/generated/web-blueprints-__init__) | imports | Flask blueprint:   Init |

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_cockpit_knowledge_counts.yaml`*
*Last verified: 2026-05-24*
