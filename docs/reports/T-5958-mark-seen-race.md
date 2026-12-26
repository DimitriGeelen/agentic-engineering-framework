# T-5958: `alerts --mark-seen` marked mail nobody had read

## Cause

`fw sidecar alerts --mark-seen` marked every row that the same call listed. With the
output discarded or cut (`>/dev/null`, `| tail -1`), a message stored after the agent last
read its mail was marked shown unread. `seen.withheld` then answered "already shown" and
the receiver never delivered it. `/resume` told agents to run exactly that command.

Example from this project's `events.jsonl`, msg aeebab31 (2026-12-26, UTC): STORED 11:32:37,
INJECT_BLOCKED "withheld: already shown" 11:33:35, ESCALATED_TO_OPERATOR 15:33:04 with push
disabled, INJECT_BLOCKED "withheld: answered" 15:47:32.

## Change

| Where | Behaviour now |
|---|---|
| `fw sidecar alerts --mark-seen <id> [<id> ...]` | Marks only the named ids: the full id, or a prefix of at least 8 characters (the listing prints 12). Marks first, then lists what is still unseen. |
| Unknown, ambiguous, too short, or dm id | Refused with a reason on stderr, exit 2. Valid ids in the same call are still marked. |
| Bare `--mark-seen` | Marks nothing, says on stderr how to name ids, exit 2. |
| `fw sidecar held-unsurfaced --withheld [--json]` | Lists stored mail marked shown with no evidence it was read. |
| `fw sidecar alerts` | Adds one line with the number of such unanswered messages. |
| `/resume` step 3 (both copies, identical) | Name the ids you read and acknowledged; never take them from a second call. |
| Read-only gate | Admits `alerts` with plain words only. `$(...)`, `$VAR`, backticks, globs, braces and quotes are refused, because a computed id list brings the race back. Also admits `held-unsurfaced`, a local read. |

**Prefixes are checked against every known id**, not only the unseen ones: the shown ledger
and the receiver store count too. Otherwise the prefix of a message that has left the listing
could match a newer message with the same start, which is the same loss again. When 12
characters are not unique, the listing prints the full id.

**Named marks are recorded as `alerts-named`.** Older bulk marks are recorded as `alerts`,
so the two can be told apart, and naming a message takes it off the withheld list.

`held-unsurfaced` without `--withheld` is unchanged; `fw doctor` and `fw audit` read it.

## What the listing shows here

Run read-only on this project on 2026-12-26: 71 unanswered and 7 answered since, all bulk-marked.
aeebab31 is listed as "answered since", because a reply to it was recorded before this listing
existed. Nothing was marked and nothing was deleted from the receiver store.

The 71 are messages without evidence of being read, not 71 proven losses: an agent that read
the listing and then bulk-marked it looks the same. Someone should go through them with
`bin/fw sidecar inbox --show <id>`.

## Limits

- Naming an id is the agent's claim that it read the message; nothing verifies that.
- Mail printed by a draining `fw sidecar inbox` counts as read, even if that output was discarded.
- Consumers keep the old behaviour until they upgrade. A session still following old `/resume`
  text gets exit 2 and the instruction, and marks nothing.

## Tests

- 122 test files name the sidecar alerts, seen or receiver code, the resume template or
  safe-commands. All 119 unit and web files pass (609 pytest, 864 bats), as does
  `bin/fw test invariants`. `bin/fw vendor self --check` is clean.
- New: `tests/unit/test_t5958_mark_seen_named.py` and one test in `t3425_sidecar_read_allowlist.bats`.
- **The three live two-agent files in `tests/integration/` are red, and were before this change:**

| File | With the change | Commit before it |
|---|---|---|
| `t3693_sidecar_e2e_test.py` | 2 failed, 1 passed | same 2 failed, 1 passed |
| `t3684_sidecar_watcher_e2e_test.py` | 6 failed, 2 passed | those 6 and one more failed, 1 passed |
| `t3782_waiting_recover_e2e_test.py` | 1 failed | not run: it sends `--urgent` without the `--urgent-reason` that T-5504 requires |

  So live hand-over between two real sessions is not confirmed by these files, before or after.
- `test_t5958_mark_seen_named.py` was committed in d0380097e (T-5959): another session's commit
  picked it up while it was staged. The content is right; the subject is not.
