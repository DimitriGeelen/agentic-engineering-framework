# T-5977, T-5978: fabric edges without a `type:`

Origin: 010-termlink's be.122 field report. Their cards carry edges written as
`relationship: <kind>` with no `type:`. Both changes are in
`agents/fabric/lib/normalize.py` (and its vendored copy).

## What was wrong

**T-5977, lint crash.** `--lint` reported the untyped entry but also compared it with
the generated list. When the card had another entry for the same target (010's `_by`),
sorting None against a string raised `TypeError`. No `##VOCAB_FINDINGS##` line was
printed, the audit FAILed "did not run", and their push was blocked. A list or mapping
as `type:` crashed too.

**T-5978, "duplicated" entries.** The generated entries were correct: each came from a
typed `calls` edge on the other card. `_by` was already in 010's cards; the normalizer
only moved it. The report did not say any of this: it printed `None (undeclared inverse
kind 'None')` with no target. Two real defects turned up:

- a list- or mapping-valued `type:` crashed the run (nothing written);
- a rewritten card re-dumped its untyped edges, losing quotes, comments and number
  spelling (`0x10` became `16`).

## What changed

- A missing, empty or non-string `type:` is "no kind" everywhere: one lint finding naming
  card and target, unmapped in normalize, never compared, counted as renamed or used to
  generate an entry.
- The text of an untyped edge is copied unchanged into the rewritten card.
- The report and `--lint` name an untyped entry that sits beside a typed one. The report
  line is the `? unmapped` line, so `fw upgrade` shows it without a change there:
  `? unmapped depended_by …/bypass.yaml: <- lib.rs (no type:; beside the generated called_by for the same target)`

## Test results

| Check | Result |
|---|---|
| `test_t5977_*` | 18 pass (13 fail on the code before the fix) |
| `test_t5978_*` | 20 pass (14 fail on the code before the fix) |
| T-5608, T-5619, T-5620 pytest | 31 pass |
| T-5609, T-5616 bats | 12 pass |
| Neighbouring fabric tests (pytest, 10 files; validate bats) | 113 and 8 pass |
| Our own cards, `--lint` and dry run | output identical to before: 0 findings, 0 changed, exit 0 |
| `fw vendor self --check` | in sync |

## Left open

1. `--convert-plain-edges` turns a plain string beside a typed `calls` edge to the same
   target into a second relation (`references`). A T-5620 test pins this on purpose, so it
   was not changed. 010's lib.rs card has this shape. A normal run does not double-count it.
2. Two crashes of the same class remain, outside both tasks' criteria (reproduced):
   normalize on an edge whose `target:` is a list, and both lint and normalize on a card
   whose own node `type:` is a list (`TypeError: unhashable type`). Not filed as a task.
3. The two new test files have no fabric cards; registering them was outside this scope.
