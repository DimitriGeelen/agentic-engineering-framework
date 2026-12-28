# t5987_cron_target_main_checkout

> T-5987: the deployed crontab is named for the MAIN checkout, whichever checkout `fw cron install` runs from.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5987_cron_target_main_checkout.bats`

## What It Does

T-5987: the deployed crontab is named for the MAIN checkout, whichever checkout
`fw cron install` runs from.
Field report (010-termlink msg 2afe06e9): an install from a linked worktree wrote
a second /etc/cron.d file named after the worktree. 34 of its 35 lines duplicated
the project's own file, so production jobs ran twice for 4.5 months. T-4822 had
made the job LINES name the main checkout, not the FILE NAME.
Temp repos and a temp FW_CRON_INSTALL_DIR only: /etc/cron.d is never touched.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5987_cron_target_main_checkout.yaml`*
*Last verified: 2026-12-27*
