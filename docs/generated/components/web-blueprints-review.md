# review

> Watchtower review blueprint: task review page — shows ACs, research artifacts, recommendation, approval actions.

**Type:** route | **Subsystem:** watchtower | **Location:** `web/blueprints/review.py`

## What It Does

T-1810: paused-dispatch helpers live in lib/ (CLI parity with `fw pause list`).
T-2645 (832 G-004): lib/ is FRAMEWORK-owned — resolving it via PROJECT_ROOT
500s every /review page in split-root consumers (roots coincide only here).

### Framework Reference

When agent ACs are complete and human ACs remain:

1. **Write your recommendation into the task file** — Add a `## Recommendation` section (Watchtower reads this) with:
   - **Recommendation:** GO / NO-GO / DEFER
   - **Rationale:** Why (cite evidence: what was fixed, what was proven, what remains)
   - **Evidence:** Bullet list of concrete proof (test results, file paths, metrics)
   You are the advisory. The human is the decision-maker. Never present a blank decision for them to fill in — always tell them what you recommend and why.
   For an inception, this is the step that replaces `EXPLOR

*(truncated — see CLAUDE.md for full section)*

## Dependencies (13)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [tasks](/docs/generated/web-blueprints-tasks) | calls | Flask blueprint: Tasks |
| [tasks](/docs/generated/web-blueprints-tasks) | registers | Flask blueprint: Tasks |
| [inception](/docs/generated/web-blueprints-inception) | calls | Blueprint 'inception' — routes: /inception |
| [inception](/docs/generated/web-blueprints-inception) | registers | Blueprint 'inception' — routes: /inception |
| [review](/docs/generated/lib-review) | calls | fw task review helper: emit Watchtower URL, QR code, and research artifact links for human review presentation. |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [tasks](/docs/generated/web-blueprints-tasks) | imports | Flask blueprint: Tasks |
| [inception](/docs/generated/web-blueprints-inception) | imports | Blueprint 'inception' — routes: /inception |
| [_review_error](/docs/generated/web-templates-_review_error) | renders | htmx partial: review error message — displayed when task review action fails (task not found, validation error). |
| [_review_error](/docs/generated/web-templates-_review_error) | imports | htmx partial: review error message — displayed when task review action fails (task not found, validation error). |
| [review](/docs/generated/web-templates-review) | renders | Full page template: task review — recommendation, evidence, AC list, approval/reject actions. |
| [_review_acs](/docs/generated/web-templates-_review_acs) | renders | htmx partial: acceptance criteria list — renders agent/human AC sections with checkboxes for review page. |

## Used By (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [test_review_acs](/docs/generated/tests-playwright-test_review_acs) | called_by | Playwright tests for /review/<task_id>/acs fragment endpoint (T-1026). |
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [__init__](/docs/generated/web-blueprints-__init__) | imported_by | Flask blueprint:   Init |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |
| [test_review](/docs/generated/tests-playwright-test_review) | tested_by | Playwright tests for Review page (T-970, T-982) |

---
*Auto-generated from Component Fabric. Card: `web-blueprints-review.yaml`*
*Last verified: 2026-03-28*
