# doctor-trusted-read-scripts

> lib/doctor-trusted-read-scripts.sh — T-5855

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/doctor-trusted-read-scripts.sh`

## What It Does

lib/doctor-trusted-read-scripts.sh — T-5855
`fw doctor` check: the read-only scripts a project declares in .trusted-read-scripts, which
the no-task gate admits (agents/context/lib/safe-commands.sh, _fw_is_declared_read_script).
Lists each entry and flags the ones the gate will refuse: missing, untracked, modified,
reached through a symlink, or outside the project. Uses the gate's own functions, so the
two cannot disagree. Prints nothing for a project that declares none. WARN, never FAIL.
doctor_trusted_read_scripts <project_root>
Adds to do_doctor's `warnings` counter (dynamic scope). Always returns 0.

---
*Auto-generated from Component Fabric. Card: `lib-doctor-trusted-read-scripts.yaml`*
*Last verified: 2026-12-24*
