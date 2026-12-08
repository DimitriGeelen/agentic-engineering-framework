# subagent-stop-stub-test

> Stub test for agents/context/subagent-stop.sh (T-1213)

**Type:** script | **Subsystem:** tests | **Location:** `agents/context/tests/subagent-stop-stub-test.sh`

## What It Does

Stub test for agents/context/subagent-stop.sh (T-1213)
Exercises both paths:
1. Under-threshold return (500B) → telemetry line written, no fw bus entry, migrated=false
2. Over-threshold return (20KB)  → telemetry line written, fw bus R-NNN entry, migrated=true
Runs in an isolated temp dir (does NOT pollute real .context/working) and uses a
synthesized transcript JSONL file.

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [subagent-stop](/docs/generated/agents-context-subagent-stop) | calls | SubagentStop hook — captures sub-agent returns. Reads sub-agent transcript from payload.transcript_path, appends telemetry line to .context/working/subagent-returns.jsonl, and if bytes > THRESHOLD posts the full message to fw bus as a blob so later turns can read via R-NNN without re-ingesting. Exits 0 always (capture-and-log, not interceptor). |

---
*Auto-generated from Component Fabric. Card: `agents-context-tests-subagent-stop-stub-test.yaml`*
*Last verified: 2026-09-08*
