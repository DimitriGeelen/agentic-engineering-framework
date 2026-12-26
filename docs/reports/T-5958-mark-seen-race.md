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
