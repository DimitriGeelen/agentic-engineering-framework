# test_theme_toggle_contrast

> T-2031: the dark-mode toggle uses --wt-text (palette text token), not --pico-color.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/test_theme_toggle_contrast.py`

## What It Does

--pico-color is overridden to white by Pico's button rule → the original bug.

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [app](/docs/generated/web-app) | calls | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [base](/docs/generated/web-templates-base) | calls | Template: {{ page_title \| default("Watchtower") }} — Agentic Engineering Framework |
| [app](/docs/generated/web-app) | imports | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |

---
*Auto-generated from Component Fabric. Card: `tests-unit-test_theme_toggle_contrast.yaml`*
*Last verified: 2026-05-24*
