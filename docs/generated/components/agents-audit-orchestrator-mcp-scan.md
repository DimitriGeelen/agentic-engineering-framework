# orchestrator-mcp-scan

> orchestrator-mcp-scan.sh — drift defense for MCP-tool task_id enforcement T-1646 (Arc C drift defense, parented under T-1644, originating in T-1641)

**Type:** script | **Subsystem:** audit | **Location:** `agents/audit/orchestrator-mcp-scan.sh`

## What It Does

orchestrator-mcp-scan.sh — drift defense for MCP-tool task_id enforcement
T-1646 (Arc C drift defense, parented under T-1644, originating in T-1641)
Detects: new MCP tools added without check_task_governance() gate; gated tools
losing their gate; mutators_ungated growing instead of shrinking.
Strategy: probe /opt/termlink via TermLink (cross-repo policy per T-559) or
direct read when running on the host that owns the repo. Inventory tools.rs
`name = "termlink_*"` entries, classify against the baseline, emit YAML summary.
Exit codes:
0  baseline match
1  drift: new unclassified tools (manual classification needed) or ratchet candidates

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [termlink-governance-subscriber](/docs/generated/cross-repo-termlink-governance-subscriber) | references | T-1066 data plane governance subscriber — watches PTY Output frames asynchronously, emits Governance frames (0x8) on pattern match. Opt-in, non-blocking, bounded queue. Reconsideration finding: run_with_governance has zero non-test callers; subscriber is wired but unused. |
| [termlink-router](/docs/generated/cross-repo-termlink-router) | tests | Hub-side request router. Selects target session for incoming RPC by tag affinity, role, and routing-cache hit. Hardcodes 13 routing-policy constants surfaced by W08 (DEFAULT_MODEL_FALLBACK, PROMOTION_THRESHOLD=5, FAILURE_THRESHOLD=3, COOLDOWN=60s, etc.). Arc A (T-1642) policy-consultation target. |

## Used By (11)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [manifest](/docs/generated/agents-mcp-manifest) | called_by | Manifest emission for the framework MCP server (T-2265): derives framework-mcp-manifest.json from policy/capability-overlay/tool-set.yaml, emitting the {name, gated} contract consumed by orchestrator-mcp-scan. |
| [test_framework_mcp_server](/docs/generated/tests-integration-test_framework_mcp_server) | called_by | T-2265 (arc-010 Slice 2): integration tests for framework MCP server. |
| [test_orchestrator_mcp_classify](/docs/generated/tests-unit-test_orchestrator_mcp_classify) | called_by | T-2154 (T-1761 build): pin classify_by_convention behaviour. |
| [test_reviewer_ac_evidence_untick](/docs/generated/tests-unit-test_reviewer_ac_evidence_untick) | called_by | T-2155 (T-1761 prevention): tests for detect_ac_evidence_untick. |
| [test_termlink_list_contract](/docs/generated/tests-unit-test_termlink_list_contract) | called_by | T-1651 — TermLink `list --json` schema contract test. |
| [check_termlink_tag_drift](/docs/generated/tools-check_termlink_tag_drift) | called_by | Scan live TermLink sessions for non-canonical tag prefixes. |
| [orchestrator](/docs/generated/web-blueprints-orchestrator) | called_by | T-1647 (W10 #2 of T-1641 Arc C) — Watchtower /orchestrator page. |
| [test_framework_mcp_server](/docs/generated/tests-integration-test_framework_mcp_server) | tested_by | T-2265 (arc-010 Slice 2): integration tests for framework MCP server. |
| [upgrade_fresh_machine_simulation](/docs/generated/tests-unit-upgrade_fresh_machine_simulation) | tested_by | T-1635: fresh-machine simulation guard for fw upgrade. |

---
*Auto-generated from Component Fabric. Card: `agents-audit-orchestrator-mcp-scan.yaml`*
*Last verified: 2026-05-01*
