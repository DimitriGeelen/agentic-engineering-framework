# test_inception

> Playwright tests for Inception pages (T-970)

**Type:** script | **Subsystem:** testing | **Location:** `tests/playwright/test_inception.py`

## What It Does

Should have inception task cards or table rows

## Dependencies (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [inception](/docs/generated/web-blueprints-inception) | tests | Blueprint 'inception' — routes: /inception |
| [approvals](/docs/generated/web-blueprints-approvals) | calls | Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling. |
| [approvals](/docs/generated/web-blueprints-approvals) | registers | Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling. |
| [target](/docs/generated/tests-playwright-target) | imports | The one place the Playwright suite decides what it is talking to (T-2784). |
| [approvals](/docs/generated/web-blueprints-approvals) | imports | Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling. |

## Related

### Tasks
- T-970: 5 initial Playwright regression tests — terminal, inception, tasks, fabric, search (T-968 Phase 2)

---
*Auto-generated from Component Fabric. Card: `tests-playwright-test_inception.yaml`*
*Last verified: 2026-04-06*
