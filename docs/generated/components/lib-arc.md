# arc

> lib/arc.sh — Arc system (T-1653 Phase 1 / T-1661 / T-1848)

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/arc.sh`

## What It Does

lib/arc.sh — Arc system (T-1653 Phase 1 / T-1661 / T-1848)
Arcs are first-class workspaces grouping tasks by theme. Two identities:
• slug  — human-readable filename stem (e.g., `orchestrator-rethink`).
Used in URLs, tags (arc:<slug>), and discussion. Stable but
not immutable — a slug may be renamed (rare; never auto).
• arc-NNN — immutable sequential numeric ID (e.g., `arc-001`) written
into the YAML's `id:` field at creation time. Never renumbered,
never reused, never deleted (status flips, file stays).
D-Immutability axiom (T-1846 inception §11.3, captured here so future
changes find it):

### Framework Reference

Enforced structurally. `fw arc create` requires `--headline-mechanic "<who> <does what> <observes what user-visible result>"` and rejects substrate-only phrasing. `fw arc close` requires `--demo <path|url|none>` — a wire-level artefact (meta.json, stream-json, screencast, live URL) traceable to the arc, or `none` with a `--justification` logged to `.context/audits/arc-bypass.jsonl`. The gates fire before any closure narrative; substrate-vs-deliverable conflation cannot bypass them.

*(truncated — see CLAUDE.md for full section)*

## Dependencies (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [update-task](/docs/generated/agents-task-create-update-task) | calls | Task Update Agent - Status transitions with auto-triggers |
| [arc_membership-sh](/docs/generated/lib-arc_membership-sh) | calls | Canonical shell helper for arc-membership scans (T-1880 / T-NEW-15). Consolidates the union-of-`arc_id:`-frontmatter + legacy `arc:<slug>`-tag scan that previously lived inline in three shell consumers: lib/arc.sh, agents/handover/handover.sh, lib/evolution_log.sh. Companion to lib/arc_membership.py (which serves the Python/Flask side).  Public API (PROJECT_ROOT must be set):   arc_tasks_with_arc_id <slug>   → T-IDs whose `arc_id:` matches slug   arc_tasks_with_tag <tag>       → T-IDs whose `tags:` includes tag  Origin: silent-corpus #1 (T-1874/75/76/77) and #2 (T-1879) — captured as L-397. Each inline consumer had to be migrated independently after the T-1850 tags-to-arc_id storage migration; consolidation prevents the next storage-format migration from leaking through nine sites again. |
| [watchtower](/docs/generated/lib-watchtower) | calls | Detects the running Watchtower instance URL and provides browser-open helpers for scripts that need to link to the web UI |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |

## Used By (29)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [enrich](/docs/generated/agents-fabric-lib-enrich) | called_by | Fabric enrichment engine — auto-detect dependency edges from source analysis. |
| [estimator](/docs/generated/agents-termlink-bvp-estimator-estimator) | called_by | BVP estimator worker implementation (T-1922, v1-heuristic, deterministic): applies a rubric-based classifier to task bodies and writes bvp_scores_proposed under M3 v2-delta semantics. |
| [fw](/docs/generated/bin-fw) | dispatched_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [write_set](/docs/generated/lib-write_set) | called_by | Disjoint write-set policy validator (T-2337, arc-011 M1 §3). |
| [test_arcs_detail_arc_id_membership](/docs/generated/tests-playwright-test_arcs_detail_arc_id_membership) | called_by | T-1876 (T-NEW-12): /arcs/<slug> reads arc_id frontmatter for constituents. |
| [arc_abandon](/docs/generated/tests-unit-arc_abandon) | called_by | T-1854 (T-NEW-6): fw arc abandon CLI verb. |
| [arc_create_no_constituent_tasks](/docs/generated/tests-unit-arc_create_no_constituent_tasks) | called_by | T-1851 (T-NEW-4): constituent_tasks: field deprecated for new arcs. |
| [arc_dual_identity_verbs](/docs/generated/tests-unit-arc_dual_identity_verbs) | called_by | T-1848 sequel — verb-side normalisation coverage. |
| [arc_lifecycle_state_machine](/docs/generated/tests-unit-arc_lifecycle_state_machine) | called_by | T-1852 (T-NEW-5a): arc lifecycle state machine. |
| [arc_membership_union](/docs/generated/tests-unit-arc_membership_union) | called_by | T-1874: _arc_tasks_for unions arc_id frontmatter + legacy arc:<slug> tag. |
| [arc_next_numeric_id_octal](/docs/generated/tests-unit-arc_next_numeric_id_octal) | called_by | T-1877 (T-NEW-13): _arc_next_numeric_id must allocate IDs across the 008/009 boundary without bash octal-parse errors. |
| [arc_remove_driver_verb](/docs/generated/tests-unit-arc_remove_driver_verb) | called_by | T-1976 — fw arc remove-driver <slug> "<name>" --rationale "<≥30 chars>" CLI verb. |
| [arc_review_verb](/docs/generated/tests-unit-arc_review_verb) | called_by | T-1962 — fw arc review <slug> CLI verb. |
| [arc_set_scoped_weight](/docs/generated/tests-unit-arc_set_scoped_weight) | called_by | T-1977 — fw arc set-scoped-weight <slug> "<name>" --weight N --rationale "<≥30 chars>" CLI verb. |
| [audit_ctl_arc_tag_only_pattern](/docs/generated/tests-unit-audit_ctl_arc_tag_only_pattern) | called_by | T-1881 (T-NEW-16): pin the ctl-arc-tag-only-pattern audit check. |
| [test_arc_membership_web_surfaces](/docs/generated/tests-unit-test_arc_membership_web_surfaces) | called_by | T-1879 (T-NEW-14): silent-corpus #2 sweep — web surfaces must read both `arc_id:` frontmatter (T-1849 canonical, T-1850 migrated) AND legacy `arc:<slug>` tag. |
| [test_arc_system](/docs/generated/tests-unit-test_arc_system) | called_by | Unit tests for fw arc CLI (T-1661 Phase 1 MVP) — pins create/focus/list/show/tag/close/migrate verbs, anchor handling, and handover injection of ## Current Arc section. |
| [test_bvp_estimator](/docs/generated/tests-unit-test_bvp_estimator) | called_by | Unit tests for the BVP estimator (T-1922, arc-006). |
| [arcs](/docs/generated/web-blueprints-arcs) | called_by | Watchtower /arcs (index) + /arcs/<id> (detail) blueprint — generic operator-facing arc surface. Reads .context/arcs/*.yaml registry + .context/working/arc-focus.yaml. Detail page shows constituent task table + section Arc Completion Discipline three-question check + fw arc close snippet for in-progress arcs. |
| [arc_abandon](/docs/generated/tests-unit-arc_abandon) | tested_by | T-1854 (T-NEW-6): fw arc abandon CLI verb. |
| [arc_create_no_constituent_tasks](/docs/generated/tests-unit-arc_create_no_constituent_tasks) | tested_by | T-1851 (T-NEW-4): constituent_tasks: field deprecated for new arcs. |
| [arc_dual_identity_verbs](/docs/generated/tests-unit-arc_dual_identity_verbs) | tested_by | T-1848 sequel — verb-side normalisation coverage. |
| [arc_lifecycle_state_machine](/docs/generated/tests-unit-arc_lifecycle_state_machine) | tested_by | T-1852 (T-NEW-5a): arc lifecycle state machine. |
| [arc_membership_union](/docs/generated/tests-unit-arc_membership_union) | tested_by | T-1874: _arc_tasks_for unions arc_id frontmatter + legacy arc:<slug> tag. |
| [arc_next_numeric_id_octal](/docs/generated/tests-unit-arc_next_numeric_id_octal) | tested_by | T-1877 (T-NEW-13): _arc_next_numeric_id must allocate IDs across the 008/009 boundary without bash octal-parse errors. |
| [arc_remove_driver_verb](/docs/generated/tests-unit-arc_remove_driver_verb) | tested_by | T-1976 — fw arc remove-driver <slug> "<name>" --rationale "<≥30 chars>" CLI verb. |
| [arc_review_verb](/docs/generated/tests-unit-arc_review_verb) | tested_by | T-1962 — fw arc review <slug> CLI verb. |
| [arc_set_scoped_weight](/docs/generated/tests-unit-arc_set_scoped_weight) | tested_by | T-1977 — fw arc set-scoped-weight <slug> "<name>" --weight N --rationale "<≥30 chars>" CLI verb. |
| [audit_ctl_arc_tag_only_pattern](/docs/generated/tests-unit-audit_ctl_arc_tag_only_pattern) | tested_by | T-1881 (T-NEW-16): pin the ctl-arc-tag-only-pattern audit check. |

---
*Auto-generated from Component Fabric. Card: `lib-arc.yaml`*
*Last verified: 2026-05-01*
