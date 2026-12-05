# discoveries

> Jinja2 template rendering the discoveries page. Shows audit discovery results with pass/warn/fail indicators.

**Type:** template | **Subsystem:** watchtower-web-ui | **Location:** `web/templates/discoveries.html`

**Tags:** `web`, `template`, `watchtower`

## What It Does

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [discoveries](/docs/generated/web-blueprints-discoveries) | rendered-by | Flask blueprint serving /discoveries route. Displays audit discovery findings with WARN/FAIL status from cron and manual audits. |

## Used By (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [discoveries](/docs/generated/web-blueprints-discoveries) | rendered_by | Flask blueprint serving /discoveries route. Displays audit discovery findings with WARN/FAIL status from cron and manual audits. |

---
*Auto-generated from Component Fabric. Card: `web-templates-discoveries.yaml`*
*Last verified: 2026-03-04*
