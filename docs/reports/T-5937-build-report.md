# T-5937 build report: session, dispatch and Tier 0 maps follow the patterns settled with 832

`aef-session-lifecycle` v4, `aef-dispatch-loop` v6 and `aef-tier0-escalation` v4 are saved and current.
The session and dispatch maps keep every step, flow, id and position (compared by script). The escalation
map gains one gateway.

**Act on first:** T-5930 is still changing. Its second round is uncommitted in this checkout: the Tier 0 hook,
the approvals page and two templates. Two consequences:

- The escalation map describes the **committed** code (`ff2be29ab`). It needs a new version when round 2 lands; see
  "When T-5930 round 2 lands".
- Both edited templates (`_approvals_content.html`, `review.html`) contain `\'\'` inside a Jinja expression. That
  does not parse, so the approvals and review pages fail if Watchtower loads them as they are now.

## What changed

**All three maps**

- The name of an io is the role of the object, the same going in and out (`task`, `dispatch`, `action-approval`).
- What exists or is written only sometimes is a `Rule:` line, no longer an expectation: the restart signal, push
  failures, bus result, action request, earlier rejection and others.
- `present="true"` is gone. It is now `pattern="\S"` (not empty) or a `Rule:` line.

**aef-dispatch-loop v6**

- A worker run is one `worker-run` io (create) that leaves `done` or `failed`. "Running" is only in a `Rule:` line.
- The bus result stays on the step that starts the worker, which creates it. No later step on the map reads it in the
  code, so it was not added to one.

**aef-tier0-escalation v4**

- The three approvals are alternatives in "look for an approval", "use the approval" and "retry". Each step has an
  "exactly one of" `Rule:` line, and the expectations that read as all required are gone. (The task description
  places this retry on the dispatch map; it is on this one.)
- "Write the bypass log" no longer requires an action approval, because an approval of the exact command has none.

## Escalation map corrected to the code after T-5930

| Was | Now |
|---|---|
| Watchtower approval writes a command approval and marks the request | only the request; it is the approval |
| Using an approval always leads to the log and the run | new gateway "approval marked as used?"; "no" goes to HALT |
| Nothing on a log entry that cannot be written | the operator is told and the command still runs |
| Inception decisions approved in Watchtower not described | Watchtower runs them; the request is consumed, and approved again only if that run fails |
| Answering twice not described | the second answer finds no pending request and changes nothing |

One limit is now stated on the map: a push that needs an action approval at git pre-push gets it only in the terminal.

## When T-5930 round 2 lands

Read from its uncommitted diff, so check against the final commit:

- **Operator review and "use the approval":** a request answered in the terminal no longer stays pending; it is
  closed when the approval is used.
- **Operator review:** a decision names one request by a new `request_id`, which also needs a row in the field catalog.
- **Operator review:** an inception decision whose outcome is unknown (for example a timeout) stays consumed.
- **"Write the bypass log":** a run by Watchtower itself also gets an entry.

## Validator

With `--field-catalog policy/aef-field-catalog.json`, also with `--strict`: no findings on the session and dispatch
maps. The escalation map has one warning, which was there before T-5917: `W-TYPE-LANE-MISMATCH` on "record a
rejection", a system step in the operator's lane. It stays: the step records the operator's own answer, and moving it
would change the layout for a warning the validator calls presentational.

`designer_store.py check` is clean. The version count in `test_corpus_lint.py` went from 70 to 73; the number of
flagged versions stays 14.

## Findings for 832 (for the parent to send)

1. **Alternatives as a `Rule:` line lose the checkable state.** "Approved" before and "consumed" after now exist only
   as prose on these steps, so no tool can compare them with the code. We chose this over parallel steps to keep the
   map readable. It is a concrete case if you consider an alternatives group on io; we are not asking for one.
2. **An object that arrives by an event and that no step reads.** You advised keeping it on the receiving step. Our
   bus result has no reader on the map, so we left it on the step that creates it. Is that right?

## Gap in our own code, not fixed here

`lib/tier0_action.py` `use()` writes the bypass-log entry before it saves the approval as used. If that save fails,
the command is stopped although the log says it was admitted. This is from reading the code; it was not reproduced.

## Commits

- `13a2e755d` the three maps with `meta.json`, and the version count
- `9bef61c17` this report and the task file
- the commit after it: the task's own check accepts exactly the one lane warning (the validator exits 1 on it)

## Checks

- **88 pytest files** that name the maps, the catalog or their checkers, without and then with `PROJECT_ROOT`. Not
  all green in this checkout:
  - `test_bpmn_frozen_v1_pin.py`: 1 failure in both passes. It fails the same way on a clean copy of the commit
    before mine, so it is older than this task. It needs its own task.
  - `test_t5227_inception_lifecycle.py`: 1 failure, seen in the second pass: the template error above. It passes on
    a clean copy of the committed code, both ways.
  - `test_t4836_consumer_validator.py`: 4 setup errors, in the second pass only, because `fw vendor` returned 1. It
    passed when run again, and on the clean copy both ways. The cause was not established; framework files were being
    edited at the time.
  - Several of the six processes per pass crashed at exit (signals 6 and 11) after their results were printed, the
    kind of crash the T-5922 report describes.
- **`fw test invariants`:** 175 ok. **4 related bats files:** 51 ok, none skipped.
- **Map-to-code check:** all five registered maps pass, and the task lifecycle's six status changes match.
- **Live `fw audit --section workflow-maps`:** data coverage passes for all three maps (6/6, 5/5 and 9/9 steps). The
  section still exits 2 for `draft-inception-readiness@v2`, an error that was there before.
- **`fw vendor self --check --task T-5937`:** in sync. This task changed nothing under `lib/`, `agents/`, `policy/`
  or `web/`.

One slip: a search of mine contained the gate's own keyword and put an approval card in the operator's queue. I
withdrew it at once (`1bc384d45d84`); nothing was approved.

Four of the five Agent criteria are ticked. The one on matching the code after T-5930 stays open: the map matches
the committed code, but round 2 of T-5930 will change it. Sending the findings to 832 is the parent's. The task is
not closed.
