# ask

> LLM-assisted Q&A for Watchtower search.

**Type:** script | **Subsystem:** watchtower | **Location:** `web/ask.py`

## What It Does

Model management (T-258, T-262, T-273: config-driven, T-377: provider-aware)

### Framework Reference

### File Structure

```
.tasks/
  active/      # In-progress tasks (e.g., T-042-add-oauth.md)
  completed/   # Finished tasks
  templates/   # Task templates by workflow type
```

### Task File Format

Tasks are Markdown with YAML frontmatter. Use `default.md` as template.

**Required frontmatter fields:**
- `id`, `name`, `description`, `status`, `workflow_type`, `horizon`, `owner`, `created`, `last_update`

*(truncated — see CLAUDE.md for full section)*

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [config](/docs/generated/web-config) | calls | Environment-based configuration for Watchtower. |
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [config](/docs/generated/web-config) | imports | Environment-based configuration for Watchtower. |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |

## Used By (10)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [learnings-route](/docs/generated/learnings-route) | called_by | Serve the /learnings page showing all project learnings, patterns, and practices. |
| [ask-py](/docs/generated/lib-ask-py) | called_by | Python implementation of fw ask subcommand (sibling of lib/ask.sh) |
| [api](/docs/generated/web-blueprints-api) | called_by | Watchtower API blueprint: JSON endpoints for AJAX/htmx — task data, metrics, approval actions. |
| [discovery_blueprint](/docs/generated/web-blueprints-discovery) | called_by | Watchtower discovery page — decisions, learnings, gaps, search, graduation |
| [ollama_provider](/docs/generated/web-llm-ollama_provider) | called_by | Ollama LLM provider — wraps the ollama Python library behind the LLMProvider interface (T-377) |
| [learnings-route](/docs/generated/learnings-route) | imported_by | Serve the /learnings page showing all project learnings, patterns, and practices. |
| [ask-py](/docs/generated/lib-ask-py) | imported_by | Python implementation of fw ask subcommand (sibling of lib/ask.sh) |
| [api](/docs/generated/web-blueprints-api) | imported_by | Watchtower API blueprint: JSON endpoints for AJAX/htmx — task data, metrics, approval actions. |
| [discovery_blueprint](/docs/generated/web-blueprints-discovery) | imported_by | Watchtower discovery page — decisions, learnings, gaps, search, graduation |
| [fabric_watch_pattern_fitness](/docs/generated/tests-unit-fabric_watch_pattern_fitness) | tested_by | T-2737 — the watch file is the denominator of every fabric coverage check, and nothing verified it fits the project `fw context init` stamped it into. |

---
*Auto-generated from Component Fabric. Card: `web-ask.yaml`*
*Last verified: 2026-09-03*
