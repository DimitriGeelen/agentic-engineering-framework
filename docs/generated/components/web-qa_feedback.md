# qa_feedback

> Q&A feedback storage — SQLite-backed thumbs up/down tracking (T-267).

**Type:** script | **Subsystem:** watchtower | **Location:** `web/qa_feedback.py`

## What It Does

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |

## Used By (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [learnings-route](/docs/generated/learnings-route) | called_by | Serve the /learnings page showing all project learnings, patterns, and practices. |
| [discovery_blueprint](/docs/generated/web-blueprints-discovery) | called_by | Watchtower discovery page — decisions, learnings, gaps, search, graduation |
| [learnings-route](/docs/generated/learnings-route) | imported_by | Serve the /learnings page showing all project learnings, patterns, and practices. |
| [discovery_blueprint](/docs/generated/web-blueprints-discovery) | imported_by | Watchtower discovery page — decisions, learnings, gaps, search, graduation |

---
*Auto-generated from Component Fabric. Card: `web-qa_feedback.yaml`*
*Last verified: 2026-09-03*
