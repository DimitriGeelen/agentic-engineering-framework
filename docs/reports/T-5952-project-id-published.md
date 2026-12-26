# T-5952: every registration publishes the project id

AEF half of TermLink T-4097 (c). Shape chosen by 010-termlink (`team:task-id-allocation`, offset 17):
the id is published at registration, and a read-only verb exists for tests and the hub's cross-check.

## The interface

**Tag:** `pid=pid-<16 hex>` on the TermLink session, for example `pid=pid-ffd1e8ea93077f93`.
It is the committed `project_id` from `.framework.yaml`. It is not a process id; `termlink whoami --json`
has a separate numeric `pid` field for that.

**Verb:** `fw project id --json`. Read-only; it never creates an id.

| Case | Output | Exit |
|---|---|---|
| Has an id | `{"project_id": "pid-…", "root": "…"}` | 0 |
| No usable id | `project_id: null`, plus `error` and `reason` (also on stderr) | 1 |
| Unknown argument or subcommand | usage on stderr | 2 |

`error` is one of `no_framework_yaml`, `unreadable`, `malformed_project_id`, `no_project_id`.

## Where the tag comes from

| Registration path | What it does now |
|---|---|
| Main session (`bin/claude-fw`) | Adds `pid=` at spawn and again on every restart. `fw-project=` and `project=` are unchanged. |
| Workers (`fw termlink dispatch`, `fw termlink spawn`) | Adds the `pid=` of the project the worker works in (`--project`). T-5951's per-worker key is unchanged. |
| Sidecar | Does not register with the hub itself. At start and at every ensure it adds `pid=` to this project's sessions that lack it, and it records `project_id` in its host registry entry. |

- A project with no valid id publishes no tag; nothing else about the registration changes.
- A session that already carries a different `pid=` is reported and left alone.
- Workers still carry no `fw-project=` tag. The sidecar types peer mail into sessions that have it.
- `pid=` is now a known prefix in the tag-format audit, so it does not raise a drift warning.

## Live check (2026-12-26)

- **Test worker** `t5952-tagtest`, its own `termlink whoami --json`:
  `["task:T-5952","task-type:build","pid=pid-ffd1e8ea93077f93"]`, fingerprint `d134fd5f1a865c67`,
  shared with 0 other sessions.
- **Main session** `claude-master-4253`: no `pid=` before the vendored copy was synced. Afterwards it had
  `pid=pid-ffd1e8ea93077f93`, with `fw-project=ef3845aba9f42f63` still there. The scheduled sidecar
  ensure added it; the session was not restarted.
- **This task's worker** `t5952-pid` was dispatched before the change and has no `pid=`. Workers already
  running are not tagged afterwards; new ones are.

## Tests

- New: `tests/unit/t5952_project_id_published.bats` (vendored consumer with and without an id, malformed id,
  the three readers agreeing, claude-fw, dispatch, spawn) and `tests/unit/test_sidecar_project_id_t5952.py`.
  All pass.
- claude-fw, termlink, dispatch and consumer-simulation bats: 406 of 406 ok. `fw test invariants`: exit 0.
  Field catalog check: matches.
- Sidecar, address, project-root and termlink Python tests: 1038 passed, 3 skipped, **1 failed**.

Two problems that this change did not cause:

1. **The one failure:** `test_t5951_worker_identity_sidecar.py::test_resolver_dispatch_row_names_the_worker_key`
   fails when it runs after `test_termlink_worker.py` and passes alone. It fails the same way on the
   commit before this one.
2. **t4249 leaks a tmux server.** `t4249_termlink_restart_on_exit.bats` leaves one behind, which keeps the
   bats runner from exiting after its last test. I stopped the two from my runs; 18 older ones remain.

## Limits

- The tag is the session's own claim. Any process that can tag a session can write any `pid=`. Binding it to
  the caller's key is TermLink T-4097 (a).
- Other projects publish the tag once they upgrade to a release that has this change.
- `fw vendor self --check` still reports drift from another worker's uncommitted files. This task's files
  match their vendored copies.
