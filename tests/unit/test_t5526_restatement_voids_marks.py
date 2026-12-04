"""T-5526: accepting a reviewer restatement must say which mention marks it voids.

2026-12-04, T-2240 AC#1: the operator accepted V-20261204-9f360b20, the new title changed
the criterion digest, mention mark MM-1e2c4538 went void without a word, and the criterion
fell back to operator-only. Accept now names the voided marks and the new text's risk hits,
and prints the exact `fw reviewer mention record` lines. It never records a mark itself.

tmp_path roots only: this repo's real ledgers are never read or written."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import mention_mark as mm  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.delegation import human_criteria  # noqa: E402
from lib.reviewer import restatement_cli as rc  # noqa: E402

TASK_ID = "T-9001"
TASK = """---
id: T-9001
name: fixture
workflow_type: build
---

# T-9001

## Acceptance Criteria

### Human
- [ ] [REVIEW] The pending Tier 0 section on the approvals page lists 3 rows
  **Steps:**
  1. Open the page
  **Expected:** 3 rows
  **If not:** note it
- [ ] [REVIEW] The page lists 3 projects
  **Expected:** 3 rows

## Verification
"""
NEW_MENTION = "[REVIEW] The pending Tier 0 section on the approvals page lists every row"
NEW_CLEAN = "[REVIEW] The approvals page lists every pending row"


def _crit(text, ac):
    return next(c for c in human_criteria(text) if c.index == ac)


def _verdict(vid, ac, proposal, digest):
    return {"id": vid, "task": TASK_ID, "ac": ac, "ac_digest": digest, "outcome": "amber",
            "guidance": f"Out of date.\nPROPOSED RESTATEMENT: `{proposal}`\n",
            "reviewer": "r1", "ts": "2026-12-04T10:00:00Z"}


def _mark_row(mid, ac, digest, keyword="Tier 0", by="operator"):
    return {"ts": "2026-12-04T09:00:00Z", "id": mid, "task": TASK_ID, "ac": ac,
            "ac_digest": digest, "keyword": keyword, "class": "tier0-or-bypass",
            "note": "a section name on the page, not an approval", "by": by}


@pytest.fixture
def proj(tmp_path, monkeypatch):
    (tmp_path / ".tasks" / "active").mkdir(parents=True)
    (tmp_path / ".context" / "reviews").mkdir(parents=True)
    task = tmp_path / ".tasks" / "active" / "T-9001-fixture.md"
    task.write_text(TASK)
    d1 = vl.criterion_digest(_crit(TASK, 1))
    d2 = vl.criterion_digest(_crit(TASK, 2))
    rows = [_verdict("V-1", 1, NEW_MENTION, d1), _verdict("V-2", 1, NEW_CLEAN, d1),
            _verdict("V-3", 2, "[REVIEW] The page lists every project", d2)]
    (tmp_path / vl.VERDICTS).write_text("".join(json.dumps(r) + "\n" for r in rows))
    marks = [_mark_row("MM-1e2c4538", 1, d1),
             _mark_row("MM-00000001", 1, d1, by="agent-override")]
    (tmp_path / mm.MARKS).write_text("".join(json.dumps(r) + "\n" for r in marks))
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.delenv("CLAUDECODE", raising=False)
    monkeypatch.delenv("AI_AGENT", raising=False)
    return tmp_path, task


def _ledger(root):
    return (root / mm.MARKS).read_text()


def test_accept_names_the_voided_mark_and_prints_the_record_line(proj, capsys):
    root, task = proj
    before = _ledger(root)
    assert rc.main(["accept", "V-1"]) == 0
    out = capsys.readouterr().out
    assert "MM-1e2c4538" in out and "void" in out
    # an agent-override row never applied, so it is not reported as voided
    assert "MM-00000001" not in out
    assert "'Tier 0'" in out and "tier0-or-bypass" in out
    assert (f"reviewer mention record {TASK_ID} --ac 1 --keyword=\"Tier 0\"") in out
    # the operator still records it: accept writes nothing to the mark ledger
    assert _ledger(root) == before
    new = _crit(task.read_text(), 1)
    assert mm.active_mark(root, TASK_ID, new)[0] is None


def test_report_matches_what_record_would_accept(proj):
    root, task = proj
    rc.accept(root, "V-1")
    new = _crit(task.read_text(), 1)
    res = mm.after_restatement(root, TASK_ID, _crit(TASK, 1), new)
    assert [h["keyword"] for h in res["hits"]] == ["Tier 0"] and res["lifts"]
    # recording exactly the line printed lifts the criterion
    mm.record(root, TASK_ID, 1, "Tier 0", "a section name on the page")
    assert mm.active_mark(root, TASK_ID, new)[0] is not None


def test_report_is_what_the_classifier_sees_on_the_restated_criterion(proj, capsys):
    """V-2 drops 'Tier 0' from the title. Accept's own `**Restated:** … was: <old>` line still
    quotes it, but that line is framework text, not classified (T-5528), so no hit remains.
    The report says what the classifier sees, so any printed line is one `record` accepts."""
    root, task = proj
    assert rc.main(["accept", "V-2"]) == 0
    out = capsys.readouterr().out
    assert "MM-1e2c4538" in out
    new = _crit(task.read_text(), 1)
    res = mm.after_restatement(root, TASK_ID, _crit(TASK, 1), new)
    assert res["hits"] == []                       # T-5528: the old title no longer fires
    assert "reviewer mention record" not in out
    for h in res["hits"]:
        assert f"--keyword={json.dumps(h['keyword'])}" in out


def test_new_text_without_any_hit_says_no_mark_is_needed(proj):
    root, _ = proj
    clean = _crit(TASK, 2)          # no risk keyword anywhere
    res = mm.after_restatement(root, TASK_ID, _crit(TASK, 1), clean)
    assert [r["id"] for r in res["voided"]] == ["MM-1e2c4538"] and res["hits"] == []
    lines = mm.restatement_report(res, TASK_ID, 1)
    assert any("no risk keyword" in ln for ln in lines)
    assert not any("reviewer mention record" in ln for ln in lines)


def test_refusing_ledger_is_reported_not_raised(proj, capsys):
    root, _ = proj
    with (root / mm.MARKS).open("a") as fh:
        fh.write("not json\n")
    assert rc.main(["accept", "V-1"]) == 0
    assert "not checked" in capsys.readouterr().out


def test_dry_run_reports_the_same_and_writes_nothing(proj, capsys):
    root, task = proj
    before = _ledger(root)
    assert rc.main(["accept", "V-1", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "MM-1e2c4538" in out and "reviewer mention record" in out
    assert task.read_text() == TASK and _ledger(root) == before


def test_criterion_without_marks_prints_nothing_new(proj, capsys):
    root, _ = proj
    assert rc.main(["accept", "V-3"]) == 0
    out = capsys.readouterr().out
    assert "mention" not in out.lower()
    assert out.count("\n") == 2


def test_no_ledger_means_no_report(proj, capsys):
    root, _ = proj
    (root / mm.MARKS).unlink()
    assert rc.main(["accept", "V-1"]) == 0
    assert "mention" not in capsys.readouterr().out.lower()
