# t5833_sv_withheld_large_dirty_set

> T-5833: the T-3165 withheld-file guard failed OPEN on a large dirty set.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5833_sv_withheld_large_dirty_set.bats`

## What It Does

T-5833: the T-3165 withheld-file guard failed OPEN on a large dirty set.
`printf '%s\n' "$_SV_DIRTY_SET" | grep -qxF -- "$rel" || return 1` under pipefail: grep -q
exits on the first match, printf takes SIGPIPE, the pipeline exits 141, and `|| return 1`
says "not withheld" — exactly when the file IS dirty (T-5823 worker: 200/200 misses at ~3,000
dirty files). Same class as L-387 / T-4921. This drives the REAL function from lib/upgrade.sh
under pipefail (bin/fw runs `set -euo pipefail`).

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5833_sv_withheld_large_dirty_set.yaml`*
*Last verified: 2026-12-23*
