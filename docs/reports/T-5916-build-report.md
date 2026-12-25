# T-5916 build report: the two inception maps declare their data, required values and branch rules

`aef-inception-lifecycle` v3 and `aef-inception-flow` v3 are saved and current. Ids, uids, flows and
layout are unchanged. Every step declares data in or out, and every gateway branch has a condition.

An inception is also a task, so a step that reads or changes the task status has a Task entry beside
its Inception entry. The maps follow the patterns settled with 832 after the first map: a result that
depends on the decision is stated as what the *next* step requires, and the deciding step carries it
as a `Rule:` line.

## aef-inception-lifecycle v3

| Step | Reads | Writes | Requires | Leaves |
|---|---|---|---|---|
| exploring, waiting on the agent | Inception, Task, questions | Task, questions, assumptions, who holds the next step, research report | EXPLORING; waiting on agent; captured, started-work or issues | started-work, horizon now |
| waiting on a peer | Inception, question | Inception, Task log | EXPLORING; waiting on peer | waiting on agent |
| waiting on the operator | Inception, question | Inception, Task log | EXPLORING; waiting on operator | waiting on agent |
| ready for a recommendation | Inception, questions | recommendation, rationale, evidence | EXPLORING; every question has a disposition and rationale | GO, NO-GO or DEFER |
| awaiting the operator's decision | Inception, questions, Task | InceptionDecision, Task | GO, NO-GO or DEFER; captured, started-work or issues | by `Rule:` lines |
| decided GO, build tasks open | decision, Task, promised decisions, build tasks | build tasks (create) | decision GO; work-completed | build task captured |
| decided NO-GO or DEFER | decision, Task, revisit date | revisit date and evidence needed | NO-GO or DEFER; work-completed, captured or started-work | - |
| closed | Task, build tasks | horizon and focus cleared, work history | work-completed | - |

| Gateway | Conditions |
|---|---|
| who holds the next step? | `waiting_on = peer`; `waiting_on = operator`; every question has a disposition and a rationale |
| decision? | `decision = go`; `decision = no-go \| defer` |

## aef-inception-flow v3

| Step | Reads | Writes | Requires | Leaves |
|---|---|---|---|---|
| file inception | - | Task, Inception (create), Focus | - | captured, type inception, EXPLORING |
| create research artifact | Task, Inception | Task, first question, research report | captured or started-work; EXPLORING | started-work, horizon now; at least one question |
| explore the question, go/no-go | Task, Inception, questions | questions, assumptions, recommendation, decision, Task | started-work; EXPLORING | GO, NO-GO or DEFER; task status by `Rule:` lines |
| file build children | decision, Task, promised decisions | build tasks (create) | decision GO; work-completed | build task captured |
| archive | decision, Task | horizon, revisit date and evidence needed, focus, work history | NO-GO or DEFER; work-completed, captured or started-work | - |

The `decision?` gateway has the same two conditions as in the lifecycle map.

## Validator

`validate-workflow-0.55.0.py --field-catalog policy/aef-field-catalog.json`: no findings on either map,
also with `--strict`. v2 had two gateway warnings on the lifecycle map and one on the flow map.

## Catalog changes

- `InceptionQuestion.confidence` allows 0, 1, 2 and 3, read from the template's `confidence: 0-3`. It is
  written as a list, like every other row; the validator reads that the same as `"0|1|2|3"`. A test
  confirms that an expected value of 4 is refused.
- New on existing objects: `Inception.evidence`, `.go_no_go_criteria`, `.inception_decisions`;
  `InceptionQuestion.question`; `InceptionDecision.diverges_from`; `Task.unlocks_inception_decision`.
- New object `Assumption` (8 fields, from `lib/assumption.sh`).
- 179 attributes became 193. All typeRefs were checked by hand: only `Episodic` and `ResearchReport` have
  no catalog entry.

## Findings for 832 (for the parent to send)

1. **Two objects of the same type in one step.** "File build children" reads the inception's Task, which
   must be work-completed, and creates another Task, which starts captured. Nothing marks them as
   different objects except the free-text `name`, so a reader or tool can pair them as one status change.
   Is there a preferred way to tell them apart?
2. **Results that go together.** After NO-GO the status is work-completed; after DEFER it is captured or
   started-work. The step after the branch covers both, so its input lists all three and cannot say which
   status belongs to which decision. We put it in the description.
3. **An object that is only unique within another.** `IW-1` is unique within its inception, not across
   the project. An InceptionQuestion entry matches on `id` alone; the owning inception cannot be named,
   because the question has no field for it. How should a contained object be matched?
4. **"Every" item in a list.** "Every question has a disposition" is written as `present="true"` with a
   description. Is that read as every instance or as the one matched?
5. **Matching on any of several fields.** Build tasks are found by `unlocks_inception_decision`, or
   `related_tasks`, or the name. Several `role="match"` fields read as all of them together.

## For AEF, not fixed here

- **Map-to-code check (T-5920).** It does not apply to these maps yet: the lifecycle map is not in
  `tools/conformance-registry.yaml`, and the flow map is there for its decision branch labels, which
  still pass. Run by hand, its comparison reports one forbidden change per map,
  work-completed to captured. Both are false: they are finding 1, two different tasks. T-5920 has to
  tell such objects apart. It also reports only changes stated within one step, so the changes made by
  the decision (stated on the following step) are not compared.
- **The deferred arrow has no code behind it.** The lifecycle map draws "deferred, reopened on its
  revisit date" back to exploring. No command does that: a recorded DEFER keeps the inception on "decided
  NO-GO or DEFER" until a new decision replaces it.
- **DEFER does not set a revisit date.** The flow map says "on DEFER set revisit_at", but
  `fw inception decide` never writes it. The maps now say the agent does.
- **DEFER over a GO recommendation can leave the task at started-work.** `update-task.sh` keeps that
  status when the recommendation is GO or NO-GO and every agent criterion is checked (T-1589). The
  exception looks only at the recommendation, not at the operator's decision. The maps state this
  behaviour. It is read from the code and the existing T-1589 tests, not reproduced for a decision.
- **The flow map's archive step covers DEFER too**, though a deferred inception is not archived. A
  `Rule:` line now says so; the step's name is unchanged.

## Commits

- `d1269bef3` catalog, its generator and tests
- `0b9e39236` both maps v3 with `meta.json`, version census 62 to 64
- `259f321ab` vendored copy of the catalog and generator
- this report and the task file: the commit that adds this file

## Checks

- 75 pytest files that name the changed code or the map store (`tests/unit`, `tests/web`): 1003 passed
  without `PROJECT_ROOT`, then 1003 passed with it. Three of the eight processes exited 134 after all
  their tests had passed. That looks like the crash at exit recorded in the T-5922 report; it was not
  investigated here.
- `fw test invariants`: 175 ok. Four related bats files: 43 ok. None failed or skipped.
- `lib/workflow_map_check.py`, the checker behind the workflow-maps audit, run on the live store: both
  maps full (lifecycle 8/8 steps, flow 4/4 tasks). It counts tasks only, so the flow map's collapsed
  "explore" step, which also declares its data, is not in the 4. The full `fw audit` section was not run.
- One Playwright file that names the store (`test_approvals_arc_closure_section.py`) was not run.
- `fw vendor self --check --task T-5916`: in sync. No file under `web/` changed.

The criterion on findings stays open until the parent has sent them to 832. The task is not closed.
