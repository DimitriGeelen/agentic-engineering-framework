# test_settings_nav_link

> T-2032: the top-bar action cluster has a gear link to the settings/appearance page.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_settings_nav_link.py`

## What It Does

the feather gear has a central circle r=3 — a cheap structural signature

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [app](/docs/generated/web-app) | calls | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [base](/docs/generated/web-templates-base) | calls | Template: {{ page_title \| default("Watchtower") }} — Agentic Engineering Framework |
| [app](/docs/generated/web-app) | imports | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_settings_nav_link.yaml`*
*Last verified: 2026-05-24*
