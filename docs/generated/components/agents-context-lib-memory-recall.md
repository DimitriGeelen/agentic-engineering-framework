# memory-recall

> Memory recall — query project knowledge for relevant prior learnings, patterns, and decisions.

**Type:** script | **Subsystem:** context-fabric | **Location:** `agents/context/lib/memory-recall.py`

## What It Does

Colors

## Dependencies (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [embeddings](/docs/generated/web-embeddings) | calls | sqlite-vec semantic search — embeds framework knowledge files (874 docs) using all-MiniLM-L6-v2, provides semantic + hybrid (RRF) search |
| [learnings-data](/docs/generated/learnings-data) | calls | Persistent store of all project learnings. Read by web UI and audit. Written by add-learning command. |
| [patterns-data](/docs/generated/patterns-data) | calls | Stores failure, success, and workflow patterns discovered during project work. |
| [decisions](/docs/generated/context-project-decisions) | calls | Decision log recording architectural and process decisions with rationale and rejected alternatives. |
| [embeddings](/docs/generated/web-embeddings) | imports | sqlite-vec semantic search — embeds framework knowledge files (874 docs) using all-MiniLM-L6-v2, provides semantic + hybrid (RRF) search |

## Used By (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [focus](/docs/generated/agents-context-lib-focus) | called_by | Context Agent - focus command |
| [fw](/docs/generated/bin-fw) | dispatched_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [t3056_recall_open_tasks](/docs/generated/tests-unit-t3056_recall_open_tasks) | tested_by | T-3056 — memory recall must see the OPEN task corpus, not only knowledge harvested from closed work. |

---
*Auto-generated from Component Fabric. Card: `agents-context-lib-memory-recall.yaml`*
*Last verified: 2026-09-03*
