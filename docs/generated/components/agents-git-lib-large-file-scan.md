# large-file-scan

> agents/git/lib/large-file-scan.sh — Large-file gate for the pre-commit hook (T-1845).

**Type:** script | **Subsystem:** git-traceability | **Location:** `agents/git/lib/large-file-scan.sh`

## What It Does

agents/git/lib/large-file-scan.sh — Large-file gate for the pre-commit hook (T-1845).
Origin: T-1828/T-1834 force-push surfaced two tracked binaries — an accidental
36MB ImageMagick PostScript at repo root, and a 78MB sqlite-vec index in
.context/working/ — both flagged by GitHub as oversized objects in history.
Sibling prevention class to T-1844 (secret-scan): same structural gap (no
pre-commit gate against accidentally-tracked artefacts), same fix shape.
This module is invoked by the pre-commit hook installed by
agents/git/lib/hooks.sh:install_hooks. It can also be run standalone:
large-file-scan.sh scan-staged       Scan git staged paths (the hook's mode)
large-file-scan.sh scan-tree         Scan the entire tracked tree (audit mode)

## Used By (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | called_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [hooks](/docs/generated/agents-git-lib-hooks) | called_by | Git Agent - Hook installation subcommand |
| [fw](/docs/generated/bin-fw) | called_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [t3377_large_file_scan](/docs/generated/tests-unit-t3377_large_file_scan) | tested_by | T-3377 — large-file scan_tree: behaviour pinned against a FIXTURE repo. |

---
*Auto-generated from Component Fabric. Card: `agents-git-lib-large-file-scan.yaml`*
*Last verified: 2026-05-15*
