# T-5732 build report: risk keywords inside document paths

## What changed

- `lib/delegation.py:659` `MENTION_PATH_EXTENSIONS`: .bpmn .md .yaml .yml .json .jsonl .csv .xlsx .png .svg .pdf .txt .html .xml.
- `lib/delegation.py:669` `mention_path_spans` finds document/data path tokens; `mask_mention_paths` replaces their letters and digits with `x`, keeping the length.
- `lib/delegation.py:689` `risk_hit` matches on the masked text and returns the hit from the original text. `classify` already takes its risk answer from `risk_hit`; its other use of the text (the go/no-go wording) is not a risk class and is unchanged.
- `lib/mention_mark.py:153` `_neutralise`: applying a mark no longer cuts a cited path open, which would have exposed the path's other words as new hits. `_context` shows the occurrence that fired, not one inside a path.

Tokens also end at `, ; : = ( ) [ ] { } | & < > * $` and quotes, not only at whitespace and backticks. This is stricter than the brief: `--skip-rca=docs/a.md` and `FW_ALLOW_X=docs/a.md` still fire. It also covers Markdown links, `file.bpmn:12` and Watchtower URLs that end in a document name.

## Tests

| Check | Result |
|---|---|
| `tests/unit/test_t5732_risk_keyword_in_document_path.py` (new) | 48 passed, with and without `PROJECT_ROOT` |
| 35 related test files, each with and without `PROJECT_ROOT` (70 runs) | 68 passed first time; the other two are explained below |
| Real criteria in `.tasks/`: risk hit before and after | 1390 compared, 0 changed |
| `bin/fw test invariants` | 174 ok, 1 not ok (see below) |

- `t4490_green_degraded_test.py` without `PROJECT_ROOT`: 16 failed in the first run, 24 passed when re-run. `lib/verdict_ledger.py` was edited by another worker during the first run, which is the likely cause.
- `test_t3579_verdict_ledger.py::test_record_before_any_commit_is_refused` failed in the re-run too, with `PROJECT_ROOT` set. The new message it trips on is in that worker's uncommitted `lib/verdict_ledger.py`. On an export of HEAD plus only this task's files the whole file passes (77).
- The invariant failure is "every collectable test file is tracked by git", naming only `tests/unit/t5856_pinned_designer_reused_sparse_clone.bats`, another worker's uncommitted file.

## Limits

- A space ends a token, so `maps/Tier-0 escalation.xlsx` still fires (pinned by a test).
- A path followed by `#anchor` or `?query` is not masked.
- A command that acts on a data file (`apply -f production.yaml`) no longer fires on the file name alone; the words around it still do.

## Not done

- The third Agent criterion stays unticked until `bin/fw test invariants` passes, which needs the T-5856 test file to be committed.
- Task not closed, nothing pushed, no Human criteria ticked.
