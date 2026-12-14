# shared

> Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering)

**Type:** library | **Subsystem:** watchtower | **Location:** `web/shared.py`

**Tags:** `flask`, `web-ui`, `shared`, `navigation`

## What It Does

Path resolution

## Dependencies (15)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [docs](/docs/generated/web-blueprints-docs) | calls | Watchtower docs blueprint: file viewer for docs/reports/ and docs/articles/ — renders markdown with syntax highlighting. |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [settings](/docs/generated/web-blueprints-settings) | calls | Watchtower settings blueprint: framework configuration display — shows hooks, cron config, notification state. |
| [settings](/docs/generated/web-blueprints-settings) | registers | Watchtower settings blueprint: framework configuration display — shows hooks, cron config, notification state. |
| [recommendation_claims](/docs/generated/lib-reviewer-recommendation_claims) | calls | T-100187: Recommendation-claims validator (T-100186 GO slice A). |
| [bvp](/docs/generated/web-blueprints-bvp) | calls | BVP scatter blueprint — T-1928 (arc-006, value-prioritisation, T-NEW-12a). |
| [approvals](/docs/generated/web-blueprints-approvals) | calls | Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling. |
| [timeline](/docs/generated/web-blueprints-timeline) | calls | Blueprint 'timeline' — routes: /timeline |
| [search_utils](/docs/generated/web-search_utils) | calls | Watchtower search utilities: full-text search across tasks, learnings, decisions for the search page. |
| [cockpit](/docs/generated/web-blueprints-cockpit) | calls | Flask blueprint: Cockpit |
| [static_scan](/docs/generated/lib-reviewer-static_scan) | calls | Static-scan reviewer (T-1443 v1.0 → v1.5). |
| [settings](/docs/generated/web-blueprints-settings) | imports | Watchtower settings blueprint: framework configuration display — shows hooks, cron config, notification state. |
| [inception-readiness](/docs/generated/lib-inception-readiness) | calls | lib/inception-readiness.sh — SHARED decision-readiness predicates for inception tasks. |
| [_breadcrumb](/docs/generated/web-templates-_breadcrumb) | renders | Breadcrumb trail (T-2009, arc-007 S2b). Rendered inside #content (full loads via _wrapper.html, htmx loads via render_page prepend) so it stays fresh on every navigation. |
| [_wrapper](/docs/generated/web-templates-_wrapper) | renders | Base layout wrapper: nav, header, footer, htmx/CSS includes |

## Used By (126)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [learnings-route](/docs/generated/learnings-route) | called_by | Serve the /learnings page showing all project learnings, patterns, and practices. |
| [enrich](/docs/generated/agents-fabric-lib-enrich) | called_by | Fabric enrichment engine — auto-detect dependency edges from source analysis. |
| [test_ac_field_render_safety](/docs/generated/tests-unit-test_ac_field_render_safety) | called_by | T-3369: AC field rendering — escaped input, un-escaped output. |
| [test_arcs_membership_cached](/docs/generated/tests-unit-test_arcs_membership_cached) | called_by | T-2774: /arcs constituent resolution must not re-scan the corpus per arc. |
| [test_breadcrumb](/docs/generated/tests-unit-test_breadcrumb) | called_by | T-2009 (arc-007 S2b): path-derived breadcrumb guard. |
| [test_command_palette](/docs/generated/tests-unit-test_command_palette) | called_by | T-2012 (arc-007 S6a): command-palette jump-list contract (server side). |
| [test_file_route_extensions](/docs/generated/tests-unit-test_file_route_extensions) | called_by | T-1764: Regression tests for the /file/<path> route. |
| [test_frontmatter_loader_equivalence](/docs/generated/tests-unit-test_frontmatter_loader_equivalence) | called_by | T-2774: the fast YAML loader must parse identically to the pure-Python one. |
| [test_nav_subsections](/docs/generated/tests-unit-test_nav_subsections) | called_by | T-2008 (arc-007 S2a): nav IA regroup + Govern sub-grouping guard. |
| [test_orchestrator_workflow_coverage](/docs/generated/tests-unit-test_orchestrator_workflow_coverage) | called_by | T-1799: /orchestrator surfaces Workflow coverage panel. |
| [test_project_root_discovery](/docs/generated/tests-unit-test_project_root_discovery) | called_by | T-1747 / G-069 — Regression tests for web.shared._discover_project_root. |
| [test_render_page_guard](/docs/generated/tests-unit-test_render_page_guard) | called_by | T-1899: render_page() runtime guard refuses templates that extend base.html. |
| [app](/docs/generated/web-app) | called_by | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [ask](/docs/generated/web-ask) | called_by | LLM-assisted Q&A for Watchtower search. |
| [api](/docs/generated/web-blueprints-api) | called_by | Watchtower API blueprint: JSON endpoints for AJAX/htmx — task data, metrics, approval actions. |
| [approvals](/docs/generated/web-blueprints-approvals) | called_by | Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling. |
| [arcs](/docs/generated/web-blueprints-arcs) | called_by | Watchtower /arcs (index) + /arcs/<id> (detail) blueprint — generic operator-facing arc surface. Reads .context/arcs/*.yaml registry + .context/working/arc-focus.yaml. Detail page shows constituent task table + section Arc Completion Discipline three-question check + fw arc close snippet for in-progress arcs. |
| [bvp](/docs/generated/web-blueprints-bvp) | called_by | BVP scatter blueprint — T-1928 (arc-006, value-prioritisation, T-NEW-12a). |
| [cockpit](/docs/generated/web-blueprints-cockpit) | called_by | Flask blueprint: Cockpit |
| [config](/docs/generated/web-blueprints-config) | called_by | Flask blueprint that renders the configuration settings page showing all framework settings with current values and resolution sources |
| [core](/docs/generated/web-blueprints-core) | called_by | Flask blueprint: Core |
| [costs](/docs/generated/web-blueprints-costs) | called_by | Watchtower /costs page — token usage dashboard with session table and project summary (T-802) |
| [cron](/docs/generated/web-blueprints-cron) | called_by | Watchtower cron blueprint: cron job status display — shows registered jobs, schedule, last run, active/paused state. |
| [designer](/docs/generated/web-blueprints-designer) | called_by | Designer blueprint — serves the pinned Workflow Designer build (T-2521). |
| [designer_api](/docs/generated/web-blueprints-designer_api) | called_by | Designer gallery-server API (T-2529) — the ``/api/*`` endpoints that 832's shipped 0.2.0 Workflow Designer client already calls. |
| [discoveries](/docs/generated/web-blueprints-discoveries) | called_by | Flask blueprint serving /discoveries route. Displays audit discovery findings with WARN/FAIL status from cron and manual audits. |
| [discovery_blueprint](/docs/generated/web-blueprints-discovery) | called_by | Watchtower discovery page — decisions, learnings, gaps, search, graduation |
| [docs](/docs/generated/web-blueprints-docs) | called_by | Watchtower docs blueprint: file viewer for docs/reports/ and docs/articles/ — renders markdown with syntax highlighting. |
| [embeddings](/docs/generated/web-blueprints-embeddings) | called_by | Embeddings blueprint — the recall substrate's own instrument panel (T-1719 A4). |
| [enforcement](/docs/generated/web-blueprints-enforcement) | called_by | Flask blueprint: Enforcement |
| [escalation](/docs/generated/web-blueprints-escalation) | called_by | Escalation drift blueprint — G-019 Layer C surface (T-1595). |
| [fabric](/docs/generated/web-blueprints-fabric) | called_by | Flask blueprint: Fabric |
| [fleet](/docs/generated/web-blueprints-fleet) | called_by | Fleet blueprint — operational dashboard for termlink fleet health (T-1103, T-1107). |
| [hooks](/docs/generated/web-blueprints-hooks) | called_by | T-1632 (B-3c of T-1626) — Watchtower /hooks page. |
| [inception](/docs/generated/web-blueprints-inception) | called_by | Blueprint 'inception' — routes: /inception |
| [metrics](/docs/generated/web-blueprints-metrics) | called_by | Flask blueprint: Metrics |
| [orchestrator](/docs/generated/web-blueprints-orchestrator) | called_by | T-1647 (W10 #2 of T-1641 Arc C) — Watchtower /orchestrator page. |
| [pending](/docs/generated/web-blueprints-pending) | called_by | Pending-updates registry blueprint — Watchtower UI for T-1268 B3. |
| [prompts](/docs/generated/web-blueprints-prompts) | called_by | Prompts blueprint — reusable agent-prompt register UI (T-1283 B3). |
| [quality](/docs/generated/web-blueprints-quality) | called_by | Flask blueprint: Quality |
| [review](/docs/generated/web-blueprints-review) | called_by | Watchtower review blueprint: task review page — shows ACs, research artifacts, recommendation, approval actions. |
| [reviewer](/docs/generated/web-blueprints-reviewer) | called_by | Reviewer blueprint — machine-reviewer system state (T-1443 v1.5a). |
| [risks](/docs/generated/web-blueprints-risks) | called_by | Flask blueprint 'risks' serving routes: /risks |
| [session](/docs/generated/web-blueprints-session) | called_by | Flask blueprint: Session |
| [sessions](/docs/generated/web-blueprints-sessions) | called_by | Flask blueprint that renders the terminal session management page listing active and historical sessions |
| [settings](/docs/generated/web-blueprints-settings) | called_by | Watchtower settings blueprint: framework configuration display — shows hooks, cron config, notification state. |
| [tasks](/docs/generated/web-blueprints-tasks) | called_by | Flask blueprint: Tasks |
| [terminal](/docs/generated/web-blueprints-terminal) | called_by | Flask blueprint providing the interactive web terminal API with session creation, I/O, resize, and profile-based configuration |
| [timeline](/docs/generated/web-blueprints-timeline) | called_by | Blueprint 'timeline' — routes: /timeline |
| [context_loader](/docs/generated/web-context_loader) | called_by | Centralized YAML loading for context project files (learnings, patterns, decisions, practices, concerns, directives). Replaces duplicated try/except blocks across blueprints. Uses shared.load_yaml() for error collection. |
| [embeddings](/docs/generated/web-embeddings) | called_by | sqlite-vec semantic search — embeds framework knowledge files (874 docs) using all-MiniLM-L6-v2, provides semantic + hybrid (RRF) search |
| [manager](/docs/generated/web-llm-manager) | called_by | LLM provider manager — registration, active-provider selection, hot-switching and failover between Ollama and OpenRouter (T-377) |
| [metrics_history](/docs/generated/web-metrics_history) | called_by | Metrics history — read and query time-series audit data. |
| [qa_feedback](/docs/generated/web-qa_feedback) | called_by | Q&A feedback storage — SQLite-backed thumbs up/down tracking (T-267). |
| [search](/docs/generated/web-search) | called_by | Tantivy BM25 full-text search engine — indexes all YAML/Markdown files, provides ranked search with snippets |
| [search_utils](/docs/generated/web-search_utils) | called_by | Watchtower search utilities: full-text search across tasks, learnings, decisions for the search page. |
| [secrets_store](/docs/generated/web-secrets_store) | called_by | Encrypted API key storage for Watchtower. |
| [subprocess_utils](/docs/generated/web-subprocess_utils) | called_by | Consistent subprocess execution for git and fw commands. Provides run_git_command() and run_fw_command() with standardized timeouts, encoding, and error handling. |
| [test_app](/docs/generated/web-test_app) | called_by | Test suite for the Watchtower web UI. |
| [scanner](/docs/generated/web-watchtower-scanner) | called_by | Watchtower scan engine — reads project state (AUTHORITY tier) and writes structured YAML scan output |
| [learnings-route](/docs/generated/learnings-route) | imported_by | Serve the /learnings page showing all project learnings, patterns, and practices. |
| [test_arc_membership_web_surfaces](/docs/generated/tests-unit-test_arc_membership_web_surfaces) | imported_by | T-1879 (T-NEW-14): silent-corpus #2 sweep — web surfaces must read both `arc_id:` frontmatter (T-1849 canonical, T-1850 migrated) AND legacy `arc:<slug>` tag. |
| [test_arcs_routes](/docs/generated/tests-unit-test_arcs_routes) | imported_by | Unit tests for /arcs and /arcs/<id> routes (T-1662) — Flask test_client pins index empty/populated, detail in-progress with three-question check, detail closed without check, 404 for unregistered, missing-task graceful render. |
| [test_breadcrumb](/docs/generated/tests-unit-test_breadcrumb) | imported_by | T-2009 (arc-007 S2b): path-derived breadcrumb guard. |
| [test_file_route_extensions](/docs/generated/tests-unit-test_file_route_extensions) | imported_by | T-1764: Regression tests for the /file/<path> route. |
| [test_frontmatter_loader_equivalence](/docs/generated/tests-unit-test_frontmatter_loader_equivalence) | imported_by | T-2774: the fast YAML loader must parse identically to the pure-Python one. |
| [test_inception_commit_rename_paths](/docs/generated/tests-unit-test_inception_commit_rename_paths) | imported_by | T-2864 — the Watchtower decision commit must stage BOTH sides of a rename. |
| [test_nav_subsections](/docs/generated/tests-unit-test_nav_subsections) | imported_by | T-2008 (arc-007 S2a): nav IA regroup + Govern sub-grouping guard. |
| [test_orchestrator_parallel_view](/docs/generated/tests-unit-test_orchestrator_parallel_view) | imported_by | T-2342 (arc-011 M1 §5) — /orchestrator/parallel view. |
| [test_orchestrator_workflow_coverage](/docs/generated/tests-unit-test_orchestrator_workflow_coverage) | imported_by | T-1799: /orchestrator surfaces Workflow coverage panel. |
| [test_project_root_discovery](/docs/generated/tests-unit-test_project_root_discovery) | imported_by | T-1747 / G-069 — Regression tests for web.shared._discover_project_root. |
| [test_render_page_guard](/docs/generated/tests-unit-test_render_page_guard) | imported_by | T-1899: render_page() runtime guard refuses templates that extend base.html. |
| [test_reviewer_audit_blueprint](/docs/generated/tests-unit-test_reviewer_audit_blueprint) | imported_by | Unit tests for /reviewer/audit Watchtower route (T-1486). |
| [test_inception_decide_hardening](/docs/generated/tests-web-test_inception_decide_hardening) | imported_by | T-1470: Watchtower /inception/decide hardens against side-effect failure. |
| [app](/docs/generated/web-app) | imported_by | Flask application entrypoint — creates app, registers all blueprints, serves Watchtower web UI on configurable port |
| [ask](/docs/generated/web-ask) | imported_by | LLM-assisted Q&A for Watchtower search. |
| [api](/docs/generated/web-blueprints-api) | imported_by | Watchtower API blueprint: JSON endpoints for AJAX/htmx — task data, metrics, approval actions. |
| [approvals](/docs/generated/web-blueprints-approvals) | imported_by | Watchtower approvals blueprint: human review queue — lists tasks with unchecked Human ACs, supports checkbox toggling. |
| [arcs](/docs/generated/web-blueprints-arcs) | imported_by | Watchtower /arcs (index) + /arcs/<id> (detail) blueprint — generic operator-facing arc surface. Reads .context/arcs/*.yaml registry + .context/working/arc-focus.yaml. Detail page shows constituent task table + section Arc Completion Discipline three-question check + fw arc close snippet for in-progress arcs. |
| [bvp](/docs/generated/web-blueprints-bvp) | imported_by | BVP scatter blueprint — T-1928 (arc-006, value-prioritisation, T-NEW-12a). |
| [cockpit](/docs/generated/web-blueprints-cockpit) | imported_by | Flask blueprint: Cockpit |
| [config](/docs/generated/web-blueprints-config) | imported_by | Flask blueprint that renders the configuration settings page showing all framework settings with current values and resolution sources |
| [core](/docs/generated/web-blueprints-core) | imported_by | Flask blueprint: Core |
| [costs](/docs/generated/web-blueprints-costs) | imported_by | Watchtower /costs page — token usage dashboard with session table and project summary (T-802) |
| [cron](/docs/generated/web-blueprints-cron) | imported_by | Watchtower cron blueprint: cron job status display — shows registered jobs, schedule, last run, active/paused state. |
| [designer](/docs/generated/web-blueprints-designer) | imported_by | Designer blueprint — serves the pinned Workflow Designer build (T-2521). |
| [designer_api](/docs/generated/web-blueprints-designer_api) | imported_by | Designer gallery-server API (T-2529) — the ``/api/*`` endpoints that 832's shipped 0.2.0 Workflow Designer client already calls. |
| [discoveries](/docs/generated/web-blueprints-discoveries) | imported_by | Flask blueprint serving /discoveries route. Displays audit discovery findings with WARN/FAIL status from cron and manual audits. |
| [discovery_blueprint](/docs/generated/web-blueprints-discovery) | imported_by | Watchtower discovery page — decisions, learnings, gaps, search, graduation |
| [docs](/docs/generated/web-blueprints-docs) | imported_by | Watchtower docs blueprint: file viewer for docs/reports/ and docs/articles/ — renders markdown with syntax highlighting. |
| [embeddings](/docs/generated/web-blueprints-embeddings) | imported_by | Embeddings blueprint — the recall substrate's own instrument panel (T-1719 A4). |
| [enforcement](/docs/generated/web-blueprints-enforcement) | imported_by | Flask blueprint: Enforcement |
| [escalation](/docs/generated/web-blueprints-escalation) | imported_by | Escalation drift blueprint — G-019 Layer C surface (T-1595). |
| [fabric](/docs/generated/web-blueprints-fabric) | imported_by | Flask blueprint: Fabric |
| [fleet](/docs/generated/web-blueprints-fleet) | imported_by | Fleet blueprint — operational dashboard for termlink fleet health (T-1103, T-1107). |
| [hooks](/docs/generated/web-blueprints-hooks) | imported_by | T-1632 (B-3c of T-1626) — Watchtower /hooks page. |
| [inception](/docs/generated/web-blueprints-inception) | imported_by | Blueprint 'inception' — routes: /inception |
| [metrics](/docs/generated/web-blueprints-metrics) | imported_by | Flask blueprint: Metrics |
| [orchestrator](/docs/generated/web-blueprints-orchestrator) | imported_by | T-1647 (W10 #2 of T-1641 Arc C) — Watchtower /orchestrator page. |
| [pending](/docs/generated/web-blueprints-pending) | imported_by | Pending-updates registry blueprint — Watchtower UI for T-1268 B3. |
| [prompts](/docs/generated/web-blueprints-prompts) | imported_by | Prompts blueprint — reusable agent-prompt register UI (T-1283 B3). |
| [quality](/docs/generated/web-blueprints-quality) | imported_by | Flask blueprint: Quality |
| [review](/docs/generated/web-blueprints-review) | imported_by | Watchtower review blueprint: task review page — shows ACs, research artifacts, recommendation, approval actions. |
| [reviewer](/docs/generated/web-blueprints-reviewer) | imported_by | Reviewer blueprint — machine-reviewer system state (T-1443 v1.5a). |
| [risks](/docs/generated/web-blueprints-risks) | imported_by | Flask blueprint 'risks' serving routes: /risks |
| [session](/docs/generated/web-blueprints-session) | imported_by | Flask blueprint: Session |
| [sessions](/docs/generated/web-blueprints-sessions) | imported_by | Flask blueprint that renders the terminal session management page listing active and historical sessions |
| [settings](/docs/generated/web-blueprints-settings) | imported_by | Watchtower settings blueprint: framework configuration display — shows hooks, cron config, notification state. |
| [tasks](/docs/generated/web-blueprints-tasks) | imported_by | Flask blueprint: Tasks |
| [terminal](/docs/generated/web-blueprints-terminal) | imported_by | Flask blueprint providing the interactive web terminal API with session creation, I/O, resize, and profile-based configuration |
| [timeline](/docs/generated/web-blueprints-timeline) | imported_by | Blueprint 'timeline' — routes: /timeline |
| [context_loader](/docs/generated/web-context_loader) | imported_by | Centralized YAML loading for context project files (learnings, patterns, decisions, practices, concerns, directives). Replaces duplicated try/except blocks across blueprints. Uses shared.load_yaml() for error collection. |
| [embeddings](/docs/generated/web-embeddings) | imported_by | sqlite-vec semantic search — embeds framework knowledge files (874 docs) using all-MiniLM-L6-v2, provides semantic + hybrid (RRF) search |
| [manager](/docs/generated/web-llm-manager) | imported_by | LLM provider manager — registration, active-provider selection, hot-switching and failover between Ollama and OpenRouter (T-377) |
| [metrics_history](/docs/generated/web-metrics_history) | imported_by | Metrics history — read and query time-series audit data. |
| [qa_feedback](/docs/generated/web-qa_feedback) | imported_by | Q&A feedback storage — SQLite-backed thumbs up/down tracking (T-267). |
| [search](/docs/generated/web-search) | imported_by | Tantivy BM25 full-text search engine — indexes all YAML/Markdown files, provides ranked search with snippets |
| [search_utils](/docs/generated/web-search_utils) | imported_by | Watchtower search utilities: full-text search across tasks, learnings, decisions for the search page. |
| [secrets_store](/docs/generated/web-secrets_store) | imported_by | Encrypted API key storage for Watchtower. |
| [subprocess_utils](/docs/generated/web-subprocess_utils) | imported_by | Consistent subprocess execution for git and fw commands. Provides run_git_command() and run_fw_command() with standardized timeouts, encoding, and error handling. |
| [test_app](/docs/generated/web-test_app) | imported_by | Test suite for the Watchtower web UI. |
| [scanner](/docs/generated/web-watchtower-scanner) | imported_by | Watchtower scan engine — reads project state (AUTHORITY tier) and writes structured YAML scan output |
| [check_render_surface_human_ac_sigpipe](/docs/generated/tests-unit-check_render_surface_human_ac_sigpipe) | tested_by | T-1900: render-surface gate error path used to die with SIGPIPE (exit 141) under set -eo pipefail when `render_surface_files_in \| head -N` produced more lines than head consumed. |
| [episodic_yaml_decision_escape](/docs/generated/tests-unit-episodic_yaml_decision_escape) | tested_by | T-1871 — episodic generator must emit valid YAML when ## Decisions content contains YAML-double-quote-hostile characters (backticks, backslashes, embedded quotes, escape sequences). |
| [extract_recommendation_close_keep_open](/docs/generated/tests-unit-extract_recommendation_close_keep_open) | tested_by | T-1960: extend extract_recommendation parser to accept CLOSE / KEEP-OPEN verdicts (in addition to GO / NO-GO / DEFER). Pinned so the arc-close recommendation surface doesn't silently fall back to verdict='?'. |
| [test_render_surface_gate](/docs/generated/tests-unit-test_render_surface_gate) | tested_by | T-1766 — render-surface Human-AC gate (P-013). |

## Related

### Tasks
- T-819: Build lib/config.sh — 3-tier config resolution for framework settings
- T-851: Linkable task references in handover session summary — clickable T-XXX links to Watchtower task pages
- T-855: Sync vendored .agentic-framework/ with T-849 through T-854 fixes
- T-964: Watchtower single terminal — xterm.js + Flask-SocketIO PTY bridge (T-962 Phase 1)
- T-984: Add Sessions link to Watchtower navigation

---
*Auto-generated from Component Fabric. Card: `web-shared.yaml`*
*Last verified: 2026-02-20*
