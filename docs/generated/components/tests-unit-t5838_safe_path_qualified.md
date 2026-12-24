# t5838_safe_path_qualified

> T-5838 — the no-task allowlist judged a command by the BASENAME of its first word, so `./cat f` matched the `cat` arm while running whatever file sits at ./cat.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5838_safe_path_qualified.bats`

## What It Does

T-5838 — the no-task allowlist judged a command by the BASENAME of its first word, so
`./cat f` matched the `cat` arm while running whatever file sits at ./cat. Same for the
`fw` and `checkpoint.sh` arms and for wrappers (`/tmp/x/timeout 5 cat f`). Found by the
claude-code seat reviewing T-5836. Through the real hook with focus null
(exit 0 = admitted, exit 2 = refused). The hook only judges text; nothing here is run.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5838_safe_path_qualified.yaml`*
*Last verified: 2026-12-23*
