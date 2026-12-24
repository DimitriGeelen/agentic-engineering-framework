# t5836_safe_tac

> T-5836 — the no-task read allowlist: `tac` is admitted like `cat`; three reads 832 listed (msg 1db5bc39) stay refused on purpose, and /resume's step 5 uses a line the gate admits.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5836_safe_tac.bats`

## What It Does

T-5836 — the no-task read allowlist: `tac` is admitted like `cat`; three reads 832 listed
(msg 1db5bc39) stay refused on purpose, and /resume's step 5 uses a line the gate admits.
Every case goes through the real hook (agents/context/check-active-task.sh) with focus
null — the state where only is_bash_safe_command lets a Bash command through.
exit 0 = admitted, exit 2 = refused (no active task).

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5836_safe_tac.yaml`*
*Last verified: 2026-12-23*
