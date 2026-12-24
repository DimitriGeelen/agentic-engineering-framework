# T-5881 build report: dry run of an unpinned designer tag checks that tag's own kit

## What changed

- `agents/designer/designer.sh:287` `_check_validator_self_consistent` (new). Reads `kit:` from the
  tag's MANIFEST and uses `<kit>/SHA256SUMS` and `<kit>/validate-workflow.py` at the tag. Requires
  the sums to hash to MANIFEST `kit_sha256` and the validator to match its line in the sums.
  Differences from the pin print as an `i` line. Exit 1 on a mismatch, 4 on a missing file.
- `agents/designer/designer.sh:327` `_sync_validator_at_tag` takes `pin_match` (default 1) and hands
  over to the new function only when it is a dry run and `pin_match` is 0. The three-anchor check
  below that is unchanged.
- `agents/designer/designer.sh:441` the dry-run caller passes `pin_match`. The install caller is unchanged.
- `tests/unit/t5056_designer_kit_manifest_anchor.bats`: seven T-5881 tests.

Two edge cases:

- MANIFEST without `kit:`: a `!` note, then the pin's paths. If such a tag has a newer `kit_sha256`
  and also carries the pinned kit, it still reports a mismatch, because nothing names the right kit.
- MANIFEST without `kit_sha256`: a `!` note says that only the validator's line in the sums was checked.

## Tests

| Run | Result |
|---|---|
| All `tests/unit/*designer*.bats` | 110 ok, 0 not ok, 0 skipped |
| `bin/fw test invariants` | exit 0, no `not ok` |
| New tests against the code before the fix | 4 of 7 fail; the other 3 pin behaviour that must not change |
| Real dry run, `designer-v0.55.0-be.5` | exit 0; kit sums `efe21bcc…` match its MANIFEST; `i` line shown |
| Real dry run, pinned `designer-v0.55.0-be.4` | exit 0; three anchors agree, as before |

be.5's validator file is identical to be.4's (`ef0409c4…`); only the kit sums differ.

## Not done

- No re-pin and no install (out of scope). Not pushed. The task is not closed.
- One direct `git fetch <URL>` meant to view the be.5 MANIFEST was refused by the Tier 0 gate. It was
  not retried and the approval request was withdrawn. The real dry run above answered the question.
