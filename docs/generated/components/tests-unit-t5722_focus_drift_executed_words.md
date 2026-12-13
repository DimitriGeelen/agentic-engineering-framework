# t5722_focus_drift_executed_words

> T-5722: the focus-drift gate (T-1730) takes a target for patterns 1 and 2 (`fw task update T-N`, `fw context add-* --task T-N`) only from commands bash would RUN, read by lib/drift_target.py.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5722_focus_drift_executed_words.bats`

## What It Does

T-5722: the focus-drift gate (T-1730) takes a target for patterns 1 and 2
(`fw task update T-N`, `fw context add-* --task T-N`) only from commands bash
would RUN, read by lib/drift_target.py. Text that merely mentions such a
command (an echo, a grep pattern, printf) is data.
Origin: codex seat, T-2410 rung-5 panel, 2026-12-11 — `echo "example fw task
update T-1200 --status started-work"` was refused while focused on T-1100.
The operator directed this task on the condition that a real cross-task command
is still refused: the CONTROL cases below cover every executed position the
helper reads, plus the fail-closed fallbacks (unparseable text, helper absent).

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5722_focus_drift_executed_words.yaml`*
*Last verified: 2026-12-12*
