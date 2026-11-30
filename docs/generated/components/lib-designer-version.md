# designer-version

> lib/designer-version.sh — semver order for Workflow Designer versions (T-5454).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/designer-version.sh`

## What It Does

lib/designer-version.sh — semver order for Workflow Designer versions (T-5454).
832 cuts two kinds of designer release (832 T-1539): stable `designer-vX.Y.Z` and
bleeding-edge `designer-vX.Y.Z-be.N`, where a be cut PRECEDES the stable release of
the same X.Y.Z. Semver order, which this file is the one implementation of:
0.54.0 < 0.55.0-be.1 < 0.55.0-be.2 < 0.55.0-be.10 < 0.55.0 < 0.55.1-be.1
Neither `sort -V` (puts 0.55.0-be.1 AFTER 0.55.0) nor a lexical compare (PL-021:
0.9.0 above 0.11.0) gives that order. Readers: agents/designer/designer.sh
(check-currency), lib/release.sh (tag-and-release refuses a be-cut pin).
Pinned by tests/unit/t5454_designer_be_cuts.bats.
Accepted shape: [designer-][v]X.Y.Z[-PRE][+BUILD], PRE = dot-separated identifiers

---
*Auto-generated from Component Fabric. Card: `lib-designer-version.yaml`*
*Last verified: 2026-11-29*
