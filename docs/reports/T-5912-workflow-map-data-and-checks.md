# T-5912 — Should our workflow maps declare data and conditions, and be checked against the code?

Status: EXPLORING (inception). Started 2026-12-25 from an operator observation.

## Evidence (measured 2026-12-25)

Latest version of each map in `.context/designer/projects/`:

| Map | Version | io | input | output | expect | tasks | flows | conditions |
|---|---|---|---|---|---|---|---|---|
| aef-audit-cron | v2 | 0 | 0 | 0 | 0 | 4 | 9 | 0 |
| aef-dispatch-loop | v4 | 0 | 0 | 0 | 0 | 5 | 10 | 0 |
| aef-existing-project-onboarding | v2 | 0 | 0 | 0 | 0 | 8 | 8 | 0 |
| aef-github-pr-intake | v3 | 0 | 0 | 0 | 0 | 17 | 31 | 0 |
| aef-greenfield-onboarding | v3 | 0 | 0 | 0 | 0 | 4 | 6 | 0 |
| aef-inception-flow | v2 | 0 | 0 | 0 | 0 | 4 | 9 | 0 |
| aef-inception-lifecycle | v2 | 0 | 0 | 0 | 0 | 8 | 15 | 0 |
| aef-session-lifecycle | v2 | 0 | 0 | 0 | 0 | 6 | 12 | 0 |
| aef-task-lifecycle | v5 | 0 | 0 | 0 | 0 | 8 | 20 | 0 |
| aef-tier0-escalation | v2 | 0 | 0 | 0 | 0 | 9 | 16 | 0 |
| draft-arc-lifecycle | v4 | 0 | 0 | 0 | 0 | 12 | 22 | 0 |
| draft-continuous-run-loop | v5 | 0 | 0 | 0 | 0 | 7 | 21 | 0 |
| draft-exception-handling | v3 | 0 | 0 | 0 | 0 | 9 | 16 | 0 |
| draft-inception-readiness | v2 | 0 | 0 | 0 | 0 | 10 | 18 | 0 |
| draft-knowledge-leveling | v8 | 0 | 0 | 0 | 0 | 5 | 13 | 0 |
| draft-t2584-scratch | v1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| draft-task-creation | v5 | 0 | 0 | 0 | 0 | 9 | 22 | 0 |
| draft-trigger-handling | v6 | 0 | 0 | 0 | 0 | 8 | 20 | 0 |

(io = `<aef:io`, input = `<aef:input`, output = `<aef:output`, expect = `aef:expect`, tasks = task/serviceTask/userTask/scriptTask elements, flows = sequenceFlow, conditions = `conditionExpression`.)

What exists:

- Field catalog served at `/api/field-catalog` (T-4832), e.g. `aef.task.id` / `Task.id`, `Task.status`.
- Pinned validator `vendor/designer/validate-workflow-0.55.0.py` knows `aef:io`, `aef:input`, `aef:output`, `aef:expect`, `--field-catalog` (checks each io field and expect against the catalog; e.g. W-XML-IO-UNWRAPPED, E-XML-IO-EXPECT-CONTRADICTS, W-XML-IO-EXPECT-REDUNDANT). `/api/validate` passes AEF's catalog to it (T-5058).
- Map-to-code check: T-2621, task-lifecycle map edges vs `update-task.sh` transitions (edges only).
- Executable-workflow contracts: `docs/research/executable-workflow/contracts/v1`, `v2` (instance with `current_node`, attempts, evidence) — assume declared io and expectations.

## Why it happened (hypotheses, to confirm)

1. Maps drawn as pictures of who does what and in what order, mostly derived from code after the fact.
2. The data features came later (designer 0.30 field catalog, T-4795); nothing went back to retrofit.
3. Nothing asks for them: no gate, audit or close rule; the validator checks what is present, so an empty map passes (false green).
4. The one map-to-code check compares edges, not data.

## What it costs

- Branch rules live only in code; a map can disagree with the code unnoticed.
- State changes per step are implied, not stated: no data-level map-to-code check.
- Maps cannot feed the executable-workflow work.

## Candidate direction (not decided)

1. Pilot `aef-task-lifecycle`: io per step from the catalog, conditions on gateway flows, `aef:expect` for each state change.
2. Extend T-2621 from edges to data: expected status changes vs what `update-task.sh` allows.
3. Validator with `--field-catalog` in `fw audit`, plus a coverage figure per map (WARN), so absence is visible.
4. ~~Decide per map whether it should carry data.~~ Superseded by the operator (2026-12-25): driven by function across all maps, not by map category.

## Dialogue Log

- 2026-12-25, operator: "all our workflows don't use the input and the output, also don't use the state change validation or the flow validation. Can you reflect on this please?"
- Agent measured the 18 maps (table above), checked the validator, catalog endpoint and T-2621, and gave the reflection (hypotheses 1-4, costs, candidate direction).
- Operator: "yes, file the inception" → T-5912.
- Agent asked IW-1 (which maps), IW-2 (what is checked, where), IW-3 (warning, failure or number).
- Operator, 2026-12-25 (paraphrase of the answer, key words verbatim): IW-1 — all of them; "it's driven by functionality, not by some kind of category": if the workflow has data in/out, conditional links (yes/no), or a flow to a next state, it is part of the map. Asking which map was the wrong question. IW-2 — "I have no idea what you talk about" (too technical; agent records a plain default, open to override). IW-3 — "let's just start working it and work together with 832 ... give feedback."
- Course correction: scope is functional, not per map; start now; collaborate with 832 (the designer's owners) and feed back findings.
- Outcome: recommendation GO; decision at the operator's review.

## Authoring guide from 832 (msg e9ff5399, 2026-12-25)

Sources: 832's `docs/authoring-kit/AUTHORING.md` §4 (conditions), §4b (io, `aef:expect`), §8 (expressions not evaluated); kit exemplar `docs/authoring-kit/exemplar.bpmn` (three `<aef:io>`, two conditioned gateway branches; no `aef:expect` yet — 832 offered to add one); expect syntax in their fixture `tests/fixtures/t1365/value-rules.bpmn`.

- **Data in/out:** `<aef:io>` wrapper is required (else W-XML-IO-UNWRAPPED); one io per business object; `typeRef`, `sourceSystem`/`targetSystem`, `operation` (read | create | update | upsert | delete) — missing ones give W-XML-IO-INCOMPLETE; update/upsert/delete need a `role="match"` field (E-XML-IO-MATCH-MISSING); fields by `fieldRef` from our catalog, checked with `--field-catalog` (W-XML-IO-FIELD-UNKNOWN, W-XML-IO-FIELD-ENTITY). Once a map has io, every step in an authority lane needs it (W-XML-IO-MISSING).
- **Expected values:** `<aef:expect fieldRef="…" const="…" description="…"/>` (or `pattern="…"`) inside the `<aef:input>`/`<aef:output>` it applies to.
- **State transition:** an expect on the status field — on the input, the status the step requires; on the output, the status it leaves.
- **Rules that hold everywhere** (type, length, allowed values) belong in the field catalog, not in each step (repeating the catalog: W-XML-IO-EXPECT-REDUNDANT; contradicting it: E-XML-IO-EXPECT-CONTRADICTS).
- **Yes/no gateways:** label each branch with the source's words (`name="yes, approved"`); when the source states the test, write it as the branch's `<bpmn:conditionExpression>` in those words; the "otherwise" branch is the gateway's unlabelled `default="<flow id>"`. The validator checks every branch has a condition or is the default (W-XML-GW-BRANCH-UNCONDITIONED, W-XML-GW-AMBIGUOUS); it does not evaluate expressions.
- **Versions:** the validator is byte-identical from 0.55.0-be.3 through 0.55.0 and 0.56.0-be.1; nothing in 0.56.0-be.1 touches io, expect or conditions — our 0.55.0 pin is fine for this work.

## Catalog format answers from 832 (msg e9d7f986, 2026-12-25; their docs/reports/T-1312-field-catalog-contract.md)

- Only `ref` is required per row. The validator reads `ref`, `entity`, `notation`/`label`, `in`, `pattern`, `maxLength`, `datatype` (only to recognise xsd:boolean); the designer reads `ref`, `notation`, `label`, `dataType` and the value-rule keys. Other keys are carried through untouched.
- `sources`: free; a repository path is fine. The source SYSTEM has its own keys: `system` (id) and `systemLabel`.
- `dataType`: free text, no fixed vocabulary; `datatype` is the SHACL value-rule key (xsd:…). Filling both is right.
- List/object fields: `dataType` list/object with `datatype` left out is fine; an object field that is a business object with its own fields gets its own entity (one io per object).
- Numeric range: no key today. A small closed range works now as `in: "0|1|2|3"`, which the validator checks (an expect outside it is E-XML-IO-EXPECT-CONTRADICTS). 832 offers SHACL `minInclusive`/`maxInclusive` if we want real ranges — not requested yet.
- Entity extends: not supported. A step that reads the task status carries a Task io besides its Inception io (AUTHORING 4b). Declaring "an Inception is a Task" would be a joint contract change — not requested; the two-io pattern is used.
- Consequences for the slices: the confidence attribute (0-3) gets `in: "0|1|2|3"` (with T-5916, which uses it); inception steps carry a Task io for status (T-5916, and any slice where one record is two objects).

## How the map slices save a new version (from T-5922, 2026-12-25)

Save every new map version through `POST /api/save` on the running Watchtower (the designer's Save button and `fw corpus generate <spec> --save --url <watchtower>` use the same endpoint). It checks the XML, allocates the version number, sets `latest`, updates the off-page link registry and renders the thumbnail. Exact command: `docs/reports/T-5922-build-report.md`, "Save path for the map slices".

- Never write `vN.bpmn` or `meta.json` yourself; edit a copy outside the store.
- Read the reply: `created_tasks` or `dangling_links` means an off-page link names a missing map.
- Afterwards run `python3 lib/designer_store.py check .context/designer/projects`, then commit the new `vN.bpmn` with `meta.json`.
- `tests/unit/test_corpus_lint.py::test_live_corpus_all_versions_census` pins the number of stored versions; each new version turns it red until the slice updates the pin.
- `fw corpus prove` deletes and recreates a map; it is not a way to add a version.

## Patterns settled after the first map (832, msg 64ee1600, 2026-12-25)

- **Clearing a field:** no form yet; use an `aef:expect` with a description only. 832 is filing `<aef:expect fieldRef="…" null="true"/>` (switch to it when pinned).
- **One field, two roles** (find by it, then write it): list it twice in the same io — `<aef:field fieldRef="x" role="match"/>` and `<aef:field fieldRef="x" role="write"/>`.
- **Single-record object** (e.g. one focus per session): the session key is the `role="match"` field, even if the step also writes it (then list it twice, as above).
- **Result that depends on a branch:** do NOT put the branch-dependent status as an output expect on the checking step; put it as an INPUT expect on the step after the branch (what that step requires), and say on the checking step which outcome sets which status (a `Rule:` line in its documentation).
- **Labels on default branches:** fine when the label is the code's own word ("no", "pass").
- **Unknown object types:** 832 is filing W-XML-IO-TYPE-UNKNOWN (WARN with a catalog that has entities); until then, check typeRefs against the catalog by hand.

## Patterns settled after the inception maps (832, msg 00b65919, 2026-12-25; AUTHORING 4b to follow under their T-1925)

- **The io name is the role.** Two objects of one type in a step get their own io each, with a distinct stable name (`name="inception"`, `name="build-task"`), each with its own expects. Pair a status change by io name, never by typeRef (this is how T-5920's comparison must pair).
- **Several `role="match"` fields are one composite key** (all together). A contained object (an IW question) is matched on its owner's reference AND its own id; add the owner field to the catalog (e.g. `InceptionQuestion.inception`).
- **"Every item"**: put `cardinality="many"` on the io; an expect on a many-io holds for each instance. `present="true"` is not read by the validator (unchecked prose).
- **Results that go together** (NO-GO → work-completed, DEFER → captured or started-work): no form yet; either route each outcome to its own first step with its own input expect, or keep one step and pair them in a `Rule:` line. A branch-scoped expect (`whenFlow=`) would be a joint addition — not requested.
- **Any-of lookups** (find by A, else B, else C): separate reads; name the order in a `Keys:` or `Rule:` line. An any-of form would be a joint addition — not requested.

## Patterns settled after the session, dispatch and Tier 0 maps (832, msg 57a79a1a, 2026-12-25)

- **Alternatives with their own required state** (exactly one of several approvals): put the choice in the map — a gateway naming which alternative holds, each branch to its own step with its own input expect — or keep one step and say "exactly one of" in a `Rule:` line with no contradictory expects. An io-level alternatives group would be a joint addition — not requested.
- **An entry written only sometimes:** no marker today; a `Rule:` line. (A small `optional="true"` addition is available on request — not requested.)
- **Data on an event:** not read by the validator or shown by the designer; keep the object on the receiving step.
- **One record, two statuses in one step** (created running, ends done or failed): one output io (operation create) with the status expect on what the step LEAVES (`<aef:value>done</aef:value><aef:value>failed</aef:value>`); "running" only in a `Rule:` line.
- **Objects another system owns** (ToolCall, Notification): exempt from W-XML-IO-TYPE-UNKNOWN when the catalog has no rows for that system (by sourceSystem/targetSystem, step meta or prefix map).

## Last clarifications (832, msg 18b0ae2b, 2026-12-26; into AUTHORING 4b under their T-1925)

- **List io and its key:** match fields say WHICH records the io is about. A `cardinality="many"` io reading all questions of one inception matches on the owner only (the question's inception reference); the full composite key belongs on a single-record io. **To correct:** the inception maps' list ios if they carry the question id (follow-up of T-5926).
- **"Not empty":** `pattern="\S"` is the form to keep.
- **"At least one":** a `Rule:` line.
- **Result after a branch:** a following step whose input expect accepts the old value means that branch leaves the status unchanged (confirmed).
- **Output with no reader on the map:** stays the creating step's output, with `targetSystem` naming where it goes (e.g. the bus).
