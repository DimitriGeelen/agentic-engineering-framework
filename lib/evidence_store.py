"""Review evidence store: one encoder, one content-addressed store (T-5661, T-5657 slice 1).

Every evidence image is stored once, as lossless WebP, at

    .context/reviews/evidence/blobs/<sha256>.webp

where <sha256> is the hash of the STORED bytes, so a verdict that records the hash names the
file, and storing the same pixels twice (from any PNG encoding, path or bytes) is one file.

    put(src, root=None)                 -> tuple[Blob, ...]   (Blob = (sha256, path))
    get_for_seat(sha, seat_kind, ...)   -> Path               the file to hand a seat
    encode(image)                       -> bytes              the one encoder

Rules the store keeps:
- Pixels are never changed: `put` decodes what it wrote and refuses (ValueError) unless the
  pixels equal the input's. Inputs it cannot hold losslessly (16-bit, float, CMYK, animation)
  are refused, never converted.
- WebP holds at most 16,383 px per side. A larger image is split into segments of at most
  MAX_SIDE x MAX_SIDE, stored separately and returned in row-major order (left to right, then
  top to bottom); nothing is cropped.
- Encoding is deterministic: same pixels -> same bytes, or dedupe would fail. No metadata
  (EXIF, ICC, XMP) is written. Bytes are stable for one libwebp version; a different libwebp
  may encode differently, which costs a duplicate, never a wrong pixel.

Seats: the T-5661 spike showed Claude Code (Read tool), codex (`codex exec -i`) and
antigravity (read_file) all read WebP. Any other seat kind gets a PNG made on the fly by
`get_for_seat`, outside the store, until a probe shows it reads WebP; the stored hash stays
the WebP's.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import tempfile
from pathlib import Path
from typing import NamedTuple, Union

from PIL import Image

STORE_REL = ".context/reviews/evidence/blobs"
#: WebP's per-side limit.
MAX_SIDE = 16383
#: Seat kinds shown (T-5661 spike, 2026-12-10) to read WebP. Others get a PNG export.
WEBP_SEATS = frozenset({"claude", "codex", "antigravity"})
#: Modes whose 8-bit values WebP (RGB/RGBA) holds exactly.
_LOSSLESS_MODES = frozenset({"1", "L", "LA", "P", "PA", "RGB", "RGBA"})
_SHA_RE = re.compile(r"[0-9a-f]{64}")


class Blob(NamedTuple):
    sha256: str
    path: Path


Source = Union[str, os.PathLike, bytes]


def _root(root) -> Path:
    if root is not None:
        return Path(root)
    return Path(os.environ.get("PROJECT_ROOT") or os.getcwd())


def _open(src: Source) -> Image.Image:
    im = Image.open(io.BytesIO(src)) if isinstance(src, (bytes, bytearray)) else Image.open(src)
    if getattr(im, "n_frames", 1) > 1:
        raise ValueError("evidence_store: animated images are not stored (only the first frame "
                         "would survive)")
    im.load()
    if im.mode not in _LOSSLESS_MODES:
        raise ValueError(f"evidence_store: mode {im.mode} cannot be stored losslessly as WebP")
    return im


def _canonical(im: Image.Image) -> Image.Image:
    """RGB or RGBA with the same pixel values; alpha kept only when the image has any."""
    rgba = im.convert("RGBA")
    if rgba.getchannel("A").getextrema() == (255, 255):
        return rgba.convert("RGB")
    return rgba


def _rgba(im: Image.Image) -> tuple:
    return im.size, im.convert("RGBA").tobytes()


def encode(im: Image.Image) -> bytes:
    """The one encoder: lossless WebP, no metadata, fixed effort; `exact` keeps the RGB under
    transparent pixels. Deterministic for a given libwebp."""
    if max(im.size) > MAX_SIDE:
        raise ValueError(f"evidence_store: {im.size} exceeds {MAX_SIDE} px; use put() to segment")
    buf = io.BytesIO()
    _canonical(im).save(buf, format="WEBP", lossless=True, quality=100, method=6, exact=True)
    return buf.getvalue()


def _segments(im: Image.Image) -> list[Image.Image]:
    w, h = im.size
    return [im.crop((x, y, min(x + MAX_SIDE, w), min(y + MAX_SIDE, h)))
            for y in range(0, h, MAX_SIDE) for x in range(0, w, MAX_SIDE)]


def _write_once(path: Path, data: bytes) -> None:
    if path.is_file() and path.stat().st_size == len(data):
        return                                  # same name = same sha256 = same bytes
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}-{os.urandom(4).hex()}")
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def put(src: Source, root=None) -> tuple[Blob, ...]:
    """Store `src` (a path or image bytes). Returns one Blob, or one per segment when a side
    exceeds MAX_SIDE. Idempotent."""
    im = _open(src)
    store = _root(root) / STORE_REL
    out = []
    for seg in _segments(im):
        data = encode(seg)
        back = Image.open(io.BytesIO(data))
        back.load()
        if _rgba(back) != _rgba(seg):
            raise ValueError("evidence_store: encoded pixels differ from the input; not stored")
        sha = hashlib.sha256(data).hexdigest()
        path = store / f"{sha}.webp"
        _write_once(path, data)
        out.append(Blob(sha, path))
    return tuple(out)


def blob_path(sha: str, root=None) -> Path:
    if not _SHA_RE.fullmatch(sha or ""):
        raise ValueError(f"evidence_store: not a sha256: {sha!r}")
    return _root(root) / STORE_REL / f"{sha}.webp"


def get_for_seat(sha: str, seat_kind: str, root=None, out_dir=None) -> Path:
    """The file to give a `seat_kind` reviewer for blob `sha`: the stored WebP for a seat that
    reads WebP, else a PNG with the same pixels written to `out_dir` (default: a folder under the
    system temp dir; never inside the store or `.context/reviews`). The blob's content is
    checked against its name first; a mismatch raises ValueError."""
    path = blob_path(sha, root)
    data = path.read_bytes()                    # FileNotFoundError when absent
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"evidence_store: {path} does not hash to its name")
    if seat_kind in WEBP_SEATS:
        return path
    target = Path(out_dir) if out_dir is not None else Path(tempfile.gettempdir()) / "fw-evidence-png"
    im = Image.open(io.BytesIO(data))
    im.load()
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=False, compress_level=9)
    png = target / f"{sha}.png"
    _write_once(png, buf.getvalue())
    return png
