# test_command_palette

> T-2012 (arc-007 S6a): command-palette jump-list contract (server side).

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_command_palette.py`

## What It Does

── 1. Jump list == NAV_ITEMS whitelist ─────────────────────────────────────

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [app](/docs/generated/web-app) | calls | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [app](/docs/generated/web-app) | imports | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_command_palette.yaml`*
*Last verified: 2026-05-23*
