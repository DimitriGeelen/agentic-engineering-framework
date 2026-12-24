# t5839_focus_drift_fw_git_commit

> T-5839: the focus-drift gate failed OPEN for the fw spelling of a cross-task commit.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5839_focus_drift_fw_git_commit.bats`

## What It Does

T-5839: the focus-drift gate failed OPEN for the fw spelling of a cross-task commit.
Reported by 832-Workflow-designer (msg 3bb80c22): with focus T-A, `git commit -m "T-B: x"`
was refused, but `fw git commit -m "T-B: x"` (the form our own guidance prints) was admitted.
lib/drift_target.py:_commit_target only read commands whose first word was `git`; the hook
trusted the helper's empty answer and skipped the regexes that would have matched.
Through the REAL hook, FRAMEWORK_ROOT pinned to this tree (832's note: a test that lifts the
hook's functions out and inherits a wrong FRAMEWORK_ROOT falls back to the regexes and stays
green on the bug).

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5839_focus_drift_fw_git_commit.yaml`*
*Last verified: 2026-12-23*
