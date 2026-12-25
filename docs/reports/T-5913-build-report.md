# T-5913 build report: AEF's own field catalog

Slice 1 of inception T-5912. Status: built and tested; one criterion open (the parent sends the questions for 832).

## Result

- `policy/aef-field-catalog.json`: format v1, 179 attributes over 15 objects, 26 of them with allowed values.
- `tools/field_catalog.py generate | check`: writes the catalog from the code, or exits 1 when the committed file no longer matches it.
- `.framework.yaml`: `DESIGNER_FIELD_CATALOG` points at the new file. The running Watchtower serves it at `/api/field-catalog` without a restart (no `web/` file changed). The sample stays in `docs/examples/`.

| Object | Attributes | Read from |
|---|---:|---|
| Task | 29 | `.tasks/templates/default.md`, `status-transitions.yaml` |
| Inception | 9 | `.tasks/templates/inception.md`, `lib/inception_lifecycle.py`, `lib/inception.sh` |
| InceptionQuestion | 4 | `lib/inception-readiness.sh`, `.tasks/templates/inception.md` |
| InceptionDecision | 5 | `lib/inception.sh` |
| Session, Focus | 9, 6 | `agents/context/lib/init.sh`, `agents/context/lib/focus.sh` |
| Handover | 15 | `agents/handover/handover.sh` |
| Budget | 5 | `agents/context/budget-gate.sh`, `lib/budget_ladder.py` |
| Dispatch | 20 | `lib/resolver.py`, `lib/spawn.py` |
| DispatchOutcome | 10 | `lib/outcome.py` |
| WorkerRun | 12 | `agents/termlink/termlink.sh` |
| Verdict | 18 | `lib/verdict_ledger.py`, `lib/delegation.py`, `lib/judge_verdict.py` |
| Tier0Request | 8 | `agents/context/check-tier0.sh`, `web/blueprints/approvals.py`, `lib/approval_withdraw.py` |
| Tier0Approval | 12 | `lib/tier0_action.py` |
| Arc | 17 | `lib/arc.sh` |

## What is derived and what is written by hand

- **Derived every run:** allowed values, the task-id pattern, and the field list of each object that is written from one template or literal.
- **By hand:** meanings, types, key roles, and which fields to leave out (each with a reason in the file).
- **Refused:** a field the code adds to, renames in or removes from such a template or literal, and a value reader that finds nothing. New values flow in at `generate`; until then `check` and the unit test fail.
- **Weaker spot:** fields written outside the main template (marked `via`) are only checked to still exist in the code. A new field of that kind is not noticed.

## Checked against real records

- **Compared:** id, status, type, owner and horizon of the 1,117 active tasks; all dispatch, verdict, arc and Tier 0 request records; the last 58 handovers; 157 worker runs; the current session, focus and budget files. None holds a value the final catalog forbids.
- **Two mistakes in the first draft, now corrected:**
  - A dispatch's `task_id` is not always a T-number (`WM-002`, `ask-adhoc`), so it has no pattern.
  - Abandoning an arc writes `abandoned_at` and `abandonment_reason`, not `closed_at`.
- **Not compared:** there were no Tier 0 approval records, so those values rest on the code alone.

## Tests

| Check | Result |
|---|---|
| Catalog, field-catalog endpoint, validate endpoint, inception lifecycle and importer fidelity tests, with `PROJECT_ROOT` | 110 passed |
| The same without `PROJECT_ROOT`, run afterwards | 110 passed |
| `t4392_self_vendor_tools.bats`, `t4847_config_set_preserves_lines.bats`, with and then without `PROJECT_ROOT` | 14 ok, 14 ok, none skipped |
| `bin/fw test invariants` | 175 ok, none skipped |
| `bin/fw vendor self --check` | in sync |

`tests/unit/test_t5913_field_catalog.py` (17 tests) also runs the pinned validator's own command with `--field-catalog` on 832's `s4-exemplar.bpmn` with a task update added. A correct status is clean, an unknown status gives E-XML-IO-EXPECT-CONTRADICTS, and an unknown field or wrong object gives the matching warning.

## For the map slices (T-5915 to T-5920)

- An inception's status is a **Task** field. Use a Task io for `aef.task.status` and an Inception io for the recommendation; mixing them gives W-XML-IO-FIELD-ENTITY.
- `fw resolver dispatch` writes a **Dispatch**; `fw termlink dispatch` writes a **WorkerRun**. Their status words differ (`success`/`error` and `done`/`failed`).
- `Task.status` allows the four values that can be set. The legacy `refined` and `blocked` are left out, so a map that expects them gets an error.
- **Not in the catalog yet:** audit findings, onboarding, pull request and learning objects (T-5918 adds what its maps lack; T-5919 will likely need the learning objects), and the session restart signal.

## Questions for 832 (for the parent to send)

1. `sources`: we put the repository path of the file that owns the field there. Is that acceptable, or must it be a source-system id?
2. We fill both `dataType` (`string`, `dateTime`, `integer`, …) and `datatype` (`xsd:…`). Is there a fixed vocabulary for `dataType`?
3. How should a list or an object field be typed? We write `dataType: list` or `object` and leave `datatype` out.
4. Is there a key for a numeric range (confidence 0 to 3)? We only say it in `description`.
5. One record can be two objects: an inception is also a task. Can an entity extend another, so that an Inception io may carry `aef.task.status` without W-XML-IO-FIELD-ENTITY?

## Commits

- `9012f0783`: catalog, generator, tests, config, fabric card
- `b17c91e0b`: vendored copy
- The commit titled "T-5913: build report and task file" (a commit cannot name its own hash)
