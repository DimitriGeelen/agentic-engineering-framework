"""T-5724: reference-aware screenshot sweep (lib/evidence_sweep.py), in a fixture tree."""

import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lib import evidence_sweep as es  # noqa: E402

NOW = time.time()
DAY = 86400


def _iso(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _task(root, tid, *, closed_days_ago=None):
    sub = "active" if closed_days_ago is None else "completed"
    d = root / ".tasks" / sub
    d.mkdir(parents=True, exist_ok=True)
    fin = "" if closed_days_ago is None else _iso(NOW - closed_days_ago * DAY)
    (d / f"{tid}-x.md").write_text(f"---\nid: {tid}\ndate_finished: {fin}\n---\n# {tid}\n")


def _shot(root, scope, tid, name, data=None):
    p = root / scope / tid / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if data is not None else f"{tid}/{name}".encode())
    return p


def _ledger(root, name, rows):
    p = root / ".context/reviews" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def _blob(root, data):
    sha = hashlib.sha256(data).hexdigest()
    p = root / es.STORE_REL / f"{sha}.webp"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return sha, p


def _run(root, **kw):
    return es.sweep(root, grace=14, now=NOW, **kw)


def test_cited_by_path_kept_uncited_deleted_and_logged(tmp_path):
    _task(tmp_path, "T-1", closed_days_ago=30)
    cited = _shot(tmp_path, ".context/visual", "T-1", "cited.png")
    loose = _shot(tmp_path, ".context/visual", "T-1", "loose.png")
    work = _shot(tmp_path, ".context/working/judge-evidence", "T-1", "copy.png")
    _ledger(tmp_path, "verdicts.jsonl", [{"task": "T-1", "evidence": [".context/visual/T-1/cited.png"]}])
    rep = _run(tmp_path, apply=True)
    assert cited.exists()
    assert not loose.exists() and not work.exists()
    assert rep["deleted"] == 2
    log = [json.loads(x) for x in (tmp_path / es.LOG_REL).read_text().splitlines()]
    assert {r["path"] for r in log} == {".context/visual/T-1/loose.png",
                                       ".context/working/judge-evidence/T-1/copy.png"}
    assert all(set(r) == {"path", "size", "sha256", "task", "ts"} for r in log)
    assert log[0]["sha256"] == hashlib.sha256(b"T-1/loose.png").hexdigest()


def test_cited_by_directory_kept_cited_by_sha_only_deleted(tmp_path):
    # T-5727: was test_cited_by_sha_and_by_directory_kept, which asserted the old rule (a SHA-256
    # match alone keeps a file). A raw file cited only by its hash is now deleted.
    _task(tmp_path, "T-2", closed_days_ago=30)
    _task(tmp_path, "T-3", closed_days_ago=30)
    by_sha = _shot(tmp_path, ".context/visual", "T-2", "a.png", b"same-bytes")
    in_dir = _shot(tmp_path, ".context/working/judge-evidence", "T-3", "b.png")
    _ledger(tmp_path, "review-runs.jsonl",
            [{"task": "T-9", "ts": _iso(NOW - 40 * DAY),
              "captures": [{"sha256": hashlib.sha256(b"same-bytes").hexdigest()}]}])
    _ledger(tmp_path, "verdicts.jsonl", [{"task": "T-3", "evidence": [".context/working/judge-evidence/T-3/"]}])
    rep = _run(tmp_path, apply=True)
    assert in_dir.exists()
    assert not by_sha.exists()
    assert rep["deleted"] == 1


def test_bare_scope_root_in_prose_is_not_a_citation(tmp_path):
    _task(tmp_path, "T-4", closed_days_ago=30)
    f = _shot(tmp_path, ".context/visual", "T-4", "a.png")
    _ledger(tmp_path, "verdicts.jsonl", [{"task": "T-8", "guidance": "screens live in .context/visual and so on"}])
    _run(tmp_path, apply=True)
    assert not f.exists()


def test_open_task_kept(tmp_path):
    _task(tmp_path, "T-5")
    f = _shot(tmp_path, ".context/visual", "T-5", "a.png")
    rep = _run(tmp_path, apply=True)
    assert f.exists() and rep["kept_by_reason"] == {"task is active": 1}


def test_unknown_task_kept(tmp_path):
    f = _shot(tmp_path, ".context/visual", "T-55", "a.png")
    _run(tmp_path, apply=True)
    assert f.exists()


def test_within_grace_kept(tmp_path):
    _task(tmp_path, "T-6", closed_days_ago=3)
    f = _shot(tmp_path, ".context/visual", "T-6", "a.png")
    rep = _run(tmp_path, apply=True)
    assert f.exists() and rep["deleted"] == 0


def test_failing_blob_reverify_skips_task(tmp_path):
    _task(tmp_path, "T-7", closed_days_ago=30)
    _task(tmp_path, "T-17", closed_days_ago=30)
    f = _shot(tmp_path, ".context/visual", "T-7", "a.png")
    g = _shot(tmp_path, ".context/visual", "T-17", "a.png")
    sha, blob = _blob(tmp_path, b"blob-bytes")
    blob.write_bytes(b"tampered")
    _ledger(tmp_path, "verdicts.jsonl",
            [{"task": "T-7", "evidence": [f"{es.STORE_REL}/{sha}.webp"]}])
    rep = _run(tmp_path, apply=True)
    assert f.exists(), "a task whose cited blob fails re-verify must be skipped whole"
    assert "T-7" in rep["skipped_tasks"] and "does not hash" in rep["skipped_tasks"]["T-7"]
    assert not g.exists(), "other tasks are still swept"


def test_missing_mapped_blob_skips_task(tmp_path):
    _task(tmp_path, "T-8", closed_days_ago=30)
    f = _shot(tmp_path, ".context/visual", "T-8", "a.png")
    old = ".context/reviews/evidence/T-8/a.png"
    _ledger(tmp_path, "evidence/migration-map.jsonl", [{"old_path": old, "store": ["ab" * 32]}])
    _ledger(tmp_path, "verdicts.jsonl", [{"task": "T-8", "evidence": [old]}])
    rep = _run(tmp_path, apply=True)
    assert f.exists() and "missing" in rep["skipped_tasks"]["T-8"]


def test_good_blob_does_not_block(tmp_path):
    _task(tmp_path, "T-10", closed_days_ago=30)
    f = _shot(tmp_path, ".context/visual", "T-10", "a.png")
    sha, _ = _blob(tmp_path, b"fine")
    _ledger(tmp_path, "verdicts.jsonl", [{"task": "T-10", "evidence": [f"{es.STORE_REL}/{sha}.webp"]}])
    _run(tmp_path, apply=True)
    assert not f.exists()


def test_in_flight_dispatch_keeps_task(tmp_path):
    _task(tmp_path, "T-11", closed_days_ago=30)
    _task(tmp_path, "T-12", closed_days_ago=30)
    f = _shot(tmp_path, ".context/visual", "T-11", "a.png")
    g = _shot(tmp_path, ".context/visual", "T-12", "a.png")
    _ledger(tmp_path, "review-dispatches.jsonl", [
        {"task": "T-11", "dispatch_id": "d-open", "complete_by": NOW + 600},
        {"task": "T-12", "dispatch_id": "d-done", "complete_by": NOW + 600}])
    _ledger(tmp_path, "review-completions.jsonl", [{"kind": "completion", "dispatch_id": "d-done"}])
    rep = _run(tmp_path, apply=True)
    assert f.exists() and "T-11" in rep["skipped_tasks"]
    assert not g.exists()


def test_recent_run_keeps_task(tmp_path):
    _task(tmp_path, "T-13", closed_days_ago=30)
    f = _shot(tmp_path, ".context/visual", "T-13", "a.png")
    _ledger(tmp_path, "review-runs.jsonl", [{"task": "T-13", "run_id": "r1", "ts": _iso(NOW - 60)}])
    _run(tmp_path, apply=True)
    assert f.exists()


def test_dry_run_changes_nothing_and_reviews_untouched(tmp_path):
    _task(tmp_path, "T-14", closed_days_ago=30)
    f = _shot(tmp_path, ".context/visual", "T-14", "a.png")
    ev = tmp_path / ".context/reviews/evidence/T-14/a.png"
    ev.parent.mkdir(parents=True)
    ev.write_bytes(b"x")
    rep = _run(tmp_path)
    assert rep["mode"] == "dry-run" and rep["deleted"] == 1 and f.exists()
    assert not (tmp_path / es.LOG_REL).exists()
    _run(tmp_path, apply=True)
    assert not f.exists() and ev.exists()


def test_grace_key_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("FW_EVIDENCE_SWEEP_GRACE_DAYS", "40")
    assert es.grace_days(tmp_path) == 40
    monkeypatch.setenv("FW_EVIDENCE_SWEEP_GRACE_DAYS", "junk")
    assert es.grace_days(tmp_path) == es.GRACE_DEFAULT


def test_cli_default_is_dry_run(tmp_path, capsys):
    _task(tmp_path, "T-15", closed_days_ago=30)
    f = _shot(tmp_path, ".context/visual", "T-15", "a.png")
    assert es.main(["--root", str(tmp_path)]) == 0
    assert f.exists() and "would delete: 1 files" in capsys.readouterr().out
