# t5475_upgrade_prunes_published_designer

> T-5475: `fw upgrade` prunes superseded Workflow Designer builds AND validators from a consumer's root vendor/designer/ when they are provably the published bytes of an older version, even when AEF no longer ships that file.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5475_upgrade_prunes_published_designer.bats`

## What It Does

T-5475: `fw upgrade` prunes superseded Workflow Designer builds AND validators
from a consumer's root vendor/designer/ when they are provably the published
bytes of an older version, even when AEF no longer ships that file.
010 be.82 report (msg ee63bc06): 0.43.0, 0.46.0, 0.49.0, 0.52.0 and
validate-workflow 0.41.0 … 0.52.0 stayed next to 0.54.0. The T-4736 rule only
deleted a file byte-identical to a same-named copy in AEF's vendor/designer/,
which keeps only the current build, and never looked at validators.
Rule under test: remove only when the name matches the vendored pattern, the
version is older than the pin (semver, lib/designer-version.sh), and the
sha256 is published for that kind and version (policy/designer-published-shas.tsv,

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5475_upgrade_prunes_published_designer.yaml`*
*Last verified: 2026-12-03*
