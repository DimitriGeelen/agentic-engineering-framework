# T-3541 build report — project id in slot 3 of the five-part address

Worker t3541-slot3, 2026-12-11, branch `bleeding-edge`, main checkout.
Rulings implemented (operator, 2026-12-11, verbatim "B for T-3541 migration, and yes to D2"):
migration option **B** (dual-read window, then refuse) and **D2 amended** (a session is bound
to a project id, resolved to a local root on each host).

## What changed

| File | Change |
|---|---|
| `lib/aef_address.py` | Slot 3 carries the project id (`pid-<16 hex>`). New: `is_project_id`, `project_id_address`, `check_project_slot`, `path_form_window_end`, `path_form_summary`. `parse()`, `serialize()` take an optional `now=` and gate path-form slot 3 through the window. CLI: `python3 lib/aef_address.py path-form-summary`. |
| `lib/aef_project_root.py` (new) | The one id → local root resolver (below). CLI: `register ROOT`, `resolve PID`, `index-path`. |
| `lib/aef_resolve.py` | Provision presence check, the D7 write-claim anchor and the `termlink_probe` project rung all resolve slot 3 through `project_root()` / `project_present()`. D2 error text updated. |
| `lib/aef_circuit.py` | D4-C reconnect loads the fabric at the resolved root; an id with no root here is `ReactivationUnavailable` (state unchanged). `default_fabric_loader` also reports `project_id`. |
| `bin/fw` | `fw whoami --register` also puts this checkout in the host index (idempotent). |
| `lib/config.sh`, `web/blueprints/config.py` | New key `AEF_PATH_FORM_UNTIL`, default `2027-02-09` (build date + 60 days). Parity lint green. |
| `agents/audit/audit.sh` | Enforcement section: WARN with count, distinct count and one example when path-form reads were logged; PASS otherwise. |
| `docs/reports/T-3287-identity-taxonomy-circuit-model.md` | D2 amended: old text quoted, new text stated, ruling cited. |
| `tests/unit/test_aef_project_root.py` (new), `tests/unit/conftest.py` | 21 tests; conftest isolates the WARN log and host index from real state and pins the window open for the older `test_aef_*` suites only. |
| `.gitignore` | `.context/working/aef-path-form-reads.jsonl` (host-local, holds paths). |

## Resolver design

A **per-host index**: `$XDG_STATE_HOME/agentic-framework/project-roots.json` (default
`~/.local/state/…`; `FW_PROJECT_INDEX` overrides), written by `fw whoami --register`, read only
through `aef_project_root.project_root()`.

- Per host, because "where does project X live here?" cannot be answered from inside any one
  project. The id is committed and shared by every clone; the root is per-host instance data.
- One id may list several roots (two checkouts of one project share the id). Only roots whose
  `.framework.yaml` still carries the id count, so a moved or deleted checkout drops out by
  itself. `$PROJECT_ROOT` wins a tie; otherwise the result is `AmbiguousProjectId`, never a guess.
- No root gives `UnknownProjectId`. The ladder treats it as an absence (HALTED, S6 handoff),
  and reconnect treats it as unavailability.
- The current project always resolves its own id, even when it is not in the index.
- Rejected: a per-project file (cannot find other projects); scanning the disk (unbounded, and
  silently picks a checkout); shelling out to `fw` (the consumers stay stdlib-only).

## Migration window (option B)

`check_project_slot()` runs in `parse()`, `serialize()` and `project_root()`.
- An id passes silently.
- Path-form inside the window passes and writes one WARN row per distinct value per process to
  `.context/working/aef-path-form-reads.jsonl`. `fw audit` reports these.
- Path-form after the window raises `AddressError` naming `AEF_PATH_FORM_UNTIL=<date>`.
- Window end resolves in this order: env `FW_AEF_PATH_FORM_UNTIL`, then `.framework.yaml`, then
  the registry default. An unparseable value is an error rather than a silent default.

## Consumers (every slot-3 dereference)

1. `aef_resolve.provision`: presence check before the project rung (`project_present`).
2. `aef_resolve.provision`: D7 `WriteClaim` anchored at `project_root(intended.project)`.
3. `aef_resolve.termlink_probe`: project rung (`project_present`).
4. `aef_circuit.CircuitRegistry.reactivate`: D4-C fabric loader called with the resolved root.

A static guard test checks that none of the old direct dereferences remain.

Not a dereference, but affected: `aef_repo_source.source_repo` passes slot 3 to
`materialize(project, artifact)`. With an id, a future materializer must pick a root and register
it. This is recorded as an OPEN QUESTION in the task; no caller exists yet.

## Elision machinery

Kept, with the reason recorded in the task. Under option B a path-form slot 3 stays legal
until the window closes, and those legacy values still need the display-only elision and the
wire refusal of `…`. For an id, display and wire are the same string (tested). The path-form
branch, `elide_path()` and the conftest pin should be deleted together as the window-end
follow-up.

## Tests and counts

- `tests/unit/test_aef_project_root.py`: 21 passed. Covers the id round trip, WARN inside the
  window, refusal after it (with an injected clock), the window end from env and from
  `.framework.yaml`, a legacy registry line read during the window and refused after it, the
  resolver (register/resolve, unknown, self, stale, ambiguous), and each consumer.
- All `tests/unit/test_aef_*.py`: 209 passed.
- `tests/lint/config-registry-parity.bats`: 3/3 ok.
- `bin/fw test invariants`: 175/175 ok, exit 0.
- `bin/fw vendor self --check --task T-3541`: in sync.
- Render: Watchtower restarted, `bin/fw watchtower current` passes, and the `config` row was shot
  at 1024/1440/1920 (`.context/visual/T-3541/`). A `[REVIEW]` Human criterion was added.

## What is open

- **Criterion 3 stays unticked on purpose.** The test should run over "a real pre-migration
  entry", but `.context/circuits/` on this host is empty, so no such entry exists. The tests use
  a labelled fixture copied from the committed T-3287 example. The operator may restate the
  criterion.
- **Follow-up before 2027-02-09:** convert the older `test_aef_*` fixtures to id-form, then
  remove path-form support, elision and the conftest pin.
- **OPEN QUESTION:** the S6 materializer contract when slot 3 is an id (see Consumers).
- The two `.fabric/components/*mail_waiting.yaml` cards from another session were swept into
  commit `8e31e03f0` by mistake. `cbd6993c9` untracked them again; the files themselves were
  not touched.
