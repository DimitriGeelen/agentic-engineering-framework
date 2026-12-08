# costs

> Watchtower /costs page — token usage dashboard with session table and project summary (T-802)

**Type:** route | **Subsystem:** watchtower | **Location:** `web/blueprints/costs.py`

## What It Does

## Dependencies (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [costs](/docs/generated/web-templates-costs) | renders | Jinja2 template for token usage dashboard — summary cards, breakdown bar, session table (T-802) |
| [context_tokens](/docs/generated/lib-context_tokens) | calls | Shared "how many tokens does THIS conversation currently hold" scan. |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [costs](/docs/generated/lib-costs) | calls | Token usage tracking from JSONL transcripts — parses Claude Code session data for cost reporting (T-801) |

## Used By (11)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [context_tokens](/docs/generated/lib-context_tokens) | called_by | Shared "how many tokens does THIS conversation currently hold" scan. |
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [core](/docs/generated/web-blueprints-core) | called_by | Flask blueprint: Core |
| [test_costs](/docs/generated/web-test_costs) | called_by | 24 pytest tests for costs blueprint — _fmt_tokens, _parse_session, _load_all_sessions, route (T-810) |
| [__init__](/docs/generated/web-blueprints-__init__) | imported_by | Flask blueprint:   Init |
| [core](/docs/generated/web-blueprints-core) | imported_by | Flask blueprint: Core |
| [test_costs](/docs/generated/web-test_costs) | imported_by | 24 pytest tests for costs blueprint — _fmt_tokens, _parse_session, _load_all_sessions, route (T-810) |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |
| [core](/docs/generated/web-blueprints-core) | registered_by | Flask blueprint: Core |
| [test_costs](/docs/generated/web-test_costs) | registered_by | 24 pytest tests for costs blueprint — _fmt_tokens, _parse_session, _load_all_sessions, route (T-810) |
| [test_costs](/docs/generated/tests-playwright-test_costs) | tested_by | Playwright tests for Costs page (T-981) |

## Related

### Tasks
- T-881: Upgrade consumer projects with T-879 xargs fix and T-880 init improvements

---
*Auto-generated from Component Fabric. Card: `web-blueprints-costs.yaml`*
*Last verified: 2026-04-03*
