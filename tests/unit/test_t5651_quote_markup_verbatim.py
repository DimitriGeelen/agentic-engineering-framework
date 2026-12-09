"""T-5651 — a quoted Evidence keeps Markdown-looking characters verbatim.

The strict reader stripped every `**` from a seat's vote (to tolerate `**Vote:** green`), which
also stripped it from inside quoted code (`**_ghost_report(...)`), so the row's quote no longer
matched the source and the vote checker reported not-found. Bold labels must still parse.
"""
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))

from lib import verdict_format as vf  # noqa: E402
from lib import vote_checker as vc  # noqa: E402

TASK = "T-9651"
QUOTES = [
    "return _ok(v=v, **_ghost_report(i, minted))",
    "x = a * b * c",
    "def __init__(self, **kw):",
    "run `fw doctor` first",
    "**bold** and __under__ and *it*",
]


def _vote(quote: str, bold_labels: bool = False) -> str:
    def lab(s):
        return f"**{s}:**" if bold_labels else f"{s}:"
    return f"""===VERDICT===
format: verdict/1
task: {TASK}
reviewer: reviewer-judge-x:claude
round: 1
vote: green
failed: []

## AC1 The code line is present
{lab('Vote')} green
{lab('Evidence')} "{quote}"
{lab('Location')} src/mod.py:2
{lab('Rule')} criterion: "the code line is present"
{lab('Conclusion')} The line is at that location, so the clause holds.

## Counter-search
Searched: the module
Found: nothing contrary

## Change-my-mind
The line missing from src/mod.py.
===END===
"""


@pytest.mark.parametrize("bold", [False, True])
@pytest.mark.parametrize("quote", QUOTES)
def test_quote_kept_verbatim(quote, bold):
    parsed, problems = vf.parse_vote(_vote(quote, bold), task=TASK, expected_acs=[1])
    assert problems == {}
    structured = vf.accepted(parsed, problems)[1]
    assert structured["criterion"]["evidence"] == [f'"{quote}"']


@pytest.mark.parametrize("quote", QUOTES)
def test_vote_checker_finds_the_verbatim_quote(tmp_path, quote):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "mod.py").write_text("# header\n" + quote + "\n")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"],
                   cwd=tmp_path, check=True)
    rev = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tmp_path, check=True,
                         capture_output=True, text=True).stdout.strip()
    parsed, problems = vf.parse_vote(_vote(quote, True), task=TASK, expected_acs=[1])
    q = vc._QUOTE_RE.match(vf.accepted(parsed, problems)[1]["criterion"]["evidence"][0])
    assert q is not None
    got = vc.check_quote(next(g for g in q.groups() if g is not None), "src/mod.py:2",
                         tmp_path, rev)
    assert got["result"] == "found-at-location", got


def test_bold_outside_quotes_still_stripped():
    text = '**Evidence:** "a **b**" and **c**'
    assert vf._clean(text) == 'Evidence: "a **b**" and c'
