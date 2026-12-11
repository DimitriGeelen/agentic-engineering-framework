"""T-5725: `fw ux shots` captures viewport-height bands straight into the evidence store.

- no full-page image is written: the convention PNG is the first band, every stored segment is
  at most one viewport tall, and none exceeds the store's MAX_SIDE
- full page height at one width (UX_SHOT_FULL_WIDTH), the top UX_SHOT_BAND_SEGMENTS bands at the
  others; a cut is named in the output and in the manifest (`cut_short`)
- a steps file ending in a crop step captures its whole band at every width
- the judge's evidence path reads the new manifest (stored_shot, segments)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agents" / "ux-review"))
import ux_shots as us  # noqa: E402
from lib import evidence_store as es  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as _p:
        _b = _p.chromium.launch()
        _b.close()
    _REASON = None
except Exception as _e:  # noqa: BLE001
    _REASON = f"Playwright/Chromium unavailable: {_e}"

TOTAL = 6500   # taller than 2 bands (the default cap at other widths)
TALL = ("<!doctype html><title>t</title><body style='margin:0'>"
        "<div style='height:3000px;background:#eee'>top</div>"
        "<h2 id='a' style='margin:0;height:40px'>A</h2><div style='height:1460px'>a body</div>"
        "<h2 id='b' style='margin:0;height:40px'>B</h2><div style='height:1960px'>rest</div></body>")


def _png_size(b: bytes) -> tuple[int, int]:
    return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")


# ── pure planning, no browser ─────────────────────────────────────────────────────────────

def test_bands_cover_rows_and_respect_the_limit():
    assert us.bands(2500, 1000) == [(0, 1000), (1000, 2000), (2000, 2500)]
    assert us.bands(6500, 1000, limit=2) == [(0, 1000), (1000, 2000)]
    assert us.bands(800, 1000, top=0) == [(0, 800)]


def test_one_width_is_full_height_the_others_are_capped(tmp_path):
    shots = us.plan(["a=http://h/a"], [1024, 1440, 1920], tmp_path, "T-9")
    assert {s.width: s.band_limit for s in shots} == {1024: 2, 1440: None, 1920: 2}
    shots = us.plan(["a=http://h/a"], [800, 1300, 1920], tmp_path, "T-9", 1440, 3)
    assert {s.width: s.band_limit for s in shots} == {800: 3, 1300: None, 1920: 3}


@pytest.mark.parametrize("raw,fn", [("12", us.parse_full_width), ("x", us.parse_full_width),
                                    ("0", us.parse_band_segments), ("99", us.parse_band_segments)])
def test_bad_config_is_refused(raw, fn):
    with pytest.raises(us.PlanError):
        fn(raw)


def test_defaults_when_unset():
    assert us.parse_full_width(None) == 1440 and us.parse_band_segments("") == 2


def test_cut_short_names_state_width_and_px():
    stored = {("a", 1024): {"mode": "top", "page_height": 6500, "captured": {"top": 0, "bottom": 2000}},
              ("a", 1440): {"mode": "full", "page_height": 6500, "captured": {"top": 0, "bottom": 6500}},
              ("c", 1024): {"mode": "crop", "page_height": 6500, "captured": {"top": 3000, "bottom": 4500}}}
    assert us.cut_short(stored) == [{"state": "a", "width": 1024, "captured_px": 2000, "total_px": 6500}]


# ── real browser ─────────────────────────────────────────────────────────────────────────

@pytest.fixture
def site(tmp_path):
    d = tmp_path / "site"
    d.mkdir()
    (d / "tall.html").write_text(TALL, encoding="utf-8")
    root = tmp_path / "project"
    root.mkdir()
    return (d / "tall.html").as_uri(), root


@pytest.mark.skipif(_REASON is not None, reason=f"browser capture not exercised: {_REASON}")
def test_tall_page_is_bands_never_a_full_page_file(site, capsys):
    url, root = site
    assert us.main(["T-9", f"tall={url}", "--root", str(root), "--widths", "1024,1440,1920",
                    "--full-width", "1440", "--band-segments", "2"]) == us.EXIT_OK
    out = capsys.readouterr().out
    d = root / ".context/visual/T-9"
    m = json.loads((d / "tall.capture.json").read_text())
    by_w = {x["width"]: x["store"] for x in m["shots"]}
    # full height at 1440: 7 bands covering every row
    full = by_w[1440]["segments"]
    assert len(full) == 7 and full[0]["top"] == 0 and full[-1]["bottom"] == TOTAL
    assert all(b["top"] == a["bottom"] for a, b in zip(full, full[1:]))
    assert by_w[1440]["page_height"] == TOTAL and by_w[1440]["mode"] == "full"
    # capped at the others
    for w in (1024, 1920):
        assert [(g["top"], g["bottom"]) for g in by_w[w]["segments"]] == [(0, 1000), (1000, 2000)]
    # no file anywhere is taller than one viewport band, nor wider than MAX_SIDE
    for f in list(d.glob("*.png")):
        w, h = _png_size(f.read_bytes())
        assert h <= us.VIEWPORT_HEIGHT and w <= es.MAX_SIDE
    from PIL import Image
    for st in by_w.values():
        for g in st["segments"]:
            with Image.open(root / g["path"]) as im:
                assert im.size[1] == g["bottom"] - g["top"] <= us.VIEWPORT_HEIGHT
    # the convention PNG is the first band
    assert _png_size((d / "tall@1440.png").read_bytes())[1] == us.VIEWPORT_HEIGHT
    # cut short: in the manifest and in the output, never silent
    assert m["full_height_width"] == 1440
    assert {(c["width"], c["captured_px"], c["total_px"]) for c in m["cut_short"]} == \
        {(1024, 2000, TOTAL), (1920, 2000, TOTAL)}
    assert out.count("CUT SHORT") == 2 and "tall@1024" in out and f"{TOTAL:,}" in out
    # the judge's evidence path reads it
    got = us.stored_shot(root, "T-9", "tall", 1440)
    assert got and len(got["segments"]) == 7 and es.is_store_path(got["path"])


@pytest.mark.skipif(_REASON is not None, reason=f"browser capture not exercised: {_REASON}")
def test_crop_still_crops_at_every_width(site, tmp_path, capsys):
    url, root = site
    f = tmp_path / "band.yaml"
    f.write_text(f"- goto: {url}\n- crop: {{from: '#a', to: '#b'}}\n", encoding="utf-8")
    assert us.main(["T-9", f"band=@{f}", "--root", str(root), "--widths", "1024,1440,1920"]) == us.EXIT_OK
    assert "CUT SHORT" not in capsys.readouterr().out
    m = json.loads((root / ".context/visual/T-9/band.capture.json").read_text())
    assert "cut_short" not in m
    for x in m["shots"]:
        st = x["store"]
        assert st["mode"] == "crop"
        assert [(g["top"], g["bottom"]) for g in st["segments"]] == [(3000, 4000), (4000, 4500)]


@pytest.mark.skipif(_REASON is not None, reason=f"browser capture not exercised: {_REASON}")
def test_short_page_is_one_band_and_not_cut(site, tmp_path, capsys):
    _url, root = site
    p = tmp_path / "site" / "short.html"
    p.write_text("<!doctype html><body style='margin:0'><div style='height:600px'>x</div></body>")
    assert us.main(["T-9", f"short={p.as_uri()}", "--root", str(root)]) == us.EXIT_OK
    m = json.loads((root / ".context/visual/T-9/short.capture.json").read_text())
    assert all(len(x["store"]["segments"]) == 1 for x in m["shots"]) and "cut_short" not in m


@pytest.mark.skipif(_REASON is not None, reason=f"browser capture not exercised: {_REASON}")
def test_horizontal_overflow_is_reported_not_hidden(site, tmp_path, capsys):
    _url, root = site
    p = tmp_path / "site" / "wide.html"
    p.write_text("<!doctype html><body style='margin:0'><div style='width:3000px;height:300px'>x</div></body>")
    assert us.main(["T-9", f"wide={p.as_uri()}", "--root", str(root)]) == us.EXIT_OK
    out = capsys.readouterr().out
    assert out.count("OVERFLOW") == 3 and "wide@1024" in out
    m = json.loads((root / ".context/visual/T-9/wide.capture.json").read_text())
    assert {x["width"]: x["store"]["overflow_x_px"] for x in m["shots"]} == {1024: 1976, 1440: 1560, 1920: 1080}


@pytest.mark.skipif(_REASON is not None, reason=f"browser capture not exercised: {_REASON}")
def test_a_band_error_is_not_checked_and_leaves_no_files(site, monkeypatch, capsys):
    url, root = site

    def boom(page, shot):
        raise RuntimeError("Page.screenshot: Timeout 30000ms exceeded.")
    monkeypatch.setattr(us, "shoot_bands", boom)
    assert us.main(["T-9", f"tall={url}", "--root", str(root)]) == us.EXIT_NOT_CHECKED
    assert "Timeout 30000ms" in capsys.readouterr().err
    assert not list(root.rglob("*.png")) and not list(root.rglob("*.capture.json"))
