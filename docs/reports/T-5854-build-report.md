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

# Round 2 (2026-12-24)

Fixes F1-F6 and the user-settings residual from independent review round 1. Nothing was pushed and
the task is not closed. The code needs its own review.

## Needs a decision first: Claude review seats are now refused on this host

This host's Claude user settings contain rules the new check refuses, so `fw reviewer judge`
dispatches no Claude seat here until the operator edits that file. This includes the claude-code seat
of this task's own next review. It took effect when the code was saved in the main checkout.

The operator either changes those rules (the refusal message names the file and the first five), or
rules that the check should warn instead of refuse. The check is one function, `_user_settings_fault`.
Details: `.context/private/security/T-5854/round2-residuals.md`.

## What changed

All in `lib/verdict_ledger.py`, except the preflight.

| Item | Change |
|---|---|
| F1 | The signed row gains `launchers`: resolved path and sha256 of each launcher with an allow rule. Registration requires that content to be the blob at the reviewed revision. Start, all four seat verbs and complete compare again. `_runtime_fault` covers only `run.sh`, so it did not already do this. |
| F2 | The signed row gains `root`. The verbs refuse when the project they resolve is another one. `PROJECT_ROOT`, exported by `run.sh`, already decides the project from any working directory, except when the project is a home directory; that case is refused at registration. |
| F3 | No code change. The CLI matches verbs exactly. `record-for-worker` is the one real verb that shares a prefix, and it refuses inside a seat. |
| F4 | `seat_launch` is one function that both registration and the judge preflight (`lib/reviewer/judge_cli.py`) call, so the two cannot disagree. |
| F5 | Harness kinds get an empty allow list and skip the root and launcher checks. Errors while resolving a path become refusals. |
| User settings | Read at preflight, registration and start, honouring `CLAUDE_CONFIG_DIR`. Unreadable settings are refused. Never written. |

## Tests

| Run | Result |
|---|---|
| New `tests/unit/test_t5854_round2_seat_identity.py` | all pass (counted below) |
| 120 Python test files, `PROJECT_ROOT` set | 1936 passed, 0 failed |
| The same 120 files, `PROJECT_ROOT` unset | 1936 passed, 0 failed |
| 13 bats files that use the ledger, the judge or review dispatches | all pass |
| `bin/fw test invariants` | 175 ok, exit 0 |
| `bin/fw vendor self --check --task T-5854` | in sync |

Fixture changes: fixture projects now hold a committed launcher, and tests see an empty Claude
configuration directory instead of the operator's. Four older tests about ids and revisions register
without a worker directory, because the launcher check would otherwise refuse before the point they
test. The empty-repository test now also asserts that new refusal.

## Consequences

- **A consumer that does not track its vendored launcher** gets no Claude or ollama-loop review until it commits that one file.
- **A changed launcher stops reviews.** An uncommitted edit to either launcher refuses new Claude and ollama-loop dispatches. Any change to one while such a review runs, a commit included, voids that review.
- **Dispatches registered before this change** cannot start, record or complete.

## Not covered

- **No live Claude Code run.** Permission matching is modelled in the tests.
- **Residuals** are listed in the private file named above.

# Round 3 (2026-12-24)

Fixes G1-G6 from independent review round 2. Nothing was pushed, no review was run and the task is not
closed. The code needs its own review.

## What changed

All in `lib/verdict_ledger.py`, except where `judge_cli` is named.

| Item | Change |
|---|---|
| G1 | "Runs the recording verbs" (`runs_verbs`: every kind but the harness kinds) is now separate from "loads Claude settings" (`_loads_claude_settings`: also not ollama-loop). Every kind in the first group needs the launcher its brief names: executable, committed at the reviewed revision, pinned in the signed row. The home-directory check covers them too. A committed file without an allow list no longer skips any of this. |
| G2 | `_user_settings_findings` returns typed findings. Warn mode lets the relative-launcher finding through; settings that cannot be read, or whose checked parts have the wrong type, are refused. |
| G3 | The signed dispatch row gains `user_settings`: code, count and names per finding; an empty list means none were found. New findings: wrapper rules, globs that reach a launcher, `env` keys, hooks and a permissive default mode. These only warn, also when `USER_SETTINGS_REFUSE` is on. If the settings change before start, the signed start row records what was found then. |
| G4 | The signed `root` is compared inside the check that start, complete and record-for-worker share, for every kind. |
| G5 | The entry points turn a missing or timed-out git and unreadable files into refusals. `register-dispatch` prints `REFUSED:` instead of a traceback. The judge preflight refuses a command-running seat when there is no commit, in a dry run too. The brief without commands is used only on `LauncherPathError`, and dispatched seats are matched by name (`judge_cli`). |

**Names, not full rules, in the signed row.** The registry is committed, and a rule's arguments can hold a
secret. The row keeps each rule's command word (`Bash(bin/fw …)`), at most 20 distinct names per finding,
and the full count. The operator sees whole rules in the warning on stderr.

## Tests

| Run | Result |
|---|---|
| New `tests/unit/test_t5854_round3_seat_guards.py` | 99 passed |
| 128 Python test files that use the ledger, the judge or the review fixtures (T-5852's included), `PROJECT_ROOT` set | 2263 passed; see note 1 |
| The same 128 files, `PROJECT_ROOT` unset | 2263 passed; see note 1 |
| 15 bats files that use the ledger, the judge or review dispatches | 122 ok, 0 failed, 0 skipped |
| `bin/fw test invariants` | exit 1: 174 ok, 1 not ok; see note 2 |
| `bin/fw vendor self --check --task T-5854` | in sync |

1. In the full run one test failed: the empty-repository test expected the old refusal text. Its
   expectation was updated and its whole file re-run both ways, with the round 3 and T-5852 files: 0 failed.
   A comment and a type annotation in the ledger also changed after the full run began.
2. The failing check is "every collectable test file is tracked by git". It names
   `tests/unit/t5856_pinned_designer_reused_sparse_clone.bats`, another worker's uncommitted file
   (T-5856). It was left alone; invariants stays red until that file is committed.

Changes to existing tests: the deny-only test now keeps its launcher and expects it pinned; the
empty-repository test expects the earlier refusal; one fake follows the new return shape; the stub worker
gained a mode that records nothing.

## Consequences

- **On this host** the operator's settings currently give four findings: relative-launcher, wrapper-rule,
  launcher-glob and default-mode. Every Claude seat's row will carry them, and its verdicts were produced
  in warn mode.
- **ollama-loop** now also needs an executable launcher that is committed, and a project that is not a home directory.
- **Dispatches registered before this change** still verify. Their rows have no `user_settings`, so the
  start row records any findings.

## Not covered

- **A deny-only revision has no allow rule for the verbs.** A Claude seat there can record only if the
  operator's settings or permission mode allow it; the launcher check cannot tell.
- **The finding list is a diagnostic.** It names known routes and does not prove there are no others.
- **The launcher's own symlink is not compared with the revision**, only the file it resolves to.
- **A launcher, or framework code it loads, that is swapped and restored during a run** is not caught by
  checks. This is the operator residual recorded in the task (arc-030).
- **No live Claude Code run.** Permission matching is modelled in the tests.

# Round 4 (2026-12-24)

Fixes H1-H3 from independent review round 3. Nothing was pushed, no review was run and the task is not
closed. The code needs its own review.

## What changed

All in `lib/verdict_ledger.py`. `lib/reviewer/judge_cli.py` did not need to change.

| Item | Change |
|---|---|
| H1 | `start` reads the user settings once. `_launch_fault` returns the findings with its verdict, and the same findings are printed and signed. Findings that say "cannot be checked" refuse wherever they are used. When the start row and the dispatch row differ, stderr says so. |
| H2 | A user rule is shown only as a first word from a fixed list (a wrapper name, or one of this project's launcher spellings) or as `Bash(…)`. Stderr and refusals always add its position in `permissions.allow`; the signed row adds it to the `Bash(…)` form. The default mode is `acceptEdits`, `auto`, `bypassPermissions` or `other`. Env and hook names are capped at 40 characters; values are never shown. |
| H3, parsing | Wrapper chains are read in a loop. More than 20 wrappers in one rule makes it uncheckable, which refuses. |
| H3, refusals | Git, subprocess and file errors behind `record`, `write-report`, `store-evidence`, `digest` and `commit_completion` are refusals. If git cannot run after a verdict row was written, the refusal names that row. An unknown launcher is a `LauncherPathError`. The `VerdictRefused` docstring now says which refusals are also on the refusal ledger. |
| H3, records | The start row of a kind that loads Claude settings always has `user_settings`. `user_settings_label` reads a row without the field as "unrecorded" and an empty list as "no known route found". |

**An empty list means no known route was found.** It does not mean the settings are clean. The detector was
not widened, as decided after review round 3.

## Tests

| Run | Result |
|---|---|
| New `tests/unit/test_t5854_round4_findings.py` | 47 passed |
| 135 Python test files that use the ledger, the judge or the review fixtures (T-5852's and T-5879's included), `PROJECT_ROOT` set | 2352 passed, 0 failed; see note 1 |
| The same 135 files, `PROJECT_ROOT` unset | 2352 passed, 0 failed; see note 1 |
| 18 bats files that use the ledger, the judge or review dispatches | 150 ok, 0 failed, 0 skipped |
| `bin/fw test invariants` | 175 ok, exit 0 |
| `bin/fw vendor self --check --task T-5854` | in sync |

1. One docstring and one line in an error branch of `_launch_fault` were tidied while these two runs were
   going. The ten test files closest to it (461 tests) were run again on the final code: 0 failed.
2. Undoing H1, H2 or the H3 limit makes the new tests fail or, for the limit, run past a 110 s timeout.

Changes to existing tests: rounds 2 and 3 now expect a rule's position instead of its text, `user_settings`
in every Claude start row, and the new return value of `_launch_fault`.

## Consequences

- **The operator finds a rule by its number**, not by its text, in every warning and refusal.
- **`seat_launch` warns at preflight and at registration, and `start` now warns too** (into the worker's
  `stderr.log`), so one dispatch can print the same warning three times.
- **A rule with a leading assignment** shows as `Bash(…)`, even when the command after it is a known one.

## Not covered

- **The user settings file's own path** is still printed on stderr, so the operator can find it. It is not in the signed row.
- **Rows signed in round 3** keep the names recorded then; the ledger is append-only.
- **A start row from round 3** without the field meant "as registered"; it now reads "unrecorded".
- **No live Claude Code run.** Permission matching is modelled in the tests.

**Traceability:** `test_t5854_round4_findings.py` is in commit `ecd1b7ee0` (T-5879), not in the round 4
commit `17c0cc4f3`. It was staged early in the shared checkout, and that commit took it along. Its content
is the final version.

# Round 5 (2026-12-24)

Fixes K1-K4 from independent review round 4. Nothing was pushed, no review was run and the task is not
closed. The code needs its own review.

## What changed

All in `lib/verdict_ledger.py`, except one error message in `lib/reviewer/judge_cli.py`.

| Item | Change |
|---|---|
| K1 | `env` keys and hook entries are printed and signed only as fixed categories, each with a count: `env:FW_*`, `env:PROJECT_ROOT`, `env:PATH`, `env:BASH_ENV`, `hooks:<known event>`, `hooks:other`. The count is the number of keys. |
| K2, settings file | Messages name it `~/.claude/settings.json` or `$CLAUDE_CONFIG_DIR/settings.json`. The reason it cannot be checked is one of a fixed set: unreadable, invalid JSON, a wrong type at a named key, or the wrapper limit. |
| K2, failures | `why_failed` is the one function that words a failed command or file: program, git subcommand, and exit status or timeout, or the system's fixed error text. The refusals behind the seat verbs and the launch checks use it. An unknown launcher value is not repeated. |
| K3, commit | When the commit step raises after a verdict row was appended, HEAD is asked. The row is reported committed (with the commit that holds it), "appended but NOT committed", or "commit state unknown; do not re-record". Self-recording seats and the runtime that records for harness seats share this function. |
| K3, other | `commit_completion` returns `(sha, error)` for git and file failures as well. A failed append has its own message: the file may hold a partial line. A failure after the verdict row was written names that row. |
| K4 | `_root` refuses when no project can be found, so every seat verb refuses cleanly, not only `digest`. The "unrecorded" docstring now names all the rows it covers, including kinds that do not load the user settings. |

There is no `env:other` category. Keys outside the four known routes are still not findings, because the
detector is not to be widened (decision after review round 3).

## Tests

| Run | Result |
|---|---|
| New `tests/unit/test_t5854_round5_fixed_text.py` | all pass (included in the runs below) |
| 130 Python test files that use the ledger, the judge or the review fixtures (T-5852's and T-5879's included), `PROJECT_ROOT` set | 2270 passed, 0 failed |
| The same 130 files, `PROJECT_ROOT` unset | 2270 passed, 0 failed |
| 16 bats files that use the ledger, the judge or review dispatches | 139 ok, 0 failed, 0 skipped |
| `bin/fw test invariants` | 175 ok, exit 0 |
| `bin/fw vendor self --check --task T-5854` | in sync |

The file lists were selected again for this round, so their counts differ from round 4. No test file named
for T-5883 exists yet, so none was run.

Changes to existing tests: round 2 expects the label instead of the path; rounds 3 and 4 expect categories;
round 4's `commit_completion` and failed-commit cases moved to round 5, which tests the new behaviour.

## Consequences

- **The operator is no longer told which `env` key or unknown hook was found**, only the category and count.
- **Failure messages give less detail.** A missing file is reported without its name.

## Not covered

- **A commit step that raises can leave the row staged.** Only a refused commit is unstaged. An unrelated
  commit could then take the row along. This was so before this round.
- **After a failed append nothing repairs the file.** The message says to check the last line first. The
  runtime that records for a harness seat goes on to its next criterion and its commit all the same.
- **Outside these paths some messages still carry raw exception text:** the judge's run-end commit, run
  registration and dispatch errors, and the consult note in the completion row.
- **Messages still name the project's own path** where the path is the problem.
- **No live Claude Code run.** Permission matching is modelled in the tests.

**Commits of this round:** `71cbeb695` (code, vendored copies, tests, task file), and the commit that adds
this section.
