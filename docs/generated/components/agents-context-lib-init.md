# init

> Context Agent - init command

**Type:** script | **Subsystem:** context-fabric | **Location:** `agents/context/lib/init.sh`

## What It Does

Context Agent - init command
Initializes working memory for a new session

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [concerns](/docs/generated/context-project-concerns) | reads | Unified concerns register (gaps + risks) tracking spec-reality gaps, identified risks, severity, mitigation plans, and resolution status. Consolidated from gaps.yaml, issues.yaml, and risks.yaml by T-397. |

## Used By (6)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [context-dispatcher](/docs/generated/context-dispatcher) | called_by | Central dispatcher for all context agent commands (init, focus, add-learning, add-pattern, add-decision, status, generate-episodic) |
| [context_init](/docs/generated/tests-unit-context_init) | called_by | Unit tests for context init (16 tests) |
| [session-metrics](/docs/generated/agents-context-session-metrics) | imported_by | Extract per-session quality metrics (CPT, error rate, edit bursts) from JSONL transcript |
| [session-metrics](/docs/generated/agents-context-session-metrics) | read_by | Extract per-session quality metrics (CPT, error rate, edit bursts) from JSONL transcript |
| [no-bare-fw-in-gate-scripts](/docs/generated/tests-lint-no-bare-fw-in-gate-scripts) | tested_by | Invariant: gate scripts must not emit bare 'fw' COMMANDS — use bin/fw, or the _emit_user_command/_fw_cmd helpers that resolve the right path per project. Origin: T-1146 GO / T-1203 — bare commands are not copy-pasteable and violate PL-007. |
| [context_init](/docs/generated/tests-unit-context_init) | tested_by | Unit tests for context init (16 tests) |

## Documentation

- [Deep Dive: Three-Layer Memory](docs/articles/deep-dives/04-three-layer-memory.md) (deep-dive)

## Related

### Tasks
- T-850: Fix session metrics — per-session deltas instead of cumulative transcript analysis
- T-855: Sync vendored .agentic-framework/ with T-849 through T-854 fixes

---
*Auto-generated from Component Fabric. Card: `agents-context-lib-init.yaml`*
*Last verified: 2026-02-20*
