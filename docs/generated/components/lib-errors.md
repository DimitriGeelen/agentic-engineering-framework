# errors

> Consistent error/warning/info output functions with TTY-aware coloring. Provides die(), error(), warn(), info(), success(), block() with standardized exit codes (0=ok, 1=error, 2=blocking). Auto-sourced by lib/paths.sh.

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/errors.sh`

**Tags:** `shell`, `errors`, `output`, `usability`, `core`

## What It Does

lib/errors.sh — Consistent error/warning/info output for the framework
Provides colored, TTY-aware output functions with standardized exit codes.
Replaces ad-hoc echo/exit patterns across 25+ agent scripts.
Usage: source "$FRAMEWORK_ROOT/lib/errors.sh"
Functions:
die MESSAGE [EXIT_CODE]   — Print error and exit (default: 1)
error MESSAGE             — Print error to stderr (no exit)
warn MESSAGE              — Print warning to stderr
info MESSAGE              — Print info to stdout
success MESSAGE           — Print success to stdout

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [colors](/docs/generated/lib-colors) | calls | Terminal color definitions: BOLD, RED, GREEN, YELLOW, CYAN, NC (no color). Sourced by all framework scripts for consistent output. |

## Used By (32)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [context-dispatcher](/docs/generated/context-dispatcher) | called_by | Central dispatcher for all context agent commands (init, focus, add-learning, add-pattern, add-decision, status, generate-episodic) |
| [handover](/docs/generated/agents-handover-handover) | called_by | Handover Agent - Mechanical Operations |
| [healing](/docs/generated/agents-healing-healing) | called_by | Healing Agent - Antifragile error recovery and pattern learning |
| [create-task](/docs/generated/agents-task-create-create-task) | called_by | Task Creation Agent - Mechanical Operations |
| [update-task](/docs/generated/agents-task-create-update-task) | called_by | Task Update Agent - Status transitions with auto-triggers |
| [paths](/docs/generated/lib-paths) | called_by | Centralized path resolution for the framework. Sets FRAMEWORK_ROOT, PROJECT_ROOT, TASKS_DIR, CONTEXT_DIR. Replaces the 3-line SCRIPT_DIR/FRAMEWORK_ROOT/PROJECT_ROOT pattern previously duplicated across 25+ agent scripts. Also sources lib/compat.sh for cross-platform helpers. |
| [inception_decide_ac_tick](/docs/generated/tests-unit-inception_decide_ac_tick) | called_by | Unit tests for T-1324 — tick_inception_decide_acs auto-ticks the templated [REVIEW]/[RUBBER-STAMP] Human AC after fw inception decide writes the Decision block, so the work-completed gate does not leave the task in partial-complete forever (G-008; P-039). |
| [inception_decide_atomicity](/docs/generated/tests-unit-inception_decide_atomicity) | called_by | T-1503: do_inception_decide must be atomic — either fully succeeds (Decision section + Updates entry + status=work-completed) or leaves the task body untouched. |
| [inception_tick_decision_recorded](/docs/generated/tests-unit-inception_tick_decision_recorded) | called_by | Unit tests for T-1466 — tick_inception_decide_acs recognizes `[Inception decision recorded]` AC wording when ## Recommendation exists. |
| [inception_tick_marker](/docs/generated/tests-unit-inception_tick_marker) | called_by | T-1472 (OBS-019 Level D): tick_inception_decide_acs detects ceremonial ACs via `<!-- @auto-tick-on-decide -->` markers — text-wording independent. |
| [lib_assumption](/docs/generated/tests-unit-lib_assumption) | called_by | Unit tests for assumption (11 tests) |
| [lib_bus](/docs/generated/tests-unit-lib_bus) | called_by | Unit tests for bus (24 tests) |
| [lib_dispatch](/docs/generated/tests-unit-lib_dispatch) | called_by | Unit tests for dispatch (9 tests) |
| [lib_errors](/docs/generated/tests-unit-lib_errors) | called_by | Unit tests for errors (11 tests) |
| [lib_inception](/docs/generated/tests-unit-lib_inception) | called_by | Unit tests for inception (12 tests) |
| [lib_init](/docs/generated/tests-unit-lib_init) | called_by | Unit tests for lib/init.sh |
| [lib_setup](/docs/generated/tests-unit-lib_setup) | called_by | Unit tests for setup (2 tests) |
| [lib_update](/docs/generated/tests-unit-lib_update) | called_by | Unit tests for update (3 tests) |
| [lib_version](/docs/generated/tests-unit-lib_version) | called_by | Unit tests for version (16 tests) |
| [inception_decide_ac_tick](/docs/generated/tests-unit-inception_decide_ac_tick) | tested_by | Unit tests for T-1324 — tick_inception_decide_acs auto-ticks the templated [REVIEW]/[RUBBER-STAMP] Human AC after fw inception decide writes the Decision block, so the work-completed gate does not leave the task in partial-complete forever (G-008; P-039). |
| [inception_decide_atomicity](/docs/generated/tests-unit-inception_decide_atomicity) | tested_by | T-1503: do_inception_decide must be atomic — either fully succeeds (Decision section + Updates entry + status=work-completed) or leaves the task body untouched. |
| [inception_tick_decision_recorded](/docs/generated/tests-unit-inception_tick_decision_recorded) | tested_by | Unit tests for T-1466 — tick_inception_decide_acs recognizes `[Inception decision recorded]` AC wording when ## Recommendation exists. |
| [inception_tick_marker](/docs/generated/tests-unit-inception_tick_marker) | tested_by | T-1472 (OBS-019 Level D): tick_inception_decide_acs detects ceremonial ACs via `<!-- @auto-tick-on-decide -->` markers — text-wording independent. |
| [lib_assumption](/docs/generated/tests-unit-lib_assumption) | tested_by | Unit tests for assumption (11 tests) |
| [lib_bus](/docs/generated/tests-unit-lib_bus) | tested_by | Unit tests for bus (24 tests) |
| [lib_dispatch](/docs/generated/tests-unit-lib_dispatch) | tested_by | Unit tests for dispatch (9 tests) |
| [lib_errors](/docs/generated/tests-unit-lib_errors) | tested_by | Unit tests for errors (11 tests) |
| [lib_inception](/docs/generated/tests-unit-lib_inception) | tested_by | Unit tests for inception (12 tests) |
| [lib_init](/docs/generated/tests-unit-lib_init) | tested_by | Unit tests for lib/init.sh |
| [lib_setup](/docs/generated/tests-unit-lib_setup) | tested_by | Unit tests for setup (2 tests) |
| [lib_update](/docs/generated/tests-unit-lib_update) | tested_by | Unit tests for update (3 tests) |
| [lib_version](/docs/generated/tests-unit-lib_version) | tested_by | Unit tests for version (16 tests) |

## Related

### Tasks
- T-797: Shellcheck cleanup: audit.sh and remaining framework scripts
- T-848: Sync vendored .agentic-framework/ with all recent fixes

---
*Auto-generated from Component Fabric. Card: `lib-errors.yaml`*
*Last verified: 2026-03-10*
