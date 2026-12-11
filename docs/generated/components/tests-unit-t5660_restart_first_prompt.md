# t5660_restart_first_prompt

> T-5660 — an INTERACTIVE fresh restart may carry a first prompt, so a continuous run carries on instead of stopping at an empty prompt (operator ruling 2026-12-10).

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5660_restart_first_prompt.bats`

## What It Does

T-5660 — an INTERACTIVE fresh restart may carry a first prompt, so a continuous
run carries on instead of stopping at an empty prompt (operator ruling 2026-12-10).
Precedence: armed directive > FW_RESTART_PROMPT (`off` disables all) > focus
anchor goal 1 (read through lib/anchor.py) > .context/restart-prompt.md > nothing.
Headless restarts and FW_RESTART_MODE=continue are untouched; the fw-<dir> session
name is kept. The wrapper runs for real against a stub `claude` that records argv
(one line per launch: argc, then each argument tab-separated), as in t3629.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5660_restart_first_prompt.yaml`*
*Last verified: 2026-12-10*
