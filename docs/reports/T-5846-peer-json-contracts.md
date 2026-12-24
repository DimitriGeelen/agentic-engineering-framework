# JSON outputs other projects may read (T-5846)

Three commands print JSON that checks in other projects read. Their keys are a contract, pinned by
`tests/unit/test_t5846_verdict_status.py`. Removing or renaming a key listed here is a breaking
change and needs notice to the readers. New keys may be added, so ignore keys you do not know.

Do not read `.context/reviews/verdicts.jsonl` or `fw reviewer verdict list` to learn whether a
verdict counts. Both hold raw rows, including rows the close gate rejects.

## fw reviewer verdict status --json

`fw reviewer verdict status T-XXX [--ac N] [--json]` reports the verdict on each Human criterion of
an active task, open or ticked. It writes nothing. It decides with the function the close gate uses
(`criterion_decision` in `lib/verdict_ledger.py`).

| Key | Meaning |
|---|---|
| `task` | the task id |
| `criteria` | one entry per Human criterion; with `--ac N`, only that one; `[]` if the task has none |
| `criteria[].ac` | the criterion's number, the same number `--ac` takes |
| `criteria[].outcome` | one of the six outcomes below |
| `criteria[].reason` | always filled, for people; only the `stale: ` prefix below is stable |
| `criteria[].verdict_id` | the ledger row that decided the outcome, or `null` |
| `criteria[].ac_digest_current` | digest of the criterion's text now |

| Outcome | Meaning |
|---|---|
| `valid-green` | a green verdict counts for the current text |
| `amber` | the deciding verdict is a valid amber |
| `red` | the deciding verdict is a valid red |
| `escalate` | the deciding verdict is a valid escalate: a reviewer sent the decision to the operator |
| `none` | no reviewer has judged this criterion, or the reviewers asked could not evaluate it |
| `invalid` | something is recorded but does not count; the reason names the failed check |

- **Stale verdicts.** When the only verdicts are for an earlier version of the text, the outcome is
  `invalid` and the reason starts with `stale: `, whatever colour the old verdict had.
- **Which verdict decides.** The latest one for the current text. If the latest is green but its
  review panel is not all green, the outcome is that of the first dissenting seat. If the panel is
  still missing seats, the outcome is `invalid` with a `panel-incomplete: ` reason.
- **Ledger damage.** A fault in the ledger itself makes every affected criterion `invalid`, including
  ones with no verdict, because the close gate refuses them too.
- **`valid-green` does not mean the box will be ticked.** The close gate never ticks inception
  criteria, and it refuses a whole task while any reviewer tick on it has lost its annotation (that
  criterion reports `invalid`).

Exit codes: 0 when the question was answered, whatever the outcomes; 1 when the task is not active or
has no such criterion (message on stderr, nothing on stdout).

## fw task delegate --dry-run --json

`fw task delegate T-XXX --dry-run --json` says who closes each open Human criterion. It writes nothing.

| Key | Meaning |
|---|---|
| `ts` | when the report was made (UTC) |
| `task` | the task id |
| `ruling` | the operator ruling behind delegation |
| `dry_run` | `true` |
| `render_surface` | whether the task changes something that renders |
| `owner_before` | the task's owner now |
| `owner_after` | the owner a real run would leave |
| `converted` | criteria a real run would convert; `[]` since T-4916 |
| `refused` | every open Human criterion that is not converted, so in practice all of them |
| `reviewer_judgeable` | the `index` of each entry whose `delegation_class` is `REVIEWER-JUDGES` |
| `reviewer_judged_count` | length of `reviewer_judgeable` |
| `refused[].index` | the criterion's number, the same as `criteria[].ac` above |
| `refused[].title` | its title, cut at 120 characters |
| `refused[].class` | the risk or subject class |
| `refused[].delegation_class` | who closes it, for example `REVIEWER-JUDGES` or `OPERATOR-ONLY` |
| `refused[].reason` | why, for people |

These entry keys appear only when they apply:

| Key | Present when |
|---|---|
| `refused[].widened_by` | a recorded widening, ruling or mention mark made it reviewer-judged; holds the record's id |
| `refused[].widening_ruling` | with `widened_by`: the ruling text or reference |
| `refused[].ruling_recorded` | the record is an operator ruling |
| `refused[].mention_marked` | the record is a mention mark |
| `refused[].widening` | a widening was considered and does not apply; says why |

A task owned by the operator, with no Human criteria and every Agent criterion ticked, returns a
different object: `ts`, `task`, `ruling`, `dry_run`, `owner_before`, `owner_after`, `converted` and
`refused` as above, without `render_surface`, `reviewer_judgeable` and `reviewer_judged_count`, plus:

| Key | Meaning |
|---|---|
| `class` | `ready-to-close` |
| `carve_out` | why the task stays with the operator, or an empty string |

## fw operator pending --json

`fw operator pending --json` lists what waits on the operator now. Every key is always present. All
are lists except `waiting_on_agent`.

| Key | Meaning |
|---|---|
| `inceptions` | inception decisions to take |
| `inception_questions` | inceptions waiting for an answer whose revisit date has passed |
| `reviews` | tasks whose open Human criteria are ready for the operator |
| `round_capped` | criteria the reviewer judge stopped judging after too many rounds without a green |
| `runmes` | prepared scripts not yet run to the end |
| `paid_proposals` | paid reviews waiting for approval |
| `issue_replies` | GitHub replies nobody has acted on |
| `outside_commits` | outside commits that did not arrive through a merged pull request |
| `hub_profiles` | missing or broken hub profiles |
| `arc_wake_limits` | arcs at their daily wake limit |
| `arc_decisions` | arc decisions waiting for approval |
| `urgent_unread` | urgent peer messages left unread |
| `dead_letters` | peer messages that could not be delivered |
| `anchor_asks` | the operator's own open asks |
| `waiting_on_agent` | number of tasks with open Human criteria that are not ready, so not listed |

Entry keys are pinned for the four lists below. Entry keys of the other lists may change.

| Key | Meaning |
|---|---|
| `inceptions[].id` | task id |
| `inceptions[].name` | task name |
| `inceptions[].recommendation` | `GO`, `NO-GO`, `DEFER` or `none written` |
| `inceptions[].path` | Watchtower path |
| `reviews[].id` | task id |
| `reviews[].name` | task name |
| `reviews[].open_human` | number of open Human criteria |
| `reviews[].path` | Watchtower path |
| `reviews[].reasons` | list of notes; empty for a ready task |
| `round_capped[].task` | task id |
| `round_capped[].ac` | the criterion's number |
| `round_capped[].title` | its title, cut at 120 characters |
| `round_capped[].rounds` | rounds without a green |
| `round_capped[].cap` | the limit reached |
| `round_capped[].digest` | digest of the criterion's text now |
| `round_capped[].history` | the counted rounds, oldest first; their inner keys are not pinned |
| `runmes[].name` | script name |
| `runmes[].state` | how far it got |
| `runmes[].line` | the command to run |

A list can be empty because its source could not be read: most sources fail to `[]` so that one broken
source does not hide the rest. An empty list is therefore not proof that nothing is waiting.
