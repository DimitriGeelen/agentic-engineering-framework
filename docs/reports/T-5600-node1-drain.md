# T-5600: why the nightly node1 run takes ~10 h, and what now leaves room for ring20's canary

Source: `.context/audits/unit-suite/node1/runs.log` and the dated reports, `scripts/node1/node1_nightly.py`
as of T-5417, ring20 msg 8db08b9a (their T-2901) and msg e869a338 (T-5401).

## Measured

| Run (started 02:33Z) | Jobs submitted | Finished | Run length | Job-slot seconds per job (length × 10 / jobs) |
|---|---:|---|---:|---:|
| 2026-12-01 | 1,767 | 15:17Z | 12.7 h | 260 s |
| 2026-12-02 | 1,768 | 17:47Z | 15.2 h | 310 s |
| 2026-12-03 | 1,768 | 20:26Z | 17.9 h | 364 s |
| 2026-12-04 | 1,787 | 13:31Z | 11.0 h | 221 s |
| 2026-12-05 | 1,825 | 10:24Z | 7.9 h | 156 s |

- **Job count:** one pool job per unit-test file. 1,898 files are discovered today, 67 excluded, so 1,831 jobs a night.
- **Pacing:** no rate limit. The loop refilled straight up to `NODE1_MAX_OPEN` = 10 open jobs and polled every 30 s
  (`NODE1_POLL_S`). node1 runs at most 12 jobs at once, so our batch held 10 of its 12 slots for the whole run.
- **Why ~10 h:** per-job time is mostly fixed overhead (clone the bundle, start the sandbox): ring20 measured a
  283 s median per job (T-5401). 1,800 jobs × 156-364 s / 10 slots = 8-18 h. Ring20 saw our jobs on node1 from
  03:31Z to 13:08Z on 2026-12-06 (9.6 h).
- **Health hold:** the feed was read before each *refill*, not before each submission, and a hold cannot pull back
  jobs that are already queued. When node1 went CANARY on 12-06 evening our run sent nothing new, but the up to 10
  jobs already open still sat in front of the canary: 16 canaries failed with "no result within 420 s".

## Batching (T-5401) is blocked on ring20's side

Fewer, larger jobs (20-40 files per job, ~45-90 jobs) would cut the overhead by ~20-40×. But ring20's fixed node1
runner accepts a `target.txt` with exactly one path and refuses anything else (T-5069 spec §7). Batching needs
ring20 to change that runner (and to say how per-file results come back in a batch log) before our side can send
batches. Nothing in this task sends a batch.

## What changed (scripts/node1/node1_nightly.py)

1. `NODE1_MAX_OPEN` default 10 → **3**: at most 3 of node1's 12 slots are ours, 9 stay free for the canary and
   other clients. Passed to pool-client as `--window` too, so its own refusal agrees.
2. The feed is read **before every submission**. Not healthy (or unreadable or stale) = pause sending, with the same
   hold loop and limits (`NODE1_HOLD_POLL_S`, `NODE1_HOLD_MAX_S`). Each pause is a `health_holds` entry with
   `phase: mid-run` (or `before-run`). Giving up marks the rest `not_sent`: the run is `incomplete`, exit 3.
3. **Carry-over:** files the previous run left unsent (`LATEST.yaml` `not_sent`) are sent first.

## The cost, for the operator

At 3 open and 156-364 s per job, a full run of 1,831 jobs needs 26-62 h, more than the 20 h wall cap
(`NODE1_MAX_WALL_S`). Until ring20's runner takes batches, a nightly run will usually end `incomplete` with
part of the list unsent (20 h × 3 slots / 156-364 s = about 600-1,400 of 1,831 files tested a night). Carry-over sends the unsent files first
the next night, so every file is tested within two to three nights instead of the same tail never being reached. Options, the
operator's call:

1. Accept it until batching lands (current default).
2. Run weekly instead of nightly (as T-5401 suggested); the cron registry is unchanged here.
3. Ask ring20 for a multi-path runner (T-5401), which is what makes a bounded drain possible.
