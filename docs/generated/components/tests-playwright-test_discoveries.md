# test_discoveries

> Playwright tests for Discoveries dashboard (T-987)

**Type:** script | **Subsystem:** tests-playwright | **Location:** `tests/playwright/test_discoveries.py`

## What It Does

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [discoveries](/docs/generated/web-blueprints-discoveries) | tests | Flask blueprint serving /discoveries route. Displays audit discovery findings with WARN/FAIL status from cron and manual audits. |
| [target](/docs/generated/tests-playwright-target) | imports | The one place the Playwright suite decides what it is talking to (T-2784). |

## Related

### Tasks
- T-987: Playwright tests for remaining pages — discoveries, docs, settings

---
*Auto-generated from Component Fabric. Card: `tests-playwright-test_discoveries.yaml`*
*Last verified: 2026-04-07*
