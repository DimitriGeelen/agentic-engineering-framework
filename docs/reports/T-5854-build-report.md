# T-5854 build report: review seat allow rules on the absolute fw path

Closes T-5819 R4 in code. The independent review is still to do. Nothing was pushed and the task is not closed.

## What changed

| Where | Change |
|---|---|
| `lib/verdict_ledger.py:787` `launcher_path` | The one place that spells a launcher's absolute path. Resolves the root and refuses any character outside `[A-Za-z0-9._/+@-]`. |
| `lib/verdict_ledger.py:802` `seat_launcher` | The launcher this project uses (`fw_command.fw_path`), as an absolute path. |
| `lib/verdict_ledger.py:809` `derive_worker_settings` | Rewrites each allow rule onto the absolute launcher. Drops a launcher that is missing or not executable. Raises for an unsafe root, a launcher that resolves outside the root, or an unknown allow rule. The deny list, `crossSessionInbound` and files with no allow list are unchanged. |
| `lib/verdict_ledger.py:1188` (registration) | Writes the derived text and signs its hash in the existing `settings_sha256` field. The committed file is still checked against `WORKER_SETTINGS_ACCEPTED`, which did not change. |
| `lib/verdict_ledger.py:896` `_settings_fault` | Derives the file again and compares bytes. Called from `_inputs_fault`, so it runs at start, at complete and when the runtime records for a harness seat. |
| `lib/verdict_ledger.py:4862` | The "put the image into the store" refusal text now names the absolute launcher, since a seat may read it and run it. |
| `lib/reviewer/judge_cli.py:1698`, `:2154` | The brief prints all four recording commands with `seat_launcher`, without `cd`. |
| `lib/reviewer/judge_cli.py:2893` | The judge stops before dispatch, with the reason, when the project path is unsafe. |

`policy/review-worker-settings.json` and `agents/termlink/termlink.sh` did not need to change. The two vendored copies are synced.

## Tests

| Run | Result |
|---|---|
| New `tests/unit/test_t5854_derived_seat_settings.py` | 37 passed |
| 119 Python test files that use the ledger, the judge or the review fixtures, `PROJECT_ROOT` set | 1891 passed, 0 failed |
| The same 119 files, `PROJECT_ROOT` unset | 1891 passed, 0 failed |
| `bin/fw test invariants` | 175 ok, exit 0 |
| 12 bats files that use the ledger, the judge or review dispatches | all pass, after the `t3579` fixture change below |
| `bin/fw test lint` | exit 1. ShellCheck reports 0 failures; the lint flags two standing skips, in `t5077_sed_i_keeps_file_meta.bats` and `t5114_guest_raw_log_owner.bats`, which this task did not touch. |

Changes to existing tests:

- **Fixtures with a launcher symlinked out of the project** (`t3580_round3`, `t3582`, `t3579_verdict_close_path.bats`, and the manual `t3582_live_review.py`): these are now refused by design, so they use a real launcher file. The manual script was edited but not run.
- **Expected values:** `t3580_round9` expects the derived settings, and `test_t5819`, `t3580_round3` and `test_t5744` expect the absolute commands.

## Not done

- **No live Claude Code run.** The match tests model prefix matching; no real seat was launched, as instructed.
- **Other projects on this host were not checked** for symlinked launchers. The project boundary gate refused it.

## Questions for the reviewer

1. **Symlinked launchers are refused, not dropped.** A project whose `.agentic-framework` or `bin/fw` leads outside it can no longer register any review dispatch, even if its other launcher is fine. `agents/sessions/antigravity/provision.sh:141` creates such a `bin/fw` link when the target has no vendored fw. Is refusing right for those projects, or should only that launcher lose its rule?
2. **The path check also covers harness seats** (codex, opencode and so on), which never load `settings.json`. A project path with a space therefore blocks every review there. This follows the acceptance criterion.
3. **No usable launcher gives an empty allow list, not a refusal.** The seat then starts but cannot record, unless the user settings allow it.
4. **A review in flight can be voided.** Complete derives again, so a dispatch registered before this change, or one whose launcher appears, disappears or loses its execute bit during the run, is refused at complete.
