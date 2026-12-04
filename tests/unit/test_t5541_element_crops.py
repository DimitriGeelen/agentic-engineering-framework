"""T-5541: /approvals is ~56,900 px; the judge's page capture stops at 16,000 px, so the elements
T-2026 AC#1 names (verdict pills GO/DEFER/NO-GO/NO-REC, the filter-button row, [HIGH]/[MED]/[LOW]
severity tags) were out of range and the reviewer returned not-evaluated.

Now: when a criterion names elements, the judge plans a crop of each element (by text or by
selector) for every palette/mode key of the planned pages, captures it beside the page captures,
and names each crop in the brief. The ledger's required pages are unchanged. Stubs only.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent))
sys.path.insert(0, str(_HERE))

from lib.reviewer import judge_cli  # noqa: E402
from test_t5513_capture_plan import _capturer, _crit, _setup  # noqa: E402

T2026 = ("Approvals content reads cleanly under the selected palette; verdict pills, filter "
         "buttons, and severity tags keep contrast",
         "2. Open `WT/approvals` and switch palettes at `/settings/appearance` across "
         "`linen / stone`\n3. Check the agent verdict pills (GO/DEFER/NO-GO/NO-REC), the "
         "arc-closure pills, the filter-button row (GO/DEFER/NO-GO/Review), severity tags "
         "([HIGH]/[MED]/[LOW]), and `.wt-submit`\n**Expected:** the DEFER pill (`--wt-warn`) "
         "keeps `#1a1a1a` dark text; `#fff` is wrong")


def test_element_targets_are_read_from_the_criterion():
    ts = judge_cli.element_targets("\n".join(T2026))
    assert [(t["kind"], t["name"]) for t in ts] == [
        ("text", "verdict pills"), ("text", "filter-button row"), ("text", "severity tags"),
        ("selector", ".wt-submit")]
    assert ts[0]["alts"] == ["GO", "DEFER", "NO-GO", "NO-REC"]
    assert ts[2]["alts"] == ["[HIGH]", "[MED]", "[LOW]"]
    assert judge_cli.element_targets("open /approvals and look at it") == []


def _crop_stub(asked: list, absent=("severity tags",)):
    def crop(base, plan, out, cap):
        asked.extend(plan)
        out.mkdir(parents=True, exist_ok=True)
        res, taken = [], 0
        for i, (key, t) in enumerate(plan):
            if t["name"] in absent:
                res.append({"key": key, "target": t["name"], "paths": [], "error": judge_cli.NOT_FOUND})
                continue
            if taken >= cap:
                res.append({"key": key, "target": t["name"], "paths": [], "error": judge_cli.OVER_CAP})
                continue
            f = out / judge_cli._crop_name(i, key, t)
            f.write_bytes(b"png")
            taken += 1
            res.append({"key": key, "target": t["name"], "paths": [f], "error": ""})
        return res
    return crop


def test_named_elements_get_one_crop_per_palette_key(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/approvals", "/settings/appearance"])
    monkeypatch.setattr(judge_cli, "_incidental_pages",
                        lambda text, pages: {"/settings/appearance": "where a setting is changed"})
    crit = _crit(*T2026)
    asked = []
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [crit], _capturer([]),
                                    dry_run=False, crop=_crop_stub(asked))
    approvals = [k for k in ev["pages"] if k.startswith("/approvals")]
    assert len(approvals) == 2 * len(judge_cli.PALETTES)     # "dark text": light and dark
    assert [k for k, _ in asked] == [k for k in approvals for _ in range(4)]   # page-major
    assert not any(k.startswith("/settings") for k, _ in asked)               # incidental page
    assert all(c["page"] in ev["pages"] for c in ev["captures"])               # ledger unchanged
    assert not any("crop-" in c["path"] for c in ev["captures"])
    lines = "\n".join(judge_cli.plan_lines(ev))
    assert "Element crops (T-5541)" in lines
    assert "verdict pills (GO/DEFER/NO-GO/NO-REC) on `/approvals [palette=linen mode=light]`" in lines
    assert lines.count("severity tags ([HIGH]/[MED]/[LOW]) on `/approvals`: not found on the page") == 1
    assert "Element crops over the cap" in lines                 # 36 found, cap 24
    brief = judge_cli._build_brief("T-9", [crit], evidence=ev)
    assert "crop-01-approvals-palette-slate" in brief and "Element crops (T-5541)" in brief


def test_dry_run_names_the_plan_and_the_cap(tmp_path, monkeypatch):
    monkeypatch.setenv("FW_REVIEWER_JUDGE_MAX_CAPTURES", "5")
    _setup(tmp_path, monkeypatch, pages=["/approvals"])
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit(*T2026)], _capturer([]),
                                    dry_run=True)
    assert len(ev["crop_plan"]) == len(ev["pages"]) * 4
    lines = "\n".join(judge_cli.plan_lines(ev))
    assert "- planned: verdict pills (GO/DEFER/NO-GO/NO-REC) on `/approvals`" in lines
    assert "At most 5 crops are taken (REVIEWER_JUDGE_MAX_CAPTURES)" in lines


def test_no_named_element_means_no_crop(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, pages=["/approvals"])
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit("/approvals shows cards")],
                                    _capturer([]), dry_run=True)
    assert ev["crop_plan"] == [] and "Element crops" not in "\n".join(judge_cli.plan_lines(ev))
