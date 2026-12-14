# approvals

> Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling.

**Type:** route | **Subsystem:** watchtower | **Location:** `web/blueprints/approvals.py`

## What It Does

T-1808: paused-dispatch surface — needs lib/ on the path so the helper imports cleanly.
T-2645 (832 G-004 sibling): lib/ is FRAMEWORK-owned — PROJECT_ROOT resolution broke
split-root consumers (masked here by the try/except fallback, feature silently dead).

## Dependencies (22)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [inception](/docs/generated/web-blueprints-inception) | calls | Blueprint 'inception' — routes: /inception |
| [tasks](/docs/generated/web-blueprints-tasks) | calls | Flask blueprint: Tasks |
| [approvals](/docs/generated/web-templates-approvals) | renders | Full page template: approvals queue — wrapper around _approvals_content partial with nav, filters, bulk actions. |
| [inception](/docs/generated/web-blueprints-inception) | registers | Blueprint 'inception' — routes: /inception |
| [tasks](/docs/generated/web-blueprints-tasks) | registers | Flask blueprint: Tasks |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [arcs](/docs/generated/web-blueprints-arcs) | calls | Watchtower /arcs (index) + /arcs/<id> (detail) blueprint — generic operator-facing arc surface. Reads .context/arcs/*.yaml registry + .context/working/arc-focus.yaml. Detail page shows constituent task table + section Arc Completion Discipline three-question check + fw arc close snippet for in-progress arcs. |
| [arcs](/docs/generated/web-blueprints-arcs) | registers | Watchtower /arcs (index) + /arcs/<id> (detail) blueprint — generic operator-facing arc surface. Reads .context/arcs/*.yaml registry + .context/working/arc-focus.yaml. Detail page shows constituent task table + section Arc Completion Discipline three-question check + fw arc close snippet for in-progress arcs. |
| [bvp](/docs/generated/web-blueprints-bvp) | calls | BVP scatter blueprint — T-1928 (arc-006, value-prioritisation, T-NEW-12a). |
| [bvp](/docs/generated/web-blueprints-bvp) | registers | BVP scatter blueprint — T-1928 (arc-006, value-prioritisation, T-NEW-12a). |
| [check-tier0](/docs/generated/agents-context-check-tier0) | calls | Tier 0 Enforcement Hook — PreToolUse gate for Bash tool |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [inception](/docs/generated/web-blueprints-inception) | imports | Blueprint 'inception' — routes: /inception |
| [tasks](/docs/generated/web-blueprints-tasks) | imports | Flask blueprint: Tasks |
| [arcs](/docs/generated/web-blueprints-arcs) | imports | Watchtower /arcs (index) + /arcs/<id> (detail) blueprint — generic operator-facing arc surface. Reads .context/arcs/*.yaml registry + .context/working/arc-focus.yaml. Detail page shows constituent task table + section Arc Completion Discipline three-question check + fw arc close snippet for in-progress arcs. |
| [bvp](/docs/generated/web-blueprints-bvp) | imports | BVP scatter blueprint — T-1928 (arc-006, value-prioritisation, T-NEW-12a). |
| [stop-driver](/docs/generated/agents-context-stop-driver) | calls | Stop hook — the continuous-run turn driver (T-3164, arc-012 S1). |
| [decided_unclosed](/docs/generated/lib-decided_unclosed) | calls | T-3175: inceptions that are DECIDED but still open — the queue nobody showed. |
| [app](/docs/generated/web-app) | calls | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [_approvals_content](/docs/generated/web-templates-_approvals_content) | renders | htmx partial: approvals content fragment — task list with AC checkboxes, loaded by htmx swap into approvals page. |
| [_continuous_halt](/docs/generated/web-templates-_continuous_halt) | renders | T-3200 — continuous-run brake. |

## Used By (19)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [test_api_approvals](/docs/generated/tests-playwright-test_api_approvals) | called_by | Playwright tests for approvals API endpoints (T-1031). |
| [test_inception](/docs/generated/tests-playwright-test_inception) | called_by | Playwright tests for Inception pages (T-970) |
| [test_approvals_blocked_arcs](/docs/generated/tests-web-test_approvals_blocked_arcs) | called_by | T-2986: an arc that meets the closure threshold but is not reviewable says so. |
| [test_approvals_origin](/docs/generated/tests-web-test_approvals_origin) | called_by | T-3078: /approvals must not assert an agent asked when none did. |
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [core](/docs/generated/web-blueprints-core) | called_by | Flask blueprint: Core |
| [shared](/docs/generated/web-shared) | called_by | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [test_inception](/docs/generated/tests-playwright-test_inception) | imported_by | Playwright tests for Inception pages (T-970) |
| [test_approvals_blocked_arcs](/docs/generated/tests-web-test_approvals_blocked_arcs) | imported_by | T-2986: an arc that meets the closure threshold but is not reviewable says so. |
| [test_approvals_origin](/docs/generated/tests-web-test_approvals_origin) | imported_by | T-3078: /approvals must not assert an agent asked when none did. |
| [__init__](/docs/generated/web-blueprints-__init__) | imported_by | Flask blueprint:   Init |
| [core](/docs/generated/web-blueprints-core) | imported_by | Flask blueprint: Core |
| [test_inception](/docs/generated/tests-playwright-test_inception) | registered_by | Playwright tests for Inception pages (T-970) |
| [test_approvals_blocked_arcs](/docs/generated/tests-web-test_approvals_blocked_arcs) | registered_by | T-2986: an arc that meets the closure threshold but is not reviewable says so. |
| [test_approvals_origin](/docs/generated/tests-web-test_approvals_origin) | registered_by | T-3078: /approvals must not assert an agent asked when none did. |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |
| [core](/docs/generated/web-blueprints-core) | registered_by | Flask blueprint: Core |
| [test_approvals](/docs/generated/tests-playwright-test_approvals) | tested_by | Playwright tests for Approvals page (T-981) |
| [approvals_close_ready_arcs](/docs/generated/tests-unit-approvals_close_ready_arcs) | tested_by | T-1961: _load_close_ready_arcs() filter logic. |

## Related

### Tasks
- T-846: Watchtower /approvals — add 'Complete All Ready' batch action for tasks with all ACs checked
- T-881: Upgrade consumer projects with T-879 xargs fix and T-880 init improvements

---
*Auto-generated from Component Fabric. Card: `web-blueprints-approvals.yaml`*
*Last verified: 2026-03-27*
