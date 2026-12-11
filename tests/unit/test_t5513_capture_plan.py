"""T-5513: `fw reviewer judge` page evidence was too thin to judge (T-2025, T-3078, T-3843,
2026-12-04): one palette, the top of a tall page, unstyled fragment routes, `/arcs/<slug>/close`
never resolved, and no word that the state a criterion needs was absent.

Now: one capture per palette (and light/dark when asked) for a criterion that mentions palettes,
fragment routes left out with their parent page captured instead, placeholder routes resolved to
real instances and labelled, absent state named ("state not present: ..."), and a cap on extra
captures. Stubs only: a fake HTTP layer and a capturer that writes files.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent))

from lib import evidence_need  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402

FULL = "<!doctype html><html><body>page</body></html>"
FRAG = "<div class='approvals-content'>partial</div>"


def _setup(tmp_path, monkeypatch, site: dict[str, tuple[int, str]] | None = None, pages=None):
    (tmp_path / ".context/working").mkdir(parents=True)
    (tmp_path / ".context/working/watchtower.url").write_text("http://wt.test:3000\n")
    monkeypatch.setattr(judge_cli, "_gather_visual", lambda *a, **k: {})
    monkeypatch.setattr(judge_cli, "_bare_get_refusals", lambda *a, **k: {})
    monkeypatch.setattr(judge_cli, "_changed_web_files", lambda *a, **k: [])
    if pages is not None:
        monkeypatch.setattr(judge_cli, "_pages_for", lambda *a, **k: list(pages))
    site = site or {}
    asked = []

    def http_get(base, page, limit=8192):
        asked.append(page)
        return site.get(page, (200, FULL))
    monkeypatch.setattr(judge_cli, "_http_get", http_get)
    return asked


def _capturer(asked: list):
    def capture(url, pages, out):
        asked.extend(pages)
        out.mkdir(parents=True, exist_ok=True)
        shots = []
        for i, pg in enumerate(pages):
            f = out / judge_cli._shot_name(i, pg)
            f.write_bytes(f"png {pg}".encode())
            shots.append(f)
        return shots, ""
    return capture


def _crit(text, body=""):
    return {"ac_index": 1, "index": 1, "text": text, "body": body, "page": True, "render": False}


# ── palettes ────────────────────────────────────────────────────────────────

def test_palette_criterion_gets_one_capture_per_palette(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/approvals"])
    asked = []
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""},
                                    [_crit("/approvals reads cleanly across palettes")],
                                    _capturer(asked), dry_run=False)
    want = [f"/approvals [palette={p}]" for p in judge_cli.PALETTES]
    assert asked == want and ev["pages"] == want
    assert all(c["ok"] for c in ev["captures"]) and len(ev["shots"]) == 6


def test_dark_mode_doubles_the_palette_fan_out(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/approvals"])
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""},
                                    [_crit("/approvals in every palette, light and dark")],
                                    _capturer([]), dry_run=True)
    assert len(ev["pages"]) == 12
    assert "/approvals [palette=console mode=dark]" in ev["pages"]
    assert judge_cli.split_key("/approvals [palette=console mode=dark]") == ("/approvals", "console", "dark")
    assert judge_cli.split_key("/approvals") == ("/approvals", "", "")


def test_no_palette_word_means_one_default_capture(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/approvals"])
    asked = []
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit("/approvals shows cards")],
                                    _capturer(asked), dry_run=False)
    assert asked == ["/approvals"] and ev["dropped"] == []


# ── cap ─────────────────────────────────────────────────────────────────────

def test_cap_limits_extra_variants_never_a_pages_first_capture(tmp_path, monkeypatch):
    monkeypatch.setenv("FW_REVIEWER_JUDGE_MAX_CAPTURES", "4")
    _setup(tmp_path, monkeypatch, pages=["/a", "/b", "/c"])
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit("/a /b /c across palettes")],
                                    _capturer([]), dry_run=True)
    assert ev["cap"] == 4
    assert ev["pages"][:3] == [f"/{x} [palette=slate]" for x in "abc"]   # every page, required
    assert ev["pages"][3] == "/a [palette=linen]" and len(ev["pages"]) == 4
    assert len(ev["dropped"]) == 18 - 4
    lines = "\n".join(judge_cli.plan_lines(ev))
    assert "Captures: 4 planned, cap 4 (REVIEWER_JUDGE_MAX_CAPTURES)" in lines
    assert "over the cap, NOT captured" in lines and "`/c [palette=console]`" in lines


def test_cap_config_falls_back_on_bad_values(tmp_path, monkeypatch):
    for bad in ("0", "-3", "abc", "100000"):
        monkeypatch.setenv("FW_REVIEWER_JUDGE_MAX_CAPTURES", bad)
        assert judge_cli.max_captures(tmp_path) == judge_cli.MAX_CAPTURES_DEFAULT
    monkeypatch.setenv("FW_REVIEWER_JUDGE_MAX_CAPTURES", "9")
    assert judge_cli.max_captures(tmp_path) == 9


# ── fragments ───────────────────────────────────────────────────────────────

def test_fragment_route_is_skipped_and_its_parent_captured(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, site={"/approvals-content": (200, FRAG)},
           pages=["/approvals-content"])
    asked = []
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit("`/approvals-content` shows")],
                                    _capturer(asked), dry_run=False)
    assert asked == ["/approvals"]
    assert "/approvals-content" in ev["fragments"]
    assert ev["labels"]["/approvals"] == "the page /approvals-content renders inside"
    brief = judge_cli._build_brief("T-9", [_crit("x")], evidence=ev)
    assert "`/approvals-content` (a fragment route" in brief


def test_fragment_probe_keeps_pages_it_cannot_read():
    assert judge_cli._fragment_routes("", ["/x"]) == {}
    assert judge_cli._fragment_parent("/approvals/continuous-state") == "/approvals"
    assert judge_cli._fragment_parent("/approvals") == ""


# ── placeholder routes ──────────────────────────────────────────────────────

def test_placeholder_route_is_one_template_not_its_tail():
    t = "Open `WT/arcs`, then `WT/arcs/<slug>/close`, and `.context/arcs/<slug>.yaml`"
    assert evidence_need.route_templates(t) == ["/arcs/<slug>/close"]
    assert evidence_need.page_routes(t) == ["/arcs"]           # never `/close`
    assert evidence_need.names_page("see WT/arcs/<slug>/review") is True


def _arcs(tmp_path, statuses):
    d = tmp_path / ".context/arcs"
    d.mkdir(parents=True, exist_ok=True)
    for slug, st in statuses.items():
        (d / f"{slug}.yaml").write_text(f"status: {st}\n")


def test_arc_templates_resolve_to_one_with_and_one_without_a_recommendation(tmp_path, monkeypatch):
    _arcs(tmp_path, {"a-old": "closed", "b-none": "in-progress", "c-rec": "in-progress"})
    _setup(tmp_path, monkeypatch, pages=[], site={
        "/arcs/b-none/close": (200, FULL + "No close recommendation yet"),
        "/arcs/c-rec/close": (200, FULL + "Agent Recommendation")})
    crit = _crit("Close-recommendation card", "open `WT/arcs/<slug>/close` with a recommendation and "
                 "one with NO recommendation; also `WT/arcs/<slug>/review`")
    asked = []
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [crit], _capturer(asked), dry_run=False)
    assert asked == ["/arcs/c-rec/close", "/arcs/b-none/close", "/arcs/c-rec/review", "/arcs/b-none/review"]
    assert ev["labels"]["/arcs/c-rec/close"] == "arc c-rec, with a close recommendation"
    assert ev["labels"]["/arcs/b-none/review"] == "arc b-none, without a close recommendation"
    assert ev["state_notes"] == []
    assert "`/arcs/b-none/close`: arc b-none, without a close recommendation" in \
        "\n".join(judge_cli.plan_lines(ev))


def test_missing_arc_class_is_named_as_absent_state(tmp_path, monkeypatch):
    _arcs(tmp_path, {"b-none": "in-progress"})
    _setup(tmp_path, monkeypatch, pages=[], site={
        "/arcs/b-none/close": (200, FULL + "No close recommendation yet")})
    crit = _crit("card", "`WT/arcs/<slug>/close` with and without a recommendation")
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [crit], _capturer([]), dry_run=True)
    assert ev["pages"] == ["/arcs/b-none/close"]
    assert ev["state_notes"] == ["state not present: no in-progress arc with a close recommendation "
                                 "(checked 1 arc(s) on /arcs/<slug>/close)"]
    brief = judge_cli._build_brief("T-9", [crit], evidence=ev)
    assert "**State not present: no in-progress arc with a close recommendation" in brief
    assert "return `not-evaluated`" in brief


def test_task_placeholder_is_the_task_under_review_and_unknown_is_named(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=[])
    crit = _crit("x", "open `WT/review/<id>` and `WT/widgets/<wid>`")
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [crit], _capturer([]), dry_run=True)
    assert ev["pages"] == ["/review/T-9"]
    assert any("`/widgets/<wid>` names a placeholder the judge cannot resolve" in n
               for n in ev["state_notes"])


# ── absent state (Tier 0 card) ──────────────────────────────────────────────

def test_no_pending_tier0_card_is_said_plainly(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/approvals"])
    crit = _crit("The origin line reads clearly on a real pending Tier 0 card on /approvals")
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [crit], _capturer([]), dry_run=True)
    assert len(ev["state_notes"]) == 1
    assert ev["state_notes"][0].startswith("state not present: /approvals shows no pending Tier 0 "
                                           "approval card with an origin task")
    assert not (tmp_path / ".context/approvals").exists()        # nothing created to make state


def test_pending_tier0_card_present_means_no_note(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/approvals"])
    d = tmp_path / ".context/approvals"
    d.mkdir(parents=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (d / "pending-abc.yaml").write_text(f"status: pending\ntimestamp: '{ts}'\norigin:\n  kind: agent\n  task: T-1\n")
    crit = _crit("origin line on a pending Tier 0 card on /approvals")
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [crit], _capturer([]), dry_run=True)
    assert ev["state_notes"] == []


# ── full page ───────────────────────────────────────────────────────────────

def test_real_capturer_shoots_bands_and_sets_the_palette(tmp_path, monkeypatch):
    """T-5728 (was: asks for a full page): bands by scroll-and-clip, never full_page, at most
    MAX_PAGE_BANDS of them; the working copy is the first band."""
    import io
    from PIL import Image
    calls = {"shots": [], "eval": [], "height": 2500}

    class Resp:
        status = 200

    class Page:
        def __init__(self): self.y = 0
        def on(self, *a): pass
        def goto(self, url, timeout=0): calls["url"] = url; return Resp()
        def evaluate(self, js, arg=None):
            if "scrollTo" in js:
                self.y = arg
                return None
            if arg is not None:
                calls["eval"].append(arg)
                return None
            if "scrollY" in js:
                return self.y
            return [1280, calls["height"]]
        def wait_for_timeout(self, ms): pass
        def screenshot(self, path=None, full_page=False, timeout=0, clip=None):
            calls["shots"].append((full_page, clip))
            buf = io.BytesIO()
            Image.new("RGB", (int(clip["width"]), int(clip["height"])), (len(calls["shots"]), 0, 0)).save(buf, "PNG")
            return buf.getvalue()

    class Browser:
        def new_page(self, viewport=None): calls["viewport"] = viewport; return Page()
        def close(self): pass

    class PW:
        chromium = type("C", (), {"launch": staticmethod(lambda: Browser())})
        def __enter__(self): return self
        def __exit__(self, *a): return False

    fake = type(sys)("playwright.sync_api")
    fake.sync_playwright = lambda: PW()
    monkeypatch.setitem(sys.modules, "playwright", type(sys)("playwright"))
    monkeypatch.setitem(sys.modules, "playwright.sync_api", fake)
    out = tmp_path / ".context/working/judge-evidence/T-9"
    shots, err = judge_cli._capture_playwright("http://wt", ["/a [palette=linen mode=dark]"], out)
    assert err == "" and len(shots) == 1
    assert calls["url"] == "http://wt/a" and calls["eval"] == [["linen", "dark"]]
    assert calls["viewport"] == {"width": 1280, "height": 1000}
    assert [fp for fp, _ in calls["shots"]] == [False] * 3                 # never full page
    assert [c["height"] for _, c in calls["shots"]] == [1000, 1000, 500]
    assert Image.open(shots[0]).size == (1280, 1000)                         # first band only
    note = json.loads((out / judge_cli.CAPTURE_NOTES).read_text())["/a [palette=linen mode=dark]"]
    assert note["cut_short"] is False and note["captured_px"] == 2500 and note["bands"] == 3
    calls["shots"].clear()
    calls["height"] = judge_cli.MAX_FULL_PAGE_PX + 1
    judge_cli._capture_playwright("http://wt", ["/tall"], out)
    assert len(calls["shots"]) == judge_cli.MAX_PAGE_BANDS                  # what one seat gets
    note = json.loads((out / judge_cli.CAPTURE_NOTES).read_text())["/tall"]
    assert note["cut_short"] is True and note["captured_px"] == judge_cli.MAX_FULL_PAGE_PX
    assert note["height"] == judge_cli.MAX_FULL_PAGE_PX + 1
