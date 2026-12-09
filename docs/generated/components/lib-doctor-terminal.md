# doctor-terminal

> lib/doctor-terminal.sh — T-5637

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/doctor-terminal.sh`

## What It Does

lib/doctor-terminal.sh — T-5637
`fw doctor` line for the Watchtower web terminal setting (TERMINAL_ENABLED,
lib/config.sh). 0 (default): INFO, the terminal is off. 1: WARN, because
Watchtower has no access control of its own yet (T-5635). Never blocks.
Contract (same as lib/doctor-tmux.sh): prints with the caller's colour variables
and increments the caller's `warnings` counter.

---
*Auto-generated from Component Fabric. Card: `lib-doctor-terminal.yaml`*
*Last verified: 2026-12-08*
