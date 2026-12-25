# t5850_throwaway_tmpfs

> T-5850: the throwaway be-tag run's /tmp was a 2 GB tmpfs, too small for a full-history clone plus a vendored consumer (first real run, be.121: "No space left on device"). The size moved to FW_THROWAWAY_TMPFS (default 8g).

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5850_throwaway_tmpfs.bats`

## What It Does

T-5850: the throwaway be-tag run's /tmp was a 2 GB tmpfs, too small for a full-history clone
plus a vendored consumer (first real run, be.121: "No space left on device"). The size moved
to FW_THROWAWAY_TMPFS (default 8g). This pins that the SIZE is all that changed: every
isolation flag of the T-5577/T-5595 run is still on the container command.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5850_throwaway_tmpfs.yaml`*
*Last verified: 2026-12-24*
