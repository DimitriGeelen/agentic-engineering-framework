# T-5788 build report: framework-repo-only audit checks are INFO in a consumer

## What changed

- `agents/audit/audit.sh:1171`: new helper `_audit_framework_source_only "<check name>"`. It returns 0 in the framework repo; elsewhere it prints one INFO line and returns 1.
- `agents/audit/audit.sh:1793`, `:2588`, `:2640`: the onboarding-seed corpus, framework-owned assets and stale-slice checks each run inside that helper. Their bodies are unchanged and deliberately not re-indented, to keep the diff small. `pass_over` is unchanged.
- `.agentic-framework/agents/audit/audit.sh`: vendored copy, synced.

A consumer now sees, for each check:

    [INFO] <check name>: framework-repo only — the source it scans lives in .agentic-framework/ here (T-5788)

A consumer's own `lib/` and `web/` are no longer scanned by these three checks. Before, a consumer that had those directories was graded on them.

## Predicate reused

`_fw_cmd` in `lib/fw-command.sh`: `FRAMEWORK.md` and `bin/fw` at the project root. `audit.sh` already loads it through `lib/paths.sh`.

The audit's other test, `_t3443_project_is_framework_root`, compares PROJECT_ROOT with FRAMEWORK_ROOT. It was not used because the framework repo audited through its own vendored copy would read as a consumer and lose these guards (the T-5434 case). No new definition was added.

## Tests

| Run | Result |
|---|---|
| New `tests/unit/t5788_framework_repo_only_checks.bats` (7) with the three checks' existing files (32) | 39 ok, 0 not ok, 0 skipped |
| First batch of other audit files (11) | 107 ok, 3 not ok (all in `audit_corpus_lint_findings.bats`, already red at HEAD, fixed below), 1 skipped |
| Second batch (7), including the fixed `audit_corpus_lint_findings.bats` | 39 ok, 0 not ok, 1 skipped |
| `bin/fw test invariants` | 175 ok, 0 not ok, 0 skipped |

The skip, the same one in both batches, was the "REAL store" test in `audit_corpus_lint_findings.bats`: another audit held the repo's lock. Re-run alone afterwards, it passed.

The new file covers: a consumer; a consumer with its own `lib/` and `web/`; the framework repo clean, with violations, and with empty sets (three WARNs remain); the framework repo with a vendored self-copy; and the real `--section structure` run on a consumer fixture.

### Existing test files edited

- `audit_split_root_asset_lint.bats`, `audit_stale_slice_reference.bats`: they run an extracted block, so they now define the helper.
- `audit_seed_corpus_refs.bats`: the fixture gets the framework markers.
- `audit_seed_corpus_refs.bats`, `audit_corpus_lint_findings.bats`: the fixture is now a committed git repo. **Four tests in these files were already red at HEAD before this task** (one and three), confirmed on an export of HEAD. The T-5663 "Review evidence" check FAILs when the project is not a git repo, so the audit exited 2. That also let the "a dangling reference exits 2" test pass whatever the seed check did.

## Not done

- Not every audit test file was run: 21 files were, chosen as the ones that extract from or run the structure section near this change.
- The "Review evidence" check still FAILs in a project that is not a git repo. That is outside this task and may deserve its own.
- Not pushed, not closed.
