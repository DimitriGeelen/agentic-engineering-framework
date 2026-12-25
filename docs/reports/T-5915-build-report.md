# T-5915 build report: aef-task-lifecycle declares its data, statuses and branch rules

`aef-task-lifecycle` v6 is saved and current. The map's declared status changes are now compared with
the transitions `update-task.sh` allows, both ways, and today they are exactly the same six.

## What each step declares

Task fields come from `policy/aef-field-catalog.json` (unchanged). Every update or upsert has a match field.

| Step | Reads | Writes | Status required | Status left |
|---|---|---|---|---|
| create the task | - | Task (create) | - | captured |
| parked in the backlog | Task | Task: horizon next or later | captured, started-work | captured |
| start work | Task | Task (horizon now), Focus, Session | captured | started-work |
| do the work | Focus, Task | Task: criteria, checks, decisions, log | started-work, issues | started-work |
| fix the problem | Task | Task: log; Pattern, Learning (create) | started-work | issues |
| completion checks | Task, Verdict | Task: finish date, owner, components | started-work, issues | work-completed |
| operator reviews | Task (owner human) | Task: operator criteria | work-completed | unchanged |
| archive the task | Task | Task: horizon; Focus; Episodic, Decision (create) | work-completed | unchanged |

Two readings to know about:

- **Completion checks:** work-completed is what the step leaves when it succeeds. A refused check exits 1
  and leaves the status alone; the expectation's description says so.
- **Create the task:** `fw work-on "name"` writes started-work directly (`--start`). The map keeps create
  and start as two steps, and the description says they can be one write.

| Gateway | Condition | Default |
|---|---|---|
| ready to start now? | `horizon = now`; `horizon = next \| later` | none needed |
| issues encountered? | `NEW_STATUS = issues` | no: go to the checks |
| completion checks pass? | a completion gate exits 1 (P-010, P-011 or another close gate) | pass |
| checks left for the operator? | `PARTIAL_COMPLETE = true (HUMAN_AC_CHECKED < HUMAN_AC_TOTAL)` | no: archive |

**Corrected on the map:** "operator reviews the remaining checks" was marked started-work. The code sets
work-completed before the review, and the file only stays in `active/`. The arrow check could not see this,
because both readings give the same six arrows. Ids, uids, flows and layout are unchanged.

## Validator

`validate-workflow-0.55.0.py --field-catalog policy/aef-field-catalog.json`: no findings, also with
`--strict`. v5 had four gateway warnings. No warning remains to explain.

## The new check

`tools/corpus_conformance.py --state-changes`, run by `fw audit --section workflow-maps`:

| Finding | Audit |
|---|---|
| a step declares a change the code forbids | FAIL, naming the step and both statuses |
| the code allows a change no step declares | WARN |
| a status is declared in a form that cannot be compared | WARN |
| the map declares no status at all | info (the coverage line already warns) |
| the check cannot run | FAIL |

- It compares with `status-transitions.yaml`, the table `update-task.sh` enforces (legacy entries excluded).
- It is in `workflow-maps`, not beside the arrow check in `structure`: `structure` runs at pre-push, so a
  FAIL there would refuse every push of unrelated work (the T-5914 reason). The arrow check is unchanged.
- It compares the required and resulting status within one step. It does not check that the status one
  step leaves is one the next step accepts.

Also fixed: `corpus_lint` reported `aef:value` inside `aef:io` as text nobody reads. Other text inside
`aef:io` is still reported.

## Findings for 832 (for the parent to send)

1. **Setting a field to null cannot be stated.** Archiving clears `horizon` and the session focus.
   `const=""` contradicts the catalog's own rule for both fields, and `absent` is wrong because null counts as
   present (v1.1 rule 8.3). We used an `aef:expect` with only a description. Is there a better form?
2. **One field, two roles.** Archiving finds the focus by `current_task` and then clears that same field.
   `role` takes one value, so the map shows the match and not the write.
3. **A single-record object still needs a match field.** Focus is one record per session with no key of its
   own. We named `focus_session`, which the step also writes.
4. **A result that depends on the branch.** A checking step followed by a gateway leaves work-completed only
   on pass. We state the success result, following rule 8.5. Is that the intended reading?
5. **Object types missing from the catalog pass silently.** Pattern, Learning, Episodic and Decision are
   `typeRef`s with no catalog entity, and the validator reports nothing, so a mistyped object name would
   not be noticed either. A note-level finding would help.
6. **Labels on default branches.** The guide says the default branch is unlabelled. We kept the existing
   labels ("no", "pass") for readers; the validator accepts them. Is a label a problem anywhere?

## For AEF, not fixed here

- The catalog has no entity for Pattern, Learning, Episodic or Decision, and no `Task.date_finalised`,
  which the finalising close writes.
- The coverage line's "steps with a declared state change 8" counts steps that state any status. Five of
  the eight change it, and create sets the first one.
- The workflow-maps audit reports one validator error on another map: `draft-inception-readiness@v2`,
  `E-INCEPTION-NOT-SOVEREIGN` on `agt_3_explore`. It was there before this task.

## Commits

- `e92c5ee1f` the check, the lint fix, tests, fabric card
- `6fb2120b8` map v6 with `meta.json`, version census 61 to 62, the v3 comparison test
- `0a5a9f492` vendor sync
- this report and the task file: the commit that adds this file

## Checks

- 39 pytest files that name the changed code or the map store: 572 passed without `PROJECT_ROOT`, then
  572 passed with it.
- 4 related bats files: 34 ok. One test skipped while another audit held the lock; it passed on a later run.
- `fw test invariants`: 175 ok, none failed. `fw vendor self --check --task T-5915`: in sync.
- Live `fw audit --section workflow-maps`: PASS for this map (data 8/8, gateways 4/4, status changes match).

Criterion 6 stays open until the parent has sent the findings to 832. The task is not closed.
