# costs

> Token usage tracking from JSONL transcripts — parses Claude Code session data for cost reporting (T-801)

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/costs.sh`

## What It Does

costs.sh — Token usage tracking from JSONL transcripts (T-801)
Parses Claude Code session JSONL transcripts to report token usage.
Subscription model: cost measured in tokens consumed, not dollars.
Data source: ~/.claude/projects/<project-dir>/*.jsonl
Usage (via bin/fw):
fw costs              # Project summary
fw costs session      # Per-session breakdown
fw costs session ID   # Detailed session view
fw costs help         # Show usage
Follows T-799 (GO) and T-800 (GO) inception decisions.

## Dependencies (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [colors](/docs/generated/lib-colors) | calls | Terminal color definitions: BOLD, RED, GREEN, YELLOW, CYAN, NC (no color). Sourced by all framework scripts for consistent output. |
| [paths](/docs/generated/lib-paths) | calls | Centralized path resolution for the framework. Sets FRAMEWORK_ROOT, PROJECT_ROOT, TASKS_DIR, CONTEXT_DIR. Replaces the 3-line SCRIPT_DIR/FRAMEWORK_ROOT/PROJECT_ROOT pattern previously duplicated across 25+ agent scripts. Also sources lib/compat.sh for cross-platform helpers. |

## Used By (9)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [handover](/docs/generated/agents-handover-handover) | called_by | Handover Agent - Mechanical Operations |
| [fw](/docs/generated/bin-fw) | called_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [context_tokens](/docs/generated/lib-context_tokens) | called_by | Shared "how many tokens does THIS conversation currently hold" scan. |
| [lib_costs tests](/docs/generated/tests-unit-lib_costs) | called_by | 26 bats unit tests for lib/costs.sh — path computation, routing, JSONL parsing, edge cases (T-807) |
| [t2380_transcript_dir_encoding](/docs/generated/tests-unit-t2380_transcript_dir_encoding) | called_by | T-2380 — the three transcript-dir read-surfaces (fw costs, discard-manifest, read-transcript.py) must encode the ~/.claude/projects/<dir> name the way Claude Code does: EVERY non-alnum char → '-'. |
| [costs](/docs/generated/web-blueprints-costs) | called_by | Watchtower /costs page — token usage dashboard with session table and project summary (T-802) |
| [claude_code](/docs/generated/web-terminal-adapters-claude_code) | called_by | Terminal adapter that spawns Claude Code agent sessions via PTY using claude -p (prompt) or claude -c (interactive) commands |
| [lib_costs tests](/docs/generated/tests-unit-lib_costs) | tested_by | 26 bats unit tests for lib/costs.sh — path computation, routing, JSONL parsing, edge cases (T-807) |
| [t2380_transcript_dir_encoding](/docs/generated/tests-unit-t2380_transcript_dir_encoding) | tested_by | T-2380 — the three transcript-dir read-surfaces (fw costs, discard-manifest, read-transcript.py) must encode the ~/.claude/projects/<dir> name the way Claude Code does: EVERY non-alnum char → '-'. |

## Related

### Tasks
- T-848: Sync vendored .agentic-framework/ with all recent fixes

---
*Auto-generated from Component Fabric. Card: `lib-costs.yaml`*
*Last verified: 2026-04-03*
