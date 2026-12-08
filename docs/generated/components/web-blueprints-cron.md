# cron

> Watchtower cron blueprint: cron job status display — shows registered jobs, schedule, last run, active/paused state.

**Type:** route | **Subsystem:** watchtower | **Location:** `web/blueprints/cron.py`

## What It Does

Cron files managed by the framework

## Dependencies (8)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [cron](/docs/generated/web-templates-cron) | renders | Full page template: cron status — job table with schedule, last run, status indicators. |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [config](/docs/generated/web-config) | calls | Environment-based configuration for Watchtower. |
| [config](/docs/generated/web-config) | imports | Environment-based configuration for Watchtower. |
| [ollama_provider](/docs/generated/web-llm-ollama_provider) | calls | Ollama LLM provider — wraps the ollama Python library behind the LLMProvider interface (T-377) |
| [ollama_provider](/docs/generated/web-llm-ollama_provider) | imports | Ollama LLM provider — wraps the ollama Python library behind the LLMProvider interface (T-377) |

## Used By (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [test_api_cron_jobs](/docs/generated/tests-playwright-test_api_cron_jobs) | called_by | Playwright tests for cron job API endpoints (T-1033). |
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [__init__](/docs/generated/web-blueprints-__init__) | imported_by | Flask blueprint:   Init |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |
| [test_cron](/docs/generated/tests-playwright-test_cron) | tested_by | Playwright tests for Cron Registry page (T-986) |

---
*Auto-generated from Component Fabric. Card: `web-blueprints-cron.yaml`*
*Last verified: 2026-03-12*
