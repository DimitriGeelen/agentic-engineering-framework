# test_terminal

> Playwright tests for Terminal page (T-970)

**Type:** script | **Subsystem:** testing | **Location:** `tests/playwright/test_terminal.py`

## What It Does

T-5638: these exercise the terminal itself; skipped with the reason while it is off.

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [terminal](/docs/generated/web-blueprints-terminal) | tests | Flask blueprint providing the interactive web terminal API with session creation, I/O, resize, and profile-based configuration |
| [target](/docs/generated/tests-playwright-target) | imports | The one place the Playwright suite decides what it is talking to (T-2784). |

## Related

### Tasks
- T-970: 5 initial Playwright regression tests — terminal, inception, tasks, fabric, search (T-968 Phase 2)
- T-980: Terminal session profile selector in Watchtower UI

---
*Auto-generated from Component Fabric. Card: `tests-playwright-test_terminal.yaml`*
*Last verified: 2026-04-06*
