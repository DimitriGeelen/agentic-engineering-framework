"""T-5683: the vote checker's region crops go through lib/evidence_store.py.

Origin: `fw reviewer judge T-5663` left a verdict row uncommitted because the vote checker wrote
`<stem>-<x>_<y>_<w>_<h>-crop.png` under .context/reviews/evidence/<task>/, and the T-5663 gate
refuses any image there that is not a store blob. A crop must land in the store as lossless
WebP named by the sha256 of its bytes, the check item must record that path and hash, no PNG may
be written under .context/reviews/, and the gate must accept the files the judge then stages.
"""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import evidence_gate as eg  # noqa: E402
from lib import evidence_store as es  # noqa: E402
from lib import vote_checker as vc  # noqa: E402

TASK = "T-9683"
SHOT = f".context/working/judge-evidence/{TASK}/02-page.png"
REGION = (895, 45, 65, 25)


def _git(root, *a):
    e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
             GIT_COMMITTER_EMAIL="t@t")
    e.pop("GIT_INDEX_FILE", None)
    e.pop("GIT_DIR", None)
    return subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True,
                          text=True, env=e).stdout


@pytest.fixture
def src(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / "README").write_text("x\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    rev = _git(tmp_path, "rev-parse", "HEAD").strip()
    shot = tmp_path / SHOT
    shot.parent.mkdir(parents=True)
    im = Image.new("RGB", (1280, 200), "white")
    for x in range(900, 960):
        for y in range(50, 65):
            im.putpixel((x, y), (x % 256, y, 0))
    im.save(shot)
    return tmp_path, rev, im


def _check(root, rev):
    x, y, w, h = REGION
    spec = f"{SHOT} region {x},{y},{w},{h}"
    return vc.check_image(f"image: {spec}", spec, root, rev, task=TASK)


def test_crop_is_a_store_blob_with_its_hash_recorded(src):
    root, rev, im = src
    r = _check(root, rev)
    assert r["region_inside"] is True and r["result"] == "ok"
    assert es.is_store_path(r["crop"]), r["crop"]
    assert r["crop"].startswith(es.STORE_REL + "/")            # root-relative, as records name it
    data = (root / r["crop"]).read_bytes()
    assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    assert r["crop_sha256"] == hashlib.sha256(data).hexdigest() == es.sha_of(r["crop"])
    x, y, w, h = REGION
    with Image.open(root / r["crop"]) as got:                 # the same pixels, losslessly
        assert got.size == (w, h)
        assert got.convert("RGB").tobytes() == im.crop((x, y, x + w, y + h)).tobytes()
    assert vc.crops({"criteria": {"2": {"items": [r]}}}) == [r["crop"]]


def test_no_png_is_written_under_reviews(src):
    root, rev, _ = src
    _check(root, rev)
    _check(root, rev)                                          # idempotent: same blob again
    reviews = root / ".context" / "reviews"
    files = [p for p in reviews.rglob("*") if p.is_file()]
    assert files and all(p.suffix == ".webp" for p in files), files
    assert len(files) == 1


def test_the_evidence_gate_accepts_the_staged_crop(src):
    root, rev, _ = src
    r = _check(root, rev)
    _git(root, "add", "--", *vc.crops({"criteria": {"1": {"items": [r]}}}))
    assert eg.scan_staged(root) == []


def test_write_crops_false_writes_nothing(src):
    root, rev, _ = src
    x, y, w, h = REGION
    spec = f"{SHOT} region {x},{y},{w},{h}"
    r = vc.check_image(f"image: {spec}", spec, root, rev, task=TASK, write_crops=False)
    assert r["region_inside"] is True and "crop" not in r
    assert not (root / ".context" / "reviews").exists()
