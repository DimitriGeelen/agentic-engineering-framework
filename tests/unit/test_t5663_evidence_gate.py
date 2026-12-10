"""T-5663: lib/evidence_gate.py — new review evidence must be in the store format and under a
per-file cap; weekly volume is reported; files committed before the gate are grandfathered by
commit ancestry (T-5657 slice 3)."""

from __future__ import annotations

import hashlib
import io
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

GATE = ROOT / "lib" / "evidence_gate.py"


def _git(repo: Path, *args: str, env=None) -> str:
    e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
             GIT_COMMITTER_EMAIL="t@t")
    e.pop("GIT_INDEX_FILE", None)
    e.pop("GIT_DIR", None)
    if env:
        e.update(env)
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, env=e).stdout.strip()


def _png(w=40, h=30, seed=0) -> bytes:
    im = Image.new("RGB", (w, h))
    im.putdata([((x + seed) % 256, (y * 3 + seed) % 256, (x * y) % 256)
                for y in range(h) for x in range(w)])
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    (r / ".context/reviews").mkdir(parents=True)
    (r / ".context/reviews/verdicts.jsonl").write_text("{}\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "init")
    return r


def _commit(repo: Path, msg="c", date=None):
    _git(repo, "add", "-A")
    env = {"GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": date} if date else None
    _git(repo, "commit", "-q", "-m", msg, env=env)


def _arm(repo: Path):
    assert eg.main(["arm", "--root", str(repo)]) == 0
    _commit(repo, "arm the gate")


def _run(repo: Path, mode: str, *extra: str):
    return subprocess.run([sys.executable, str(GATE), mode, "--root", str(repo), *extra],
                          capture_output=True, text=True, cwd=repo,
                          env={k: v for k, v in os.environ.items()
                               if k not in ("GIT_INDEX_FILE", "GIT_DIR")
                               and not k.startswith("FW_EVIDENCE_")})


# --- the one decision ---------------------------------------------------------------------

def test_png_under_reviews_is_refused():
    why = eg.refusal(".context/reviews/evidence/T-1/AC1.png", _png(), new_path=True, cap_bytes=10**7)
    assert why and "store format" in why


def test_png_bytes_under_another_name_are_refused():
    why = eg.refusal(".context/reviews/evidence/T-1/notes.txt", _png(), new_path=True,
                     cap_bytes=10**7)
    assert why and "image" in why


def test_store_blob_is_accepted(tmp_path):
    (sha, path), = es.put(_png(), root=tmp_path)
    rel = f"{es.STORE_REL}/{sha}.webp"
    assert eg.refusal(rel, path.read_bytes(), new_path=True, cap_bytes=10**7) is None


def test_store_blob_with_wrong_name_is_refused(tmp_path):
    (sha, path), = es.put(_png(), root=tmp_path)
    wrong = "0" * 64
    why = eg.refusal(f"{es.STORE_REL}/{wrong}.webp", path.read_bytes(), new_path=True,
                     cap_bytes=10**7)
    assert why and "sha256" in why


def test_oversize_new_blob_is_refused(tmp_path):
    (sha, path), = es.put(_png(200, 200), root=tmp_path)
    data = path.read_bytes()
    why = eg.refusal(f"{es.STORE_REL}/{sha}.webp", data, new_path=True, cap_bytes=len(data) - 1)
    assert why and "cap" in why


def test_cap_applies_only_to_new_paths():
    big = b"x" * 1000
    assert eg.refusal(".context/reviews/verdicts.jsonl", big, new_path=False, cap_bytes=10) is None
    assert eg.refusal(".context/reviews/new.jsonl", big, new_path=True, cap_bytes=10)


def test_outside_reviews_is_not_this_gates_business():
    assert eg.refusal("docs/shot.png", _png(), new_path=True, cap_bytes=10) is None


# --- staged mode (pre-commit) -------------------------------------------------------------

def test_staged_new_png_refused(repo):
    _arm(repo)
    p = repo / ".context/reviews/evidence/T-9/AC1.png"
    p.parent.mkdir(parents=True)
    p.write_bytes(_png())
    _git(repo, "add", "-A")
    r = _run(repo, "scan-staged")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "AC1.png" in r.stdout


def test_staged_store_blob_accepted(repo):
    _arm(repo)
    es.put(_png(), root=repo)
    _git(repo, "add", "-A")
    r = _run(repo, "scan-staged")
    assert r.returncode == 0, r.stdout + r.stderr


def test_staged_oversize_blob_refused(repo):
    _arm(repo)
    es.put(_png(300, 300, seed=5), root=repo)
    _git(repo, "add", "-A")
    r = subprocess.run([sys.executable, str(GATE), "scan-staged", "--root", str(repo)],
                       capture_output=True, text=True, cwd=repo,
                       env=dict({k: v for k, v in os.environ.items()
                                 if k not in ("GIT_INDEX_FILE", "GIT_DIR")},
                                FW_EVIDENCE_FILE_CAP_MB="0.0001"))
    assert r.returncode == 1, r.stdout + r.stderr
    assert "cap" in r.stdout


def test_staged_old_files_untouched_do_not_block(repo):
    old = repo / ".context/reviews/evidence/T-1/old.png"
    old.parent.mkdir(parents=True)
    old.write_bytes(_png())
    _commit(repo, "old evidence before the gate")
    _arm(repo)
    (repo / ".context/reviews/verdicts.jsonl").write_text("{}\n{}\n")
    _git(repo, "add", "-A")
    assert _run(repo, "scan-staged").returncode == 0


def test_staged_deletion_of_old_png_passes(repo):
    old = repo / ".context/reviews/evidence/T-1/old.png"
    old.parent.mkdir(parents=True)
    old.write_bytes(_png())
    _commit(repo, "old")
    _arm(repo)
    _git(repo, "rm", "-q", str(old.relative_to(repo)))
    assert _run(repo, "scan-staged").returncode == 0


# --- tree mode (audit) --------------------------------------------------------------------

def test_tree_grandfathers_files_in_the_baseline(repo):
    old = repo / ".context/reviews/evidence/T-1/old.png"
    old.parent.mkdir(parents=True)
    old.write_bytes(_png())
    _commit(repo, "old")
    _arm(repo)
    r = _run(repo, "audit")
    assert r.returncode == 0, r.stdout + r.stderr


def test_tree_refuses_png_committed_after_the_baseline(repo):
    _arm(repo)
    p = repo / ".context/reviews/evidence/T-2/new.png"
    p.parent.mkdir(parents=True)
    p.write_bytes(_png(seed=3))
    _commit(repo, "slipped past with --no-verify")
    r = _run(repo, "audit")
    assert r.returncode == 2, r.stdout + r.stderr
    assert "FAIL" in r.stdout and "new.png" in r.stdout


def test_tree_grandfathering_is_by_ancestry_not_date(repo):
    """A PNG on a side branch dated BEFORE the baseline, merged after it, is not grandfathered:
    it is not in the baseline commit's tree."""
    base = _git(repo, "rev-parse", "HEAD")
    _git(repo, "checkout", "-q", "-b", "side")
    p = repo / ".context/reviews/evidence/T-3/side.png"
    p.parent.mkdir(parents=True)
    p.write_bytes(_png(seed=7))
    _commit(repo, "old-dated", date="2020-01-01T00:00:00+00:00")
    _git(repo, "checkout", "-q", "main")
    assert _git(repo, "rev-parse", "HEAD") == base
    _arm(repo)
    _git(repo, "merge", "-q", "--no-ff", "-m", "merge side", "side")
    r = _run(repo, "audit")
    assert r.returncode == 2, r.stdout
    assert "side.png" in r.stdout


def test_tree_modified_grandfathered_png_is_refused(repo):
    old = repo / ".context/reviews/evidence/T-1/old.png"
    old.parent.mkdir(parents=True)
    old.write_bytes(_png())
    _commit(repo, "old")
    _arm(repo)
    old.write_bytes(_png(seed=9))
    _commit(repo, "rewrote evidence")
    assert _run(repo, "audit").returncode == 2


def test_no_baseline_is_a_warning_not_silence(repo):
    old = repo / ".context/reviews/evidence/T-1/old.png"
    old.parent.mkdir(parents=True)
    old.write_bytes(_png())
    _commit(repo, "old")
    r = _run(repo, "audit")
    assert r.returncode == 1, r.stdout
    assert "baseline" in r.stdout


def test_baseline_not_an_ancestor_fails(repo):
    _arm(repo)
    (repo / eg.BASELINE_REL).write_text("0" * 40 + "\n")
    _commit(repo, "bogus baseline")
    r = _run(repo, "audit")
    assert r.returncode == 2
    assert "ancestor" in r.stdout


def test_arm_refuses_to_move_an_existing_baseline(repo):
    _arm(repo)
    assert eg.main(["arm", "--root", str(repo)]) != 0


# --- weekly report ------------------------------------------------------------------------

def test_weekly_report_and_budget_warn(repo):
    _arm(repo)
    for i in range(3):
        es.put(_png(120, 120, seed=20 + i), root=repo)
    _commit(repo, "store blobs")
    r = _run(repo, "audit")
    assert r.returncode == 0, r.stdout
    assert any(line.startswith("WEEK ") for line in r.stdout.splitlines())
    r2 = subprocess.run([sys.executable, str(GATE), "audit", "--root", str(repo)],
                        capture_output=True, text=True, cwd=repo,
                        env=dict({k: v for k, v in os.environ.items()
                                  if k not in ("GIT_INDEX_FILE", "GIT_DIR")},
                                 FW_EVIDENCE_WEEKLY_BUDGET_MB="0.00001"))
    assert r2.returncode == 1, r2.stdout
    assert "WARN" in r2.stdout and "budget" in r2.stdout


def test_weekly_report_counts_bytes_per_iso_week(repo):
    _arm(repo)
    p = repo / ".context/reviews/evidence/T-4/a.md"
    p.parent.mkdir(parents=True)
    p.write_text("x" * 1000)
    _commit(repo, "w", date="2026-12-07T10:00:00+00:00")   # Monday of 2026-W50
    weeks = eg.weekly(repo)
    assert weeks.get("2026-W50", (0, 0))[0] >= 1000
