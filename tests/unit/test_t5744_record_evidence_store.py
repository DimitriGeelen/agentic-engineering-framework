"""T-5744 — a verdict row may only cite evidence the commit gate accepts.

Origin: 832-Workflow-designer, be.116 (msg 5a0ae2ea). A seat followed the judge brief, copied
PNGs into .context/reviews/evidence/<T>/ and recorded a row citing them; the evidence commit was
refused by the store gate (lib/evidence_gate.py, T-5662); the row was committed anyway with a
later retry, and its evidence path no longer existed, so their pre-push audit refused every push.

The fix keeps such a row from ever being written: `record` refuses an image under
.context/reviews/ that the gate would refuse, and names `store-evidence`, which puts the image
into the store and prints the blob path to cite.
"""
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from lib import verdict_ledger as vl  # noqa: E402
import test_t3579_verdict_ledger as base  # noqa: E402
# Fixtures from the T-3579 harness (registered dispatch, producer commit, hermetic env).
from test_t3579_verdict_ledger import root, _worker_attributed_reviewer  # noqa: E402,F401
from _review_runtime import hermetic_review_env  # noqa: E402,F401

PIL = pytest.importorskip("PIL.Image")


def _png(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    PIL.new("RGB", (8, 8), (200, 30, 30)).save(buf, format="PNG")
    path.write_bytes(buf.getvalue())
    return path


def _store_evidence(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "lib" / "verdict_ledger.py"),
                           "store-evidence", *args], cwd=root, capture_output=True, text=True,
                          env={**os.environ, "PROJECT_ROOT": str(root)})


def test_record_refuses_a_png_copy_under_reviews_evidence(root):
    """832's sequence, step 1: the seat cites its own PNG copy, as the old brief said."""
    base._task(root, base.TASTE)
    base._produce(root)
    copy = f".context/reviews/evidence/{base.TASK}/designer@1920-rv-1.png"
    _png(root / copy)
    with pytest.raises(vl.VerdictRefused, match="store-evidence"):
        base._rec(root, evidence=["evidence.md", copy])
    assert not base._lines(root, vl.VERDICTS), "no row may be written"


def test_record_refuses_on_a_non_green_too(root):
    """The commit is refused whatever the outcome, so the row is refused whatever the outcome."""
    base._task(root, base.TASTE)
    base._produce(root)
    copy = f".context/reviews/evidence/{base.TASK}/shot-rv-1.png"
    _png(root / copy)
    with pytest.raises(vl.VerdictRefused, match="store-evidence"):
        base._rec(root, outcome="amber", guidance="see the shot", evidence=[copy])


def test_record_accepts_the_store_blob_that_store_evidence_prints(root):
    """832's sequence, step 3, done right the first time: store the image, cite the blob."""
    base._task(root, base.TASTE)
    base._produce(root)
    src = _png(root / ".context/visual" / base.TASK / "designer@1920.png")
    out = _store_evidence(root, str(src))
    assert out.returncode == 0, out.stderr
    blobs = out.stdout.split()
    assert blobs and all(b.startswith(".context/reviews/evidence/blobs/") and b.endswith(".webp")
                         for b in blobs)
    assert all((root / b).is_file() for b in blobs)
    base._rec(root, evidence=["evidence.md", *blobs])
    assert base._lines(root, vl.VERDICTS)[-1]["evidence"] == ["evidence.md", *blobs]


def test_record_still_accepts_an_image_outside_reviews(root):
    """The gate covers .context/reviews/ only; the rule must not reach further."""
    base._task(root, base.TASTE)
    base._produce(root)
    src = _png(root / ".context/visual" / base.TASK / "page.png")
    base._rec(root, evidence=["evidence.md", str(src.relative_to(root))])


def test_store_evidence_refuses_a_missing_or_non_image_file(root):
    (root / "notes.md").write_text("not an image\n")
    for arg in ("notes.md", "does-not-exist.png"):
        out = _store_evidence(root, arg)
        assert out.returncode != 0, arg
        assert out.stdout.strip() == "", arg


def test_brief_no_longer_tells_seats_to_cp_a_screenshot():
    src = (ROOT / "lib" / "reviewer" / "judge_cli.py").read_text(encoding="utf-8")
    assert "Copy (`cp`) any" not in src
    assert "{fw} store-evidence <file>" in src      # T-5854: fw is the seat's absolute launcher
