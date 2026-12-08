# doctor-upstream-leftovers

> lib/doctor-upstream-leftovers.sh — T-5623

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/doctor-upstream-leftovers.sh`

## What It Does

lib/doctor-upstream-leftovers.sh — T-5623
`fw doctor` check: <file>.upstream template copies left in the project by
earlier `fw upgrade` runs (lib/upgrade_template_sync.py writes them beside a
consumer-customised template). 150-skills-manager had be.94 and be.97 copies
sit unmerged until they were committed by accident.
Binds consumer projects: the framework repo never has these files, so there
the check prints nothing. Advisory: WARN, never FAIL.
doctor_upstream_leftovers <project_root> <days>
WARN (and warnings+1, do_doctor's counter via dynamic scope) when any copy is
older than <days>; INFO when all are newer; nothing when there are none.

---
*Auto-generated from Component Fabric. Card: `lib-doctor-upstream-leftovers.yaml`*
*Last verified: 2026-12-08*
