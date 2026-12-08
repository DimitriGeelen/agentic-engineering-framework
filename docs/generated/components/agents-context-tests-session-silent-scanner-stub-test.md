# session-silent-scanner-stub-test

> Stub test for agents/context/session-silent-scanner.sh (T-1212)

**Type:** script | **Subsystem:** tests | **Location:** `agents/context/tests/session-silent-scanner-stub-test.sh`

## What It Does

Stub test for agents/context/session-silent-scanner.sh (T-1212)

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [session-silent-scanner](/docs/generated/agents-context-session-silent-scanner) | calls | Silent-session scanner — S3 antifragility fallback for SessionEnd. Cron-invoked every 15 min. Walks $HOME/.claude/projects/*/<session>.jsonl, finds sessions older than SESSION_SILENT_THRESHOLD_MIN (default 30) whose session_id does NOT appear under .context/handovers/. For matches runs `fw handover` with RECOVERED=1. Closes SessionEnd gap (/exit skips hook, API 500 kills before hook fires). T-1222 cap prevents commit storms. |

---
*Auto-generated from Component Fabric. Card: `agents-context-tests-session-silent-scanner-stub-test.yaml`*
*Last verified: 2026-09-08*
