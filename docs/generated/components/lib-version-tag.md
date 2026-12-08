# version-tag

> lib/version-tag.sh — the be-tag a build sits exactly on (T-5615).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/version-tag.sh`

## What It Does

lib/version-tag.sh — the be-tag a build sits exactly on (T-5615).
FW_VERSION (bin/fw _derive_version) is release-based on purpose: it excludes
vX.Y.Z-be.N tags so every version comparison stays release-based (T-4431).
A field tester on a be-tag therefore reads `1.8.15+3777.g277042c72` and cannot
tell which be-tag that is. This file adds the tag as DISPLAY ONLY:
writer  fw_record_version_tag  — called by `fw upgrade` beside
fw_record_version_sha; writes `version_tag:`
into the consumer's .framework.yaml, or
removes it when the source is on no be-tag
reader  fw_version_tag         — live `git tag --points-at` in a git checkout;

---
*Auto-generated from Component Fabric. Card: `lib-version-tag.yaml`*
*Last verified: 2026-12-07*
