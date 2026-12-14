# settings

> Watchtower settings blueprint: framework configuration display — shows hooks, cron config, notification state.

**Type:** route | **Subsystem:** watchtower | **Location:** `web/blueprints/settings.py`

## What It Does

── arc-007 S1 (T-1988): appearance presets + per-user persistence ──────────
The 6 named presets from the arc headline mechanic. Each is a curated combo
over the S0 foundation axes (T-1991). Axis values MUST match foundations.css.

## Dependencies (16)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [settings](/docs/generated/web-templates-settings) | renders | Full page template: settings — hook configuration, notification state, framework paths. |
| [appearance](/docs/generated/web-templates-appearance) | renders | arc-007 S1 (T-1988): Appearance picker — 6 presets + foundation axes. Fragment (rendered inside _wrapper.html → base.html). |
| [config](/docs/generated/web-config) | calls | Environment-based configuration for Watchtower. |
| [secrets_store](/docs/generated/web-secrets_store) | calls | Encrypted API key storage for Watchtower. |
| [config](/docs/generated/web-config) | imports | Environment-based configuration for Watchtower. |
| [secrets_store](/docs/generated/web-secrets_store) | imports | Encrypted API key storage for Watchtower. |
| [ollama_provider](/docs/generated/web-llm-ollama_provider) | calls | Ollama LLM provider — wraps the ollama Python library behind the LLMProvider interface (T-377) |
| [manager](/docs/generated/web-llm-manager) | calls | LLM provider manager — registration, active-provider selection, hot-switching and failover between Ollama and OpenRouter (T-377) |
| [openrouter_provider](/docs/generated/web-llm-openrouter_provider) | calls | OpenRouter LLM provider — OpenAI-compatible API client behind the LLMProvider interface (T-377) |
| [ollama_provider](/docs/generated/web-llm-ollama_provider) | imports | Ollama LLM provider — wraps the ollama Python library behind the LLMProvider interface (T-377) |
| [manager](/docs/generated/web-llm-manager) | imports | LLM provider manager — registration, active-provider selection, hot-switching and failover between Ollama and OpenRouter (T-377) |
| [openrouter_provider](/docs/generated/web-llm-openrouter_provider) | imports | OpenRouter LLM provider — OpenAI-compatible API client behind the LLMProvider interface (T-377) |
| [_star](/docs/generated/web-templates-_star) | renders | Pin/unpin toggle for the current page (T-2010, arc-007 S2c). Rendered in the breadcrumb bar (_breadcrumb.html) only when the page is a pinnable nav destination (wt_pinnable set; None on home/detail/off-nav pages → no toggle). |
| [_pins](/docs/generated/web-templates-_pins) | renders | Pinned-pages strip in the top nav (T-2010, arc-007 S2c). |

## Used By (12)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [test_settings_models](/docs/generated/tests-playwright-test_settings_models) | called_by | Playwright tests for settings models endpoint (T-1025). |
| [test_nav_layout_polish](/docs/generated/tests-unit-test_nav_layout_polish) | called_by | T-2033: arc-007 nav-layout polish — static guards for the sidebar/rail fixes. |
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [shared](/docs/generated/web-shared) | called_by | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [test_nav_layout_polish](/docs/generated/tests-unit-test_nav_layout_polish) | imported_by | T-2033: arc-007 nav-layout polish — static guards for the sidebar/rail fixes. |
| [__init__](/docs/generated/web-blueprints-__init__) | imported_by | Flask blueprint:   Init |
| [shared](/docs/generated/web-shared) | imported_by | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [test_nav_layout_polish](/docs/generated/tests-unit-test_nav_layout_polish) | registered_by | T-2033: arc-007 nav-layout polish — static guards for the sidebar/rail fixes. |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |
| [shared](/docs/generated/web-shared) | registered_by | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [test_settings](/docs/generated/tests-playwright-test_settings) | tested_by | Playwright tests for Settings page (T-987) |
| [test_render_surface_gate](/docs/generated/tests-unit-test_render_surface_gate) | tested_by | T-1766 — render-surface Human-AC gate (P-013). |

---
*Auto-generated from Component Fabric. Card: `web-blueprints-settings.yaml`*
*Last verified: 2026-03-09*
