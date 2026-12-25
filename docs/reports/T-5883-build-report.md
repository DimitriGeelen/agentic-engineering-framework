# T-5883 build report: a seat that cannot observe an outcome no longer escalates to the operator

Origin: 010-termlink, their T-1415. A codex seat answered `escalate` in four rounds because it could
not see the evidence, and each time the criterion went to the operator with nothing to decide.

## Token format

A vote is one of:

`green | amber | red | escalate:tier0 | escalate:secret-account | escalate:sovereignty | not-evaluated`

| Written | Recorded | Effect |
|---|---|---|
| `escalate:<known class>` | `outcome: escalate`, `escalate_class: <class>` | Stops the panel and goes to the operator; the note names the risk class |
| `escalate`, or an unknown class such as `escalate:cannot-observe` | `outcome: not-evaluated`, `downgraded_from: escalate`, `vote_as_cast`, `downgrade` (the reason) | Not an escalation; the not-evaluated panel rules apply |

The seat's guidance is kept after the downgrade reason, and its evidence report is unchanged. Case
does not matter, and a space after the colon is accepted. Exactly one class is allowed.

## What changed

- **Brief** (`lib/reviewer/judge_cli.py`, `_build_brief` from line 1940): escalate is only for the
  three risks and must name one. Not being able to observe, run or reach something is
  not-evaluated. Output recorded in the task is evidence to judge. The widened section says "amber,
  red or not-evaluated". The recorded-ruling section says red for a mismatch, amber or
  not-evaluated when nothing is shown. The act-outcome instruction (line 1752) now accepts
  command output recorded in the task as evidence, cited by task file and line, and says a seat
  that lacks access returns not-evaluated. It keeps amber when the outcome is absent or cannot be
  observed read-only (T-5482), and escalate for acts that need a login or an account, now as
  `escalate:secret-account`.
- **Format** (`lib/verdict_format.py:62`, `:108` `split_vote`, `:356` the downgrade in `parse_vote`,
  `:399` the overall-vote check): the classes, the parser and the format instructions.
- **Ledger** (`lib/verdict_ledger.py`):
  - `:5974` `record` settles class or downgrade. Every recording path goes through it.
  - `:2940` `_same_vote`: the report and the recorded outcome must agree, class included.
  - `:4216` the new row fields must agree with the row. Rows without them are read as before.
  - `:5422` an escalate recorded before this change, so without a class, is not reused in a new
    run. Without this, 010's old codex votes would have blocked their re-run. The old row still
    stands until the review is run again, and no older vote of that seat replaces it.
  - `:6908` `--outcome escalate:<unknown>` is taken as a plain escalate, not a usage error.

Who may record, signatures, dispatch binding and commit checks (T-3581) are unchanged.

## Tests

- New: `tests/unit/test_t5883_escalate_needs_a_risk_class.py`, 44 tests: brief wording, parser,
  ledger, and three-seat panels with fake workers.
- All 147 test files that mention the judge, format, ledger or vote checker (T-5852, T-5854 and
  T-5879 included), run with and without `PROJECT_ROOT`: 294 of 294 file runs pass, 5,772 test
  passes over both modes.
  After the last wording change (the act-outcome instruction), the 99 of those files that use the
  judge were run again in both modes: 198 of 198 pass.
- `bin/fw test invariants`: 175 of 175 pass.
- Fixtures changed: four `escalate` votes in `test_t3579_verdict_ledger.py` and
  `test_t5846_verdict_status.py` now name a class, because those tests are about real escalations.
  The shared fixture `example_vote` writes a plain `escalate` as `escalate:sovereignty`.

## Limits and things not done

- **A real risk with a misspelled class is also downgraded** (`escalate:tier-0`, for example), as
  the spec asks. The other seats can then close the criterion. The row and the seat's text show it.
- A claude green beside one downgraded seat closes a panel only with a second green from another
  vendor. That is the existing rule for not-evaluated, unchanged.
- Old escalates without a class still count toward the round cap (default 5). 010's T-1415 had four
  such rounds, so a re-run that ends without a green may reach the cap.
- No live review was run. That codex follows the new wording is not tested; the downgrade does not
  depend on it.
- `CLAUDE.md` does not mention the classes; it was outside this task's files.
- The new test file has no fabric card.
