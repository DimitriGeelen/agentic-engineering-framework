# T-5728 build report: the judge's own page captures are bands

Slice 2b of T-5723 (operator GO 2026-12-11). Follows T-5725 (`fw ux shots` bands).

## What changed

- `lib/reviewer/judge_cli.py`
  - `_capture_playwright` no longer calls `page.screenshot(full_page=True)` (nor the T-5513 16,000 px
    viewport shot). Each page goes through `_shoot_page_bands`, which calls T-5725's
    `ux_shots.shoot_bands` (reused, not copied), puts every band in the evidence store, and writes only the
    first band to the existing working-copy name (`NN-<page>.png`).
  - Bound: `MAX_PAGE_BANDS = review_seat_evidence.MAX_ATTACHED` (20) bands of `ux_shots.VIEWPORT_HEIGHT`
    (1000 px). `MAX_FULL_PAGE_PX` is now derived (20,000; was 16,000). No new registry key.
  - Capture viewport 1280x900 -> 1280x1000 (`shoot_bands` clips bands out of the viewport).
  - The page's capture note carries `height`, `captured_px`, `cut_short`, `bands`, `segments`
    (and `overflow_x_px` when wider than the viewport). `_stored_capture(root, page, f, note)` cites the
    noted segments when every blob is present in the store, and adds `page_height`, `captured_px`,
    `cut_short` to the capture record (so the run record carries them). Otherwise it falls back to
    `put_page` of the working copy, as before, so fake capturers and other tools keep working.
  - Cut short is never silent: `cut_short_lines(ev)` is printed by the judge output
    (`CUT SHORT — <page>: captured the top N of H px (20 bands, ...)`), and the brief's note names
    the rows shown. `ev["notes"]` drops the segment lists (they live in the capture records).
- Tests: `tests/unit/test_t5728_judge_band_capture.py` (new, 3); updated
  `test_t5513_capture_plan.py` (fake page now checks bands, no full page, bound) and
  `t4960_judge_capture_notes_test.py` (real Chromium: first-band working copy, 20 bands, cut short).

## Tests

| Suite | Result |
|---|---|
| 123 Python files naming judge_cli / review_seat_evidence / verdict_ledger / evidence_store / ux_shots | 1858 passed, 0 failed, 0 skipped |
| 10 bats files naming them (t3445, t3579, t3695, t3959, t3962, t4381, t4469, t4623, t4916, t5117) | 100 ok, 0 not ok, 0 skip |
| `bin/fw reviewer judge T-1719 --dry-run` | rc 0, plans page /embeddings |
| `bin/fw vendor self --check --task T-5728` | in sync |

## Before / after bytes: live /approvals (62,990 px), one judge capture

Scratch script against the running Watchtower, each leg in its own isolated root.

| | Before (T-5513 path: 16,000 px PNG + put_page) | After (bands) |
|---|---|---|
| Working copy under judge-evidence | 2,187,443 B | 137,475 B (first band) + 5,130 B notes |
| Evidence store | 18 segments, 653,290 B | 20 segments, 844,042 B |
| Total | 2,840,733 B | 986,647 B (35% of before) |
| Page rows covered | 16,000 px (said as "clipped") | 20,000 px, `cut_short` recorded |
| Wall time | 39 s | 49 s |

## Open

- OPEN QUESTION (in the task's Decisions): pages under 4,000 px used to be one stored image; they are
  now 1000 px bands (a 2,500 px page = 3 images). `_seat_image_overflow` still refuses visibly before
  dispatch, but a task that fitted the 20-image seat cap before may now be refused. Option (b): shoot
  short pages as one band of their own height. Built as (a); the operator decides.
- The existing 303 MB under `.context/working/judge-evidence/` is not cleaned up by this slice.
