# T-5930 build report: an approval admits exactly one run

The analysis and the reproduction are private until released (T-5578). This report states properties only.

## Properties that now hold

1. One Tier 0 approval, given in Watchtower or in the terminal, admits exactly one run of the approved command.
2. A run is allowed only after its approval has been marked as used. If it cannot be marked, the command is blocked
   and the block message says why.
3. Submitting the same decision again does not renew an approval that was already used.
4. A command Watchtower runs itself on approval (an inception decision) uses that approval. It becomes available for
   one retry only when that run fails.
5. Every admitted run leaves a bypass-log entry, or the missing entry is reported on stderr, to the operator as a
   hook `systemMessage`, and as a `bypass-log-failed` event in `.context/working/tier0-action-events.jsonl`. The run
   is still allowed: its approval is already used.

## Choice: one record, not two marked together

Watchtower now writes one record, the resolved card, and decides under the lock the hook already takes. Marking two
records together was rejected: it keeps two sources for one fact, and every later reader has to know about both.

For a command that also maps to an action, a Watchtower approval is likewise one consumable record. It stays an
approval of the **exact command text**, which is what the page shows and what the block message says. It is not
written to the action store, so the terminal and action paths keep their behaviour. **Existing limit, unchanged:** a
forced push approved only in Watchtower passes the text gate, but git's pre-push hook still asks for an action
approval, which only the terminal gives.

## Files

- `web/blueprints/approvals.py`: one record, written atomically under the lock; HTTP 503 and nothing recorded when
  the lock stays busy for 10 s.
- `agents/context/check-tier0.sh`: allow only once marked used; the log entry is written before the hook returns.
- `lib/tier0_action.py`: one bypass-log writer for all paths; it reports failure.
- `tests/unit/test_t5930_approval_single_use.py`: 19 tests through the real endpoint, terminal verb and hook.

## Behaviour changes to know about

- An approved run waits for its log entry (it was written in the background before).
- The `/enforcement` page's "Active Approval" notice reads the terminal's record only, so it no longer appears for a
  Watchtower approval. `/approvals` shows that approval and whether it has been used.
- A Watchtower process started before this change keeps the old behaviour until it is restarted.

## Test results

Not recorded here: the round 1 worker reached its time limit. The Round 2 results below cover the same suites.

## Commits

- `e43ced9f9` code and tests
- `740cf1acf` the hook declares its own bypass entry
- `ff2be29ab` vendored copy, report, criteria

## Left for the parent

Criterion 5 (two-vendor review) and the close. Nothing was pushed.

# Round 2: request ids, one record, bound results, reporting

Answers the independent review of round 1 (S1-S5 in the task). Properties only (T-5578).

## Properties that now hold

1. **S1.** Every request has an id that never changes. A decision names that id and is refused (HTTP 409, nothing
   written) when it is not the current request or was already decided. An open request keeps its id when the command
   is retried, so an open page stays valid.
2. **S2.** Pending, approved and used are one record. A decision that stops halfway leaves one record and no usable
   approval; running the command again files a new request. A request answered in the terminal is closed on the page
   when the command runs.
3. **S3.** When Watchtower runs a command itself, the result changes only the record of that run, and only if nothing
   else has changed it. A timeout or a lost run is "outcome unknown": the approval stays used, with no retry. A run
   that definitely failed gives one retry.
4. **S4.** Such a run leaves a bypass-log entry before it starts, through the hook's own writer, or the missing entry
   is reported.
5. **S5.** A log writer that cannot load, lock or write is reported to the operator, on stderr and as an event; an
   event that cannot be written is reported as well. Waiting for the store lock is bounded (10 s). An unexpected
   error in the Tier 0 hook blocks the command (exit status 2).

## Behaviour changes to know about

- A request filed before this change has no id and cannot be decided on the page. Run the command again.
- A request is not filed while the approval lock is busy; the block message says so.
- After a timeout, the page asks to check the task before running the decision again.
- `fw_hook_crash_trap` takes an optional `block` argument; only the Tier 0 hook uses it.
- Beyond the three files named for this round: `lib/config.sh` (that argument), `bin/fw` (two lines, so the terminal
  approval shows an event it could not record) and the two templates that hold the form.

## Test results (2026-12-26)

| What | Result |
|---|---|
| `test_t5930_approval_single_use.py` | 62 passed, with and without `PROJECT_ROOT` |
| Listed approvals and Tier 0 suites, plus related ones (45 files with the row above) | all passed without `PROJECT_ROOT`; with it, all but one test |
| `bin/fw test invariants` (all 36 files, run as six groups) | 175 passed, none skipped |
| `bin/fw vendor self --check`, `bin/fw watchtower current` | in sync, current |
| Private reproduction with the request id posted | blocked, allowed once, blocked, blocked |

- Without `PROJECT_ROOT`, 12 tests in 6 files first failed on a template quoting error of this round. It was fixed,
  and those tests then passed; the rest of the suite was not repeated in that mode.
- The one failure with `PROJECT_ROOT`: `test_t5128_approvals_ac_cache.py` compares card ages in whole days on the live
  task list, and T-5022 became a day older while it ran (finished 00:33:00Z). It passed when run again. Not caused by
  this change.
- One invariant test found the hook's card-writing block by its old opening line and was updated; its assertion is
  the same.
- The private reproduction, unchanged, posts no request id, so its decision is now refused and nothing is allowed.

## Commits

- `9cdeaae0e` code and tests
- `bc2aca778` vendored copy
- `fd923d471` invariant test follows the new inputs
- this report and the task criteria: the commit that adds this section

## Left for the parent

- The two-vendor review of round 2, and the close. Nothing was pushed.
- **Field catalog:** the request's new `request_id` field is not in `policy/aef-field-catalog.json`, because policy
  edits were outside this round. The catalog check stays green, as it reads only the hook's first field list. Add the
  field in `tools/field_catalog.py` and regenerate.
- Withdraw, expire, clean-up and the terminal approve verb still do not take the approval lock (private analysis,
  "Remaining").

# Round 3: one request id, one lock, one deadline

Answers the independent review of round 2 (U1-U5 in the task). Properties only (T-5578).

## Properties that now hold

1. **U1.** Every approval carries the id of the request it answers, whether it was given on the page, in the terminal
   or for an action. It counts only while that request is open or approved and unused. An approval whose request was
   used, rejected, withdrawn or replaced is refused and removed. Rejecting on the page removes approvals already given
   in the terminal. The terminal checks the request and gives its approval under the same lock as everyone else.
2. **U2.** When Watchtower runs a command itself, the approval comes back only if no process was ever started. A run
   that started stays used, whatever its exit status.
3. **U3.** On the action path, the page's request is closed before the run is allowed. If the lock is busy or the
   request cannot be closed, the command is blocked and the message says why. The git pre-push gate does the same.
4. **U4.** All lock waits of one hook run share one deadline: 10 s by default, never more than 20 s. A busy lock ends in
   a block with a reason.
5. **U5.** Withdraw, expiry and card clean-up read and write under the approval lock.

Kept: a run whose approval is already used is allowed even if its log entry fails, and the failure is reported.

## Behaviour changes to know about

- One approval that covers several actions is for one run. Using one of them ends the others.
- The terminal refuses a request that has expired, been cleaned up (after 2 hours) or been withdrawn. Run the command
  again first; the page already worked this way.
- If a request cannot be filed, there is nothing to approve in the terminal either. The block message says so.
- Approvals given just before the upgrade carry no id and are refused. Give them again (they last 5 minutes).
- A failed run by Watchtower no longer offers a retry; the page asks to check the task.

## Files

- New `lib/tier0_request.py`: the lock, the shared deadline and the request records. It never gives an approval.
- `lib/tier0_action.py`, `agents/context/check-tier0.sh`, `web/blueprints/approvals.py`, and the terminal verb and
  expiry in `bin/fw`.
- `lib/approval_withdraw.py` and the clean-up in `agents/context/checkpoint.sh`.
- `tools/field_catalog.py`: where three catalog fields are written now.
- No template was edited.

## Test results (2026-12-26)

| What | Result |
|---|---|
| `test_t5930_approval_single_use.py` | 113 passed, with and without `PROJECT_ROOT` |
| The four other listed Python files | 40 passed, with and without `PROJECT_ROOT` |
| The seven listed bats suites, plus six related ones (13 files) | 198 passed, none skipped, with and without `PROJECT_ROOT` |
| `bin/fw test invariants` (all 36 files, run as six groups) | 175 passed, none skipped |
| `bin/fw vendor self --check`, `bin/fw watchtower current` | in sync, current |
| Approvals and review pages on the live Watchtower | HTTP 200 |
| Private reproduction with the request id posted | blocked, allowed once, blocked, blocked |

- **Two tests are red:** `test_committed_catalog_is_what_the_code_gives` and `test_scratch_tree_gives_the_same_catalog`
  in `test_t5913_field_catalog.py`. The code that writes three catalog fields moved, so the generated
  `policy/aef-field-catalog.json` names the old source files. Policy edits were outside this round.
- Tests that wrote an approval by hand now also file its request (`tests/tier0_seed.bash`), and fixtures that copy the
  action module copy the new one too. Their assertions are unchanged. In the T-5930 tests, the case "a failed run gives
  one retry" now expects no retry, as U2 asks.

## Commits

- `2dabd0436` code and tests
- `ee0e495f2` vendored copy
- this report and the task criteria: the commit that adds this section

## Left for the parent

- Regenerate the field catalog: `python3 tools/field_catalog.py generate`, then vendor and commit. That clears the two
  red tests. The new id fields are listed in the tool as not published yet.
- The two-vendor review of round 3, and the close. Nothing was pushed.
- **For the operator:** the hook entry sets no timeout or failure rule. Claude Code's changelog lists an
  `onFailure: "block"` setting, which would also cover a hook stopped from outside. That is hook wiring.

# Round 4: what was shown is what is granted

Answers the independent review of round 3 (V1-V4 in the task). Properties only (T-5578).

## Properties that now hold

1. **V1.** The terminal grants exactly the request it showed. It reads the request's id and content once and hands both
   back when granting. If another request is waiting by then, it refuses ("the request changed while you were approving;
   run it again"), grants nothing and leaves the new request open.
2. **V2.** Expiry and clean-up count from the time of the grant, which is recorded on the card, and never remove a
   request whose grant can still be used. They never replace an unused approval. When a request is gone, the message
   says it "has expired or was removed".
3. **V3.** The bypass-log entry, or the event that says it is missing, is written before the approval is used. A hook
   stopped after using an approval has therefore already recorded the run. If the run is blocked after all, the entry
   is taken back and a `run-not-admitted` event is recorded.
4. **V4.** After a partial failure the message says that the approval may be used up and that a new one may be needed.
   "Nothing was changed" is said only when a lock could not be taken or the request had changed.

## Behaviour changes to know about

- For an exact-text request, the terminal now shows the command (first 200 characters), not only its hash.
- `approve-pending` and `approve-exact` in the action module need the reference that `pending-show` prints.
- An expired request that sits beside an unused approval of the same text is removed, with no "expired" card.
- An approval used while its log entry fails is still allowed and reported, as accepted in round 2.

## Files

`lib/tier0_request.py`, `lib/tier0_action.py`, `agents/context/check-tier0.sh` and the terminal verb in `bin/fw`. No
template, setting or policy file was edited; the field catalog did not change.

## Test results (2026-12-26)

| What | Result |
|---|---|
| `test_t5930_approval_single_use.py` | 144 passed, with and without `PROJECT_ROOT` |
| The four other listed Python files | 40 passed, with and without `PROJECT_ROOT` |
| The seven listed bats suites, plus six related ones (13 files) | 166 passed, none skipped, with and without `PROJECT_ROOT` |
| `test_t5913_field_catalog.py` | 21 passed |
| `bin/fw test invariants` (all 36 files, run as six groups) | 175 passed, none skipped |
| `bin/fw vendor self --check`, `bin/fw watchtower current` | in sync, current |
| Approvals and review pages on the live Watchtower | HTTP 200 |
| Private reproduction with the request id posted | blocked, allowed once, blocked, blocked |

- Three existing tests now expect the new behaviour: a fresh grant protects an old request, a lock failure is named by
  its message, and the module's approve verb needs the reference.
- `tests/governance/test_pretooluse_gates.bats` had two tests that were already red before this round: they expected the
  question line without a request id. The expectation is corrected.
- **A mistake, repaired:** two governance suites that both swap the shared `.context/working/focus.yaml` were run at the
  same time, which left the test's empty value in that file. It was set back to T-5930, the task the parent session
  had last selected. Any other uncommitted content of that file was not recoverable.

## Commits

- `03017c482` code and tests
- `8fc40e9db` vendored copy
- `ac09711d4` corrected expectation in the gates suite
- this report and the task criteria: the commit that adds this section

## Left for the parent

- The two-vendor review of round 4, and the close. Nothing was pushed.
- **git pre-push:** the hook refuses correctly but does not print the module's reason, so the V4 wording is not seen
  there. Its template is versioned and needs reinstalling in each repository, so it was left alone.
- A hook stopped from outside still does not block the command (T-5939).
