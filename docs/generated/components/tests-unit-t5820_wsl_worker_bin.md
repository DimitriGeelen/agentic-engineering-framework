# t5820_wsl_worker_bin

> T-5820 — on WSL, `command -v claude` can find the Windows npm install under /mnt/c/. A review worker running it sees the repo as \\wsl.localhost\... and dies on git "dubious ownership".

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5820_wsl_worker_bin.bats`

## What It Does

T-5820 — on WSL, `command -v claude` can find the Windows npm install under /mnt/c/. A review
worker running it sees the repo as \\wsl.localhost\... and dies on git "dubious ownership".
The claude-kind review worker must never be a binary on a Windows mount.
The mount pattern (_WIN_MOUNT_RE) is overridden after sourcing, so no real /mnt/c is needed.
The dispatch tests run cmd_dispatch itself in a sandbox project; every binary is a stub.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5820_wsl_worker_bin.yaml`*
*Last verified: 2026-12-23*
