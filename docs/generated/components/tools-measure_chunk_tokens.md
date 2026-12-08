# measure_chunk_tokens

> Measure the embedder's real input ceiling and the corpus chunk-token distribution.

**Type:** script | **Subsystem:** framework-core | **Location:** `tools/measure_chunk_tokens.py`

## What It Does

## Dependencies (3)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [embeddings](/docs/generated/web-embeddings) | calls | sqlite-vec semantic search — embeds framework knowledge files (874 docs) using all-MiniLM-L6-v2, provides semantic + hybrid (RRF) search |
| [config](/docs/generated/web-config) | calls | Environment-based configuration for Watchtower. |
| [config](/docs/generated/web-config) | imports | Environment-based configuration for Watchtower. |

## Used By (2)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [test_chunk_cap](/docs/generated/tests-unit-test_chunk_cap) | called_by | The chunker must never emit a chunk the embedder cannot swallow whole. |
| [embeddings](/docs/generated/web-embeddings) | called_by | sqlite-vec semantic search — embeds framework knowledge files (874 docs) using all-MiniLM-L6-v2, provides semantic + hybrid (RRF) search |

---
*Auto-generated from Component Fabric. Card: `tools-measure_chunk_tokens.yaml`*
*Last verified: 2026-08-15*
