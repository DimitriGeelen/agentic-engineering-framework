# config

> Watchtower /config page — show all FW_* settings with current values and sources

**Type:** template | **Subsystem:** watchtower | **Location:** `web/templates/config.html`

## What It Does

### Framework Reference

4-tier resolution: explicit CLI flag > `FW_*` env var > `.framework.yaml` > hardcoded default. Persistent per-project config: `fw config set KEY VALUE` writes to `.framework.yaml`.

Agent-relevant settings:
- `FW_CONTEXT_WINDOW` (registry default 800000; **this project: 975000**) — budget enforcement ceiling. Every band in §Context Budget Management is a percentage of it.
- `FW_PORT` (3000) — Watchtower listen port (also resolved via triple-file; see Watchtower Port section)
- `FW_SAFE_MODE` (0) — bypass task gate (escape hatch). **Must be set on the Claude
  process itself, not as a command p

*(truncated — see CLAUDE.md for full section)*

## Dependencies (6)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [config](/docs/generated/web-blueprints-config) | renders | Flask blueprint that renders the configuration settings page showing all framework settings with current values and resolution sources |
| [config](/docs/generated/lib-config) | reads | Resolves framework configuration values using 3-tier precedence — explicit argument, FW_* environment variable, then hardcoded default |
| [base](/docs/generated/web-templates-base) | renders | Template: {{ page_title \| default("Watchtower") }} — Agentic Engineering Framework |
| [config](/docs/generated/lib-config) | imports | Resolves framework configuration values using 3-tier precedence — explicit argument, FW_* environment variable, then hardcoded default |
| [config](/docs/generated/web-blueprints-config) | imports | Flask blueprint that renders the configuration settings page showing all framework settings with current values and resolution sources |
| [base](/docs/generated/web-templates-base) | imports | Template: {{ page_title \| default("Watchtower") }} — Agentic Engineering Framework |

## Used By (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [config](/docs/generated/web-blueprints-config) | rendered_by | Flask blueprint that renders the configuration settings page showing all framework settings with current values and resolution sources |

## Related

### Tasks
- T-819: Build lib/config.sh — 3-tier config resolution for framework settings
- T-881: Upgrade consumer projects with T-879 xargs fix and T-880 init improvements
- T-895: Update Watchtower config page template for .framework.yaml source
- T-901: Add project info section to Watchtower /config page

---
*Auto-generated from Component Fabric. Card: `web-templates-config.yaml`*
*Last verified: 2026-04-04*
