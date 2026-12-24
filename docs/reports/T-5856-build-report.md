# T-5856 build report: pinned designer missing after an upgrade from a sparse clone

> **Correction (round 2):** round 1 below names a reused clone as the likely cause of 832's report. That was wrong: 832 clones fresh each run. The confirmed cause is that `fw vendor --print-includes` left the designer files out of its list when the pin file was not on disk. A reused clone is a second route to the same symptom, and round 1's fix covers it. See [Round 2](#round-2).

## Reproduction

Reproduced before any code change, twice, in `tests/unit/t5856_pinned_designer_reused_sparse_clone.bats`:

- **t1** (small fixture): sparse, partial clone at tag A; tag B, which pins renamed files, checked out without re-running the sparse-checkout line. The new files were in HEAD, not on disk, and `fw vendor` printed "absent at source" for both.
- **t9** (announced recipe, this repo's tree, the clone's own `fw upgrade`): same line, and the upgrade still ended "Upgrade Complete".

The pin moved from 0.55.0-be.2 (be.119, be.120) to 0.55.0-be.4 (be.121), so a clone reused from be.120 or earlier hits this at be.121, the tag 832 reported. **Not confirmed by 832:** that its job reused a clone is inferred from this match.

## What changed

| Where | Change |
|---|---|
| `bin/fw:831-884` | Three helpers before `do_vendor`. `_vendor_pinned_unchecked` is true when the source is a sparse or partial clone, is the top of its own work tree, and has the file in HEAD but not on disk. `_vendor_checkout_pinned` fetches the content, checks out that one file and adds its sparse pattern. |
| `bin/fw:1261` | The pinned-designer loop calls it before copying and prints one line naming the file and why. |
| `bin/fw:1128` | `--dry-run` names the file and writes nothing. |
| `lib/upgrade.sh:4082`, `:4093` | A pinned file still missing is named in the last two lines of `fw upgrade`, with the `designer sync --from-tag` command for that project. |
| `lib/release-tags.sh:69` | The notice says to re-run the sparse-checkout line after checking out a new tag in a reused clone. |

Behaviour worth knowing:

- The pattern is appended to `info/sparse-checkout`. `git sparse-checkout add` was not used: it re-applies every pattern and may remove other files.
- In cone mode the file is checked out but no pattern is added, because a cone pattern would bring in every build in `vendor/designer/`. A later checkout may drop the file again; the next vendor restores it.
- The content is fetched before the checkout. The first version did not do this, and t4 showed that an unreachable upstream left an empty file, which was then vendored.
- A full clone with the file deleted, and a non-git source, print "absent at source" as before.

## Tests

| Run | Result |
|---|---|
| t5856 (new) | 9/9 |
| `upgrade_fresh_machine_simulation.bats` | 18/19 in the full run; the failure passed when re-run alone (below) |
| t5655 (2 files), t5656 (+1 new test), t4500, t5595, t4672, t4836 | 47/47 |
| t4278, t4870, t4720, `fw_vendor_completeness`, t2093, t2094, `upgrade_auto_clone`, t3064 | 59/59 |
| `bin/fw test invariants` (after the commit) | 175/175 |
| `bin/fw vendor self --check --task T-5856` | in sync |

No test was skipped. The one failure was "T-3832: live fw vendor ignores ignored leftovers": it vendors the live checkout twice, and it refused because `docs/reports/T-5732-build-report.md`, another worker's file, differed between the two. The whole simulation file has not been re-run in one piece since.

## Not done

- No push, no close, no review run.
- The new test has no fabric card (`bin/fw fabric register` was outside the allowed files).
- Only the pinned designer files are recovered. Any other path newly added to the include list would be missed the same way by a reused clone; the new notice line covers that case only if it is followed.
- Commit 1b435096a carries the trailer "Claude Opus 5.6" instead of the requested "5.5". It was not amended because other workers commit to this checkout.

## Round 2

**Confirmed cause (832, msg 5477b900).** 832's first sparse phase checks out only `/bin/` and `/lib/`. It then builds the second phase from the clone's own `fw vendor --print-includes --upgrade`, which reads the designer paths from `policy/designer-pin.yaml`. That file was not on disk, so the printer skipped both paths and exited 0 with 17 paths instead of 19.

### What changed

| Where | Change |
|---|---|
| `bin/fw`, `_fw_vendor_pin_text` (new) | Reads the pin from disk, otherwise from the clone's git HEAD; a partial clone fetches that one file. A tree nested in another repo never reads that repo's pin. |
| `bin/fw`, `_fw_vendor_print_includes` | Reads the pin before printing anything. If it cannot, it prints an error on stderr, nothing on stdout, and exits 1. With the pin on disk the list is unchanged (compared with the previous `bin/fw`, with and without `--upgrade`). |
| `lib/release-tags.sh`, notice | One added line: anyone building the list themselves checks out `/bin/` and `/policy/designer-pin.yaml` first. If the list cannot be built, no notice is printed and the command fails; before, it would have printed a recipe with an empty list. |

`lib/upgrade.sh` needed no change: its own first phase already includes the pin, its comment says so, and a failing printer makes it fall back to a full checkout.

### Tests

| Run | Result |
|---|---|
| t5856, with new t10 (832's sequence, then the clone's `fw upgrade`), t11 (pin unreadable), t12 (nested tree) | 12/12 |
| t5655 (2 files), t5656 (+2 new), t4500, t5595, t3773 | 40/40 |
| `upgrade_fresh_machine_simulation.bats`, whole file in one run | 19/19 |
| `bin/fw test invariants` | 175/175 |
| `bin/fw vendor self --check --task T-5856` | in sync |

No test was skipped.

### Notes

- Clones of tags before this fix still print the short list, because the printer runs from the clone. For those tags, add `/policy/designer-pin.yaml` to the first phase.
- The round 1 test now has a fabric card.
- `fw vendor self` also refreshed the vendored copies of `lib/review_cost.py`, `lib/reviewer/judge_cli.py` and `lib/verdict_ledger.py` from other workers' committed source. Those copies are not in the T-5856 commits.
- No push, no close, no review run.
