# t5845_focus_drift_ssh

> T-5845: an ssh remote command is a drift target. ssh joins the words after the host and runs them in the remote shell exactly as `sh -c` runs its string; the host can be this machine or a pool worker on the same repo.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5845_focus_drift_ssh.bats`

## What It Does

T-5845: an ssh remote command is a drift target. ssh joins the words after the host and runs
them in the remote shell exactly as `sh -c` runs its string; the host can be this machine or a
pool worker on the same repo. Reported by 832-Workflow-designer (msg 9a1d1c13, their T-1906).
Before: `ssh host "cd /x && fw task update T-B …"` gave no target (one word, never parsed) and
the hook admitted it. Through the REAL hook, FRAMEWORK_ROOT pinned to this tree.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5845_focus_drift_ssh.yaml`*
*Last verified: 2026-12-23*
