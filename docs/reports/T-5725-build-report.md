# T-5725 build report: `fw ux shots` captures bands, never a full-page image

Slice 2 of T-5723 (operator GO 2026-12-11). Spec: `docs/reports/T-5723-screenshot-storage.md`.

## What changed

- `agents/ux-review/ux_shots.py`
  - `capture()` shoots every width as 1000 px bands (`shoot_bands`) and puts each band straight
    into the evidence store (`lib/evidence_store.put`). No full-page image is written anywhere.
    The convention path `.context/visual/<task>/<state>@<width>.png` holds the first band only.
  - Full page height at one width only: `UX_SHOT_FULL_WIDTH` (default 1440; if that width is not
    configured, the nearest configured one). Other widths: the top `UX_SHOT_BAND_SEGMENTS` bands
    (default 2). A steps file ending in a crop step captures its whole band at every width, as before.
  - Bands are shot by scrolling to each band and clipping it out of the viewport. `full_page=True`
    clips were tried first and time out on the live 63,000 px /approvals (see below).
  - Never silent:
    - `CUT SHORT` lines name state, width, and captured vs total px; the manifest has `cut_short`.
    - `OVERFLOW` lines report a page wider than the viewport; the manifest has `overflow_x_px`.
    - The existing `segment_report` 20-image seat warning, with its crop-step hint, is unchanged.
  - The manifest's `store` entry also carries `mode` (full/top/crop), `page_height`, `captured`,
    and `full_height_width`.
  - A browser error while shooting a band is NOT CHECKED (exit 3), and no file is left behind.
  - `store_shots()` takes the captured bands as they are. A PNG made by another tool still goes
    through `put_page`.
- `lib/config.sh`, `web/blueprints/config.py`: two registry keys, `UX_SHOT_FULL_WIDTH` (1440)
  and `UX_SHOT_BAND_SEGMENTS` (2). `bin/fw ux shots` passes them as env, as it does for the widths.
  There are also CLI overrides, `--full-width` and `--band-segments`.
- Consumers: no code change was needed.
  - `visual_checklist` only checks that the convention file exists, and it does.
  - `judge_cli._gather_visual` cites the store blobs named in the manifest.
  - `verdict_ledger._seat_named_screenshots` reads segment paths, as it already did.
- Test fakes in three suites now accept the new `capture`/`store_shots` arguments.

## Tests

| Suite | Result |
|---|---|
| `tests/unit/test_t5725_capture_bands.py` (new, real Chromium) | 13 passed, 0 skipped |
| ux_shots suites: test_ux_shots, test_t4391_ux_steps, test_t5662_store_captures, test_t5686_seat_attach_cap, test_t5173_oversized_evidence (+ new) | 117 passed |
| All 93 Python files naming ux_shots / visual_checklist / judge_cli / review_seat_evidence / evidence_store (first build) | 1470 passed, 0 failed, 0 skipped |
| bats: t4212_ux_shots (5), t4213_visual_checklist (10), t5632_visual_gate_scoped_focus (7) | 22 ok, 0 not ok, 0 skip |
| bats: t4381_unit_suite_accounting (9), t4916_delegate_reroute (8) | 17 ok |
| tests/lint/config-registry-parity.bats | 3 ok |
| `bin/fw reviewer judge T-5725 --dry-run` (Visual Verification table, new captures) | rc 0; plans the run, cites the three store blobs |

The 1470-test sweep ran before the scroll-band fix. After the fix, the ux_shots, new and bats
suites were re-run (rows above).

## Before / after bytes: live /approvals (one tall page, three widths)

Measured 2026-12-11 on the running Watchtower: /approvals is 68,071 / 62,990 / 60,386 px tall at
1024 / 1440 / 1920.

| | Before (full-page PNG per width) | After (this slice) |
|---|---|---|
| Written PNG files | 3 files, 25,269,427 B (8.1 to 8.6 MB each, 60 to 116 megapixels) | 3 first-band working copies, 404,553 B |
| Evidence-store WebP | 193 segments, 5,875,762 B (put_page of the full PNGs) | 67 segments, 2,519,398 B (63 at 1440 + 2 + 2) |
| Total on disk | 31,145,189 B | 2,923,951 B (about 9.4% of before) |
| Wall time | not timed separately (3 full-page shots needed a 120 s screenshot timeout) | 179 s, mostly page load |

Output of the run, abridged:
- `CUT SHORT — approvals@1024: captured the top 2,000 of 68,071 px` (and the same at 1920, 60,386 px)
- `WARNING — approvals@1440 is stored as 63 segments, more than the 20 images a review seat is given`, with the crop-step hint

The first version, which used `full_page=True` clips, failed this same run at the first 1440 band:
`Page.screenshot: Timeout 30000ms exceeded`. That failure is why bands are now scroll-and-clip.

## Open

- Fixed and sticky elements now appear in every band they cover. This is the price of not
  re-laying out a 60,000 px document per band. A reviewer sees what a scrolling reader sees.
- Horizontal overflow beyond the viewport is reported and recorded, not captured.
- The judge's own page captures (`judge_cli._stored_capture`) are outside this slice and unchanged.
