# self-vendor-files

> self-vendor-files.sh — which source files `fw vendor self` keeps in .agentic-framework/.

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/self-vendor-files.sh`

## What It Does

self-vendor-files.sh — which source files `fw vendor self` keeps in .agentic-framework/.
T-5823: the _self_vendor_{libs,agents,web,policy} helpers (lib/upgrade.sh) and the
audit's check_self_vendor_drift each carried their own extension or name list. A
tracked file with an unlisted extension (web/requirements.txt, policy/*.nft) was
never synced, and every check stayed green because each used a similar list. One
enumeration, used by both sides, so they cannot disagree about what counts.
The set is what do_vendor (bin/fw) ships for the same include: the whole subtree
minus do_vendor's excludes. Gitignored files are dropped too: they are host-local
and must not be committed into the copy. tests/unit/t5823_self_vendor_whole_tree.bats
fails if do_vendor gains an exclude this function does not honour.

---
*Auto-generated from Component Fabric. Card: `lib-self-vendor-files.yaml`*
*Last verified: 2026-12-23*
