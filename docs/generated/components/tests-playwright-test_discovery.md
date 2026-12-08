# test_discovery

> Playwright tests for Discovery pages — learnings, decisions, gaps (T-986)

**Type:** script | **Subsystem:** tests-playwright | **Location:** `tests/playwright/test_discovery.py`

## What It Does

Should have at least some learning references (L-XXX or task refs)

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [discoveries](/docs/generated/web-blueprints-discoveries) | tests | Flask blueprint serving /discoveries route. Displays audit discovery findings with WARN/FAIL status from cron and manual audits. |
| [target](/docs/generated/tests-playwright-target) | imports | The one place the Playwright suite decides what it is talking to (T-2784). |

## Related

### Tasks
- T-986: Playwright tests for untested Watchtower pages — discovery, metrics, quality, enforcement, risks, cron, core

---
*Auto-generated from Component Fabric. Card: `tests-playwright-test_discovery.yaml`*
*Last verified: 2026-04-07*
