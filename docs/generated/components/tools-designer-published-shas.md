# designer-published-shas

> tools/designer-published-shas.sh — regenerate policy/designer-published-shas.tsv (T-5475).

**Type:** script | **Subsystem:** framework-core | **Location:** `tools/designer-published-shas.sh`

## What It Does

tools/designer-published-shas.sh — regenerate policy/designer-published-shas.tsv (T-5475).
The table lists every Workflow Designer build and validator AEF has ever pinned,
with the sha256 the pin recorded for it. It is mined from the git history of
policy/designer-pin.yaml: every committed version of the pin names one build
(version + sha256) and, from 0.30.0 on, one validator (validator_path +
validator_sha256). `fw upgrade` reads the table to prove that a superseded file
in a consumer's vendor/designer/ is the published bytes of an older version,
because AEF's own vendor/designer/ does not keep every build (T-5273 onward
delete the previous one at a re-pin).
Usage: tools/designer-published-shas.sh [--check]

---
*Auto-generated from Component Fabric. Card: `tools-designer-published-shas.yaml`*
*Last verified: 2026-12-03*
