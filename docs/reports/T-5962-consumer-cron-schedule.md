# T-5962: upgrade keeps a consumer's cron schedule

## What went wrong

`fw upgrade` created a missing `.context/cron-registry.yaml` as `jobs: []`, added the two
framework-owned jobs, and regenerated `.context/cron/agentic-audit.crontab` from that. A
consumer scheduled before the registry existed lost its whole audit schedule. The audit still
said "Cron registry in sync": it compares the registry with the crontab made from it.

## What changed

| Where | Behaviour now |
|---|---|
| `fw upgrade`, no registry | Jobs in the older crontabs go into the new registry; each is printed as `IMPORTED cron job <id> from <file>` |
| `fw cron restore-defaults` | Lists the default jobs the registry lacks; `--apply` adds them. Existing jobs are never changed, and nothing runs until `fw cron install` |
| `fw doctor`, `fw audit` | WARN "Cron registry schedules no framework audits", separate from the in-sync check |
| `fw upgrade`, registry exists | Unchanged. No audit job is ever added on upgrade |

### Import rules

- **Files read:** `.context/cron/*.crontab`, then the installed `agentic-audit*` files that name
  this project. If the same command is in two files it is imported once, and the tracked file's
  schedule wins.
- **Commands:** schedule, flock wrapper and arguments are kept. Only what the renderer adds back
  is removed (`cd`, `PROJECT_ROOT=`, the fw path, the logger suffix).
- **Ids:** a job the framework knows gets its default id. Others get an id made from the comment
  above the line.
- **Paused jobs:** jobs already paused stay paused. A line that ran as a user other than root, or
  that ends in `&` or `;`, is imported paused with a WARN, because the renderer would run it
  differently.
- **Not carried over:** custom environment lines (such as `MAILTO`) and lines that are not valid
  cron entries. Each gets a WARN.
- **Unreadable crontab:** upgrade writes no registry, leaves the crontab alone and WARNs.

## The default audit job set

Defined once, as `AUDIT_JOBS` in `lib/cron-seed.sh`.

**Source of the job set:** the crontab template that `fw audit schedule install` wrote into
consumers before the registry existed, `_cron_generate_source` in `agents/audit/audit.sh`
(history: T-184, T-196, T-239/T-240, T-387). It has ten jobs and matches the peer's list:
`structural-30m`, `traceability-hourly`, `observations-6h`, `oe-fast-30m`, `oe-hourly`,
`oe-daily`, `oe-weekly`, `full-daily`, `docs-daily`, `retention-daily`.

Two differences from that template, both taken from the framework's own registry:

- **Minutes:** offset so jobs do not collide on the shared audit lock (T-3070). `*/30` became
  `5,35`, for example.
- **Retention:** goes by the date in the filename, because git resets mtime (T-658).

The template stays in `audit.sh` for projects without a registry. A test fails if the two sets
stop covering the same sections.

An existing job that runs the same audit under another id counts as present, for both the WARN
and `restore-defaults`. A consumer that restored its schedule by hand is therefore not warned and
does not get each audit twice.

## `fw init`

Unchanged: a fresh project gets the two framework-owned jobs and **no audit jobs**, as before.
So **every fresh project now shows the new WARN** until its operator runs `restore-defaults` or
adds an audit job. The greenfield test allows that WARN, with the reason stated there.

## Open points

1. **`fw cron install` still refuses to replace a pre-registry installed file** (T-3161 gate),
   even when every job in it was imported. Its message says to populate the registry and re-run,
   but the re-run is refused too; only `FW_CRON_ALLOW_UNMIGRATED_OVERWRITE=1` gets past it. The
   old installed schedule keeps running meanwhile. Not changed here, because it loosens a safety
   gate. A possible fix is to allow the install when the registry covers every installed job.
2. **Consumers already hit are not repaired by upgrading:** their registry exists, so nothing is
   imported. They get the WARN, and `restore-defaults` is their operator's call.

## Tests

| Suite | Result |
|---|---|
| `t5962_consumer_cron_schedule.bats` (import, restore-defaults, WARN) | 10/10 |
| `t5962_upgrade_keeps_schedule.bats` (old consumer upgraded with its own vendored fw, scrubbed env) | 2/2: all 11 old jobs kept, second upgrade changes nothing |
| `upgrade_fresh_machine_simulation*.bats` and `fw_onboarding_greenfield.bats` | 39/40 |
| 38 existing cron-related bats files | 288/289 on the first run; the red one is fixed, below |
| `bin/fw test invariants` | green |
| `bin/fw vendor self --check` | in sync |

`t3062_prepush_runtime`, `t4634_integration_suite_gate` and `t4897_unit_suite_rerun_hint` mention
cron only in passing and were not run.

Two failures, neither caused by this change:

- **Greenfield "no PROJECT-SCOPE warning":** still red on this host. The only unexplained WARNs are
  orphan message inboxes on the host's shared hub (T-4418), not findings about the new project.
- **`test_audit_cron_drift.bats` "in-sync":** the review-evidence check (`lib/evidence_gate.py`,
  T-5663) FAILs when a git repository has no commits, and the fixture had none. The fixture now
  makes one. The check itself is unchanged, so a real project audited before its first commit gets
  the same FAIL; that needs its own task.
