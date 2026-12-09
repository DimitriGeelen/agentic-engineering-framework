"""T-5661: lib/evidence_store.py — one encoder (WebP lossless), one content-addressed store."""

from __future__ import annotations

import hashlib
import io
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import evidence_store as es  # noqa: E402


def _img(w: int, h: int, mode: str = "RGB") -> Image.Image:
    """A non-flat test image: every pixel depends on its position, so a crop, shift or
    re-ordered segment changes the pixels."""
    im = Image.new("RGBA", (w, h))
    im.putdata([((x * 7 + y) % 256, (y * 3) % 256, (x + 2 * y) % 256, 255 if (x + y) % 5 else 128)
                for y in range(h) for x in range(w)])
    return im.convert(mode)


def _png_bytes(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _pixels(path_or_img) -> tuple:
    im = path_or_img if isinstance(path_or_img, Image.Image) else Image.open(path_or_img)
    im.load()
    return (im.size, im.convert("RGBA").tobytes())


def test_put_writes_lossless_webp_named_by_stored_bytes(tmp_path):
    src = tmp_path / "shot.png"
    _img(64, 40).save(src)
    blobs = es.put(src, root=tmp_path)
    assert len(blobs) == 1
    sha, path = blobs[0]
    assert path == tmp_path / es.STORE_REL / f"{sha}.webp"
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha
    assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    assert _pixels(path) == _pixels(src)


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "L", "LA", "P", "1"])
def test_pixels_identical_for_each_8bit_mode(tmp_path, mode):
    im = _img(33, 21, mode)
    (sha, path), = es.put(_png_bytes(im), root=tmp_path)
    assert _pixels(path) == _pixels(im)


def test_bytes_and_path_input_store_one_file(tmp_path):
    im = _img(50, 30, "RGBA")
    src = tmp_path / "a.png"
    im.save(src)
    a = es.put(src, root=tmp_path)
    b = es.put(src.read_bytes(), root=tmp_path)
    c = es.put(_png_bytes(im), root=tmp_path)
    assert a == b == c
    assert len(list((tmp_path / es.STORE_REL).iterdir())) == 1


def test_encoding_is_deterministic(tmp_path):
    im = _img(120, 90, "RGBA")
    one = es.encode(im)
    two = es.encode(_img(120, 90, "RGBA"))
    assert one == two
    # and through the store: a second root gets byte-identical files
    (s1, p1), = es.put(_png_bytes(im), root=tmp_path / "r1")
    (s2, p2), = es.put(_png_bytes(im), root=tmp_path / "r2")
    assert s1 == s2 and p1.read_bytes() == p2.read_bytes()


def test_same_pixels_from_different_png_encodings_dedupe(tmp_path):
    im = _img(40, 40)
    fast, slow = io.BytesIO(), io.BytesIO()
    im.save(fast, format="PNG", compress_level=0)
    im.save(slow, format="PNG", compress_level=9, optimize=True)
    assert fast.getvalue() != slow.getvalue()
    assert es.put(fast.getvalue(), root=tmp_path) == es.put(slow.getvalue(), root=tmp_path)


def _reassemble(blobs, w, h):
    """Paste the segments back in row-major order and return the image."""
    out = Image.new("RGBA", (w, h))
    x = y = 0
    row_h = 0
    for _, p in blobs:
        seg = Image.open(p).convert("RGBA")
        if x + seg.width > w:
            x, y = 0, y + row_h
        out.paste(seg, (x, y))
        x += seg.width
        row_h = seg.height
    return out


def test_tall_image_is_split_not_cropped(tmp_path):
    h = es.MAX_SIDE * 2 + 100
    im = _img(6, h)
    blobs = es.put(_png_bytes(im), root=tmp_path)
    assert len(blobs) == 3
    sizes = [Image.open(p).size for _, p in blobs]
    assert all(w <= es.MAX_SIDE and hh <= es.MAX_SIDE for w, hh in sizes)
    assert sum(hh for _, hh in sizes) == h
    assert _pixels(_reassemble(blobs, 6, h)) == _pixels(im)


def test_wide_image_is_split_not_cropped(tmp_path):
    w = es.MAX_SIDE + 5
    im = _img(w, 4)
    blobs = es.put(_png_bytes(im), root=tmp_path)
    assert len(blobs) == 2
    assert _pixels(_reassemble(blobs, w, 4)) == _pixels(im)


def test_image_at_the_limit_is_one_blob(tmp_path):
    blobs = es.put(_png_bytes(_img(3, es.MAX_SIDE)), root=tmp_path)
    assert len(blobs) == 1


def test_refuses_what_it_cannot_store_losslessly(tmp_path):
    im16 = Image.new("I;16", (8, 8))
    with pytest.raises(ValueError):
        es.put(_png_bytes(im16), root=tmp_path)
    frames = [_img(8, 8), _img(8, 8, "RGB").transpose(Image.Transpose.FLIP_LEFT_RIGHT)]
    buf = io.BytesIO()
    frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:])
    with pytest.raises(ValueError):
        es.put(buf.getvalue(), root=tmp_path)
    assert not (tmp_path / es.STORE_REL).exists() or not any((tmp_path / es.STORE_REL).iterdir())


def test_get_for_seat_webp_seats_get_the_blob(tmp_path):
    (sha, path), = es.put(_png_bytes(_img(20, 10)), root=tmp_path)
    for kind in ("claude", "codex", "antigravity"):
        assert es.get_for_seat(sha, kind, root=tmp_path) == path


def test_get_for_seat_other_seats_get_png_same_pixels(tmp_path):
    im = _img(20, 10, "RGBA")
    (sha, path), = es.put(_png_bytes(im), root=tmp_path)
    out = tmp_path / "export"
    p1 = es.get_for_seat(sha, "opencode", root=tmp_path, out_dir=out)
    assert p1.parent == out and p1.suffix == ".png"
    assert Image.open(p1).format == "PNG"
    assert _pixels(p1) == _pixels(im)
    # deterministic: the PNG export is the same bytes every time
    first = p1.read_bytes()
    p1.unlink()
    assert es.get_for_seat(sha, "opencode", root=tmp_path, out_dir=out).read_bytes() == first
    # the store itself holds only the WebP
    assert [p.name for p in (tmp_path / es.STORE_REL).iterdir()] == [f"{sha}.webp"]


def test_get_for_seat_refuses_bad_or_tampered_blob(tmp_path):
    (sha, path), = es.put(_png_bytes(_img(8, 8)), root=tmp_path)
    with pytest.raises(ValueError):
        es.get_for_seat("../" + sha, "codex", root=tmp_path)
    with pytest.raises(FileNotFoundError):
        es.get_for_seat("0" * 64, "codex", root=tmp_path)
    path.write_bytes(path.read_bytes() + b"x")
    with pytest.raises(ValueError):
        es.get_for_seat(sha, "codex", root=tmp_path)
