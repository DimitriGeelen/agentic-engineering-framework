# task_pair_acd

> Task-pair §ACD gate (P-012). G-066 prong 2 — detect substrate-vs- deliverable conflation at work-completed time. Mirror of T-1668/T-1671's arc-level gate at the per-task level.

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/task_pair_acd.sh`

## What It Does

lib/task_pair_acd.sh
Task-pair §ACD gate (P-012). G-066 prong 2 — detect substrate-vs-
deliverable conflation at work-completed time. Mirror of T-1668/T-1671's
arc-level gate at the per-task level.
Built from T-1713 GO decision (2026-05-04). T-1713 itself shipped the
pattern G-066 documents: inception with GO scope, no build task ever
filed, gate never wired. T-1762 closes that loop.
Public functions:
extract_deliverables <inception_task_file>
Print one promised deliverable per line from the inception's

## Dependencies (1)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [task_pair_acd-py](/docs/generated/lib-task_pair_acd-py) | calls | Task-pair §ACD gate (P-012, T-1762) — Python core. Parses inception Recommendation->Decomposition headings, verifies promised follow-up build tasks shipped via related_tasks chain. Mirror of T-1668/T-1671 arc-level §ACD gate at task-pair level (G-066 prong 2 implementation per T-1713 GO). |

## Used By (7)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [update-task](/docs/generated/agents-task-create-update-task) | called_by | Task Update Agent - Status transitions with auto-triggers |
| [test_review_code_inline](/docs/generated/tests-playwright-test_review_code_inline) | called_by | T-1765: Pin the visual contract that prose-context `<code>` elements flow inline (not as atomic inline-blocks) so long backticked paths break gracefully with surrounding text rather than dropping wholesale to the next line. |
| [test_file_route_extensions](/docs/generated/tests-unit-test_file_route_extensions) | called_by | T-1764: Regression tests for the /file/<path> route. |
| [test_task_pair_acd_gate](/docs/generated/tests-unit-test_task_pair_acd_gate) | called_by | T-1762: task-pair §ACD gate (P-012) — gate behaviour (T-1713 Spike 3) |
| [test_task_pair_acd_parser](/docs/generated/tests-unit-test_task_pair_acd_parser) | called_by | T-1762: task-pair §ACD gate (P-012) — parser spike (T-1713 Spike 1) |
| [test_task_pair_acd_gate](/docs/generated/tests-unit-test_task_pair_acd_gate) | tested_by | T-1762: task-pair §ACD gate (P-012) — gate behaviour (T-1713 Spike 3) |
| [test_task_pair_acd_parser](/docs/generated/tests-unit-test_task_pair_acd_parser) | tested_by | T-1762: task-pair §ACD gate (P-012) — parser spike (T-1713 Spike 1) |

---
*Auto-generated from Component Fabric. Card: `lib-task_pair_acd.yaml`*
*Last verified: 2026-05-06*
