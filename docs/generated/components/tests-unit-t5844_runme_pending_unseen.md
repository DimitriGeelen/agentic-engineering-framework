# t5844_runme_pending_unseen

> T-5844: `fw runme pending` was silent about a handed-over run nobody watched.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5844_runme_pending_unseen.bats`

## What It Does

T-5844: `fw runme pending` was silent about a handed-over run nobody watched. A watch removed
watch.json once it reported EXIT, so a finished run that was never watched looked exactly like
one that was (AEF-ontology-agent PL-009: a be.120 run finished unseen on 13 Dec). The watch now
writes `reported` (the run's id); pending names FINISHED UNSEEN once per run, and HANDED OVER,
NEVER WATCHED for a runme nobody has run or watched.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5844_runme_pending_unseen.yaml`*
*Last verified: 2026-12-24*
