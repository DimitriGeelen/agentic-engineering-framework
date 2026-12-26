# T-5951: each dispatched worker signs with its own TermLink identity

Implements T-3287 D1 (identity belongs to the instance, not the role) for level 5, the worker.
Commit `6b2fcc7db`; vendored copy committed after it.

## What I found

The task assumed that `fw termlink dispatch` passes the project key through to workers. It does not.

- **Bare `termlink` calls in a worker signed as the host.** `cmd_spawn` and `run.sh` both start from
  an allow-list (T-4647, T-4665) that drops every `TERMLINK_IDENTITY_*` and `TERMLINK_AGENT_ID`.
  With nothing put in their place, TermLink fell back to the host key. Measured in this task's own
  worker, dispatched before the change: `whoami` gave `d1993c2c`, the host key, shared with 34
  other sessions.
- **`fw sidecar` and `fw rail post` in a worker signed as the project.** They select the configured
  project key when no identity is set (`lib/sidecar/identity.py`, `lib/rail-identity.sh`).
- **The process that carried the project key was not the worker.** The process naming `t5904-r7`
  with `TERMLINK_IDENTITY_FILE` set was the main session's own `termlink.sh wait --name t5904-r7`.

Either way a worker could not be told from its dispatcher or its siblings, so the goal stands.

| Path | How the identity reaches it |
|---|---|
| Main session | `bin/claude-fw` exports the project key and passes it to `termlink spawn --env` (T-4454, T-4811) |
| Build worker | `cmd_dispatch` writes `env.sh`; `run.sh` clears its environment, then sources `env.sh` |
| Review worker | As above, but the environment is `env.json`, hash-signed at registration, with a closed key list in `lib/verdict_ledger.py` |

## What I changed

- **Own key per dispatch.** `cmd_dispatch` creates `<dispatch dir>/<name>/<name>.worker-identity.key`
  (mode 600). The session registers with it and `run.sh` exports it after the environment is loaded.
  A reused worker name gets a new key.
- **Why the dispatch directory.** It is git-ignored, inside the project, unique to the run and
  removed with it. TermLink's own identities directory is in `$HOME`, and keys would pile up there.
- **Callers cannot choose it.** `--env` with any of the three identity variables is refused.
- **Review workers.** `run.sh` derives the path from the registered name and directory, so
  `env.json`, its hash and the ledger's key list are unchanged.
- **Seats run by another user.** The step that opens the seat's directory for reading now skips the
  private key.
- **`fw rail post` and `fw rail identity`** use the worker's key inside a worker.
- **Project processes started by a worker.** A receiver, watcher or Watchtower started from a worker
  would have inherited the worker's key. `lib/sidecar/identity.py` now drops a worker key found
  outside its worker, so sidecar calls and notices sent as the project keep the project key.

If TermLink cannot report the fingerprint, dispatch warns and records `null`. The worker still gets
its own key path and never falls back to the project or host key.

## Where the fingerprint is recorded

| Dispatch | Record |
|---|---|
| Every dispatch | `identity_fingerprint` in the worker's `meta.json`, and one line in `.context/dispatch/identities.jsonl`, which survives pruning of worker directories |
| Through the resolver | also `worker_identity` on its row in `.context/dispatches.jsonl` |
| Review | **not in the registry row**; join on `dispatch_id` with `identities.jsonl` |

The review registry row is written and signed by `lib/verdict_ledger.py`, which this task may not
touch while another worker edits it. `identities.jsonl` is unsigned and local to this host
(git-ignored), so it is weaker evidence than a signed registry field.

## Live check (2026-12-26)

Two workers were dispatched with the committed code. Each ran `termlink whoami --json` and
`termlink agent identity --resolve --json`.

| Who | Fingerprint (first 8) |
|---|---|
| Worker `t5951-live-a` | `d6a7cb39` (both commands, shared with 0 sessions) |
| Worker `t5951-live-b` | `4bd91f66` (both commands, shared with 0 sessions) |
| Project key | `bdd184bd` |
| Main session (`whoami --session`) | `bdd184bd`, unchanged |
| Host key | `d1993c2c` |

The recorded fingerprints matched. The three running project sidecar processes still select the
project key. Both test sessions ended by themselves, and their directories and keys are removed.
I did not run a live review dispatch; that path is covered by tests only.

## Tests

- New: `tests/unit/t5951_worker_identity.bats` (8 tests) and
  `tests/unit/test_t5951_worker_identity_sidecar.py` (6 tests).
- Every test file naming the dispatcher, rail identity, sidecar identity, spawn environment, review
  dispatch or notices: 48 bats files (342 tests) and 102 pytest files (1,982 tests), no failures.
- `bin/fw test invariants`: passed. `bin/fw vendor self --check`: in sync.
- The identity, sidecar, rail, notice and dispatch files again with a worker key in the environment,
  as future workers will run them (32 files): one failed. `rail_identity_guard.bats` describes a
  project session and inherited the worker's key; its setup now clears those variables and it passes.

## Left open

1. **Registry field for reviews.** Add the fingerprint to the signed registration in
   `lib/verdict_ledger.py` once T-5904 is done with that file.
2. **`bin/watchtower.sh`** drops session variables on start but not `TERMLINK_IDENTITY_*`. Its sidecar
   calls are covered by the rule above; a direct `termlink` call from a Watchtower that a worker
   restarted would sign with that worker's key. The file was outside this task's limits.
3. **Peers see a new sender key per worker.** A peer that recognises this project by fingerprint
   alone will not recognise its workers until TermLink's dispatcher certificate (T-4097 b) exists.
   The `from_project` label on rail posts is unchanged.
4. **Workers already running** when this landed keep their old identity until they end.
