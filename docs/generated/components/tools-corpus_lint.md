# corpus_lint

> corpus_lint — per-map + cross-map lint for the designer corpus (T-2604).

**Type:** script | **Subsystem:** framework-core | **Location:** `tools/corpus_lint.py`

## What It Does

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [corpus_spec](/docs/generated/tools-corpus_spec) | imports | corpus_spec — declarative spec ⇄ designer-corpus BPMN (T-2603, arc T-2602 GO). |
| [designer-pin](/docs/generated/policy-designer-pin) | calls | Pinned Workflow Designer build record (T-2521): the AEF-832 integration contract naming the vendored release (tag, sha, artifact) of the 832-Workflow-designer single-file build. Bumped via pull-at-tag protocol, never edited in place. |
| [designer-pin](/docs/generated/policy-designer-pin) | reads | Pinned Workflow Designer build record (T-2521): the AEF-832 integration contract naming the vendored release (tag, sha, artifact) of the 832-Workflow-designer single-file build. Bumped via pull-at-tag protocol, never edited in place. |

## Used By (6)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [audit_corpus_lint_findings](/docs/generated/tests-unit-audit_corpus_lint_findings) | called_by | T-2985 (arc-014, designer-corpus): corpus-lint findings reach the daily audit. |
| [test_t5915_map_state_changes](/docs/generated/tests-unit-test_t5915_map_state_changes) | called_by | T-5915: the status changes a map's steps declare are compared with the code's, both ways. |
| [fw](/docs/generated/bin-fw) | dispatched_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [audit_corpus_lint_findings](/docs/generated/tests-unit-audit_corpus_lint_findings) | tested_by | T-2985 (arc-014, designer-corpus): corpus-lint findings reach the daily audit. |

---
*Auto-generated from Component Fabric. Card: `tools-corpus_lint.yaml`*
*Last verified: 2026-07-22*
