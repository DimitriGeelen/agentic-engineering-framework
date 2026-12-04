"""T-5528: the `**Restated:**` note `fw reviewer restatement accept` writes under a criterion is
framework text, not the producer's. It quotes the old title, so classifying it kept a risk
keyword the restatement removed (e.g. 'Tier 0') firing. Fixture text only, no live repo state."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import delegation as dl  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import restatement_cli as rc  # noqa: E402

TASK = """---
id: T-9001
workflow_type: build
---

## Acceptance Criteria

### Human
- [ ] [REVIEW] The pending Tier 0 section on the approvals page lists 3 rows
  **Steps:**
  1. Open the page
  **Expected:** 3 rows
  **If not:** note it
"""
CLEAN = "[REVIEW] The approvals page lists every pending row"


def _restated(new=CLEAN):
    crit = dl.human_criteria(TASK)[0]
    lines = rc.restated_lines(crit, new, "V-1", "2026-12-04")
    text = TASK.replace("\n".join(crit.lines), "\n".join(lines))
    return crit, dl.human_criteria(text)[0]


def test_restated_note_is_not_producer_text():
    _, new = _restated()
    assert "**Restated:**" in new.body_text
    assert "**Restated:**" not in new.producer_text
    assert "Tier 0" not in new.producer_text


def test_dropped_keyword_no_longer_fires():
    old, new = _restated()
    assert dl.risk_hit(old) == ("tier0-or-bypass", "Tier 0")   # the original title fires
    assert dl.risk_hit(new) == ("", "")


def test_keyword_kept_in_new_title_still_fires():
    _, new = _restated("[REVIEW] The pending Tier 0 section lists every row")
    assert dl.risk_hit(new)[0] == "tier0-or-bypass"


def test_digest_still_covers_the_restated_note():
    """The digest reads the raw lines, so the note (and a later edit of it) still counts."""
    crit = dl.human_criteria(TASK)[0]
    lines = rc.restated_lines(crit, CLEAN, "V-1", "2026-12-04")
    with_note = "\n".join(lines)
    without_note = "\n".join(ln for ln in lines if "**Restated:**" not in ln)
    a = dl.human_criteria(TASK.replace("\n".join(crit.lines), with_note))[0]
    b = dl.human_criteria(TASK.replace("\n".join(crit.lines), without_note))[0]
    assert a.producer_text == b.producer_text
    assert vl.criterion_digest(a) != vl.criterion_digest(b)


def test_producer_written_restated_word_elsewhere_is_kept():
    """Only a line that STARTS with the note is skipped, like the reviewer notes."""
    text = TASK.replace("**If not:** note it", "**If not:** note it; **Restated:** is fine")
    crit = dl.human_criteria(text)[0]
    assert "**Restated:** is fine" in crit.producer_text


def test_reviewer_still_sees_the_restated_note():
    """judge_cli tells the reviewer to read a `**Restated:**` line; it must still be shown."""
    _, new = _restated()
    assert "**Restated:**" in vl.criterion_text(new)
    assert "**Restated:**" in vl.criterion_body(new)
