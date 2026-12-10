"""T-5694: the seat attach-cap refusal (T-5686) also counts the judge's own page captures.

T-4458 (2026-12-10): 11 judge-captured pages, stored as 37 screenshot segments, plus 12 checklist
shots. The ledger needs every seat to cite a verified screenshot of every required page, but
`_seat_image_overflow` counted only checklist segments and criterion-cited images, so the dry run
still planned a dispatch and the third rung-5 panel was spent on evidence no seat received.
Now: a dry run counts each planned page as at least one image; a real run counts the stored
segments of each capture, after capture and before any seat. Element crops (T-5541) are extra
evidence and never counted.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import review_seat_evidence  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from t3580_judge_cli_test import NOCAP, TID, repo  # noqa: E402,F401
from t4214_visual_evidence_test import RENDER, _render_task  # noqa: E402

CAP = review_seat_evidence.MAX_ATTACHED
PAGES = [f"/p{i}" for i in range(11)]
RENDER_C = {"ac_index": 1, "render": True, "raw_body": RENDER, "body": RENDER}
PAGE_C = {"ac_index": 2, "render": False, "page": True, "raw_body": "The /p0 page lists rows.",
          "body": "The /p0 page lists rows."}


def _segs(n: int, tag: str) -> list[dict]:
    return [{"sha256": f"{tag}{i:03d}", "path": f".context/reviews/evidence/blobs/{tag}{i:03d}.webp",
             "top": i * 1000, "bottom": (i + 1) * 1000} for i in range(n)]


def _shots(n: int) -> list[dict]:
    return [{"state": f"s{i}", "width": 1024, "path": f".context/visual/{TID}/s{i}@1024.png",
             "sha256": "ab" * 32} for i in range(n)]


def _capture(page: str, n: int, ok: bool = True) -> dict:
    if not ok:
        return {"page": page, "ok": False, "sha256": "", "path": "", "error": "timeout"}
    segs = _segs(n, page.strip("/") + "-")
    return {"page": page, "ok": True, "sha256": segs[0]["sha256"], "path": segs[0]["path"],
            "segments": segs, "error": ""}


def _evidence(pages, shots, captures=(), crops=()) -> dict:
    captures = list(captures)
    return {"needed": True, "pages": list(pages), "error": "", "captures": captures,
            "shots": [s["path"] for c in captures if c["ok"] for s in c.get("segments") or []],
            "partial": [c["page"] for c in captures if not c["ok"]], "crops": list(crops),
            "visual": {"widths": [1024], "shots": shots, "problems": []}}


# T-4458's real-run shape: 11 pages stored as 37 segments (3 + 3 + ... + 4).
T4458_CAPTURES = [_capture(p, 3 if i < 7 else 4) for i, p in enumerate(PAGES)]


# ── the counting helper ──────────────────────────────────────────────────────────────────────

def test_dry_run_counts_each_planned_page_as_one_image():
    msg = judge_cli._seat_image_overflow(_evidence(PAGES, _shots(12)), [RENDER_C])
    assert msg.startswith("evidence over the seat attach cap — nothing dispatched")
    assert "AC#1 needs 23 images" in msg
    assert "12 checklist segments" in msg and "0 cited by the criterion" in msg
    assert "11 page captures" in msg


def test_real_run_counts_stored_segments_of_each_capture():
    assert sum(len(c["segments"]) for c in T4458_CAPTURES) == 37
    msg = judge_cli._seat_image_overflow(_evidence(PAGES, _shots(12), T4458_CAPTURES), [RENDER_C])
    assert "AC#1 needs 49 images" in msg and "37 page captures" in msg
    assert "/p7: 4 segments" in msg


def test_refusal_names_both_remedies():
    msg = judge_cli._seat_image_overflow(_evidence(PAGES, _shots(12)), [RENDER_C])
    assert "crop step" in msg and "T-4958" in msg
    assert "fewer pages" in msg


def test_page_criterion_counts_its_pages_but_not_the_checklist():
    many = [f"/q{i}" for i in range(CAP + 1)]
    msg = judge_cli._seat_image_overflow(_evidence(many, []), [PAGE_C])
    assert "AC#2 needs 21 images" in msg and "21 page captures" in msg
    # the ledger needs the checklist only for a render green
    assert judge_cli._seat_image_overflow(_evidence(["/p0"], _shots(30)), [PAGE_C]) == ""


def test_element_crops_are_not_counted():
    crops = [{"key": "/p0", "target": "x", "error": "",
              "paths": [s["path"] for s in _segs(30, "crop-")]}]
    assert judge_cli._seat_image_overflow(_evidence(PAGES[:2], _shots(6), crops=crops),
                                          [RENDER_C]) == ""


def test_failed_capture_is_not_counted():
    caps = [_capture("/p0", 2), _capture("/p1", 0, ok=False)]
    assert judge_cli._seat_image_overflow(_evidence(["/p0", "/p1"], _shots(18), caps),
                                          [RENDER_C]) == ""
    caps = [_capture("/p0", 3), _capture("/p1", 0, ok=False)]
    assert "nothing dispatched" in judge_cli._seat_image_overflow(
        _evidence(["/p0", "/p1"], _shots(18), caps), [RENDER_C])


def test_under_the_cap_is_unchanged():
    assert judge_cli._seat_image_overflow(_evidence(PAGES[:3], _shots(6)), [RENDER_C]) == ""
    assert judge_cli._seat_image_overflow(_evidence([], _shots(CAP)), [RENDER_C]) == ""  # T-5687
    assert judge_cli._seat_image_overflow(_evidence(["/p0"], _shots(CAP - 1)), [RENDER_C]) == ""


# ── judge(): refuses before dispatch, dry run and real run ───────────────────────────────────

def _setup(repo, monkeypatch, ev):
    tf = _render_task(repo)
    tf.write_text(tf.read_text() + "\n## Visual Verification\n\n| state | control |\n")
    monkeypatch.setattr(judge_cli, "_gather_evidence", lambda *a, **k: ev)
    monkeypatch.setattr(judge_cli, "_unseeable", lambda *a, **k: {})
    monkeypatch.setattr(vl, "register_run", lambda *a, **k: pytest.fail("a run was registered"))


def test_judge_dry_run_refuses_on_planned_pages(repo, monkeypatch):
    _setup(repo, monkeypatch, _evidence(PAGES, _shots(12)))
    res = judge_cli.judge(TID, repo, capture=NOCAP, dry_run=True)
    assert res["code"] == 1 and "nothing dispatched" in res["error"]
    assert "11 page captures" in res["error"]


def test_judge_real_run_refuses_on_stored_segments(repo, monkeypatch):
    _setup(repo, monkeypatch, _evidence(PAGES, _shots(12), T4458_CAPTURES))
    res = judge_cli.judge(TID, repo, capture=NOCAP, dry_run=False)
    assert res["code"] == 1 and "37 page captures" in res["error"]


def test_judge_small_page_criterion_still_plans(repo, monkeypatch):
    _setup(repo, monkeypatch, _evidence(["/review"], _shots(6)))
    res = judge_cli.judge(TID, repo, capture=NOCAP, dry_run=True)
    assert "seat attach cap" not in (res.get("error") or "")
    assert res["code"] == 0 and res.get("brief")


# ── dry run: the last run's stored segments are the estimate (T-4458: 10 pages, 37 segments) ──

T4458_LAST = {"/": 18, "/gaps": 7, "/patterns": 5}


def test_dry_run_uses_the_last_runs_segments_as_the_estimate():
    pages = ["/", "/gaps", "/patterns"] + [f"/x{i}" for i in range(7)]
    ev = _evidence(pages, _shots(10))
    assert judge_cli._seat_image_overflow(ev, [RENDER_C]) == ""           # 10 + 10: at the cap
    msg = judge_cli._seat_image_overflow(ev, [RENDER_C], T4458_LAST)
    assert "AC#1 needs 47 images" in msg and "37 page captures" in msg and "/: 18 segments" in msg
    assert "planned" in msg


def test_estimate_is_not_used_once_pages_are_captured():
    caps = [_capture("/", 1)]
    assert judge_cli._seat_image_overflow(_evidence(["/"], _shots(6), caps), [RENDER_C],
                                          {"/": 50}) == ""


def _write_run(repo, task, captures):
    import json
    p = repo / vl.RUNS
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps({"kind": "run", "run_id": f"run-{task}", "task": task,
                            "captures": captures}) + "\n")


def test_last_page_segments_reads_the_tasks_latest_run(tmp_path):
    _write_run(tmp_path, "T-1", [_capture("/", 2)])
    _write_run(tmp_path, "T-1", [_capture("/", 18), _capture("/gaps", 7),
                                 _capture("/x", 0, ok=False)])
    _write_run(tmp_path, "T-2", [_capture("/", 99)])
    assert judge_cli._last_page_segments(tmp_path, "T-1") == {"/": 18, "/gaps": 7}
    assert judge_cli._last_page_segments(tmp_path, "T-3") == {}


def test_judge_dry_run_refuses_on_the_last_runs_segments(repo, monkeypatch):
    pages = ["/", "/gaps", "/patterns"] + [f"/x{i}" for i in range(7)]
    _setup(repo, monkeypatch, _evidence(pages, _shots(10)))
    _write_run(repo, TID, [_capture(p, n) for p, n in T4458_LAST.items()])
    res = judge_cli.judge(TID, repo, capture=NOCAP, dry_run=True)
    assert res["code"] == 1 and "37 page captures" in res["error"]
