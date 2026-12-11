# T-5724 build report: reference-aware screenshot sweep (slice 1 of T-5723)

## Verb
`fw evidence sweep [--apply] [--task T-XXX] [--grace-days N] [--json]`. Dry-run is the default; files are deleted only with `--apply`.
Scope: `.context/visual/T-*/` and `.context/working/judge-evidence/T-*/`. It never writes under `.context/reviews/`.

A file is deleted only when all of these hold:
1. The task is in `.tasks/completed/` only, and its `date_finished` is older than `EVIDENCE_SWEEP_GRACE_DAYS` (default 14).
2. No line of `.context/reviews/**/*.jsonl` cites it. A citation is its path, a directory above it, a glob prefix, or its SHA-256. A bare scope root counts only as an exact JSON value, not inside prose.
3. No review for the task is in flight. That means no dispatch without a completion whose `complete_by` window is still open, and no run registered in the last 4500 s. If the ledgers can't be read, the task counts as in flight.
4. Every evidence-store blob the task's rows cite exists and re-hashes to its name. This covers blobs named directly and blobs reached through the T-5664 migration map. Any failure skips the whole task, and the task is reported.

Sweep log: `.context/visual/sweep-log.jsonl`, one row per deletion with path, size, sha256, task and ts. It sits in the directory that is already git-ignored, and the module only ever appends to it.

## Files changed
- `lib/evidence_sweep.py` (new) and its fabric card
- `bin/fw`: the `evidence sweep` route and its `fw help` line
- `lib/config.sh` and `web/blueprints/config.py`: the `EVIDENCE_SWEEP_GRACE_DAYS` key
- `tests/unit/test_t5724_evidence_sweep.py` (new)
- vendored copies under `.agentic-framework/`

## Tests
- `tests/unit/test_t5724_evidence_sweep.py`: 14 passed. The fixture-tree cases:
  - files cited by path, by SHA-256 or by directory are kept
  - prose naming only the scope root is not a citation
  - an uncited file of a closed task past grace is deleted and logged
  - an open task's files and an unknown task's files are kept
  - files within the grace period are kept
  - a tampered blob or a missing mapped blob skips that task, and other tasks are still swept
  - an in-flight dispatch and a recent run keep the task's files
  - dry-run changes nothing, and `.context/reviews` is untouched
  - the grace key is read from the environment
  - the CLI defaults to dry-run
- `tests/lint/config-registry-parity.bats`: 3/3 ok, no skips.
- `bin/fw vendor self --check --task T-5724`: in sync.

## Figures on this repo (2026-12-11)
- Dry-run: would delete 142 files (11.6 MB). It keeps 1712 files (614.1 MB):
  - 1061 cited by a review ledger
  - 479 belong to tasks closed less than 14 days ago
  - 172 belong to active tasks
- Real sweep: deleted the same 142 files (11.6 MB) across 51 tasks and wrote 142 log rows. Before deleting, I copied the files to `/tmp/t5724-backup/files.tar` (on this host only, not durable).
- `python3 lib/verdict_ledger.py audit` gave identical output before and after (`diff` empty): "424 row(s), 0 failure(s), … exit 3: warnings only".

## Open
**OPEN QUESTION (also in the task's Decisions):** the "cited by SHA-256" rule keeps most of the space. Almost every capture's hash appears in some ledger:
- review-runs `visual.shots[].sha256` and `captures[].sha256`
- the migration map's `old_sha256`, whose bytes the store already holds
- verdict `evidence_sha256` for the copy under `.context/reviews/evidence/`

As a result 1061 files stay. Narrowing the rule is a policy call. It also needs proof that the audit never re-reads those raw files.

No cron entry was added; scheduling is the operator's call.

## T-5727: keep rule narrowed to path citations (2026-12-11)

### Readers of evidence files (checked before any code change)
I grepped `lib/`, `bin/` and `agents/` for every reader of evidence files. None of them re-opens a raw capture that it knows only by its hash. The full table, with file:line for each reader, is in the T-5727 task file under "Evidence readers". In summary:
- `verdict_ledger._evidence_fault` and `_evidence_hash` (the latter through `evidence_migration.hash_path`) read only the paths in a row's `evidence` list.
- `_visual_fault` compares sets of hashes and opens no file.
- `_seat_named_screenshots` opens run `captures[].path` and `shots[].path`, and only at record time, while the review is in flight.
- `evidence_migration.read_bytes` reads git blobs or the store.
- `vote_checker`, `review_seat_evidence` and `restatement_cli` read by path.
- `judge_cli` and `visual_checklist` read `.context/visual/<task>/<state>@<width>.png` by naming convention, at judge or commit time.

### Rule change
In `lib/evidence_sweep.py`, `cited()` now keeps a file only for one of three reasons: its path is cited, a directory above it is cited, or a glob prefix covers it. A SHA-256 that appears in a ledger is no longer a reason to keep the file, and `Refs.shas` and `_SHA_RE` are removed. The grace check, the in-flight check and the blob re-verify are unchanged.

### Tests
16 passed:
- 14 are the T-5724 tests. One of them asserted the old rule, so I inverted and renamed it (`test_cited_by_sha_and_by_directory_kept` → `test_cited_by_directory_kept_cited_by_sha_only_deleted`).
- 2 are new, in `tests/unit/test_t5727_evidence_sweep_sha_only.py`. The fixture is a git repo with committed ledgers. After the sweep deletes the files cited only by SHA-256, the `verdict_ledger.audit` output is identical. The direct evidence probes (`_evidence_fault`, `_evidence_hash`, `_visual_fault`) are also identical. The path-cited file is kept, and a control test shows the probe does detect a path-cited file that has been deleted.
- The fixture rows have no signed dispatch, so the audit itself stops at the schema check. That is why the direct probes are needed.

### Figures on this repo
- Dry-run: would delete 15 files (0.4 MB): 3 walk PNGs and 12 `*.steps.yaml`. It keeps 1704 files (616.1 MB):
  - 1046 cited by path or directory (292.7 MB)
  - 486 belong to tasks closed less than 14 days ago
  - 172 belong to active tasks
- Real sweep: before deleting, I saved the 15 files to `/tmp/t5727-backup/swept-files.tgz` (on this host only). The sweep deleted those 15 files (0.4 MB), and the log paths match the backup list. `python3 lib/verdict_ledger.py audit` before and after: `diff` empty (431 rows, 0 failures, exit 3).

### Finding: the premise was wrong
The open question assumed that the SHA rule was holding about 600 MB. It was holding 15 files. The space that is kept splits two ways:
- **Path-cited files.** Review-runs `captures[].path` and `visual.shots[].path` cite 761 files (290 MB). Verdict `evidence` paths cite 609 files (152 MB). The two sets overlap, so these add up to the 292.7 MB above, not to their sum.
- **The rest.** Files of tasks still inside the 14-day grace period or still active.

Run-row paths are re-opened only while their review is in flight (`_seat_named_screenshots`). After that, the audit uses only their hashes. So a further narrowing that stops counting run-row `path` fields as citations is possible, but it is a separate policy call. Verdict `evidence` paths must stay, because `_evidence_hash` re-reads them.
