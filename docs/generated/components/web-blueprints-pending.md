# pending

> Pending-updates registry blueprint — Watchtower UI for T-1268 B3.

**Type:** route | **Subsystem:** watchtower | **Location:** `web/blueprints/pending.py`

## What It Does

Split into pending vs resolved for display

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [pending](/docs/generated/web-templates-pending) | renders | Pending cross-project/cross-machine action registry, rendered by web/blueprints/pending.py from pending-updates.yaml. |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |

## Used By (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [__init__](/docs/generated/web-blueprints-__init__) | imported_by | Flask blueprint:   Init |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |

---
*Auto-generated from Component Fabric. Card: `web-blueprints-pending.yaml`*
*Last verified: 2026-04-23*
