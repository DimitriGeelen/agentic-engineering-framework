# designer-pin

> Pinned Workflow Designer build record (T-2521): the AEF-832 integration contract naming the vendored release (tag, sha, artifact) of the 832-Workflow-designer single-file build. Bumped via pull-at-tag protocol, never edited in place.

**Type:** config | **Subsystem:** governance | **Location:** `policy/designer-pin.yaml`

**Tags:** `policy`, `designer`, `T-2521`, `vendoring`

## What It Does

T-2521: pinned Workflow Designer build — the AEF↔832 integration contract.
832-Workflow-designer is the single source of truth (SoT). AEF vendors a
RELEASED single-file build artifact — never 832 source — and never edits the
vendored copy in place. Improvements route upstream to 832 (see protocol).
Bump procedure (pull-at-tag, T-247/D-335, first used for 0.4.0): 832 cuts a
release (annotated tag designer-vX.Y.Z carrying dist artifact + MANIFEST.yaml)
→ rail announce (version, sha256, bytes, tag — stays the trigger + verdict
handshake) → update this pin from the announce → `fw designer sync --from-tag`
(canonical intake step, T-2616) fetches artifact + MANIFEST AT the tag from
the source origin (host-local, see below) → independent sha256 must match BOTH the MANIFEST at

## Used By (12)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [corpus_lint](/docs/generated/tools-corpus_lint) | called_by | corpus_lint — per-map + cross-map lint for the designer corpus (T-2604). |
| [corpus_spec](/docs/generated/tools-corpus_spec) | called_by | corpus_spec — declarative spec ⇄ designer-corpus BPMN (T-2603, arc T-2602 GO). |
| [designer](/docs/generated/web-blueprints-designer) | called_by | Designer blueprint — serves the pinned Workflow Designer build (T-2521). |
| [designer](/docs/generated/agents-designer-designer) | read_by | fw designer: vendors and serves a pinned Workflow Designer release build via the Watchtower /designer blueprint (832-Workflow-designer is source of truth; T-2521). |
| [fw](/docs/generated/bin-fw) | read_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [doctor-drift](/docs/generated/lib-doctor-drift) | read_by | lib/doctor-drift.sh — T-3778 |
| [upgrade](/docs/generated/lib-upgrade) | read_by | fw upgrade - Sync framework improvements to a consumer project |
| [corpus_lint](/docs/generated/tools-corpus_lint) | read_by | corpus_lint — per-map + cross-map lint for the designer corpus (T-2604). |
| [corpus_spec](/docs/generated/tools-corpus_spec) | read_by | corpus_spec — declarative spec ⇄ designer-corpus BPMN (T-2603, arc T-2602 GO). |
| [designer](/docs/generated/web-blueprints-designer) | read_by | Designer blueprint — serves the pinned Workflow Designer build (T-2521). |
| [init](/docs/generated/lib-init) | written_by | fw init - Bootstrap a new project with the Agentic Engineering Framework |
| [upgrade](/docs/generated/lib-upgrade) | written_by | fw upgrade - Sync framework improvements to a consumer project |

---
*Auto-generated from Component Fabric. Card: `policy-designer-pin.yaml`*
*Last verified: 2026-09-08*
