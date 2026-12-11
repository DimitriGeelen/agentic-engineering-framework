# T-5723: storing screenshots efficiently — brief for outside consultation

Inception T-5723. Origin: the operator, 2026-12-11 ("it doesn't have to be JPEG, it can be in any other
format, but 4 gigs for this session is a lot ... if there's a way to make it more efficient"). The goal is
efficiency; no format is decided.

## The system (as much as a reviewer needs)

An agent-governance framework (AEF) used by several projects. Screenshots are taken for three purposes:

1. **Review evidence.** A command (`fw ux shots`) drives a headless browser (Playwright) over a web
   dashboard at three widths (1024, 1440, 1920 px) and saves PNGs under `.context/visual/<task>/`.
   Independent AI review seats (different model vendors) then look at these images and vote whether a
   page renders correctly; they read text in them. Tall pages are split into 1000 px segments when they
   are sent to a seat. A seat may receive at most 20 images.
2. **The evidence ledger.** Images a seat saw are stored once in a content-addressed store
   (`.context/reviews/evidence/blobs/<sha256>.webp`, already WebP), and every verdict row in an
   append-only ledger records the SHA-256 of each evidence file it relied on. A changed or missing file
   makes that row fail verification. Rows are never edited.
3. **Project captures.** Consumer projects take their own screenshots (e.g. an Android game player
   saving emulator frames via `adb screencap`; web projects via Playwright).

## Measurements

**Our dashboard screenshots** (19 random captures, encoded in memory, 2026-12-11):

| Format | Total | vs PNG as stored |
|---|---|---|
| PNG (as stored) | 1.8 MB | 1.0x |
| WebP lossless | 0.6 MB | 2.9x smaller, pixel-identical |
| WebP quality 90 | 1.2 MB | 1.5x smaller |
| JPEG quality 95 | 3.0 MB | larger than PNG |
| JPEG quality 90 | 2.3 MB | larger than PNG |

Content is UI: text, flat colours, thin lines.

**Store census:** 848 PNG captures, 297 MB. 112 of them are taller than 4000 px (full-page captures)
and hold 224 MB, about 75%. One was 95 megapixels, above WebP's 16383 px dimension limit. On disk:
raw captures 303 MB (PNG), review working copies 298 MB (PNG), evidence store 271 MB (WebP). Raw
captures and working copies are not in git and are never cleaned up.

**A consumer project (Android game frames, 2400x1080, small outlined game font), their figures:**
PNG about 1.4 MB per frame; 4.2 GB for one session. JPEG q95 3.5x smaller than PNG; q90 4.8x but OCR
(tesseract) lost header digits on 4 of 5 frames; q97 matched PNG on all 5; label words identical at all
qualities; a vision-model reader was unaffected even at JPEG q85. Converting an archive of 3346 files
took it from 4.45 GB to 1.32 GB with zero decode-verification failures. They locate files by stem
(trying .jpg/.jpeg/.png/.webp) so old and new names both resolve.

## Draft direction (not decided)

1. **Format per content kind**, one framework setting with per-purpose override: UI screenshots ->
   WebP lossless; photographic/game frames -> lossy (JPEG or WebP) at a quality that keeps text
   readable; PNG only where pixel-exact diffs are needed.
2. **Capture shape:** crop to the element under review by default; full-page only on request (a crop
   step already exists).
3. **Retention:** once a task closes, keep only the evidence-store copy; delete raw captures and working
   copies.

## Constraints

- Existing ledger rows reference evidence by path and SHA-256; they must keep verifying. Converting an
  already-recorded file changes its hash.
- Review seats must read small UI text reliably; a verdict taken on a degraded image is worse than none.
- WebP: 16383 px maximum dimension. Not every downstream tool or model API accepts WebP.
- Several projects, several hosts; the setting must work for a project that never runs the review
  machinery.
