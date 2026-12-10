"""T-5664: migrate existing review evidence into the store (T-5657 option B).

Old PNGs under .context/reviews/ are re-encoded losslessly into the store, deduped, and removed
from the tree; an append-only mapping (old path, old sha256, old git blob -> store blobs) is what
lib/verdict_ledger.py and lib/vote_checker.py follow, so every existing ledger row still verifies.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import evidence_migration as em  # noqa: E402
from lib import evidence_store as es  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib import vote_checker as vc  # noqa: E402

TOOL = ROOT / "lib" / "evidence_migration.py"


def _git(repo: Path, *args: str) -> str:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    env.pop("GIT_INDEX_FILE", None)
    env.pop("GIT_DIR", None)
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, env=env).stdout.strip()


def _png(w=48, h=32, seed=0, mode="RGB", **save) -> bytes:
    im = Image.new("RGBA", (w, h))
    im.putdata([((x * 7 + seed) % 256, (y * 3 + seed) % 256, (x + y) % 256,
                 255 if (x + y) % 7 else 100) for y in range(h) for x in range(w)])
    buf = io.BytesIO()
    im.convert(mode).save(buf, format="PNG", **save)
    return buf.getvalue()


def _pixels(data: bytes) -> tuple:
    im = Image.open(io.BytesIO(data))
    im.load()
    return im.size, im.convert("RGBA").tobytes()


A = ".context/reviews/evidence/T-1/AC1-shot.png"
B = ".context/reviews/evidence/T-1/AC1-shot-copy.png"       # byte-identical copy of A
C = ".context/reviews/evidence/T-2/crop.png"
REPORT = ".context/reviews/evidence/T-1/AC1-report.md"


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    for rel, data in ((A, _png()), (B, _png()), (C, _png(30, 20, seed=4, mode="RGBA")),
                      (REPORT, b"# report\n")):
        p = r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "old evidence")
    return r


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _migrate(repo: Path, *extra: str):
    return subprocess.run([sys.executable, str(TOOL), "migrate", "--root", str(repo), *extra],
                          capture_output=True, text=True, cwd=repo,
                          env={k: v for k, v in os.environ.items()
                               if k not in ("GIT_INDEX_FILE", "GIT_DIR")})


def test_dry_run_counts_and_changes_nothing(repo):
    before = _git(repo, "status", "--porcelain")
    r = _migrate(repo, "--dry-run")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "files: 3" in r.stdout and "unique images: 2" in r.stdout
    assert "bytes before:" in r.stdout and "bytes after:" in r.stdout
    assert _git(repo, "status", "--porcelain") == before
    assert not (repo / em.MAP_REL).exists()
    assert not (repo / es.STORE_REL).exists()


def test_migrate_stores_dedupes_maps_and_removes(repo):
    old = {rel: _sha(repo / rel) for rel in (A, B, C)}
    r = _migrate(repo)
    assert r.returncode == 0, r.stdout + r.stderr
    for rel in (A, B, C):
        assert not (repo / rel).exists()
    assert (repo / REPORT).exists()                       # non-images stay
    rows = [json.loads(x) for x in (repo / em.MAP_REL).read_text().splitlines()]
    by = {x["old_path"]: x for x in rows}
    assert set(by) == {A, B, C}
    assert by[A]["old_sha256"] == old[A] and by[A]["store"] == by[B]["store"]   # deduped
    blobs = list((repo / es.STORE_REL).glob("*.webp"))
    assert len(blobs) == 2
    for x in rows:
        assert x["pixels_identical"] is True
        for s in x["store"]:
            assert _sha(repo / es.STORE_REL / f"{s}.webp") == s


def test_migrate_is_append_only_and_idempotent(repo):
    assert _migrate(repo).returncode == 0
    first = (repo / em.MAP_REL).read_text()
    assert _migrate(repo).returncode == 0
    assert (repo / em.MAP_REL).read_text() == first


def test_unstorable_image_stops_everything(repo):
    bad = ".context/reviews/evidence/T-3/deep.png"
    p = repo / bad
    p.parent.mkdir(parents=True)
    Image.new("I;16", (8, 8), 300).save(p)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "16-bit")
    r = _migrate(repo)
    assert r.returncode != 0
    assert "deep.png" in (r.stdout + r.stderr)
    for rel in (A, B, C, bad):
        assert (repo / rel).exists()                      # nothing removed
    assert not (repo / em.MAP_REL).exists()


def test_dirty_evidence_is_refused(repo):
    (repo / A).write_bytes(_png(seed=9))                  # working tree differs from HEAD
    r = _migrate(repo)
    assert r.returncode != 0
    assert (repo / B).exists()


# --- following the mapping ------------------------------------------------------------------

def test_mapping_gives_old_hash_and_existence(repo):
    old = _sha(repo / A)
    assert _migrate(repo).returncode == 0
    assert em.mapped(repo, A) is not None
    assert em.hash_path(repo, A) == old
    assert em.mapped(repo, ".context/reviews/evidence/T-9/never.png") is None


def test_tampered_store_blob_breaks_the_mapping(repo):
    assert _migrate(repo).returncode == 0
    row = em.mapped(repo, C)
    blob = repo / es.STORE_REL / f"{row['store'][0]}.webp"
    blob.write_bytes(blob.read_bytes()[:-4] + b"\0\0\0\0")
    em.clear_cache()
    assert em.mapped(repo, C) is None


def test_ledger_evidence_checks_follow_the_mapping(repo):
    old = {rel: _sha(repo / rel) for rel in (A, C)}
    assert vl._evidence_fault(repo, A) == ""
    assert _migrate(repo).returncode == 0
    em.clear_cache()
    for rel in (A, C):
        assert vl._evidence_fault(repo, rel) == "", rel
        assert vl._evidence_hash(repo, rel) == old[rel]
    assert "does not exist" in vl._evidence_fault(repo, ".context/reviews/evidence/T-1/gone.png")


def test_ledger_directory_hash_follows_the_mapping(repo):
    d = ".context/reviews/evidence/T-1"
    before = vl._evidence_hash(repo, d)
    assert before == vl._hash_path((repo / d).resolve())  # same hash the ledger always recorded
    assert _migrate(repo).returncode == 0
    em.clear_cache()
    assert vl._evidence_hash(repo, d) == before


def test_vote_checker_reads_a_migrated_image(repo):
    orig = (repo / C).read_bytes()
    assert _migrate(repo).returncode == 0
    em.clear_cache()
    data, where = vc.read_cited(repo, "", C)
    assert data == orig, where


def test_vote_checker_falls_back_to_store_pixels_without_the_git_blob(repo):
    orig = (repo / C).read_bytes()
    assert _migrate(repo).returncode == 0
    em.clear_cache()
    row = em.mapped(repo, C)
    data = em.read_bytes(repo, dict(row, old_blob="0" * 40))
    assert data is not None and _pixels(data) == _pixels(orig)


def test_seat_copy_path_follows_the_mapping(repo):
    name = "shot-judge-t-1-r1-abcdef123456.png"
    rel = f".context/reviews/evidence/T-1/{name}"
    (repo / rel).write_bytes(_png(seed=11))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seat copy")
    assert vc.seat_copy_path(name, "T-1", repo) == rel
    assert _migrate(repo).returncode == 0
    em.clear_cache()
    assert not (repo / rel).exists()
    assert vc.seat_copy_path(name, "T-1", repo) == rel


def test_tall_image_is_segmented_and_reassembles(repo):
    tall = ".context/reviews/evidence/T-4/tall.png"
    p = repo / tall
    p.parent.mkdir(parents=True)
    p.write_bytes(_png(6, es.MAX_SIDE + 50, seed=2))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "tall")
    orig = p.read_bytes()
    assert _migrate(repo).returncode == 0
    em.clear_cache()
    row = em.mapped(repo, tall)
    assert len(row["store"]) == 2
    data = em.read_bytes(repo, dict(row, old_blob="0" * 40))
    assert _pixels(data) == _pixels(orig)


def test_ledger_cited_directory_that_migration_emptied_still_verifies(repo):
    """git keeps no empty directory: a cited directory whose files all migrated is gone in a
    fresh clone, and must still exist and hash as before through the mapping."""
    d = ".context/reviews/evidence/T-2"                    # holds only C
    before = vl._evidence_hash(repo, d)
    assert before == vl._hash_path((repo / d).resolve())
    assert _migrate(repo).returncode == 0
    em.clear_cache()
    assert not (repo / d).exists()
    assert vl._evidence_fault(repo, d) == ""
    assert vl._evidence_hash(repo, d) == before
    assert vl._evidence_fault(repo, ".context/reviews/evidence/T-8") != ""


def test_ledger_without_mapping_follow_refuses_a_migrated_file(repo):
    """Control: the mapping is what keeps the row verifying; with no mapping file the
    same removed path is refused."""
    assert _migrate(repo).returncode == 0
    (repo / em.MAP_REL).unlink()
    em.clear_cache()
    assert "does not exist" in vl._evidence_fault(repo, A)
    assert vl._evidence_hash(repo, A) == ""


def test_stage_dry_run_then_real_run_reuses_and_reverifies(repo, tmp_path):
    stage = tmp_path / "stage"
    r = _migrate(repo, "--dry-run", "--stage", str(stage))
    assert r.returncode == 0, r.stdout + r.stderr
    staged = [json.loads(x) for x in (stage / em.STAGE_RESULTS).read_text().splitlines()]
    assert len(staged) == 2 and all(x["ok"] for x in staged)
    assert not (repo / es.STORE_REL).exists()              # dry run: repo untouched
    # a second dry run resumes from the stage and agrees
    assert _migrate(repo, "--dry-run", "--stage", str(stage)).returncode == 0
    # tamper one staged blob: the real run must not trust it, and re-encodes that image
    victim = stage / es.STORE_REL / f"{staged[0]['store'][0]}.webp"
    victim.write_bytes(b"not a webp")
    r = _migrate(repo, "--stage", str(stage))
    assert r.returncode == 0, r.stdout + r.stderr
    em.clear_cache()
    for rel in (A, B, C):
        assert em.mapped(repo, rel) is not None
    for f in (repo / es.STORE_REL).glob("*.webp"):
        assert _sha(f) == f.stem


def test_stage_inside_the_repo_is_refused(repo):
    r = _migrate(repo, "--dry-run", "--stage", str(repo / "stage"))
    assert r.returncode == 2 and "outside the repository" in r.stdout
