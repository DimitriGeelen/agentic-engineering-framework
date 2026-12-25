# T-5922 build report: one definition of a map's current version

## Root cause

`lib/designer_scope.py` `mark()` (T-5415). It wrote `v<N+1>.bpmn` and appended the entry to
`versions` in `meta.json`, but did not set `latest` or `updated` (the `meta.setdefault("versions", …)`
line, `lib/designer_scope.py:93` in that commit). Commit `5021abea3` (2026-11-27) used it on nine maps,
and it is the only commit that added the skipped version of any of them.

It was not held back on purpose. T-5415's criterion was a new current version for each map, its text
records no hold, and `designer_scope` itself read the highest `versions` entry, so it treated the new
version as current. T-5415 did require designer 0.52.0 or later before marking; 0.55.0 is served now.

**A second fault made it dangerous.** `POST /api/save` numbered a new version `latest + 1`. On these
nine maps the next designer save would have overwritten the newest `.bpmn` file and added a duplicate
entry. No map was saved in that window, so nothing was lost.

## What changed

`lib/designer_store.py` is the one definition. `latest` is the current version, and it is the newest
file on disk unless `meta.json` records why not (`latest_held: {newest, reason}`). A hold names one
version and does not excuse a later one.

| Writer or reader | Now |
|---|---|
| `designer_scope.py mark` | advances `latest` and `updated` |
| `POST /api/save` | numbers above `latest`, every `versions` entry and every file, so it cannot overwrite |
| `POST /api/delete` | keeps a hold unless the deleted version is one the hold concerns |
| `designer_scope.py scope`, `stay-home` | read `latest` (highest entry only when `latest` is absent) |
| `fw audit --section workflow-maps` | FAILs when `latest` is not the newest version and no reason is recorded (was WARN); a recorded hold is an info line with its reason |

By hand: `python3 lib/designer_store.py check|sync|hold .context/designer/projects …`.

## The nine maps

Corrected with `designer_store.py sync`. Only `latest` and `updated` changed (plus the end-of-file
newline); no BPMN file changed. Each new version differs from the one before by one line,
`scope="framework"`.

| Map | `latest` |
|---|---|
| aef-audit-cron | 1 → 2 |
| aef-dispatch-loop | 3 → 4 |
| aef-existing-project-onboarding | 1 → 2 |
| aef-greenfield-onboarding | 2 → 3 |
| aef-inception-flow | 1 → 2 |
| aef-inception-lifecycle | 1 → 2 |
| aef-session-lifecycle | 1 → 2 |
| aef-task-lifecycle | 4 → 5 |
| aef-tier0-escalation | 1 → 2 |

## Save path for the map slices (T-5915 to T-5919)

Save every new version through `POST /api/save` on the running Watchtower. It checks that the XML is
well formed, allocates the number, sets `latest`, updates the off-page link registry and renders the
thumbnail.

```
cd /opt/999-Agentic-Engineering-Framework && jq -n --arg id <map-id> --rawfile bpmn <edited.bpmn> --arg note "T-XXXX: <what changed>" '{id:$id,bpmn:$bpmn,note:$note}' | curl -sS --fail-with-body -H 'Content-Type: application/json' --data-binary @- "$(bin/fw watchtower url)/api/save"
```

- The Save button in the designer and `fw corpus generate <spec> --save --url <watchtower>` use the same endpoint.
- Do not write `vN.bpmn` or `meta.json` yourself. Edit a copy outside the store.
- Read the reply. `created_tasks` or `dangling_links` means an off-page link names a missing map, and
  the save may have created a task.
- Afterwards run `python3 lib/designer_store.py check .context/designer/projects`, then commit the new
  `vN.bpmn` with `meta.json`.
- `tests/unit/test_corpus_lint.py::test_live_corpus_all_versions_census` pins the number of stored
  versions (61). Each new version turns it red until the slice updates the pin.
- `fw corpus prove` deletes all versions of a map and recreates one. It is not a way to add a version.

The command was run against a scratch project whose `latest` lagged (latest 1, newest v2): it saved v3,
left v2 in place and set `latest` to 3.

## Commits

- `1c2f2b9d2` store module, both writers, audit check, tests, fabric card
- `fb57c8344` the nine `meta.json` corrections
- `cf74c7ed7` vendor sync
- this report and the task file: the commit that adds this file

## Checks

- 47 pytest files that name the changed code or the map store: 577 passed without `PROJECT_ROOT`, then
  577 passed with it. No failures.
- `fw test invariants` (36 files) and the 7 related unit bats files: 248 ok, none failed or skipped.
- `fw vendor self --check --task T-5922`: in sync. Watchtower restarted, `fw watchtower current` passes,
  and `/api/list` serves the nine new versions.
- `test_t5227_inception_lifecycle.py` had paired the live `meta.json` with a fixed `v1.bpmn`, so it
  only worked while `latest` was stale. It now copies the current version.
- **Not run: the live `fw audit --section workflow-maps`.** Another audit held the lock on every
  attempt. The section is tested on fixture projects (FAIL, hold, pass), and its checker
  `lib/workflow_map_check.py`, run directly on the live store, reports no stale map.

## Found, not fixed

Pytest processes that save a map often crash at exit (codes 134 and 139), after all their tests have
passed. The background thumbnail browser from T-4607 (`write_version_png_async`) is still running when
Python exits. This is older than T-5922: the code before it crashed in 7 of 10 runs with the designer
artifact present, and in 0 of 30 without it. It needs its own task, because a runner that reads the
exit code sees a failure.
