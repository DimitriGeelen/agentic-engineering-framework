# T-3773 build report: estate-scoped review backends (Option 1)

Operator ruling 2026-12-11: Option 1, a committed estate overlay that is not vendored.

## What moved where

| Backend | Before | After |
|---|---|---|
| claude-code, local-gpu, openrouter (pinned paid) | `policy/review-backends.yaml` | unchanged: shipped and vendored |
| codex, antigravity, opencode, mistral-vibe | `policy/review-backends.yaml` | `.context/estate/review-backends.yaml`, each with `estate: ring20` |

- Where the overlay lives: `.context/estate/`. `bin/fw vendor --print-includes --upgrade` lists every path vendor and upgrade copy. It covers all of `policy/` and only `.context/designer/projects` under `.context/`, so a `policy/estate/` path would still have shipped.
- mistral-vibe is the fourth subscription the task anticipated (T-5370). It moved with the other three.
- The entries moved verbatim. The only addition is the `estate:` line.
- Estate identity: one config key, `ESTATE`, in `lib/config.sh` FW_CONFIG_REGISTRY and `web/blueprints/config.py` SETTINGS. This repo sets it in `.framework.yaml` (`bin/fw config set ESTATE ring20`).

## Mechanism (files changed)

- `lib/review_cost.py`:
  - `load_registry(path, estate)` merges the shipped registry with the overlay.
  - The overlay is validated: it needs a top-level `estate:`, and every entry must carry the same value.
  - New helpers: `estate_id`, `estate_refusal` / `check_estate`, `backend_file`, `registry_files`, `estate_declaration`, `estate_status`.
  - `backend add --estate` creates or extends the overlay. An agent may add internal backends only.
  - `backend set` edits whichever file declares the backend.
  - New CLI verbs: `estate-status` and `estate-check --id|--kind`. The audit line is added to `audit_lines`.
- `lib/verdict_ledger.py`:
  - `_registry_blobs` / `_registry_blob` and `committed_registry_parse` read the shipped file and the overlay as committed at one revision.
  - The overlay is read only from the project's own commit. The framework-tree fallback that `_committed_blob` uses for the shipped file is never used for the overlay, because that would hand one estate's seats to another.
  - A revision with no overlay yields the shipped blob byte for byte, so pins recorded before the split keep their sha256.
- `lib/review_seat_health.py`: `committed_registry` reads through the same parser.
- Refusal at use:
  - `lib/review_credential.py` (`fw review credential`). It also takes the credential block from the file that declares the backend.
  - `lib/review_isolation.py` (`fw review isolated-run`).
  - `agents/termlink/termlink.sh` review dispatch, which runs `estate-check --kind` before pinning the model or binary.
  - `lib/reviewer/judge_cli.py` never plans a seat bound to another estate.
- `agents/context/check-project-boundary.sh`: the credential-file allowlist is now the union over both files.
- `bin/fw` doctor: one line from `estate-status`. It WARNs when ESTATE is set and the overlay is missing or empty, or when the overlay names a different estate.
- `policy/review-backends.yaml`: the header documents the estate scope.

## Tests

- New: `tests/unit/test_t3773_estate_backends.py` (13 passed) and `tests/unit/t3773_estate_vendor.bats` (4 ok, 0 skipped).
- Fixtures that treated the shipped file as the whole registry now read shipped plus overlay:
  - `tests/test_helper.bash` `seed_estate_registry`
  - `tests/unit/_review_runtime.py` `full_registry_doc` / `full_registry_text` / `seed_estate`
  - 16 test files adjusted.
- Every test file that greps for review-backends, review_cost, review_credential, verdict_ledger, review_policy, review_seat_health or review_isolation was run after the split:
  - 101 pytest files: 1849 passed, 0 failed, 0 skipped.
  - 16 bats files: 187 ok, 0 not ok, 0 skipped.
  - Before the fixture fixes, 4 bats files and 16 pytest files failed, all on fixtures that expected the estate backends in the shipped file. The 3 pytest files still failing after the first round passed unmodified on a HEAD clone, and pass now.
- `tests/lint/config-registry-parity.bats`: 3/3 ok.

## Invariants checked on this host

- `python3 lib/verdict_ledger.py audit` before and after: identical output (436 rows, 0 failures, 5 acknowledged, exit 3).
- `bin/fw reviewer judge T-1542 --dry-run --json` before and after: rung 5, seats claude-code, codex, antigravity.
- Pre-split commit 7652e37f1 compared with HEAD:
  - `kind_vendors` gives the same six kinds at both.
  - `registry_pin` at the pre-split commit equals the sha256 of the single file.
- `bin/fw vendor self --check --task T-3773`: clean.
- `bin/fw watchtower current`: 0 after a restart, because `web/` was touched.
- `bin/fw doctor`: exit 0, no FAIL line, and it prints the estate line.

## Commits

7652e37f1 (mechanism), 2092b7e3f (split + fixtures), e5190f9a1 (tests), a594f758f (vendor self).

## Left open

- Option 1's accepted cost: the moved antigravity entry and `docs/harnesses.md` still describe this estate's account details. They are committed, and so reach the public mirror at release. They were moved verbatim, not stripped.
- No decision question came up that the ruling did not cover.
