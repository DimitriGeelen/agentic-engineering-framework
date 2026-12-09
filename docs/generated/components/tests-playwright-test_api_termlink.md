# test_api_termlink

> Playwright tests for TermLink sessions API (T-1025).

**Type:** script | **Subsystem:** tests-playwright | **Location:** `tests/playwright/test_api_termlink.py`

**Tags:** `playwright`, `test`

## What It Does

T-5638: these exercise the terminal itself; skipped with the reason while it is off.

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [conftest](/docs/generated/tests-playwright-conftest) | calls | Playwright test fixtures for Watchtower (T-969) |
| [terminal](/docs/generated/web-blueprints-terminal) | calls | Flask blueprint providing the interactive web terminal API with session creation, I/O, resize, and profile-based configuration |

---
*Auto-generated from Component Fabric. Card: `tests-playwright-test_api_termlink.yaml`*
*Last verified: 2026-04-07*
