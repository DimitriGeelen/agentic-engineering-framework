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

## Outside consultation (2026-12-11)

Run with `fw review isolated-run` (seats outside the repo, tools off, this brief only), one seat at a
time: codex (OpenAI), opencode (Z.ai GLM), mistral-vibe (Mistral). opencode and mistral-vibe were
labelled independent; codex was labelled non-independent because it ran a command in its sandbox,
so its answer counts as consultation, not as an independent verdict. Raw answers kept outside git
(`.context/working/t5723-consult/`).

**Where all three agree**
- **Never re-encode a ledger-recorded file**, not even losslessly: it changes the hash. A new format
  applies at write time to new captures only; old and new formats coexist. The verifier should
  resolve evidence by hash (and the file's magic bytes), not by a hard-coded `.webp` name. New rows
  record source hash -> stored hash, encoder settings and crop/segment offsets.
- **UI screenshots: WebP lossless by default.** Drop "PNG for pixel-exact diffs": the requirement is
  *lossless*, which WebP lossless already meets. Keep PNG only as a compatibility fallback (and for
  images above WebP's 16383 px limit if not tiled).
- **AVIF and JPEG XL: not now.** Not listed as accepted inputs by the major vision-model APIs;
  benchmark later if at all.
- **Tall pages: segment at capture.** Store segments plus a manifest (offsets, total height), never the
  full-page file. A seat sees at most 20 images, so most of a 95 MP page is stored but never reviewed;
  cap height at what can be reviewed and say so, never truncate silently.
- **Lossy quality for photographic/game frames is set by a test, not assumed:** run the project's own
  OCR (and a vision-model read-back) on PNG vs encoded frames over a representative set and require
  zero regressions. Start at JPEG q97 (the only level 117's data proves); **correction (117, msg
  cad1823e, 2026-12-11): 117 actually runs JPEG q95 and reports q95 held on their game frames (q90 lost
  digits); they will confirm q95 with `fw screenshots check-quality` once adopted.** opencode suggests JPEG with
  4:4:4 chroma (no colour subsampling) at q90-92 may pass smaller on outlined coloured text (untested).

**Where they differ: which lever saves most**
- codex and opencode: **retention > crop > format** for this repo. Retention removes up to ~600 MB of
  the ~870 MB on disk with no ledger risk; format mostly shrinks bytes retention would delete anyway,
  since the evidence store is already WebP. Crop is the only lever that shrinks the permanent store.
- mistral-vibe: **crop > format > retention**.
- For the game project all agree format is the whole win (4.45 -> 1.32 GB measured).

**Retention must be reference-aware:** delete a raw capture or working copy only after tracing every
ledger row, task and active review that cites it and re-verifying the kept blobs; grace period and a
sweep log. opencode: unreviewed captures (beyond the 20-image cap) have no other copy.

**Risks the brief missed**
- Cropping can hide defects around the element: keep one full-page pass at one width (opencode,
  codex).
- Smaller files do not mean fewer vision tokens; vendor downscaling may hurt small text more than the
  codec (codex, opencode).
- Screenshots can contain secrets; redact before recording (codex).
- After retention the evidence store is the only copy: back it up and re-hash periodically (opencode).
- Samples are small (19 UI captures, 5 game frames).
- For long game sessions, **skipping unchanged frames** (duplicate suppression) may save more than any
  codec (opencode, codex).

**Synthesis for the decision (agent's reading, not decided):** adopt all three levers, with retention
first for AEF and format first for capture-heavy projects; WebP lossless for new UI evidence; lossy
profiles per project gated by an OCR test; segment tall pages at capture; and never touch recorded
evidence bytes.
