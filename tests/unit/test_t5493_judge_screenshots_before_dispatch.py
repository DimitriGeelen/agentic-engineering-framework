"""T-5493: `fw reviewer judge` dispatched 5 seats on T-2026 (a page criterion, not render-surface)
and every one returned not-evaluated: the brief told each seat the task's missing Visual
Verification checklist "does NOT pass … MUST NOT return green", a rule the ledger applies only to
render criteria. And a criterion naming its page bare (T-4394: "/approvals looks … as before")
had no page to capture at all.

Now: the checklist line goes only to render criteria; a render criterion on a task with no
checklist, or a screenshot criterion with no page or no capture, is not dispatched (zero seats,
reason "not dispatched: no screenshots for a render criterion (<why>)"); bare routes are captured.
Fakes only: FakeWorker plays the dispatched reviewer, the capturer writes files.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from lib import evidence_need  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from _visual_evidence import add_checklist  # noqa: E402
from t3580_judge_cli_test import (  # noqa: E402,F401
    TASTE,
    TID,
    FakeWorker,
    _judge,
    _mk_task,
    _produce,
    repo,
)
from t4214_visual_evidence_test import _page_capture, _render_task  # noqa: E402

# A page criterion (names a route, touches no web/ file): not render-surface, so the ledger needs
# the page screenshots but not the Visual Verification checklist.
PAGE = ("- [ ] [REVIEW] The summary on `/review` reads clearly\n"
        "  **Steps:**\n  1. Open it\n  **Expected:** reads as a peer briefing\n  **If not:** note it\n")
# T-4394's shape: the route is named bare in the title and as `<url>/path` in the steps.
BARE = ("- [ ] [REVIEW] /review reads exactly as before\n"
        "  **Steps:**\n  1. Open `<url>/review`\n  **Expected:** unchanged\n  **If not:** note it\n")


class _Capture:
    def __init__(self, fail: str = ""):
        self.calls: list[list[str]] = []
        self.fail = fail

    def __call__(self, url, pages, out):
        self.calls.append(list(pages))
        if self.fail:
            return [], self.fail
        return _page_capture(url, pages, out)


def _forbid_capture(url, pages, out):
    raise AssertionError("no capture for a criterion that is not dispatched or needs no screenshot")


def test_page_criterion_without_checklist_is_captured_dispatched_and_not_forbidden(repo):
    _mk_task(repo, PAGE)
    _produce(repo)
    cap, w = _Capture(), FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=cap)
    assert cap.calls == [["/review"]]
    assert not res.get("not_dispatched") and len(w.calls) == 1
    brief = w.calls[0]["brief"]
    assert "- `.context/working/judge-evidence/" in brief or ".png`" in brief
    assert "does NOT pass" not in brief and "Visual evidence (every checklist" not in brief
    assert res["outcomes"] == {1: "green"}


def test_bare_route_is_captured(repo):
    _mk_task(repo, BARE)
    _produce(repo)
    cap, w = _Capture(), FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=cap)
    assert cap.calls == [["/review"]] and len(w.calls) == 1
    assert res["outcomes"] == {1: "green"}


def test_page_routes_match_names_page():
    text = "/approvals looks as before; open `<url>/cron` and /opt/x and https://github.com/a/b"
    assert evidence_need.page_routes(text) == ["/approvals", "/cron"]
    assert evidence_need.names_page(text)
    assert evidence_need.page_routes("see https://github.com/o/r/pull/1") == []


def test_render_criterion_without_checklist_dispatches_nothing(repo):
    _render_task(repo)                                    # render-surface, no checklist
    w = FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=_forbid_capture)
    assert w.calls == [] and res["code"] == 1
    [nd] = res["not_dispatched"]
    assert nd["ac"] == 1 and nd["reason"].startswith(judge_cli.NOT_DISPATCHED)
    assert "Visual Verification" in nd["reason"] and "nothing dispatched" in res["error"]


def test_render_criterion_without_checklist_dry_run_reports_it(repo):
    _render_task(repo)
    res = _judge(repo, dry_run=True, capture=_forbid_capture)
    assert res["code"] == 1 and res["not_dispatched"][0]["reason"].startswith(judge_cli.NOT_DISPATCHED)


def test_capture_failure_dispatches_nothing(repo):
    _mk_task(repo, PAGE)
    _produce(repo)
    cap, w = _Capture(fail="browser failure: boom"), FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=cap)
    assert cap.calls == [["/review"]] and w.calls == []
    [nd] = res["not_dispatched"]
    assert "screenshot capture failed: browser failure: boom" in nd["reason"]


def test_no_page_derived_dispatches_nothing(repo, monkeypatch):
    _mk_task(repo, PAGE)
    _produce(repo)
    monkeypatch.setattr(judge_cli, "_pages_for", lambda *a, **k: [])
    w = FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=_forbid_capture)
    assert w.calls == [] and res["code"] == 1
    assert "no page of this project's Watchtower" in res["not_dispatched"][0]["reason"]


def test_render_criterion_with_checklist_unchanged(repo):
    tf = _render_task(repo)
    add_checklist(tf, repo, TID)
    cap, w = _Capture(), FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=cap)
    assert cap.calls == [["/review"]] and not res.get("not_dispatched")
    assert "Read EVERY screenshot above" in w.calls[0]["brief"]
    assert res["outcomes"] == {1: "green"}


def test_non_screenshot_criterion_unaffected(repo):
    _mk_task(repo, TASTE)
    _produce(repo)
    w = FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=_forbid_capture)
    assert not res.get("not_dispatched") and not res["evidence"]["needed"]
    assert res["outcomes"] == {1: "green"}


def test_mixed_task_drops_only_the_render_criterion(repo):
    (repo / "web/blueprints").mkdir(parents=True, exist_ok=True)
    (repo / "web/blueprints/review.py").write_text('@bp.route("/review")\ndef r(): pass\n')
    from t4214_visual_evidence_test import RENDER
    _mk_task(repo, RENDER + TASTE, extra_fm="components:\n  - web/blueprints/review.py\n")
    _produce(repo)
    w = FakeWorker("green")
    res = _judge(repo, dispatcher=w, capture=_forbid_capture)
    assert [x["ac"] for x in res["not_dispatched"]] == [1]
    assert len(w.calls) == 1 and set(res["outcomes"]) == {2}
