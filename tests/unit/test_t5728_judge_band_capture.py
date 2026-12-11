"""T-5728: the judge's own page captures are bands (ux_shots.shoot_bands, T-5725) put straight in
the evidence store. The capture record cites the noted bands, carries page height, captured rows
and cut_short, and the judge prints a CUT SHORT line; a note whose blobs are missing falls back to
storing the working copy, as before the bands."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

from PIL import Image

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent))

from lib import evidence_store  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402

CRIT = [{"index": 1, "ac_index": 1, "body": "renders", "render": True}]


def _png(h: int, shade: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, h), (shade, 10, 10)).save(buf, "PNG")
    return buf.getvalue()


def _setup(tmp_path, monkeypatch, pages):
    (tmp_path / ".context/working").mkdir(parents=True)
    (tmp_path / ".context/working/watchtower.url").write_text("http://127.0.0.1:3000\n")
    monkeypatch.setattr(judge_cli, "_pages_for", lambda *a, **k: list(pages))
    monkeypatch.setattr(judge_cli, "_gather_visual", lambda *a, **k: {})
    monkeypatch.setattr(judge_cli, "_http_get", lambda *a, **k: (0, ""))
    monkeypatch.setattr(judge_cli, "_bare_get_refusals", lambda *a, **k: {})


def _band_capturer(root: Path, heights: dict, drop_blob: bool = False):
    """Writes what the real capturer writes: first band as working copy, bands in the store."""
    def capture(url, pages, out):
        out.mkdir(parents=True, exist_ok=True)
        shots, notes = [], {}
        for i, pg in enumerate(pages):
            total, n = heights[pg]
            segs = []
            for b in range(n):
                blob = evidence_store.put(_png(100, b + 1), root)[0]
                segs.append({"sha256": blob.sha256, "path": evidence_store.rel(blob.path, root),
                             "top": b * 100, "bottom": (b + 1) * 100})
            if drop_blob:
                (root / segs[-1]["path"]).unlink()
            f = out / judge_cli._shot_name(i, pg)
            f.write_bytes(_png(100, 1))
            shots.append(f)
            notes[pg] = {"height": total, "captured_px": n * 100, "cut_short": n * 100 < total,
                         "clipped": n * 100 < total, "bands": n, "segments": segs,
                         "console_errors": [], "console_error_count": 0}
        (out / judge_cli.CAPTURE_NOTES).write_text(json.dumps(notes))
        return shots, ""
    return capture


def test_noted_bands_are_cited_and_cut_short_is_recorded(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, ["/tall", "/short"])
    cap = _band_capturer(tmp_path, {"/tall": (5000, 3), "/short": (200, 2)})
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, CRIT, cap, dry_run=False)
    tall, short = ev["captures"]
    assert tall["ok"] and len(tall["segments"]) == 3 and tall["path"] == tall["segments"][0]["path"]
    assert tall["cut_short"] is True and tall["captured_px"] == 300 and tall["page_height"] == 5000
    assert short["cut_short"] is False and len(short["segments"]) == 2
    assert ev["shots"] == [g["path"] for c in (tall, short) for g in c["segments"]]
    assert all("segments" not in n for n in ev["notes"].values())      # brief notes stay small
    # judge output: page, captured vs total px
    assert judge_cli.cut_short_lines(ev) == [
        "CUT SHORT — /tall: captured the top 300 of 5,000 px (3 bands, the most one review seat "
        "is given)"]
    brief = judge_cli._build_brief("T-9", CRIT, evidence=ev)
    assert "`/tall` is 5,000 px tall" in brief and "first 300 px of the page only" in brief
    # only working copies (first band) under judge-evidence, no further PNG
    wd = tmp_path / judge_cli.EVIDENCE_DIR / "T-9"
    assert sorted(p.name for p in wd.glob("*.png")) == ["01-tall.png", "02-short.png"]
    assert all(Image.open(p).size == (64, 100) for p in wd.glob("*.png"))


def test_note_with_a_missing_blob_falls_back_to_storing_the_working_copy(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, ["/a"])
    cap = _band_capturer(tmp_path, {"/a": (300, 3)}, drop_blob=True)
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, CRIT, cap, dry_run=False)
    (c,) = ev["captures"]
    assert c["ok"] and len(c["segments"]) == 1 and "cut_short" not in c   # put_page of the copy
    assert judge_cli.cut_short_lines(ev) == []


def test_capture_bound_is_the_seat_attach_cap():
    from lib import review_seat_evidence
    assert judge_cli.MAX_PAGE_BANDS == review_seat_evidence.MAX_ATTACHED
    assert judge_cli.MAX_FULL_PAGE_PX == review_seat_evidence.MAX_ATTACHED * 1000
