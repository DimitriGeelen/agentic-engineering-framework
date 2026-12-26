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

@@RESULTS@@

## Commits

@@COMMITS@@

## Left for the parent

Criterion 5 (two-vendor review) and the close. Nothing was pushed.
