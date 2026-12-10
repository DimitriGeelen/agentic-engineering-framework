"""T-5687: a render criterion on a task whose web/ change derives no page of the app (T-4657: an
API-only change, every /api/ route dropped as not a page, T-5646) had no route to a verdict: the
judge refused it for want of a page, although the task's own Visual Verification checklist held
every state at every width. Now such a criterion is dispatched and judged on the checklist shots
alone; with neither a page nor a complete checklist it is refused as before; and the ledger still
accepts a green only under `_visual_fault` (every shot exists and is cited).
Fakes only: FakeWorker plays the dispatched reviewer.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from _visual_evidence import add_checklist  # noqa: E402
from t3580_judge_cli_test import TID, FakeWorker, _judge, _mk_task, _produce, repo  # noqa: E402,F401
from test_t5493_judge_screenshots_before_dispatch import PAGE  # noqa: E402
from t4214_visual_evidence_test import _render_task, _verdict_rows  # noqa: E402

NO_PAGE = "no page of this project's Watchtower"


def _forbid_capture(url, pages, out):
    raise AssertionError("no page capture when no page was derived")


def _no_pages(monkeypatch):
    monkeypatch.setattr(judge_cli, "_pages_for", lambda *a, **k: [])


def test_checklist_only_render_criterion_is_dispatched_and_judged(repo, monkeypatch):
    add_checklist(_render_task(repo), repo, TID)
    _no_pages(monkeypatch)
    w = FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=_forbid_capture)
    assert not res.get("not_dispatched") and len(w.calls) == 1
    brief = w.calls[0]["brief"]
    assert "SCREENSHOT CAPTURE FAILED" not in brief
    assert "No page of this project's app was derived" in brief
    assert f".context/visual/{TID}/page@1024.png" in brief
    assert res["outcomes"] == {1: "green"}
    assert [t["ac"] for t in vl.apply(TID, repo)["ticked"]] == [1]


def test_checklist_only_dry_run_plans_a_dispatch(repo, monkeypatch):
    add_checklist(_render_task(repo), repo, TID)
    _no_pages(monkeypatch)
    res = _judge(repo, dry_run=True, capture=_forbid_capture)
    assert not res.get("not_dispatched")
    assert "nothing dispatched" not in (res.get("error") or "")


def test_no_page_and_incomplete_checklist_is_refused_as_before(repo, monkeypatch):
    add_checklist(_render_task(repo), repo, TID)
    (repo / ".context/visual" / TID / "page@1440.png").unlink()
    _no_pages(monkeypatch)
    w = FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=_forbid_capture)
    assert w.calls == [] and res["code"] == 1
    [nd] = res["not_dispatched"]
    assert nd["reason"].startswith(judge_cli.NOT_DISPATCHED) and NO_PAGE in nd["reason"]
    assert "nothing dispatched" in res["error"]


def test_no_page_and_no_checklist_is_refused(repo, monkeypatch):
    _render_task(repo)
    _no_pages(monkeypatch)
    w = FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=_forbid_capture)
    assert w.calls == [] and res["code"] == 1 and res["not_dispatched"][0]["ac"] == 1


def test_checklist_only_green_citing_no_shot_is_refused_by_the_ledger(repo, monkeypatch):
    add_checklist(_render_task(repo), repo, TID)
    _no_pages(monkeypatch)
    w = FakeWorker("green", cite_shots=False)
    res = _judge(repo, dispatcher=w, capture=_forbid_capture)
    assert len(w.calls) == 1
    assert res["outcomes"] == {1: "unknown"}
    assert _verdict_rows(repo) == []
    assert vl.apply(TID, repo)["ticked"] == []


def test_unseeable_rules_directly():
    crit = [{"ac_index": 1, "render": True, "page": True}]
    shots = [{"state": "s", "width": w, "path": f"p@{w}.png", "sha256": "a" * 64}
             for w in (1024, 1440, 1920)]
    full = {"pages": [], "visual": {"widths": [1024, 1440, 1920], "shots": shots, "problems": []}}
    assert judge_cli._unseeable(full, crit, dry_run=False) == {}
    bad = {"pages": [], "visual": {"widths": [1024], "shots": shots, "problems": ["blank cell"]}}
    assert NO_PAGE in judge_cli._unseeable(bad, crit, dry_run=False)[1]
    page_only = [{"ac_index": 1, "render": False, "page": True}]   # T-4657's shape
    assert judge_cli._unseeable(full, page_only, dry_run=False) == {}
    assert NO_PAGE in judge_cli._unseeable(bad, page_only, dry_run=False)[1]
    assert NO_PAGE in judge_cli._unseeable({"pages": []}, page_only, dry_run=False)[1]


# T-4657's actual shape: not render-surface, but the criterion names an own-origin /api/ URL, so
# it is a page criterion (needs screenshots) whose only "page" is dropped as not a page.
def _page_task(repo, monkeypatch):
    _mk_task(repo, PAGE)
    _produce(repo)
    add_checklist(next((repo / ".tasks" / "active").glob(f"{TID}-*.md")), repo, TID)
    _no_pages(monkeypatch)


def test_page_criterion_with_checklist_and_no_page_is_judged_on_the_shots(repo, monkeypatch):
    _page_task(repo, monkeypatch)
    w = FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=_forbid_capture)
    assert not res.get("not_dispatched") and len(w.calls) == 1
    brief = w.calls[0]["brief"]
    assert "No page of this project's app was derived" in brief
    assert "SCREENSHOT CAPTURE FAILED" not in brief and "extra evidence" not in brief
    assert "Cite EVERY screenshot" in brief
    assert res["outcomes"] == {1: "green"}


def test_page_criterion_green_citing_no_shot_is_refused(repo, monkeypatch):
    _page_task(repo, monkeypatch)
    res = _judge(repo, dispatcher=FakeWorker("green", cite_shots=False), capture=_forbid_capture)
    assert res["outcomes"] == {1: "unknown"} and _verdict_rows(repo) == []
