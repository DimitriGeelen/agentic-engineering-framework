"""T-5709 (T-5700 GO, option a): pages a criterion names stay required; routes derived only from the
task's changed web files become CONTEXT pages.

T-4458 (2026-12-10): its criterion names the search page and the dashboard, but the judge also
required every GET route of the changed blueprint (11 pages, 37 stored screenshots), and since
T-5694 refused the review (47 images > 20). Now, when every screenshot criterion names a page:
  * the named pages are required (the run's `pages`, what `_run_fault` checks);
  * derived-only routes are context (`context_pages`): captured once, cited in the brief after the
    required evidence while room remains under review_seat_evidence.MAX_ATTACHED, never counted
    by the T-5694 seat-cap refusal, never required by the ledger.
A criterion naming no page keeps derived routes required, as before.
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
from lib.delegation import human_criteria  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402

CAP = review_seat_evidence.MAX_ATTACHED
DERIVED = ["/search", "/", "/gaps", "/decisions", "/patterns"]
NAMING = ("The search page `/search` shows a notice and the dashboard "
          "http://wt.test:3000/ is not held")


def _setup(tmp_path, monkeypatch, pages=DERIVED):
    (tmp_path / ".context/working").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".context/working/watchtower.url").write_text("http://wt.test:3000\n")
    monkeypatch.setattr(judge_cli, "_gather_visual", lambda *a, **k: {})
    monkeypatch.setattr(judge_cli, "_bare_get_refusals", lambda *a, **k: {})
    monkeypatch.setattr(judge_cli, "_changed_web_files", lambda *a, **k: [])
    monkeypatch.setattr(judge_cli, "_fragment_routes", lambda *a, **k: {})
    monkeypatch.setattr(judge_cli, "_pages_for", lambda *a, **k: list(pages))


def _crit(text, ac=1, render=True):
    return {"ac_index": ac, "index": ac, "text": text, "body": "", "raw_body": "",
            "page": True, "render": render}


def _capturer(asked: list, fail=()):
    def capture(url, pages, out):
        asked.extend(pages)
        out.mkdir(parents=True, exist_ok=True)
        shots = []
        for i, pg in enumerate(pages):
            if pg in fail:
                continue
            f = out / judge_cli._shot_name(i, pg)
            f.write_bytes(f"png {pg}".encode())
            shots.append(f)
        return shots, ("partial: " + "; ".join(f"{p}: timeout" for p in fail)) if fail else ""
    return capture


# ── the plan: named pages required, derived-only pages context ───────────────────────────────

def test_named_plus_derived_splits(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit(NAMING)],
                                    _capturer([]), dry_run=True)
    assert ev["pages"] == ["/search", "/"]
    assert ev["context_pages"] == ["/gaps", "/decisions", "/patterns"]


def test_criterion_naming_no_page_keeps_derived_required(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""},
                                    [_crit("The layout reads clearly")], _capturer([]), dry_run=True)
    assert ev["pages"] == DERIVED
    assert ev["context_pages"] == []


def test_mixed_criteria_keep_derived_required(tmp_path, monkeypatch):
    # one criterion names pages, another names none: the second still needs the derived routes
    _setup(tmp_path, monkeypatch)
    ev = judge_cli._gather_evidence(
        tmp_path, "T-9", {"text": ""},
        [_crit(NAMING), _crit("The layout reads clearly", ac=2)], _capturer([]), dry_run=True)
    assert ev["pages"] == DERIVED and ev["context_pages"] == []


def test_real_run_captures_context_apart(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    asked = []
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit(NAMING)],
                                    _capturer(asked, fail=("/gaps",)), dry_run=False)
    assert asked == ["/search", "/", "/gaps", "/decisions", "/patterns"]
    assert [c["page"] for c in ev["captures"]] == ["/search", "/"]
    assert all(c["ok"] for c in ev["captures"])
    assert [c["page"] for c in ev["context_captures"]] == ["/gaps", "/decisions", "/patterns"]
    # a failed context capture is not a partial capture of a required page
    assert ev["partial"] == [] and not ev["error"]
    assert len(ev["shots"]) == 2


# ── the T-5694 seat-cap count: required pages only ───────────────────────────────────────────

def _segs(n, tag):
    return [{"sha256": f"{tag}{i:03d}", "path": f".context/reviews/evidence/blobs/{tag}{i:03d}.webp",
             "top": i * 1000, "bottom": (i + 1) * 1000} for i in range(n)]


def _cap(page, n, ok=True):
    if not ok:
        return {"page": page, "ok": False, "sha256": "", "path": "", "error": "timeout"}
    segs = _segs(n, page.strip("/").replace("/", "-") + "x-")
    return {"page": page, "ok": True, "sha256": segs[0]["sha256"], "path": segs[0]["path"],
            "segments": segs, "error": ""}


def _shots(n):
    return [{"state": f"s{i}", "width": 1024, "path": f".context/visual/T-9/s{i}@1024.png",
             "sha256": "ab" * 32} for i in range(n)]


def _ev(pages, ctx, captures=(), ctx_captures=(), shots=0):
    captures = list(captures)
    return {"needed": True, "pages": list(pages), "context_pages": list(ctx), "error": "",
            "captures": captures, "context_captures": list(ctx_captures),
            "shots": [s["path"] for c in captures if c["ok"] for s in c.get("segments") or []],
            "partial": [], "crops": [], "visual": {"widths": [1024], "shots": _shots(shots),
                                                   "problems": []}}


RENDER_C = {"ac_index": 1, "render": True, "raw_body": "layout", "body": "layout"}


def test_cap_count_excludes_context_dry_run():
    ctx = [f"/c{i}" for i in range(30)]
    assert judge_cli._seat_image_overflow(_ev(["/a", "/b"], ctx, shots=10), [RENDER_C],
                                          {p: 5 for p in ctx}) == ""


def test_cap_count_excludes_context_real_run():
    ctx = [f"/c{i}" for i in range(5)]
    ev = _ev(["/a"], ctx, [_cap("/a", 2)], [_cap(p, 9) for p in ctx], shots=10)
    assert judge_cli._seat_image_overflow(ev, [RENDER_C]) == ""
    # required pages alone over the cap still refuse
    ev = _ev(["/a"], ctx, [_cap("/a", 11)], [_cap(p, 9) for p in ctx], shots=10)
    assert "nothing dispatched" in judge_cli._seat_image_overflow(ev, [RENDER_C])


# ── the brief: context listed after required evidence, under its own heading ────────────────

def _brief(ev):
    return judge_cli._build_brief("T-9", [{"ac_index": 1, "index": 1, "text": "layout",
                                           "body": "", "render": True, "page": True}],
                                  evidence=ev)


def test_brief_names_context_after_required_evidence():
    ctx = ["/c0", "/c1"]
    ev = _ev(["/a"], ctx, [_cap("/a", 1)], [_cap(p, 1) for p in ctx], shots=2)
    b = _brief(ev)
    head = "context — not required; judge the criterion on the required pages"
    assert head in b
    req = b.index(ev["captures"][0]["path"])
    ctx_at = b.index(ev["context_captures"][0]["path"])
    vis = b.index(".context/visual/T-9/s1@1024.png")
    assert req < vis < ctx_at                 # attached in brief order: required evidence first
    assert b.index(head) < ctx_at


def test_brief_context_over_the_cap_is_named_not_cited():
    ctx = ["/c0", "/c1", "/c2"]
    ev = _ev(["/a"], ctx, [_cap("/a", 2)], [_cap("/c0", 5), _cap("/c1", 20), _cap("/c2", 1)],
             shots=10)
    b = _brief(ev)
    # evidence-area images, attached in brief order (bare `x.png` mentions in the brief's fixed
    # text are counted by the judge too, conservatively, but are never files a seat is given)
    imgs = [r for r in review_seat_evidence.cited(b)
            if r.lower().endswith(review_seat_evidence.IMAGE_EXTS)]
    assert len(imgs) <= CAP                    # every cited image reaches the seat
    assert ev["context_captures"][0]["segments"][-1]["path"] in b      # 2 + 10 + 5 = 17
    assert ev["context_captures"][1]["path"] not in b                  # 20 more: no room
    assert ev["context_captures"][2]["path"] in b                      # 1 more: 18
    assert "context, not attached" in b and "`/c1`" in b


def test_brief_without_context_is_unchanged():
    ev = _ev(["/a"], [], [_cap("/a", 1)], shots=2)
    assert "context — not required" not in _brief(ev)


# ── the ledger: context pages recorded apart, never required ─────────────────────────────────

class _Ctx:
    root = Path(".")
    task_id = "T-9"


PAGE_AC = ("- [ ] [REVIEW] The search page opens on `/search` with the notice\n"
           "  **Steps:** 1. open the page\n  **Expected:** the notice shows\n"
           "  **If not:** note it\n")


def test_ledger_green_citing_required_only_is_accepted(monkeypatch):
    monkeypatch.setattr(vl, "_is_render_review", lambda ctx, crit: False)
    run = {"run_id": "R-1", "task": "T-9", "acs": [1], "pages": {"1": ["/search"]},
           "context_pages": {"1": ["/gaps"]},
           "captures": [{"page": "/search", "ok": True, "sha256": "aa" * 32},
                        {"page": "/gaps", "ok": False, "sha256": "", "error": "timeout"}],
           "visual": None}
    monkeypatch.setattr(vl, "run_for_dispatch", lambda root, d: (run, None, ""))
    crit = human_criteria("## Acceptance Criteria\n\n### Human\n" + PAGE_AC)[0]
    row = {"dispatch_id": "D-1", "run_id": "R-1", "rung": "rung-3-termlink-single-reviewer",
           "ac": 1, "evidence_sha256": {"e0": "aa" * 32}}
    assert vl._run_fault(_Ctx(), row, crit, recording=False) is None


def _register(repo, **kw):
    import subprocess
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=t", "-c",
                    "user.email=t@x.y", "commit", "-q", "--allow-empty", "-m", "T-9: x"],
                   cwd=repo, check=True)
    return vl.register_run(f"run-{len(kw)}", "T-9", acs=[1], rung="rung-1-termlink-single-reviewer",
                           seats=[{"seat": "s", "vendor": "v", "brief_sha256": "ab" * 32}],
                           pages={"1": ["/search"]}, captures=[], root=repo, **kw)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    import subprocess
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    return tmp_path


def test_run_record_keeps_context_apart(repo):
    row = _register(repo, context_pages={"1": ["/gaps"]})
    assert row["pages"] == {"1": ["/search"]}
    assert row["context_pages"] == {"1": ["/gaps"]}


def test_run_record_without_context_has_the_old_shape(repo):
    row = _register(repo)
    assert "context_pages" not in row
    row = _register(repo, context_pages={"1": []})
    assert "context_pages" not in row
