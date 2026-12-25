# T-5926 build report: three maps follow the data patterns settled with 832

`aef-task-lifecycle` v7, `aef-inception-lifecycle` v4 and `aef-inception-flow` v4 are saved and current.
Steps, flows, conditions, names of steps and layout are unchanged (compared by script).

**Needs action by T-5930:** its uncommitted edit to `agents/context/check-tier0.sh` moves the code that two
catalog rows are read from (`BypassEntry.command_hash` and `.match_path`). `tools/field_catalog.py check`, and
8 tests in `test_t5913_field_catalog.py`, fail in this checkout until that is followed up. When T-5930 commits,
it should point those two readers at `lib/tier0_action.py` and run `python3 tools/field_catalog.py generate`.
I tried to tell its worker through the sidecar; the address could not be resolved, so nothing was sent.

## All three maps

- **The name of an io is the role of the object**, and is the same going in and coming out, so a status change
  can be paired by name. Task lifecycle: `task`, `focus`, `session`, and so on. Inception maps: `inception`,
  `inception-task` (the inception's own task record), `build-task`, `question`, `decision`, and so on.
- `cardinality="many"` is set where a step handles several: questions, assumptions, build tasks, verdicts,
  decisions made.

## aef-task-lifecycle v7

- Listed as both `match` and `write`: the focus's `current_task` when archiving, and `focus_session` when
  starting work. "Do the work" now finds the focus by `focus_session`.
- "Completion checks" no longer says it always leaves work-completed. The operator review and archive steps
  require it (they already did), and two `Rule:` lines say what a pass and a refusal do to the status.

## The inception maps v4

- A question is matched on `InceptionQuestion.inception` and `id` together.
- "Every question has a disposition and a rationale" is an expectation on the `question` io with
  `cardinality="many"`, written as `pattern="\S"` (not empty). `present="true"` is gone.
- "At least one question is filed first" is now a `Rule:` line.
- Open build tasks were matched on three fields at once, which reads as all three together. The code accepts
  any one, so they are three lookups with a `Rule:` line (lifecycle map).
- Which status goes with NO-GO and which with DEFER is a `Rule:` line on the step after the decision.

## Catalog

One new attribute, `InceptionQuestion.inception` (261 to 262). Because of the T-5930 edit above, the file was
generated from the committed code plus this change, not from the working tree.

## The map-to-code check had to change

`tools/corpus_conformance.py --state-changes` only compared statuses stated within one step. With
work-completed moved, it would have reported the two changes to work-completed as missing. It now handles a
step that writes the status without stating the result:

- it takes the result from what the next steps require, looking through gateways only;
- a branch whose next step accepts the status as it was counts as no change;
- if no following step states a status, it reports `UNCLEAR` rather than passing.

The task lifecycle still matches the code's six changes exactly. Four new tests cover this. Pairing by io name,
and comparing the inception maps, stay with T-5920.

## Findings for 832 (for the parent to send)

1. **A list and its key.** On a `cardinality="many"` io, matching on the inception and the question id reads as
   picking one question, while the step reads all questions of the inception. Should a list io match on the owner
   only, or is the full key understood to apply per instance?
2. **"Not empty" has no form of its own.** We use `pattern="\S"`. Is that the form you want, or will the
   validator read `present="true"` later?
3. **"At least one" has no form.** `cardinality` has `one` and `many`, no minimum. We use a `Rule:` line.
4. **How to read a result stated after the branch.** Our check assumes that a branch leaves the status alone when
   its next step accepts the old value. If you agree, it is worth a line in AUTHORING 4b.

## Commits

- `8027cfad4` the check and its tests
- `18f2ff53f` catalog and generator
- `3a26c241f` the three maps with `meta.json`, version count 67 to 70
- `b1a6d5623` vendored copies
- this report and the task file: the commit that adds this file

## Checks

- **Validator** with `--strict --field-catalog`: no findings on any of the three. `designer_store.py check`: clean.
- **42 pytest files** that name the maps, the catalog or their checkers: 630 passed and 8 failed, the same
  without and with `PROJECT_ROOT`. All 8 are the catalog tests described above. On a clean copy of the committed
  code those tests pass, both ways. Both runs exited 134 after the results were printed; T-5922 records that
  kind of crash at exit, and it was not investigated here.
- **`fw test invariants`:** 174 ok, 1 failed: T-5930's new test file is not yet tracked by git.
- **9 related bats files:** 81 ok. One of them skipped at first because another audit held the lock; it passed on a later run.
- **Live `fw audit --section workflow-maps`:** all three maps pass, and the status changes match. The section still
  exits 2 for `draft-inception-readiness@v2`, an error that was there before (T-5915 report).
- **`fw vendor self --check --task T-5926`:** in sync. Only this task's three files were copied. A full
  `fw vendor self` would also have copied T-5930's unfinished edits. Nothing under `web/` changed.

The task is not closed.
