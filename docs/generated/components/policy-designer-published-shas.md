# designer-published-shas

> policy/designer-published-shas.tsv — every Workflow Designer build and validator AEF has pinned, with the sha256 its pin recorded (T-5475). kind<TAB>version<TAB>sha256.

**Type:** script | **Subsystem:** governance | **Location:** `policy/designer-published-shas.tsv`

## What It Does

policy/designer-published-shas.tsv — every Workflow Designer build and validator AEF
has pinned, with the sha256 its pin recorded (T-5475). kind<TAB>version<TAB>sha256.
Generated from the git history of policy/designer-pin.yaml by
tools/designer-published-shas.sh; regenerate after a re-pin. Read by fw upgrade to
prune superseded builds from a consumer's vendor/designer/ (lib/upgrade.sh).

---
*Auto-generated from Component Fabric. Card: `policy-designer-published-shas.yaml`*
*Last verified: 2026-12-03*
