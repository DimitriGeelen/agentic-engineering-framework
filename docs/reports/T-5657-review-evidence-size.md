# T-5657: Review evidence is 1.5 GB in the tree — store it small and keep it small

**Trigger:** operator, 2026-12-09: "1.5 gig way to much, really can we not optimize compression and make this
structural?" (after the T-5648 measurement: `.context/reviews` is 80 % of every checkout's bytes).

## IW-1: What it is made of, and what smarter storage saves

Measured on HEAD, 2026-12-09.

| Item | Value |
|---|---|
| `.context/reviews` in the tree | 1,528 MB, 3,989 files |
| PNG screenshots | 3,567 files, 1,519 MB (99.4 %) |
| Byte-identical duplicates (same blob under another name) | 1,282 copies; unique content ~985 MB |
| Growth (PNGs added) | last 7 days: 2,086 / 856 MB; last 30 days: 3,417 / 1,379 MB; first: 2026-10-01 |
| Median screenshot | 1280 × 1136 px; 22 % taller than 4,000 px; tallest seen 38,556 px |

Re-encoding, measured on a random sample of 60 unique PNGs (31.7 MB):

| Encoding | Size vs. today | Pixels |
|---|---|---|
| **WebP lossless** | **24 %** | identical |
| WebP quality 80 | 64 % | lossy (flat UI compresses worse lossy than lossless) |
| JPEG quality 80 | 107 % | lossy, larger than today |
| WebP q80, capped 1920 × 4000 | 26 % | lossy and cropped |

WebP has a 16,383 px limit per side: 1 of 60 sample shots was taller.

**Answer:** the waste has three sources, each fixable without losing anything a reviewer sees:
1. Encoding: the PNGs are written poorly compressed; WebP lossless is 4× smaller with the same pixels.
2. Copies: the same image is stored again per reviewer seat and per run (1,282 copies).
3. Unreadable full-page shots: very tall captures (e.g. T-5650's 13,683 px /config page) cost the most and are
   the least useful; reviewers read crops or viewport-sized segments.

Together, roughly 1.5 GB → about 0.25 GB for what is there today, and new evidence at about a quarter of today's rate
before dedupe.

## IW-2: Keeping it small by structure

- **Store once, by content (dedupe):** evidence files are written to a content-addressed store
  (`.context/reviews/evidence/blobs/<sha256>.webp`); per-seat and per-run records refer to the hash. The verdict
  ledger already records sha256 per evidence file, so provenance is the same hash; a copy per seat becomes a reference.
- **Encode at capture:** `fw ux shots`, the judge's captures and crops write WebP lossless. One place encodes
  (a small `lib/evidence_store.py`), so nothing else writes PNG into the store.
- **Segment tall pages at capture:** a page taller than a cap (e.g. 4,000 px) is stored as viewport-height segments
  plus a crop of the region a criterion names; never one 38,000 px image (which WebP cannot hold anyway).
- **A gate that keeps it so:** pre-commit / `fw audit` refuses a new file under `.context/reviews/` that is not in
  the store format, or larger than a per-file cap, and reports the evidence size per week (a WARN above a weekly budget).
- **Risk to check in the first build slice:** each reviewer seat must accept WebP (Claude Code's image reading,
  `codex exec -i`, the antigravity seat). If one does not, the store keeps WebP and the seat export converts to PNG on
  the fly; the stored hash stays the WebP's.

## IW-3: The 1.5 GB already there

The ledger binds each existing row to its file's sha256, so rewriting a file in place would make those rows refuse.
Options:
- **A. Leave it; fix going forward.** Simple, zero risk to existing verdicts; the tree stays ≥ 1.5 GB.
- **B. Migrate with a recorded mapping.** Re-encode and dedupe existing files into the store; an append-only mapping
  (old sha256 → new file, re-encode is lossless so the pixels are provably identical) that the verifier follows. The
  tree drops to about 0.25 GB; every row still verifies. History keeps the old blobs (rewriting history is Tier 0 and
  breaks bound revisions), but consumer clones since T-5655 no longer download them.
- **C. Move old evidence out of the repository** (an archive store with the same hashes). Smallest tree, but
  evidence leaves version control; a bigger change to the provenance model.

Recommended: **B**. It keeps every verdict verifiable and gives back most of the space.

## Dialogue Log

- 2026-12-09, operator (after T-5648 F5): "1.5 gig way to much, really can we not optimize compression and make
  this structural?" → this inception; measured before proposing.
