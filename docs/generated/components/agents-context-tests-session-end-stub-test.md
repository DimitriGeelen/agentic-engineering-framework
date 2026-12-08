# session-end-stub-test

> Stub test for agents/context/session-end.sh hook behaviour (T-1212)

**Type:** script | **Subsystem:** tests | **Location:** `agents/context/tests/session-end-stub-test.sh`

## What It Does

Stub test for agents/context/session-end.sh (T-1212)

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [session-end](/docs/generated/agents-context-session-end) | calls | SessionEnd hook — S1 reason logger + S2 handover trigger. Always exits 0. S1: appends {ts, session_id, reason} JSON line to .context/working/.session-end-log. S2: if no handover exists for current session_id, runs `fw handover` in the background (fast return, some end-reasons like API 500 give little grace). Fallback: session-silent-scanner via cron every 15 min catches sessions where this hook never fired. |

---
*Auto-generated from Component Fabric. Card: `agents-context-tests-session-end-stub-test.yaml`*
*Last verified: 2026-09-08*
