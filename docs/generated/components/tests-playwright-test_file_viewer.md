# test_file_viewer

> Playwright tests for /file/<path> viewer endpoint (T-1025).

**Type:** script | **Subsystem:** tests-playwright | **Location:** `tests/playwright/test_file_viewer.py`

**Tags:** `playwright`, `test`

## What It Does

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [conftest](/docs/generated/tests-playwright-conftest) | calls | Playwright test fixtures for Watchtower (T-969) |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [target](/docs/generated/tests-playwright-target) | imports | The one place the Playwright suite decides what it is talking to (T-2784). |

---
*Auto-generated from Component Fabric. Card: `tests-playwright-test_file_viewer.yaml`*
*Last verified: 2026-04-07*
