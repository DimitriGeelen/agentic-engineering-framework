# _wrapper

> Base layout wrapper: nav, header, footer, htmx/CSS includes

**Type:** fragment | **Subsystem:** watchtower | **Location:** `web/templates/_wrapper.html`

## What It Does

## Dependencies (6)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [base](/docs/generated/web-templates-base) | extends | Template: {{ page_title \| default("Watchtower") }} — Agentic Engineering Framework |
| [_breadcrumb](/docs/generated/web-templates-_breadcrumb) | includes | Breadcrumb trail (T-2009, arc-007 S2b). Rendered inside #content (full loads via _wrapper.html, htmx loads via render_page prepend) so it stays fresh on every navigation. |
| [docs_detail](/docs/generated/web-templates-docs_detail) | wraps | Full page template: document detail — renders markdown file content with breadcrumbs and navigation. |
| [docs_index](/docs/generated/web-templates-docs_index) | wraps | Full page template: document index — lists docs/reports/ and docs/articles/ files with last-modified dates. |
| [feedback_analytics](/docs/generated/web-templates-feedback_analytics) | wraps | Jinja2 template for feedback analytics page. Displays handover quality feedback trends and session statistics. |
| [settings](/docs/generated/web-templates-settings) | wraps | Full page template: settings — hook configuration, notification state, framework paths. |

## Used By (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [app](/docs/generated/web-app) | rendered_by | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [shared](/docs/generated/web-shared) | rendered_by | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |

---
*Auto-generated from Component Fabric. Card: `web-templates-_wrapper.yaml`*
*Last verified: 2026-02-20*
