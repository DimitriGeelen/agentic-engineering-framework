# sessions

> Flask blueprint that renders the terminal session management page listing active and historical sessions

**Type:** route | **Subsystem:** watchtower | **Location:** `web/blueprints/sessions.py`

## What It Does

## Dependencies (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [registry](/docs/generated/web-terminal-registry) | calls | Provides CRUD operations and YAML file persistence for terminal session records stored in .context/sessions/ |
| [sessions](/docs/generated/web-templates-sessions) | renders | Jinja2 template rendering the sessions management page with session cards showing provider, status, and metadata |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [registry](/docs/generated/web-terminal-registry) | imports | Provides CRUD operations and YAML file persistence for terminal session records stored in .context/sessions/ |

## Used By (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [__init__](/docs/generated/web-blueprints-__init__) | imported_by | Flask blueprint:   Init |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |
| [test_sessions](/docs/generated/tests-playwright-test_sessions) | tested_by | Playwright tests for Sessions page (T-983) |

## Related

### Tasks
- T-983: Watchtower sessions page — list active terminal sessions with status and controls

---
*Auto-generated from Component Fabric. Card: `web-blueprints-sessions.yaml`*
*Last verified: 2026-04-06*
