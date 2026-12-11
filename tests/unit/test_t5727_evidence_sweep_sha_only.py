"""T-5727: a raw capture cited by a ledger only through its SHA-256 is deleted by the sweep, and
what lib/verdict_ledger.py verifies is unchanged; a raw capture a row cites by path is kept.

The fixture is a git repository with committed ledgers. Two observations are taken before and
after one real sweep and must be identical:

1. `verdict_ledger.audit(root)` — the full audit output and exit code;
2. the evidence checks a green row goes through, called directly, because the fixture rows have
   no signed dispatch and the audit stops at that fault before it reaches evidence:
   `_evidence_fault` and `_evidence_hash` for every `evidence` path, and `_visual_fault` for the
   run's shots against the row's cited hashes.

A control deletes a path-cited file and shows the same probe does change, so an identical result
is evidence and not a probe that cannot see anything.
"""

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lib import evidence_sweep as es  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402

NOW = time.time()
DAY = 86400


def _iso(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _w(root, rel, data):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def _git(root, *a):
    subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True)


def _fixture(root: Path):
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.invalid")
    _git(root, "config", "user.name", "fixture")
    fin = _iso(NOW - 30 * DAY)
    _w(root, ".tasks/completed/T-20-x.md", f"---\nid: T-20\ndate_finished: {fin}\n---\n# T-20\n".encode())
    a, b, k = b"shot-1024-bytes", b"shot-1440-bytes", b"kept-by-path"
    raw = {
        "a": _w(root, ".context/visual/T-20/home@1024.png", a),
        "b": _w(root, ".context/visual/T-20/home@1440.png", b),
        "w": _w(root, ".context/working/judge-evidence/T-20/01-home.png", a),
        "k": _w(root, ".context/visual/T-20/kept.png", k),
    }
    frozen_a = ".context/reviews/evidence/T-20/home@1024.png"
    frozen_b = ".context/reviews/evidence/T-20/home@1440.png"
    _w(root, frozen_a, a)
    _w(root, frozen_b, b)
    kept_rel = ".context/visual/T-20/kept.png"
    rows = [
        {"id": "V-1", "task": "T-20", "ac": 1, "outcome": "green",
         "evidence": [frozen_a, frozen_b],
         "evidence_sha256": {frozen_a: _sha(a), frozen_b: _sha(b)}},
        {"id": "V-2", "task": "T-20", "ac": 2, "outcome": "green",
         "evidence": [kept_rel], "evidence_sha256": {kept_rel: _sha(k)}},
    ]
    run = {"kind": "run", "run_id": "R-1", "task": "T-20", "ts": _iso(NOW - 30 * DAY),
           "captures": [{"page": "/", "ok": True, "sha256": _sha(a)}],
           "visual": {"widths": [1024, 1440], "problems": [],
                      "shots": [{"state": "home", "width": 1024, "sha256": _sha(a)},
                                {"state": "home", "width": 1440, "sha256": _sha(b)}]}}
    rv = root / ".context/reviews"
    (rv / "verdicts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (rv / "review-runs.jsonl").write_text(json.dumps(run) + "\n")
    _git(root, "add", ".tasks", ".context/reviews")
    _git(root, "commit", "-q", "-m", "fixture")
    return raw, rows, run


def _observe(root: Path, rows, run):
    code, lines = vl.audit(root)
    probes = []
    for r in rows:
        for e in r["evidence"]:
            probes.append((r["id"], e, vl._evidence_fault(root, e), vl._evidence_hash(root, e)))
    probes.append(("visual", vl._visual_fault(run["visual"], set(rows[0]["evidence_sha256"].values()))))
    return code, lines, probes


def test_sha_only_raw_deleted_audit_identical(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    raw, rows, run = _fixture(tmp_path)
    before = _observe(tmp_path, rows, run)
    assert before[2][-1] == ("visual", None), "the fixture's visual record must pass"
    assert all(p[2] == "" for p in before[2][:-1]), "every evidence path must exist before"

    rep = es.sweep(tmp_path, apply=True, grace=14, now=NOW)

    assert not raw["a"].exists() and not raw["b"].exists() and not raw["w"].exists(), \
        "raw files cited only by SHA-256 are deleted"
    assert raw["k"].exists(), "a raw file a row cites by path is kept"
    assert rep["deleted"] == 3 and rep["kept_by_reason"] == {"cited by a review ledger": 1}
    assert (tmp_path / ".context/reviews/evidence/T-20/home@1024.png").exists()
    after = _observe(tmp_path, rows, run)
    assert after == before


def test_control_probe_sees_a_deleted_path_cited_file(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    raw, rows, run = _fixture(tmp_path)
    before = _observe(tmp_path, rows, run)
    raw["k"].unlink()
    after = _observe(tmp_path, rows, run)
    assert after[2] != before[2], "the probe must notice a missing path-cited file"
