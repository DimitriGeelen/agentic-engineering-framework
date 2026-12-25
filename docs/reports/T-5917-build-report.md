# T-5917 build report: session, dispatch and Tier 0 maps declare their data, states and branch rules

`aef-session-lifecycle` v3, `aef-dispatch-loop` v5 and `aef-tier0-escalation` v3 are saved and current.
All 20 steps declare data in or out, and every branch of a deciding gateway has a condition or is the
default. Ids, uids, flows and positions are unchanged (compared by script). The maps follow both sets of
patterns settled with 832.

**Act on first:** a Tier 0 approval given in Watchtower is not reliably single-use. See the first item under
"Gaps in our own code".

## aef-session-lifecycle v3

| Step | Reads | Writes | Requires | Leaves |
|---|---|---|---|---|
| session init | last handover, task | session, focus; old budget reading deleted | - | session active; a focused task |
| work loop | focus, task | task, budget reading | a focused task; started-work or issues | band by `Rule:` line |
| session capture | budget reading, open observations | tasks, learnings, decisions, observations (create) | budget critical | tasks captured; observations pending |
| handover | session, open tasks, previous handover | handover, restart signal | - | narrative pending |
| push-verify | earlier push failures | push failures | - | by `Rule:` lines |
| operator review | handover, tasks waiting for review | tasks, inception decisions | work-completed | - |

| Gateway | Condition | Default |
|---|---|---|
| budget critical? | `level = critical` | no |
| restart requested? | restart signal present and less than 300 seconds old | no |

**Text corrected because the code has moved on:** the fixed 225K/255K/285K budget bands, the restart with
`claude -c` (it is a fresh session), pushing to all remotes (it is origin only), and advancing `master` at
session end (only a release does that).

## aef-dispatch-loop v5

| Step | Reads | Writes | Requires | Leaves |
|---|---|---|---|---|
| record the dispatch | task, workflow file | dispatch (create) | workflow not marked inline | pending |
| start the worker | dispatch | worker run, dispatch, result on the bus | pending | run: running, then done or failed; dispatch outcome by `Rule:` line |
| operator answers the pause | paused dispatch | - | paused, with a question | - |
| record the retry | paused dispatch, task | retry dispatch (create) | paused | pending, naming the paused one |
| evaluate the outcome | ended dispatch, task | dispatch outcome (create) | success or error | - |

Gateway "worker paused?": `outcome = paused` and `outcome = success | error`.

## aef-tier0-escalation v3

| Step | Reads | Writes | Requires | Leaves |
|---|---|---|---|---|
| scan | Bash tool call | - | - | - |
| look for an approval | tool call, action approvals, command approval, Watchtower request | lapsed approvals | - | expired, or deleted |
| use the approval | the approval that matched | the same | approved | admitted (push) or consumed |
| write the bypass log | used action approvals | bypass log entry (create) | admitted or consumed | - |
| stop the command | tool call, earlier rejection | request, actions to approve | - | request pending |
| notify | request | push message | pending | - |
| operator reviews | request, actions | approvals, request | pending | by `Rule:` lines |
| record a rejection | request | request | pending | rejected |
| retry | the three kinds of approval | tool call | approved | - |

| Gateway | Condition | Default |
|---|---|---|
| destructive pattern matched? | a Tier 0 pattern matches the command text | no |
| valid approval already on file? | a live, unused approval matches every action or the exact command | no |
| disposition? | `decision = approved`; `decision = rejected` | none needed |

Two notes are corrected: a duplicate firing is recognised by tool call, not by equal text, and `fw audit`
checks only that the bypass log exists.

## Validator

`validate-workflow-0.55.0.py --strict --field-catalog policy/aef-field-catalog.json`: no errors and no data
or gateway warnings on any of the three (the old versions had six gateway warnings). One warning remains, on
the Tier 0 map, and was there before: `W-TYPE-LANE-MISMATCH` on "record a rejection", a system step drawn in
the operator's lane. Moving it would change the map's structure.

**Ambiguities, following the settled patterns:**

- One record can play two roles in a step (paused and retry dispatch; new and earlier request). Each role
  has its own named entry.
- One worker run passes through two statuses in one step, so it has two entries.
- Of the three kinds of approval, one is enough. They are separate reads, and a `Rule:` line gives the order.

## Catalog changes

193 attributes became 261, and 16 objects became 26.

- **New objects:** RestartSignal, PushState, Learning, Decision, Observation, DispatchWorkflow, BusResult,
  Tier0ActionRequest, Tier0CommandApproval, BypassEntry.
- **New on existing objects:** `Handover.where_we_are`, `.suggested_first_action`; `Dispatch.terminal_event`,
  `.events_count`, `.worker_writes`; `Tier0Approval.call_id`.
- Two object types have no catalog entry because other systems own them: `ToolCall` (Claude Code) and
  `Notification` (ntfy). All other types were checked and are in the catalog.
- The task-lifecycle map and both inception maps still validate with no findings.

## Findings for 832 (for the parent to send)

1. **Alternatives with their own required state.** The retry needs one of three approvals, each with its own
   expected status. Written as separate reads they look as if all three are required. This is a stronger case
   than the any-of lookups already discussed, because the expectations are wrong when read together.
2. **An entry that applies only sometimes.** The restart signal, the action request and the worker run are
   each written only in some cases. Nothing on an io can say so; we use a `Rule:` line.
3. **Events cannot show data.** The validator counts data on steps only. "Worker result on bus" is an event
   that receives an object, and we had to put that object on the step before it. May an event carry `aef:io`?
4. **One record, two statuses in one step.** A worker run is created as running and ends as done or failed in
   the same step. Two entries with different names look like two records.
5. **Objects another system owns.** The planned `W-XML-IO-TYPE-UNKNOWN` will report `ToolCall` and
   `Notification`. Should we add catalog rows with that system's id, or will an io whose
   `sourceSystem`/`targetSystem` is not ours be exempt?

## Gaps in our own code, not fixed here

1. **Security: a Watchtower approval is not reliably single-use.** Reproduced in a scratch project. Details
   and a possible fix are in `.context/private/security/T-5917/` (git-ignored) until it is fixed. It needs
   its own task.
2. **An answered pause is never run.** `fw pause resolve` and the Watchtower form record the retry as
   pending, and no code starts a worker for a dispatch that is already recorded. The map's arrow from the
   retry back to the worker has no code behind it.
3. **A worker that leaves no last event counts as success.** `lib/spawn.py` `_classify_status` does this by
   contract, so a worker that was killed or timed out without a result is recorded as a success.
4. **Most dispatches stay pending.** 10,191 of 10,993 rows in `.context/dispatches.jsonl` do, including all
   2,993 of kind `ollama-direct`: `fw ask` records an outcome row but never updates the dispatch. The cause
   for the other kinds was not looked into.
5. **`verification_passed` is always true at task close.** The close calls `fw outcome backprop
   --skip-verification`, which records true without running anything, also when the checks were skipped.
6. **Approving in the terminal leaves the Watchtower request pending**, so an approval that was already used
   still looks like it is waiting.
7. **The bypass log is thin.** None of its 98 Tier 0 entries names a task, and a failure to write an entry is
   not reported.
8. **A session is never closed.** `session.yaml` stays `active`; nothing records the end.
9. **The session map leaves out two paths:** a session that ends below the critical band, and an armed
   continuous run, which restarts without a signal. The second is now in the gateway's note.
10. **"Worker result on bus" does not match the code.** The outcome comes from the worker's own result file.
    The event is unchanged; a `Rule:` line on the step before it says so.

## Commits

- `9f330356f` catalog, its generator and test
- `385204fa3` the three maps with `meta.json`, version census 64 to 67
- `29d32d578` vendored copy of the catalog and generator
- this report and the task file: the commit that adds this file

## Checks

- 30 pytest files that name the map store, the catalog or their checkers: 495 passed without `PROJECT_ROOT`,
  then 495 passed with it. In each run one of the four processes exited 134 after all its tests had passed,
  the crash at exit recorded in the T-5922 report.
- `fw test invariants`: 175 ok. Four related bats files: 45 ok, of which one was skipped.
- **Not run: that skipped test** (the audit reading the real store) **and the live
  `fw audit --section workflow-maps`.** Another audit held the lock on every attempt. The checker behind the
  section, `lib/workflow_map_check.py`, run directly on the live store, reports all three maps full (6/6, 5/5
  and 9/9 steps).
- Map-to-code check, all five registered maps: pass. The status-change comparison does not cover these
  three maps.
- `fw vendor self --check --task T-5917`: in sync. No file under `web/` changed.

One slip: a file search of mine tripped the Tier 0 gate and put an approval card in the operator's queue.
I withdrew it at once (`66ce8602ffc3`); nothing was approved.

The criterion on findings stays open until the parent has sent them to 832. The task is not closed.
