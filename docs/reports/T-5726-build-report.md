# T-5726 build report — screenshot format setting, helper, safe compact, quality check

Slice 3 of T-5723 (spec: docs/reports/T-5723-screenshot-storage.md).

## Settings

| Key | Default | Values |
|-----|---------|--------|
| `SCREENSHOT_FORMAT` | `webp-lossless` | `webp-lossless`, `webp`, `jpeg`, `png` |
| `SCREENSHOT_QUALITY` | `95` | 1-100; used only by `webp` and `jpeg` |

Both are in `lib/config.sh` FW_CONFIG_REGISTRY and `web/blueprints/config.py` SETTINGS
(parity lint 3/3 ok). Resolution: env `FW_*` > `.framework.yaml` > default.

## Library — `lib/screenshots.py`

- `save(image_or_png_bytes, dir, stem, purpose=None, *, fmt=None, quality=None)` → Path.
  Atomic write. A lossless output is decoded and compared pixel for pixel before it is kept.
  An image with a side above 16,383 px is saved as PNG with a warning and is never cut.
  `purpose` "pixel-diff" or "diff" picks PNG; `fmt=` overrides both. webp-lossless reuses
  `lib/evidence_store.encode` (lossless, exact, no metadata).
- `find(dir, stem)` → Path or None. Resolves .webp/.png/.jpg/.jpeg, with the configured
  extension first.
- Consumers: `sys.path.insert(0, ".agentic-framework/lib"); import screenshots`. Usage is in
  `bin/fw screenshots help`.

## Commands

- `fw screenshots compact <dir> [--apply] [--json] [-v]`. Dry-run by default.
  - Converts PNG to the configured format. Each output is verified: pixels equal for lossless,
    dimensions equal for lossy. On `--apply` it is verified again from disk before the
    original is unlinked.
  - Refuses a `<dir>` under `.context/reviews/` (exit 2) and every file under it.
  - Refuses every file a review ledger cites. The check uses `evidence_sweep.scan_refs`/`cited`
    plus a literal match of the path on every ledger line.
  - Leaves a file alone when its encoding is not smaller.
  - Prints counts and MB before/after/saved. Exit 1 if any file failed.
- `fw screenshots check-quality <dir> --format F [--quality N] [--sample K] [--json]`.
  - Runs tesseract on each sampled original and its re-encoded copy, and reports match or
    mismatch per file with a word diff.
  - Exit 0 all match, 1 mismatch, 3 `NOT CHECKED: …` when there is no OCR tool on PATH or
    OCR finds no text.

## Tests

`tests/unit/test_t5726_screenshots.py`: 25 passed. They cover:
- the setting, the env variable and the purpose override;
- invalid values;
- a save/find round trip for each of the 4 formats;
- the tall-image PNG fallback;
- compact: dry-run, apply, lossy, failed verification keeps the original, `.context/reviews/`
  refused, cited files refused (scoped and literal), CLI counts;
- NOT CHECKED and a real tesseract run.

`help-router-parity.bats` 2/2 ok. `bin/fw vendor self --check --task T-5726` is in sync.
All 8 Verification lines pass under `set -o pipefail`.

## Render

Watchtower restarted and `bin/fw watchtower current` passes. The `config` state was shot at
1024/1440/1920 with `.context/visual/T-5726/config.steps.yaml` (a crop to the two rows). A
`[REVIEW]` Human criterion is open.

Observation: the narrow raw-default column wraps `webp-lossless` mid-word. This is the
existing column style, not changed here.

## Open / notes

- No open questions. Decisions are recorded in the task: the citation test outside the sweep
  scopes, the per-purpose map, skipping when the encoding is not smaller.
- Commit c3c96f705 untracks two fabric cards of another task (`*mail_waiting.yaml`). They had
  been swept into a968b10f1 by a directory `git add`, and they stay on disk.
- The task file's Agent ticks and the Human-criterion text were first written through a Python
  heredoc, not the Edit tool. No Human box was ticked.
- compact was never run with `--apply` on real repo directories. Fixtures only.
