"""T-5542: a criterion that names a closed arc's pages literally (T-5517 AC#1 named
`/arcs/onboarding-shape-detection/close`, closed by T-5518 the same day) got those pages and
nothing else: the reviewer saw a closed arc and had to find out from the YAML why.

Now: the brief says the named arc is not in progress, and the plan adds in-progress arcs in the
state the criterion asks about (with / without a close recommendation); when none exists, the
brief says so. A closed or draft arc is never picked for a placeholder. Stubs only.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent))
sys.path.insert(0, str(_HERE))

from lib.reviewer import judge_cli  # noqa: E402
from test_t5513_capture_plan import FULL, _arcs, _capturer, _crit, _setup  # noqa: E402

CRIT = ("Arc pages no longer ask you to decide an arc the agent has not advised on",
        "when no close recommendation exists. Steps: 1. Open "
        "http://wt.test:3000/arcs/old-arc/close 2. Open http://wt.test:3000/arcs/old-arc")


def _closed(tmp_path, slug):
    (tmp_path / f".context/arcs/{slug}.yaml").write_text(
        "status: closed\nclosed_at: 2026-12-04T12:38:15Z\n")


def test_named_closed_arc_is_said_and_in_progress_arcs_are_added(tmp_path, monkeypatch):
    _arcs(tmp_path, {"b-none": "in-progress", "c-rec": "in-progress", "d-draft": "draft"})
    _closed(tmp_path, "old-arc")
    _setup(tmp_path, monkeypatch, pages=["/arcs/old-arc/close", "/arcs/old-arc"], site={
        "/arcs/b-none/close": (200, FULL + "No close recommendation yet"),
        "/arcs/c-rec/close": (200, FULL + "Agent Recommendation")})
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit(*CRIT)],
                                    _capturer([]), dry_run=True)
    assert ev["pages"][:2] == ["/arcs/old-arc/close", "/arcs/old-arc"]   # still captured
    assert "/arcs/b-none/close" in ev["pages"] and "/arcs/b-none" in ev["pages"]
    assert "/arcs/c-rec/close" in ev["pages"]
    assert not any("d-draft" in p for p in ev["pages"])
    assert ev["labels"]["/arcs/old-arc/close"].startswith("arc old-arc, closed")
    assert ev["labels"]["/arcs/b-none/close"] == "arc b-none, without a close recommendation"
    notes = "\n".join(ev["state_notes"])
    assert "arc old-arc that the criterion names is closed (since 2026-12-04T12:38:15Z)" in notes
    assert "not in progress" in notes
    brief = judge_cli._build_brief("T-9", [_crit(*CRIT)], evidence=ev)
    assert "is closed (since 2026-12-04T12:38:15Z)" in brief


def test_no_in_progress_arc_is_said_and_no_closed_arc_is_substituted(tmp_path, monkeypatch):
    _arcs(tmp_path, {"d-draft": "draft"})
    _closed(tmp_path, "old-arc")
    _closed(tmp_path, "other-closed")
    _setup(tmp_path, monkeypatch, pages=["/arcs/old-arc/close"])
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""}, [_crit(*CRIT)],
                                    _capturer([]), dry_run=True)
    assert ev["pages"] == ["/arcs/old-arc/close"]
    assert "state not present: no in-progress arc in .context/arcs to open" in ev["state_notes"]
    assert any("arc old-arc that the criterion names is closed" in n for n in ev["state_notes"])


def test_named_in_progress_arc_adds_nothing(tmp_path, monkeypatch):
    _arcs(tmp_path, {"live": "in-progress", "other": "in-progress"})
    _setup(tmp_path, monkeypatch, pages=["/arcs/live/close", "/arcs"])
    ev = judge_cli._gather_evidence(tmp_path, "T-9", {"text": ""},
                                    [_crit("x", "Open http://wt.test:3000/arcs/live/close")],
                                    _capturer([]), dry_run=True)
    # T-5709: `/arcs`, derived only, is a context page
    assert ev["pages"] == ["/arcs/live/close"] and ev["context_pages"] == ["/arcs"]
    assert ev["state_notes"] == []
    assert "/arcs/live/close" not in ev["labels"]
