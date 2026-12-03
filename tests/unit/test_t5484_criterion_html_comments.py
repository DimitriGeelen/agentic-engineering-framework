"""T-5484: an HTML comment is not part of a Human criterion's body.

The criterion parser (lib/delegation.py parse_criteria) slices a criterion from its checkbox to
the next criterion or subhead, so the shipped template's `### Human` guidance comment, which
mentions screenshots and .png, became the tail of the last criterion. The reviewer brief then
told the reviewer "The evidence for Criterion 1 is images" for a shell-and-text criterion
(T-4706). The fix strips comments for classification and brief text (`Criterion.text_lines`,
`producer_text`, `verdict_ledger.criterion_text`) and keeps the digest input
(`criterion_body`) exactly as it was, so recorded verdicts, rulings and mention marks stay bound.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import verdict_ledger as vl  # noqa: E402
from lib.delegation import human_criteria, strip_html_comments  # noqa: E402
from lib.reviewer.judge_cli import names_image  # noqa: E402


def _task(human: str) -> str:
    return ("---\nid: T-9\nname: x\nworkflow_type: build\n---\n\n# T-9\n\n"
            "## Acceptance Criteria\n\n### Agent\n- [x] done\n\n### Human\n"
            + human + "\n## Verification\n\ntrue\n")


#: T-4706's real criterion, followed by the template's Human guidance comment (abridged, with
#: the words that fired the image tests kept verbatim).
T4706 = """- [ ] [RUBBER-STAMP] Install the regenerated crontab so the Watchtower keep-alive (`watchtower-ensure-5m`) runs
  **Steps:**
  1. `cd /opt/999-Agentic-Engineering-Framework && bin/fw cron install && grep -c "watchtower ensure" /etc/cron.d/agentic-audit-999-agentic-engineering-framework`
  **Expected:** prints `1`; `bin/fw doctor` then shows `Cron registry in sync` (the Verification line that checks it turns green).
  **If not:** run `bin/fw cron status` and note the error.

<!-- Criteria requiring human verification (UI/UX, subjective quality). Not blocking.
     [REVIEW] example (genuine human judgment):
       - [ ] [REVIEW] Dashboard renders correctly
         **Steps:**
         1. Open https://example.com/dashboard in browser
         **Expected:** All panels visible, no console errors
         **If not:** Screenshot the broken panel and note the console error
-->

<!--
  listed state needs screenshots at every UX_SHOT_WIDTHS width:
  fw ux shots <T-ID> <state>=<URL>. This comment is inert: the gate ignores it.
-->
"""

PNG = """- [ ] [REVIEW] The dashboard header is aligned
  **Steps:**
  1. Open `docs/shots/header@1440.png`
  **Expected:** the title and the menu share one baseline
  **If not:** note the offset
"""

SHOT = """- [ ] [REVIEW] The empty state reads well
  **Steps:**
  1. Look at the attached screenshot of the empty state
  **Expected:** one sentence, no jargon
  **If not:** note the wording
"""

BETWEEN = """- [ ] [REVIEW] First criterion about the cron line
  **Expected:** prints `1`
<!-- a note between two criteria
     naming header@1920.png and a screenshot
     over several lines -->
- [ ] [REVIEW] Second criterion about the doctor line
  **Expected:** shows `in sync`
"""

#: Digests computed by the code BEFORE T-5484 (git HEAD 20c51c2f0) on these exact fixtures.
#: They must not move: a recorded verdict, ruling or mention mark is bound to them.
PINNED = {
    "T4706#1": "20590fd7573d",
    "PNG#1": "9435145ed6c8",
    "SHOT#1": "18c04ca699cc",
    "BETWEEN#1": "d927f843d4db",
    "BETWEEN#2": "1a4b8382fb82",
}


def _crits(human):
    return human_criteria(_task(human))


def test_t4706_criterion_is_not_image_evidence():
    (c,) = _crits(T4706)
    assert names_image(f"{c.title}\n{vl.criterion_body(c)}")      # the leak, still in the raw body
    text = vl.criterion_text(c)
    assert not names_image(f"{c.title}\n{text}")
    assert "<!--" not in text and "Screenshot" not in text and "Dashboard" not in text
    assert "**If not:** run `bin/fw cron status`" in text
    assert "<!--" not in c.producer_text and "screenshots" not in c.producer_text
    assert c.expected.startswith("prints `1`") and "Screenshot" not in c.expected


def test_real_png_and_screenshot_criteria_still_image_evidence():
    for human in (PNG, SHOT):
        (c,) = _crits(human)
        assert vl.criterion_text(c) == vl.criterion_body(c)
        assert names_image(f"{c.title}\n{vl.criterion_text(c)}")


def test_multiline_comment_between_criteria_leaks_into_neither():
    a, b = _crits(BETWEEN)
    assert (a.index, b.index) == (1, 2)
    for c in (a, b):
        text = vl.criterion_text(c)
        assert "png" not in text and "screenshot" not in text and "several lines" not in text
        assert not names_image(f"{c.title}\n{text}")
        assert "note between" not in c.producer_text
    assert vl.criterion_text(b).endswith("shows `in sync`")


def test_digests_unchanged():
    got = {}
    for name, human in (("T4706", T4706), ("PNG", PNG), ("SHOT", SHOT), ("BETWEEN", BETWEEN)):
        for c in _crits(human):
            got[f"{name}#{c.index}"] = vl.criterion_digest(c)
    assert got == PINNED


def test_strip_keeps_inline_text_and_uncommented_lines():
    assert strip_html_comments(["a", "", "b"]) == ["a", "", "b"]
    assert strip_html_comments(["keep <!-- drop --> this", "<!-- whole -->", "x"]) == ["keep  this", "x"]
    assert strip_html_comments(["a <!-- open", "inside", "close --> b"]) == ["a", " b"]
