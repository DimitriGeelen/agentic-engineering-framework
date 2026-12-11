"""T-5686: a render review whose checklist evidence a seat cannot fully receive is not dispatched.

T-3580: `fw ux shots` stored the 22,503 px /config page as 49 evidence segments (23 + 15 + 11 over
three widths). A seat is attached at most review_seat_evidence.MAX_ATTACHED (20) images in brief
order, and the ledger's `_visual_fault` needs every checklist shot cited, so two rung-5 panels were
spent on evidence no seat could see. The judge now refuses before dispatch, in the shape of the
T-5173 refusal; `fw ux shots` warns at capture time.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agents" / "ux-review"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import review_seat_evidence  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
import ux_shots  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from t3580_judge_cli_test import NOCAP, TID, repo  # noqa: E402,F401
from t4214_visual_evidence_test import RENDER, _render_task  # noqa: E402

CAP = review_seat_evidence.MAX_ATTACHED


def _segs(n: int, tag: str) -> list[dict]:
    return [{"sha256": f"{tag}{i:03d}", "path": f".context/reviews/evidence/blobs/{tag}{i:03d}.webp",
             "top": i * 1000, "bottom": (i + 1) * 1000} for i in range(n)]


def _shot(state: str, width: int, n: int) -> dict:
    s = {"state": state, "width": width, "path": f".context/visual/{TID}/{state}@{width}.png",
         "sha256": "ab" * 32}
    if n > 1:
        s["segments"] = _segs(n, f"{state}{width}-")
    return s


def _evidence(shots: list[dict]) -> dict:
    return {"needed": True, "pages": ["/review"], "shots": [], "error": "", "captures": [],
            "partial": [], "visual": {"widths": [1024, 1440, 1920], "shots": shots, "problems": []}}


T3580_SHOTS = [_shot("config", 1024, 23), _shot("config", 1440, 15), _shot("config", 1920, 11)]
SMALL_SHOTS = [_shot(st, w, 1) for st in ("list", "detail") for w in (1024, 1440, 1920)]
RENDER_C = {"ac_index": 1, "render": True, "raw_body": RENDER, "body": RENDER}


# ── the counting helper ──────────────────────────────────────────────────────────────────────

def test_overflow_names_every_state_width_and_the_remedy():
    msg = judge_cli._seat_image_overflow(_evidence(T3580_SHOTS), [RENDER_C])
    assert msg.startswith("evidence over the seat attach cap — nothing dispatched")
    for sw, n in (("config@1024", 23), ("config@1440", 15), ("config@1920", 11)):
        assert f"{sw}: {n} segments" in msg
    assert "49" in msg and str(CAP) in msg and "crop step" in msg and "T-4958" in msg


def test_under_the_cap_is_silent():
    assert judge_cli._seat_image_overflow(_evidence(SMALL_SHOTS), [RENDER_C]) == ""
    # exactly at the cap is still receivable (no required page: T-5694 counts page captures too)
    at_cap = [_shot("a", 1024, CAP)]
    assert judge_cli._seat_image_overflow({**_evidence(at_cap), "pages": []}, [RENDER_C]) == ""


def test_images_the_criterion_cites_count_too():
    body = RENDER + "  **Evidence:** `docs/reports/x.png`\n"
    c = {**RENDER_C, "raw_body": body, "body": body}
    at_cap = [_shot("a", 1024, CAP)]
    msg = judge_cli._seat_image_overflow(_evidence(at_cap), [c])
    assert "nothing dispatched" in msg and "docs/reports/x.png" in msg


def test_non_render_criteria_are_not_counted():
    c = {**RENDER_C, "render": False}
    assert judge_cli._seat_image_overflow(_evidence(T3580_SHOTS), [c]) == ""


# ── judge(): refuses before dispatch, dry run included ───────────────────────────────────────

def _setup(repo, monkeypatch, shots):
    tf = _render_task(repo)                  # a web/ component: the criterion is a render one
    tf.write_text(tf.read_text() + "\n## Visual Verification\n\n| state | control |\n")
    monkeypatch.setattr(judge_cli, "_gather_evidence", lambda *a, **k: _evidence(shots))
    monkeypatch.setattr(judge_cli, "_unseeable", lambda *a, **k: {})
    monkeypatch.setattr(vl, "register_run", lambda *a, **k: pytest.fail("a run was registered"))


@pytest.mark.parametrize("dry_run", [True, False])
def test_judge_refuses_over_the_cap(repo, monkeypatch, dry_run):
    _setup(repo, monkeypatch, T3580_SHOTS)
    res = judge_cli.judge(TID, repo, capture=NOCAP, dry_run=dry_run)
    assert res["code"] == 1
    assert "nothing dispatched" in res["error"] and "config@1024: 23 segments" in res["error"]
    assert "crop step" in res["error"]


def test_judge_dry_run_under_the_cap_plans_a_dispatch(repo, monkeypatch):
    _setup(repo, monkeypatch, SMALL_SHOTS)
    res = judge_cli.judge(TID, repo, capture=NOCAP, dry_run=True)
    assert "seat attach cap" not in (res.get("error") or "")
    assert res["code"] == 0 and res.get("brief")


# ── fw ux shots warns at capture time ────────────────────────────────────────────────────────

def test_segment_report_warns_per_state_and_width():
    stored = {("config", 1024): {"segments": _segs(23, "a")},
              ("config", 1440): {"segments": _segs(15, "b")},
              ("small", 1024): {"segments": _segs(1, "c")}}
    out = ux_shots.segment_report(stored)
    joined = "\n".join(out)
    assert "config@1024" in joined and "23 segments" in joined and "crop" in joined
    assert not any("small" in w for w in out)
    assert any(str(CAP) in w for w in out)


def test_main_warns_and_still_writes(tmp_path, monkeypatch, capsys):
    def fake_capture(shots, *_a, **_k):
        for s in shots:
            Path(s.path).parent.mkdir(parents=True, exist_ok=True)
            Path(s.path).write_bytes(b"x" * 10)
        return [s.path for s in shots]
    monkeypatch.setattr(ux_shots, "capture", fake_capture)
    monkeypatch.setattr(ux_shots, "store_shots",
                        lambda shots, root, *_a: {(s.state, s.width): {"sha256": "x", "path": str(s.path),
                                                                  "segments": _segs(CAP + 1, "z")}
                                             for s in shots})
    written = []
    monkeypatch.setattr(ux_shots, "write_manifests", lambda *a, **k: written.append(1))
    rc = ux_shots.main(["T-9", "page=http://127.0.0.1:9/x", "--root", str(tmp_path),
                         "--widths", "1024,1440,1920"])
    err = capsys.readouterr().err
    assert rc == ux_shots.EXIT_OK and written
    assert "page@1024" in err and f"{CAP + 1} segments" in err and "crop" in err
