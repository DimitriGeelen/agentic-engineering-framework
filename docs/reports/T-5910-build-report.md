# T-5910 build report — restatement proposals held to the accept limit

Reported by 010-termlink (msg 1e607426, their T-1426): the judge proposed a 1,233-character restatement; `fw reviewer restatement accept` refuses anything over `restatement_cli.MAX_LEN` (400).

## What changed

- `lib/reviewer/judge_cli.py`: the judge brief states the limit from `restatement_cli.MAX_LEN` (imported, not copied), "any `[REVIEW]` prefix included".
- `lib/reviewer/restatement_cli.py` and `lib/verdict_ledger.py`: an amber row whose proposed restatement is over the limit is marked `NEEDS_SHORTER` (status, length, limit, and a reason that points at `--text`); it is not offered for accept as written. The row hash covers the mark; a row recorded before the mark is listed the same way.
- Chosen over a title/Steps split: one limit, one field, no format change for existing rows.

## Tests

- `tests/unit/test_t5910_restatement_limit.py`: brief follows the constant (monkeypatched to 377), 401 and 1,233 characters marked, exactly 400 unmarked and accepted as written, only ambers marked, pre-mark rows listed the same, the row hash covers the mark.
- With `test_t4930_restatement.py` and `test_t5526_restatement_voids_marks.py`: 39 passed with PROJECT_ROOT, 39 passed without (run by the parent on 2026-12-25 after the worker hit its one-hour limit during the wider suite).
- The wider verdict_ledger/judge suite is run by T-5904 round 2, which must keep T-5910's tests green.

## Commits

- `fc4fa7dd4` — limit in the brief; over-limit proposals marked as needing a shorter form; tests
- `13f683cc6` — vendored copy synced, test component card

## Open

- Criterion 4: tell 010-termlink the be-tag that carries the fix (after be.122 is cut).
