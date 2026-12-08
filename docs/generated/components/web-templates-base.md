# base

> Template: {{ page_title | default("Watchtower") }} — Agentic Engineering Framework

**Type:** template | **Subsystem:** watchtower | **Location:** `web/templates/base.html`

## What It Does

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [_pins](/docs/generated/web-templates-_pins) | includes | Pinned-pages strip in the top nav (T-2010, arc-007 S2c). |

## Used By (13)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [test_nav_layout_polish](/docs/generated/tests-unit-test_nav_layout_polish) | called_by | T-2033: arc-007 nav-layout polish — static guards for the sidebar/rail fixes. |
| [test_settings_nav_link](/docs/generated/tests-unit-test_settings_nav_link) | called_by | T-2032: the top-bar action cluster has a gear link to the settings/appearance page. |
| [test_theme_toggle_contrast](/docs/generated/tests-unit-test_theme_toggle_contrast) | called_by | T-2031: the dark-mode toggle uses --wt-text (palette text token), not --pico-color. |
| [_wrapper](/docs/generated/web-templates-_wrapper) | extended_by | Base layout wrapper: nav, header, footer, htmx/CSS includes |
| [arc_detail](/docs/generated/web-templates-arc_detail) | extended_by | Renders /arcs/<id> detail page — arc metadata, completion stats with G-062 audit-detective threshold call-out (matches T-1656), constituent task table with status badges, section Arc Completion Discipline three-question check inline (in-progress only), fw arc close CLI snippet. |
| [arcs_index](/docs/generated/web-templates-arcs_index) | extended_by | Renders /arcs index — list of every arc with focus dot indicator, status badge (in-progress/closed), constituent count, anchor task link, link to arc detail. |
| [bvp](/docs/generated/web-templates-bvp) | extended_by | BVP quadrant scatter plot of tasks/arcs by value score vs composite cost, served by web/blueprints/bvp.py. |
| [escalation_drift](/docs/generated/web-templates-escalation_drift) | extended_by | G-019 Layer C escalation-drift scanner results (H1/H2/H3 findings), rendered by web/blueprints/escalation.py. |
| [orchestrator](/docs/generated/web-templates-orchestrator) | extended_by | Orchestrator dispatch-substrate dashboard, rendered by web/blueprints/orchestrator.py. |
| [reviewer_audit](/docs/generated/web-templates-reviewer_audit) | extended_by | Corpus-mode reviewer audit results (Pass A drift signal, Pass B re-verification), rendered by web/blueprints/reviewer.py. |
| [reviewer_overrides](/docs/generated/web-templates-reviewer_overrides) | extended_by | Active TTL'd reviewer false-positive override listing, rendered by web/blueprints/reviewer.py. |
| [config](/docs/generated/web-templates-config) | imported_by | Watchtower /config page — show all FW_* settings with current values and sources |
| [config](/docs/generated/web-templates-config) | rendered_by | Watchtower /config page — show all FW_* settings with current values and sources |

## Related

### Tasks
- T-854: Pass project name to Watchtower templates — resolve from project root, display in header
- T-855: Sync vendored .agentic-framework/ with T-849 through T-854 fixes

---
*Auto-generated from Component Fabric. Card: `web-templates-base.yaml`*
*Last verified: 2026-02-20*
