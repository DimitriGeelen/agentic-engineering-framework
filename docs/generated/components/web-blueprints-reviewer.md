# reviewer

> Reviewer blueprint — machine-reviewer system state (T-1443 v1.5a).

**Type:** route | **Subsystem:** watchtower | **Location:** `web/blueprints/reviewer.py`

## What It Does

## Dependencies (6)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [shared](/docs/generated/web-shared) | calls | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [overrides](/docs/generated/lib-reviewer-overrides) | calls | Reviewer override mechanism (T-1443 v1.4). |
| [shared](/docs/generated/web-shared) | imports | Shared helpers for all web blueprints — path resolution, navigation groups, ambient status strip, render_page (htmx/full page rendering) |
| [overrides](/docs/generated/lib-reviewer-overrides) | imports | Reviewer override mechanism (T-1443 v1.4). |
| [reviewer_audit](/docs/generated/web-templates-reviewer_audit) | renders | Corpus-mode reviewer audit results (Pass A drift signal, Pass B re-verification), rendered by web/blueprints/reviewer.py. |
| [reviewer_overrides](/docs/generated/web-templates-reviewer_overrides) | renders | Active TTL'd reviewer false-positive override listing, rendered by web/blueprints/reviewer.py. |

## Used By (6)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [test_reviewer_audit_blueprint](/docs/generated/tests-unit-test_reviewer_audit_blueprint) | called_by | Unit tests for /reviewer/audit Watchtower route (T-1486). |
| [__init__](/docs/generated/web-blueprints-__init__) | called_by | Flask blueprint:   Init |
| [test_reviewer_audit_blueprint](/docs/generated/tests-unit-test_reviewer_audit_blueprint) | imported_by | Unit tests for /reviewer/audit Watchtower route (T-1486). |
| [__init__](/docs/generated/web-blueprints-__init__) | imported_by | Flask blueprint:   Init |
| [test_reviewer_audit_blueprint](/docs/generated/tests-unit-test_reviewer_audit_blueprint) | registered_by | Unit tests for /reviewer/audit Watchtower route (T-1486). |
| [__init__](/docs/generated/web-blueprints-__init__) | registered_by | Flask blueprint:   Init |

---
*Auto-generated from Component Fabric. Card: `web-blueprints-reviewer.yaml`*
*Last verified: 2026-04-25*
