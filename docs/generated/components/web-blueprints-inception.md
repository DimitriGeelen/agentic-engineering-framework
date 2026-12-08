# inception

> Blueprint 'inception' — routes: /inception

**Type:** route | **Subsystem:** watchtower | **Location:** `web/blueprints/inception.py`

## What It Does

Ensure blank line before lists so markdown parser recognizes them

### Framework Reference

When the active task has `workflow_type: inception`:
1. **State the phase** — Say "This is an inception/exploration task" before doing any work
2. **Present the filled template** for review before executing any spikes or prototypes
   - **The recommendation reads `EXPLORING` while you explore (T-5226).** File with a rationale and no verdict (`fw inception start "<question>" --rationale "…"`); agent filings default to `EXPLORING`, meaning *not ready for decision*. While it reads EXPLORING, `fw task review`, `fw task review-batch` and `fw inception decide` refuse the inception, and the Watchtowe

*(truncated — see CLAUDE.md for full section)*

## Dependencies (10)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [inception](/docs/generated/web-templates-inception) | renders | Watchtower UI page: Inception |
| [inception_detail](/docs/generated/web-templates-inception_detail) | renders | Watchtower UI page: Inception Detail |
| [assumptions](/docs/generated/web-templates-assumptions) | renders | Watchtower UI page: Assumptions |
| [subprocess_utils](/docs/generated/web-subprocess_utils) | calls | Consistent subprocess execution for git and fw commands. Provides run_git_command() and run_fw_command() with standardized timeouts, encoding, and error handling. |
| [assumptions](/docs/generated/context-project-assumptions) | calls | Project assumption register. Tracks assumptions made during inception and build tasks, with validation status and evidence. |
| [inception](/docs/generated/lib-inception) | calls | fw inception - Inception phase workflow |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [subprocess_utils](/docs/generated/web-subprocess_utils) | imports | Consistent subprocess execution for git and fw commands. Provides run_git_command() and run_fw_command() with standardized timeouts, encoding, and error handling. |
| [decided_unclosed](/docs/generated/lib-decided_unclosed) | calls | T-3175: inceptions that are DECIDED but still open — the queue nobody showed. |

## Used By (18)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [test_api_inception](/docs/generated/tests-playwright-test_api_inception) | called_by | Playwright tests for inception API endpoints (T-1031). |
| [test_inception_close_card](/docs/generated/tests-unit-test_inception_close_card) | called_by | T-3180: a decided inception must have a way to close it. |
| [app](/docs/generated/web-app) | called_by | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [approvals](/docs/generated/web-blueprints-approvals) | called_by | Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling. |
| [review](/docs/generated/web-blueprints-review) | called_by | Watchtower review blueprint: task review page — shows ACs, research artifacts, recommendation, approval actions. |
| [test_inception_close_card](/docs/generated/tests-unit-test_inception_close_card) | imported_by | T-3180: a decided inception must have a way to close it. |
| [test_inception_commit_rename_paths](/docs/generated/tests-unit-test_inception_commit_rename_paths) | imported_by | T-2864 — the Watchtower decision commit must stage BOTH sides of a rename. |
| [test_inception_decide_hardening](/docs/generated/tests-web-test_inception_decide_hardening) | imported_by | T-1470: Watchtower /inception/decide hardens against side-effect failure. |
| [__init__](/docs/generated/web-blueprints-__init__) | imported_by | Flask blueprint:   Init |
| [approvals](/docs/generated/web-blueprints-approvals) | imported_by | Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling. |
| [review](/docs/generated/web-blueprints-review) | imported_by | Watchtower review blueprint: task review page — shows ACs, research artifacts, recommendation, approval actions. |
| [test_inception_close_card](/docs/generated/tests-unit-test_inception_close_card) | registered_by | T-3180: a decided inception must have a way to close it. |
| [app](/docs/generated/web-app) | registered_by | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |
| [approvals](/docs/generated/web-blueprints-approvals) | registered_by | Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling. |
| [review](/docs/generated/web-blueprints-review) | registered_by | Watchtower review blueprint: task review page — shows ACs, research artifacts, recommendation, approval actions. |
| [test_inception](/docs/generated/tests-playwright-test_inception) | tested_by | Playwright tests for Inception pages (T-970) |

## Related

### Tasks
- T-959: Batch inception review page in Watchtower — surface pending go/no-go decisions with summaries (T-954 Phase 3a)

---
*Auto-generated from Component Fabric. Card: `web-blueprints-inception.yaml`*
*Last verified: 2026-02-20*
