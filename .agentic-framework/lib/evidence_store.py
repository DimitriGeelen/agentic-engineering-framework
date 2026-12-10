"""Review evidence store: one encoder, one content-addressed store (T-5661, T-5657 slice 1).

Every evidence image is stored once, as lossless WebP, at

    .context/reviews/evidence/blobs/<sha256>.webp

where <sha256> is the hash of the STORED bytes, so a verdict that records the hash names the
file, and storing the same pixels twice (from any PNG encoding, path or bytes) is one file.

    put(src, root=None)                 -> tuple[Blob, ...]   (Blob = (sha256, path))
    put_page(src, root=None, ...)       -> tuple[Segment, ...] a page shot, segmented when tall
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

Pages (T-5662): `put_page` stores a page screenshot. A page taller than the segment cap
(config EVIDENCE_SEGMENT_CAP_PX, default 4000 px) is stored as viewport-height segments, top to
bottom, each with the page rows it covers (`top` inclusive, `bottom` exclusive); a shorter page is
one blob. Records name segments by store hash and path; nobody keeps a private copy.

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


class Segment(NamedTuple):
    """One stored piece of a page shot: rows top..bottom (bottom exclusive) of the page."""
    sha256: str
    path: Path
    top: int
    bottom: int


#: T-5662: a page taller than this is stored as viewport-height segments.
SEGMENT_CAP_KEY = "EVIDENCE_SEGMENT_CAP_PX"
SEGMENT_CAP_DEFAULT = 4000
#: The viewport height the judge and `fw ux shots` capture at; the default segment height.
VIEWPORT_PX = 900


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


def segment_cap(root=None) -> int:
    """EVIDENCE_SEGMENT_CAP_PX: env FW_EVIDENCE_SEGMENT_CAP_PX > .framework.yaml > 4000.
    500..MAX_SIDE; anything else means the default. Not yet in the FW_CONFIG_REGISTRY
    (lib/config.sh): registering it needs its web/blueprints/config.py twin (parity lint)."""
    raw = os.environ.get(f"FW_{SEGMENT_CAP_KEY}") or ""
    if not raw:
        try:
            import yaml
            data = yaml.safe_load((_root(root) / ".framework.yaml").read_text()) or {}
            for scope in (data, data.get("config") or {}):
                if isinstance(scope, dict) and scope.get(SEGMENT_CAP_KEY) not in (None, ""):
                    raw = str(scope[SEGMENT_CAP_KEY])
                    break
        except Exception:  # noqa: BLE001 - no or unreadable config: the default
            raw = ""
    try:
        n = int(str(raw).strip())
    except ValueError:
        return SEGMENT_CAP_DEFAULT
    return n if 500 <= n <= MAX_SIDE else SEGMENT_CAP_DEFAULT


def put_page(src: Source, root=None, *, cap_px: int | None = None,
             segment_px: int = VIEWPORT_PX) -> tuple[Segment, ...]:
    """Store a page screenshot. Height <= cap: one Segment covering the whole page. Taller: one
    Segment per `segment_px` rows, top to bottom (the last may be shorter). Pixels are never
    changed; idempotent like `put`."""
    im = _open(src)
    cap = segment_cap(root) if cap_px is None else int(cap_px)
    w, h = im.size
    if segment_px < 1:
        raise ValueError("evidence_store: segment height must be positive")
    bands = [(0, h)] if h <= cap else [(y, min(y + segment_px, h)) for y in range(0, h, segment_px)]
    out = []
    for top, bottom in bands:
        piece = im if (top, bottom) == (0, h) else im.crop((0, top, w, bottom))
        buf = io.BytesIO()
        piece.save(buf, format="PNG")            # lossless hand-over to put(); put checks pixels
        blobs = put(buf.getvalue(), root)
        if len(blobs) != 1:                      # wider than MAX_SIDE: not a page shot
            raise ValueError(f"evidence_store: a page {w} px wide cannot be stored as one segment")
        out.append(Segment(blobs[0].sha256, blobs[0].path, top, bottom))
    return tuple(out)


def rel(path, root=None) -> str:
    """`path` relative to the project root, as records name it."""
    return str(Path(path).resolve().relative_to(_root(root).resolve()))


def is_store_path(p) -> bool:
    """True for a path (relative or absolute) naming a blob in the store: `.../<STORE_REL>/<sha>.webp`."""
    s = str(p).replace("\\", "/")
    name = s.rsplit("/", 1)[-1]
    return (("/" + STORE_REL + "/") in ("/" + s)) and name.endswith(".webp") \
        and bool(_SHA_RE.fullmatch(name[:-5]))


def sha_of(p) -> str:
    """The sha256 a store path names ('' for anything else)."""
    return str(p).replace("\\", "/").rsplit("/", 1)[-1][:-5] if is_store_path(p) else ""


def segment_records(segs, root=None) -> list[dict]:
    """[{sha256, path (root-relative), top, bottom}] for records."""
    return [{"sha256": s.sha256, "path": rel(s.path, root), "top": s.top, "bottom": s.bottom}
            for s in segs]
