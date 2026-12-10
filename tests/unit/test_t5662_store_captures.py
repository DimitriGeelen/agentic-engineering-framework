"""T-5662: review captures are written through the evidence store (lib/evidence_store.py).

- the same screenshot stored twice is one store file
- a tall page is stored as viewport-height segments with their rows recorded
- the judge's capture records and crops name store blobs; the brief lists them
- `fw ux shots` records each shot's store entry; the judge reads it
- a store blob is cited as it is (no per-seat copy); a seat gets WebP or PNG via get_for_seat
- a verdict citing a store blob records the store hash and still verifies; the vote checker reads it
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agents" / "ux-review"))

from lib import evidence_store as es  # noqa: E402
from lib import review_seat_evidence as rse  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib import vote_checker as vc  # noqa: E402
from lib.reviewer import judge_cli as jc  # noqa: E402
import ux_shots  # noqa: E402


def _page(w: int, h: int) -> Image.Image:
    """A page-like image whose rows all differ, so a shifted or swapped segment is caught."""
    im = Image.new("RGB", (w, h))
    im.putdata([((x + y) % 256, (y // 3) % 256, (y * 7) % 256) for y in range(h) for x in range(w)])
    return im


def _png(im: Image.Image, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, format="PNG")
    return path


def _store_files(root: Path) -> list[Path]:
    d = root / es.STORE_REL
    return sorted(d.glob("*.webp")) if d.is_dir() else []


# ── the store: dedupe and segments ──────────────────────────────────────────────────────────

def test_same_screenshot_twice_is_one_store_file(tmp_path):
    im = _page(40, 30)
    a = _png(im, tmp_path / "a" / "shot.png")
    b = tmp_path / "b" / "other-name.png"
    b.parent.mkdir()
    im.save(b, format="PNG", compress_level=1)          # other PNG bytes, same pixels
    assert a.read_bytes() != b.read_bytes()
    s1 = es.put_page(a, tmp_path, cap_px=4000)
    s2 = es.put_page(b, tmp_path, cap_px=4000)
    assert [x.sha256 for x in s1] == [x.sha256 for x in s2]
    assert len(_store_files(tmp_path)) == 1


def test_short_page_is_one_segment_covering_the_page(tmp_path):
    f = _png(_page(30, 120), tmp_path / "p.png")
    (seg,) = es.put_page(f, tmp_path, cap_px=500, segment_px=50)
    assert (seg.top, seg.bottom) == (0, 120)
    assert hashlib.sha256(seg.path.read_bytes()).hexdigest() == seg.sha256


def test_tall_page_is_stored_as_viewport_height_segments(tmp_path):
    im = _page(20, 1130)
    f = _png(im, tmp_path / "tall.png")
    segs = es.put_page(f, tmp_path, cap_px=1000, segment_px=300)
    assert [(s.top, s.bottom) for s in segs] == [(0, 300), (300, 600), (600, 900), (900, 1130)]
    for s in segs:                                       # each segment holds exactly its rows
        got = Image.open(s.path)
        got.load()
        assert got.size == (20, s.bottom - s.top)
        assert got.convert("RGB").tobytes() == im.crop((0, s.top, 20, s.bottom)).tobytes()


def test_segment_cap_comes_from_config(tmp_path, monkeypatch):
    monkeypatch.delenv("FW_EVIDENCE_SEGMENT_CAP_PX", raising=False)
    assert es.segment_cap(tmp_path) == 4000
    (tmp_path / ".framework.yaml").write_text("EVIDENCE_SEGMENT_CAP_PX: 2500\n")
    assert es.segment_cap(tmp_path) == 2500
    monkeypatch.setenv("FW_EVIDENCE_SEGMENT_CAP_PX", "nonsense")
    assert es.segment_cap(tmp_path) == 4000


def test_store_path_helpers(tmp_path):
    (seg,) = es.put_page(_png(_page(8, 8), tmp_path / "x.png"), tmp_path)
    rel = es.rel(seg.path, tmp_path)
    assert rel == f"{es.STORE_REL}/{seg.sha256}.webp"
    assert es.is_store_path(rel) and es.sha_of(rel) == seg.sha256
    assert not es.is_store_path(".context/working/judge-evidence/T-1/01-x.png")


# ── the judge: page captures and crops ──────────────────────────────────────────────────────

def _fake_capture(heights: dict):
    def capture(base, pages, outdir):
        outdir.mkdir(parents=True, exist_ok=True)
        out = []
        for i, p in enumerate(pages):
            out.append(_png(_page(16, heights.get(p, 50)), outdir / jc._shot_name(i, p)))
        return out, ""
    return capture


def test_judge_capture_record_names_store_blobs_and_segments(tmp_path, monkeypatch):
    monkeypatch.setenv("FW_EVIDENCE_SEGMENT_CAP_PX", "1000")
    cap = _fake_capture({"/tall": 2000})
    shots, _ = cap("", ["/short", "/tall"], tmp_path / jc.EVIDENCE_DIR / "T-1")
    short = jc._stored_capture(tmp_path, "/short", shots[0])
    tall = jc._stored_capture(tmp_path, "/tall", shots[1])
    assert short["ok"] and es.is_store_path(short["path"]) and len(short["segments"]) == 1
    assert short["sha256"] == vl._hash_path(tmp_path / short["path"])
    assert len(tall["segments"]) == 3                    # 2000 rows, 900-row viewport segments
    assert [(g["top"], g["bottom"]) for g in tall["segments"]] == [(0, 900), (900, 1800), (1800, 2000)]
    assert tall["sha256"] == tall["segments"][0]["sha256"]
    ev = {"captures": [short, tall], "shots": [g["path"] for c in (short, tall) for g in c["segments"]]}
    lines = jc.shot_lines(ev)
    assert len(lines) == 4
    assert "segment 2 of 3, page rows 900-1800" in lines[2]


def test_judge_capture_refused_by_store_is_cited_as_captured(tmp_path):
    bad = tmp_path / "junk.png"
    bad.write_bytes(b"not an image")
    rec = jc._stored_capture(tmp_path, "/x", bad)
    # cited as before the store, by its own bytes, and the refusal is recorded
    assert rec["ok"] is True and rec["path"] == "junk.png" and rec["sha256"] == vl._hash_path(bad)
    assert "evidence store refused" in rec["store_error"]
    assert _store_files(tmp_path) == []


def test_judge_crops_go_to_the_store(tmp_path):
    f = _png(_page(10, 10), tmp_path / "crop-01-x.png")
    paths, err = jc._store_crops(tmp_path, [f, f])
    assert err == "" and len(paths) == 2 and paths[0] == paths[1] and es.is_store_path(paths[0])
    assert len(_store_files(tmp_path)) == 1


def test_brief_tells_seats_to_cite_store_blobs_not_copy():
    src = (ROOT / "lib" / "reviewer" / "judge_cli.py").read_text()
    assert "cite it by that path, never copy it (T-5662)" in src


# ── fw ux shots ─────────────────────────────────────────────────────────────────────────────

def test_ux_shots_store_and_manifest_are_read_by_the_judge(tmp_path):
    shots = ux_shots.plan(["toolbar=http://h/t"], [1024, 1440, 1920], tmp_path, "T-9")
    for s in shots:
        _png(_page(12, 30 + s.width // 100), s.path)
    stored = ux_shots.store_shots(shots, tmp_path)
    ux_shots.write_manifests(shots, tmp_path, "T-9", stored)
    rec = json.loads(ux_shots.manifest_path(tmp_path, "T-9", "toolbar").read_text())
    for x in rec["shots"]:
        assert es.is_store_path(x["store"]["path"])
        assert x["store"]["sha256"] == vl._hash_path(tmp_path / x["store"]["path"])
    got = ux_shots.stored_shot(tmp_path, "T-9", "toolbar", 1440)
    assert got and got["path"] == stored[("toolbar", 1440)]["path"]
    assert ux_shots.stored_shot(tmp_path, "T-9", "toolbar", 800) is None


def test_ux_shots_old_manifest_has_no_store_entry(tmp_path):
    m = ux_shots.manifest_path(tmp_path, "T-9", "a")
    m.parent.mkdir(parents=True)
    m.write_text(json.dumps({"shots": [{"width": 1024, "path": "x.png", "sha256": "0" * 64}]}))
    assert ux_shots.stored_shot(tmp_path, "T-9", "a", 1024) is None


# ── the ledger: no per-seat copy of a store blob ────────────────────────────────────────────

def test_freeze_keeps_store_blob_and_copies_only_legacy(tmp_path):
    (seg,) = es.put_page(_png(_page(8, 8), tmp_path / "s.png"), tmp_path)
    blob = es.rel(seg.path, tmp_path)
    legacy = ".context/visual/T-1/a@1024.png"
    _png(_page(8, 9), tmp_path / legacy)
    out = vl._freeze_seat_evidence(tmp_path, "T-1", "judge-t-1-r1-abc", [blob, legacy])
    assert out[0] == blob
    assert out[1] == f"{vl.REPORT_DIR}/T-1/a@1024-judge-t-1-r1-abc.png"
    assert len(_store_files(tmp_path)) == 1
    assert not (tmp_path / vl.REPORT_DIR / "T-1" / f"{seg.sha256}-judge-t-1-r1-abc.webp").exists()


# ── the seat export: get_for_seat ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind,ext", [("codex", ".webp"), ("antigravity", ".webp"), ("opencode", ".png")])
def test_seat_export_gives_store_blob_through_get_for_seat(tmp_path, kind, ext):
    project, tree = tmp_path / "p", tmp_path / "tree"
    im = _page(14, 14)
    (seg,) = es.put_page(_png(im, project / "s.png"), project)
    rel = es.rel(seg.path, project)
    copied = rse.copy_cited(f"See `{rel}`.", project, tree, seat_kind=kind)
    assert copied == [f"{rse.STORE_AREA}{seg.sha256}{ext}"]
    got = Image.open(tree / copied[0])
    got.load()
    assert got.convert("RGB").tobytes() == im.tobytes()
    if ext == ".webp":
        assert hashlib.sha256((tree / copied[0]).read_bytes()).hexdigest() == seg.sha256


def test_seat_export_reads_kind_from_dispatch_dir(tmp_path):
    project, tree, wdir = tmp_path / "p", tmp_path / "w" / "tree", tmp_path / "w"
    (seg,) = es.put_page(_png(_page(6, 6), project / "s.png"), project)
    wdir.mkdir()
    (wdir / "brief.md").write_text(f"`{es.rel(seg.path, project)}`\n")
    (wdir / "worker_kind.txt").write_text("opencode\n")
    assert rse.main([str(wdir / "brief.md"), str(project), str(tree)]) == 0
    assert (tree / rse.STORE_AREA / f"{seg.sha256}.png").is_file()


def test_ledger_names_png_given_seat_by_its_blob():
    sha = "c" * 64
    m = vl._STORE_BLOB_RE.search(f".context/reviews/evidence/blobs/{sha}.webp")
    assert m and m.group(1) == sha


# ── provenance: the recorded hash is the store hash, and still verifies ─────────────────────

def test_recorded_evidence_hash_is_the_store_hash_and_verifies(tmp_path):
    (seg,) = es.put_page(_png(_page(20, 20), tmp_path / "s.png"), tmp_path)
    rel = es.rel(seg.path, tmp_path)
    assert vl._evidence_fault(tmp_path, rel) == ""
    recorded = {rel: vl._hash_path((tmp_path / rel).resolve())}   # what `record` writes
    assert recorded[rel] == seg.sha256
    # the green check (`_green_fault`): the hash must still match the file at that path
    assert recorded[rel] == vl._hash_path((tmp_path / rel).resolve())
    # a second store of the same pixels never rewrites the blob
    es.put_page(_png(_page(20, 20), tmp_path / "t.png"), tmp_path)
    assert vl._hash_path((tmp_path / rel).resolve()) == recorded[rel]


def test_vote_checker_reads_store_image_and_checks_region(tmp_path):
    (seg,) = es.put_page(_png(_page(50, 40), tmp_path / "s.png"), tmp_path)
    rel = es.rel(seg.path, tmp_path)
    data, src = vc.read_cited(tmp_path, "", rel)
    assert data == seg.path.read_bytes() and src == "working tree"
    assert vc.image_size(data) == (50, 40)
    res = vc.check_image(f"image: {rel} region 0,0,20,10", f"{rel} region 0,0,20,10",
                         tmp_path, "", task="T-1", write_crops=False)
    assert res["image_exists"] and res["region_inside"] is True, res
    out = vc.check_image(f"image: {rel} region 40,30,20,20", f"{rel} region 40,30,20,20",
                         tmp_path, "", task="T-1", write_crops=False)
    assert out["region_inside"] is False
