# resolve

> Healing Agent - resolve command

**Type:** script | **Subsystem:** healing | **Location:** `agents/healing/lib/resolve.sh`

## What It Does

Healing Agent - resolve command
Mark issue resolved and log pattern for future learning

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [learnings-data](/docs/generated/learnings-data) | reads | Persistent store of all project learnings. Read by web UI and audit. Written by add-learning command. |

## Used By (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [healing](/docs/generated/agents-healing-healing) | called_by | Healing Agent - Antifragile error recovery and pattern learning |

## Documentation

- [Deep Dive: The Healing Loop](docs/articles/deep-dives/05-healing-loop.md) (deep-dive)

---
*Auto-generated from Component Fabric. Card: `agents-healing-lib-resolve.yaml`*
*Last verified: 2026-02-20*
