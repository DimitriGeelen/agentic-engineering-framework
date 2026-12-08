# test_review

> Playwright tests for Review page (T-970, T-982)

**Type:** script | **Subsystem:** testing | **Location:** `tests/playwright/test_review.py`

## What It Does

Find a task ID from the tasks page to test review

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [review](/docs/generated/web-blueprints-review) | tests | Watchtower review blueprint: task review page — shows ACs, research artifacts, recommendation, approval actions. |
| [target](/docs/generated/tests-playwright-target) | imports | The one place the Playwright suite decides what it is talking to (T-2784). |

## Related

### Tasks
- T-970: 5 initial Playwright regression tests — terminal, inception, tasks, fabric, search (T-968 Phase 2)
- T-982: Deduplicate approvals Playwright tests (T-981 follow-up)

---
*Auto-generated from Component Fabric. Card: `tests-playwright-test_review.yaml`*
*Last verified: 2026-04-06*
