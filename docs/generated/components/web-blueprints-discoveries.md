# discoveries

> Flask blueprint serving /discoveries route. Displays audit discovery findings with WARN/FAIL status from cron and manual audits.

**Type:** route | **Subsystem:** watchtower-web-ui | **Location:** `web/blueprints/discoveries.py`

**Tags:** `web`, `blueprint`, `watchtower`

## What It Does

## Dependencies (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [app](/docs/generated/web-app) | registered-by | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [discoveries](/docs/generated/web-templates-discoveries) | renders | Jinja2 template rendering the discoveries page. Shows audit discovery results with pass/warn/fail indicators. |
| [shared](/docs/generated/web-shared) | uses | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [metrics_history](/docs/generated/web-metrics_history) | calls | Metrics history — read and query time-series audit data. |

## Used By (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |
| [test_discoveries](/docs/generated/tests-playwright-test_discoveries) | tests_by | Playwright tests for Discoveries dashboard (T-987) |
| [test_discovery](/docs/generated/tests-playwright-test_discovery) | tests_by | Playwright tests for Discovery pages — learnings, decisions, gaps (T-986) |
| [__init__](/docs/generated/web-blueprints-__init__) | uses_by | Flask blueprint:   Init |

---
*Auto-generated from Component Fabric. Card: `web-blueprints-discoveries.yaml`*
*Last verified: 2026-03-04*
