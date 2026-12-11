"""T-5529: the judge's capture plan spent the cap on pages a criterion only mentions.

T-2741 (2026-12-04): a criterion judging one arc page's close button across 6 palettes x 2 modes
planned 36 captures, because /settings/appearance (where the palettes are switched) and /arcs
(the list page the arc page is reached from) were fanned out per palette too. At the default cap
of 24 the bone and console variants of the arc page were dropped and the run was not-evaluated.

Now: a page mentioned only as the place to change a setting or as navigation, and a list page
that is the parent of a judged page without being named itself, is captured once; the palette
and mode variants go to the judged pages, and the incidental pages are dropped before any variant
of a judged page. Stubs only (fixture pages, no live Watchtower).
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent))
sys.path.insert(0, str(_HERE))

from lib.reviewer import judge_cli  # noqa: E402
from test_t5513_capture_plan import _capturer, _crit, _setup  # noqa: E402

T2741_TITLE = ("[REVIEW] The close-arc CTA still reads as a button you would press, across palettes: "
               "on http://wt.test:3000/arcs/readme-first-run, at the close block, cycling the six "
               "palettes in light and dark at http://wt.test:3000/settings/appearance, the label "
               "stays legible on its fill and it reads as the primary action, not a link or badge.")
ARC = "/arcs/readme-first-run"


def _t2741(tmp_path, monkeypatch, cap=None):
    if cap is not None:
        monkeypatch.setenv("FW_REVIEWER_JUDGE_MAX_CAPTURES", str(cap))
    _setup(tmp_path, monkeypatch, pages=[ARC, "/settings/appearance", "/arcs"])
    return judge_cli._gather_evidence(tmp_path, "T-2741", {"text": ""}, [_crit(T2741_TITLE)],
                                      _capturer([]), dry_run=True)


def test_t2741_keeps_every_variant_of_the_judged_page(tmp_path, monkeypatch):
    ev = _t2741(tmp_path, monkeypatch)
    arc = [k for k in ev["pages"] if judge_cli.split_key(k)[0] == ARC]
    assert len(arc) == 12                                         # 6 palettes x light/dark
    assert f"{ARC} [palette=console mode=dark]" in arc
    assert f"{ARC} [palette=bone mode=light]" in arc
    once = "/settings/appearance"
    assert [k for k in ev["pages"] if judge_cli.split_key(k)[0] == once] == \
        [f"{once} [palette=slate mode=light]"]
    # T-5709: `/arcs` is only derived (the criterion does not name it): a context page, captured
    # once, never required, so it is no longer an incidental page of the required plan.
    assert ev["context_pages"] == ["/arcs"]
    assert len(ev["pages"]) == 13 and ev["dropped"] == []
    assert ev["incidental"] == {"/settings/appearance": "where a setting is changed"}
    assert "Captured once, not per palette (the criterion does not judge it): `/settings/appearance`" \
        in "\n".join(judge_cli.plan_lines(ev))


def test_incidental_pages_go_before_any_judged_variant(tmp_path, monkeypatch):
    ev = _t2741(tmp_path, monkeypatch, cap=12)
    assert len(ev["pages"]) == 12
    assert all(judge_cli.split_key(k)[0] == ARC for k in ev["pages"])
    assert set(ev["dropped"]) == {"/settings/appearance [palette=slate mode=light]"}  # T-5709
    lines = "\n".join(judge_cli.plan_lines(ev))
    assert "`/settings/appearance [palette=slate mode=light]`" in lines


def test_judged_page_first_capture_is_never_dropped(tmp_path, monkeypatch):
    ev = _t2741(tmp_path, monkeypatch, cap=1)
    assert ev["pages"] == [f"{ARC} [palette=slate mode=light]"]
    assert len(ev["dropped"]) == 11 + 1          # T-5709: `/arcs` is a context page


def test_navigation_wording_marks_a_named_page_incidental(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/approvals", "/"])
    crit = _crit("The approvals card is legible across palettes",
                 "1. Navigate from http://wt.test:3000/ to the approvals page\n"
                 "2. Open http://wt.test:3000/approvals and check the card")
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [crit], _capturer([]), dry_run=True)
    assert [k for k in ev["pages"] if judge_cli.split_key(k)[0] == "/"] == ["/ [palette=slate]"]
    assert len([k for k in ev["pages"] if k.startswith("/approvals")]) == 6


def test_a_page_judged_and_also_navigated_from_stays_judged(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/arcs", "/arcs/x"])
    crit = _crit("The /arcs list and the arc page read well across palettes",
                 "Open /arcs/x from /arcs")
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [crit], _capturer([]), dry_run=True)
    assert ev["incidental"] == {}
    assert len(ev["pages"]) == 12


def test_all_pages_incidental_changes_nothing(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/settings/appearance"])
    crit = _crit("Switch the palette at /settings/appearance across palettes")
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [crit], _capturer([]), dry_run=True)
    assert ev["incidental"] == {} and len(ev["pages"]) == 6


def test_no_palette_fan_out_plan_is_unchanged(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=[ARC, "/arcs"])
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit(f"`{ARC}` shows the button")],
                                    _capturer([]), dry_run=True)
    # T-5709: `/arcs`, derived only, is a context page; the required plan is the named page
    assert ev["pages"] == [ARC] and ev["context_pages"] == ["/arcs"] and ev["dropped"] == []
