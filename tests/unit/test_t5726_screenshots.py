"""T-5726: screenshot format setting, save/find helper, safe compact, OCR quality check.

Fixture images in a temp project root; no live repo state is read or written.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import screenshots  # noqa: E402  # pyright: ignore[reportMissingImports]

SCRIPT = ROOT / "lib" / "screenshots.py"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch, tmp_path):
    for k in ("FW_SCREENSHOT_FORMAT", "FW_SCREENSHOT_QUALITY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))


def ui_image(w=320, h=200, alpha=False) -> Image.Image:
    im = Image.new("RGBA" if alpha else "RGB", (w, h), (250, 250, 250, 255) if alpha else (250, 250, 250))
    d = ImageDraw.Draw(im)
    for i in range(0, w, 16):
        d.rectangle([i, 10, i + 8, 40], fill=(20, 90, (i * 7) % 255))
    d.text((10, 60), "Settings 42", fill=(0, 0, 0))
    if alpha:
        d.rectangle([0, 150, 50, 199], fill=(255, 0, 0, 0))
    return im


def png_bytes(im: Image.Image) -> bytes:
    b = io.BytesIO()
    im.save(b, format="PNG")
    return b.getvalue()


def run_cli(*args, env_extra=None, cwd=None):
    env = dict(os.environ)
    env.update(env_extra or {})
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                          env=env, cwd=cwd)


# --- settings -------------------------------------------------------------------------------

def test_defaults_and_framework_yaml(tmp_path):
    assert screenshots.configured_format() == "webp-lossless"
    assert screenshots.configured_quality() == 95
    (tmp_path / ".framework.yaml").write_text("SCREENSHOT_FORMAT: jpeg\nSCREENSHOT_QUALITY: 97\n")
    assert screenshots.configured_format() == "jpeg"
    assert screenshots.configured_quality() == 97


def test_env_wins_and_purpose_override(monkeypatch):
    monkeypatch.setenv("FW_SCREENSHOT_FORMAT", "webp")
    assert screenshots.configured_format() == "webp"
    assert screenshots.configured_format(purpose="pixel-diff") == "png"


@pytest.mark.parametrize("bad", ["gif", "", "WEBPX"])
def test_bad_format_refused(bad):
    with pytest.raises(ValueError):
        screenshots.check_format(bad or "nope")


@pytest.mark.parametrize("bad", [0, 101, "x"])
def test_bad_quality_refused(bad):
    with pytest.raises(ValueError):
        screenshots.check_quality(bad)


# --- save / find ----------------------------------------------------------------------------

@pytest.mark.parametrize("fmt,ext,lossless", [
    ("webp-lossless", ".webp", True), ("png", ".png", True),
    ("webp", ".webp", False), ("jpeg", ".jpg", False)])
def test_save_find_round_trip(tmp_path, fmt, ext, lossless):
    im = ui_image()
    p = screenshots.save(png_bytes(im), tmp_path / "shots", "page", fmt=fmt)
    assert p == tmp_path / "shots" / f"page{ext}"
    assert screenshots.find(tmp_path / "shots", "page") == p
    out = Image.open(p)
    out.load()
    assert out.size == im.size
    if lossless:
        assert screenshots.same_pixels(im, out)
    assert not list((tmp_path / "shots").glob(".*tmp"))


def test_save_honours_setting_and_accepts_pil(tmp_path, monkeypatch):
    p = screenshots.save(ui_image(alpha=True), tmp_path, "a")
    assert p.suffix == ".webp"
    assert screenshots.same_pixels(ui_image(alpha=True), Image.open(p))
    monkeypatch.setenv("FW_SCREENSHOT_FORMAT", "jpeg")
    assert screenshots.save(ui_image(alpha=True), tmp_path, "b").suffix == ".jpg"
    assert screenshots.save(ui_image(), tmp_path, "c", purpose="pixel-diff").suffix == ".png"


def test_find_resolves_any_extension(tmp_path):
    (tmp_path / "x.jpeg").write_bytes(screenshots.encode(ui_image(), "jpeg", 90))
    assert screenshots.find(tmp_path, "x") == tmp_path / "x.jpeg"
    assert screenshots.find(tmp_path, "missing") is None


def test_tall_image_saved_as_png_not_cut(tmp_path):
    im = Image.new("RGB", (8, screenshots.MAX_WEBP_SIDE + 5), (1, 2, 3))
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        p = screenshots.save(im, tmp_path, "tall")
    assert p.suffix == ".png"
    assert any("saved as PNG" in str(x.message) for x in w)
    assert Image.open(p).size == im.size


def test_stem_with_directory_refused(tmp_path):
    with pytest.raises(ValueError):
        screenshots.save(ui_image(), tmp_path, "../escape")


# --- compact --------------------------------------------------------------------------------

def _archive(root: Path, n=3) -> Path:
    d = root / "shots"
    d.mkdir(parents=True)
    for i in range(n):
        (d / f"s{i}.png").write_bytes(png_bytes(ui_image(320 + i, 200)))
    return d


def test_compact_dry_run_writes_nothing(tmp_path):
    d = _archive(tmp_path)
    before = sorted(p.name for p in d.iterdir())
    rep = screenshots.compact(d, root=tmp_path)
    assert rep["converted"] == 3 and rep["bytes_saved"] > 0
    assert sorted(p.name for p in d.iterdir()) == before


def test_compact_apply_converts_verifies_deletes(tmp_path):
    d = _archive(tmp_path)
    originals = {p.stem: Image.open(p).copy() for p in d.glob("*.png")}
    rep = screenshots.compact(d, apply=True, root=tmp_path)
    assert rep["converted"] == 3 and rep["failed"] == 0
    assert not list(d.glob("*.png"))
    for stem, im in originals.items():
        assert screenshots.same_pixels(im, Image.open(d / f"{stem}.webp"))


def test_compact_lossy_checks_dimensions(tmp_path, monkeypatch):
    monkeypatch.setenv("FW_SCREENSHOT_FORMAT", "jpeg")
    d = _archive(tmp_path, 1)
    rep = screenshots.compact(d, apply=True, root=tmp_path)
    # a flat UI capture may not get smaller as JPEG: then it is kept, never made larger
    if rep["converted"]:
        assert Image.open(d / "s0.jpg").size == (320, 200)
        assert not (d / "s0.png").exists()
    else:
        assert (d / "s0.png").exists()


def test_compact_failed_verify_keeps_original(tmp_path, monkeypatch):
    d = _archive(tmp_path, 1)
    monkeypatch.setattr(screenshots, "verify", lambda *_a, **_k: "forced mismatch")
    rep = screenshots.compact(d, apply=True, root=tmp_path)
    assert rep["failed"] == 1 and rep["converted"] == 0
    assert (d / "s0.png").exists() and not (d / "s0.webp").exists()


def test_compact_refuses_reviews_dir_and_files(tmp_path):
    rev = tmp_path / ".context" / "reviews" / "evidence"
    rev.mkdir(parents=True)
    (rev / "x.png").write_bytes(png_bytes(ui_image()))
    with pytest.raises(ValueError, match="reviews"):
        screenshots.compact(rev, apply=True, root=tmp_path)
    rep = screenshots.compact(tmp_path / ".context", apply=True, root=tmp_path)
    assert rep["refused_reviews"] == 1 and (rev / "x.png").exists()


def test_compact_refuses_cited_files(tmp_path):
    vis = tmp_path / ".context" / "visual" / "T-1"
    vis.mkdir(parents=True)
    (vis / "cited.png").write_bytes(png_bytes(ui_image()))
    (vis / "free.png").write_bytes(png_bytes(ui_image(330)))
    other = tmp_path / "shots"
    other.mkdir()
    (other / "kept.png").write_bytes(png_bytes(ui_image(340)))
    led = tmp_path / ".context" / "reviews"
    led.mkdir(parents=True)
    (led / "verdicts.jsonl").write_text(
        json.dumps({"task": "T-1", "evidence": [".context/visual/T-1/cited.png"]}) + "\n"
        + json.dumps({"note": "see shots/kept.png"}) + "\n")
    rep = screenshots.compact(tmp_path / ".context" / "visual", apply=True, root=tmp_path)
    assert rep["refused_cited"] == 1 and rep["converted"] == 1
    assert (vis / "cited.png").exists() and (vis / "free.webp").exists()
    rep2 = screenshots.compact(other, apply=True, root=tmp_path)
    assert rep2["refused_cited"] == 1 and (other / "kept.png").exists()


def test_compact_cli_prints_counts(tmp_path):
    d = _archive(tmp_path, 2)
    r = run_cli("compact", str(d), env_extra={"PROJECT_ROOT": str(tmp_path)})
    assert r.returncode == 0, r.stderr
    assert "would convert: 2" in r.stdout and "saved" in r.stdout and "dry run" in r.stdout


# --- check-quality --------------------------------------------------------------------------

def test_check_quality_not_checked_without_ocr(tmp_path):
    d = _archive(tmp_path, 1)
    r = run_cli("check-quality", str(d), "--format", "jpeg", "--quality", "90",
                env_extra={"PATH": str(tmp_path / "empty-bin")})
    assert r.returncode == 3
    assert r.stdout.startswith("NOT CHECKED:") and "OCR" in r.stdout


@pytest.mark.skipif(not shutil.which("tesseract"), reason="tesseract not installed")
def test_check_quality_with_tesseract(tmp_path):
    d = tmp_path / "frames"
    d.mkdir()
    im = Image.new("RGB", (900, 160), "white")
    try:
        font = ImageFont.load_default(size=48)
    except TypeError:
        font = ImageFont.load_default()
    ImageDraw.Draw(im).text((20, 40), "SCORE 1234 LEVEL 7", fill="black", font=font)
    im.save(d / "f.png")
    code, rep = screenshots.check_quality_dir(d, "jpeg", 95, 5)
    assert code in (0, 1)
    assert rep["checked"] == 1
    assert rep["files"][0]["result"] in ("match", "mismatch")
