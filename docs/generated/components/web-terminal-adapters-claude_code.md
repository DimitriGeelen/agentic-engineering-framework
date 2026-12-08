# claude_code

> Terminal adapter that spawns Claude Code agent sessions via PTY using claude -p (prompt) or claude -c (interactive) commands

**Type:** script | **Subsystem:** watchtower | **Location:** `web/terminal/adapters/claude_code.py`

## What It Does

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [costs](/docs/generated/lib-costs) | calls | Token usage tracking from JSONL transcripts — parses Claude Code session data for cost reporting (T-801) |
| [base](/docs/generated/web-terminal-adapters-base) | implements | SessionAdapter protocol — defines the interface for terminal session backends (local shell, Claude Code). Used by terminal blueprint. |

## Used By (4)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [terminal](/docs/generated/web-blueprints-terminal) | called_by | Flask blueprint providing the interactive web terminal API with session creation, I/O, resize, and profile-based configuration |
| [__init__](/docs/generated/web-terminal-adapters-__init__) | called_by | Provider adapters for terminal session management (T-967). |
| [terminal](/docs/generated/web-blueprints-terminal) | imported_by | Flask blueprint providing the interactive web terminal API with session creation, I/O, resize, and profile-based configuration |
| [__init__](/docs/generated/web-terminal-adapters-__init__) | imported_by | Provider adapters for terminal session management (T-967). |

## Related

### Tasks
- T-967: Session profiles + provider registry for orchestrator readiness (T-962 Phase 4)

---
*Auto-generated from Component Fabric. Card: `web-terminal-adapters-claude_code.yaml`*
*Last verified: 2026-04-06*
