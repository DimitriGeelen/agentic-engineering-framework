"""T-5894: an evidence quote of rendered text (markdown emphasis removed) is found in a file that
writes the emphasis, and nothing looser: different words, or an identifier's underscores, still
have to match as written.

Hermetic: a temp git repo; the reviewed revision is its HEAD.
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import vote_checker as vc  # noqa: E402

TASK_TEXT = """# T-1: demo

## Decisions
- **Operator, verbatim:** "A"
- **Chose:** A. Because it is simpler.

## Notes
4. **No planning or task policy.** TermLink routes
   messages between sessions.
5. The helper is `snake_case_name` in lib/a_b.py.
"""


def _git(root, *a):
    return subprocess.run(["git", *a], cwd=root, check=True, capture_output=True,
                          text=True).stdout


@pytest.fixture
def repo(tmp_path):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@t")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / "T-1.md").write_text(TASK_TEXT)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    return tmp_path, _git(tmp_path, "rev-parse", "HEAD").strip()


@pytest.mark.parametrize("quote,line", [
    ('- Operator, verbatim: "A"', 4),
    ("- Chose: A. Because it is simpler.", 5),
    ("4. No planning or task policy. TermLink routes messages between sessions.", 8),
])
def test_rendered_quotes_from_the_field_report_are_found(repo, quote, line):
    root, rev = repo
    got = vc.check_quote(quote, f"T-1.md:{line}", root, rev)
    assert got["result"] == "not-found"          # verbatim still does not match
    assert got["plain"] in ("found-at-location", "found-elsewhere")
    assert vc._found(got)


def test_a_changed_word_is_still_not_found(repo):
    root, rev = repo
    got = vc.check_quote("- Chose: B. Because it is simpler.", "T-1.md:5", root, rev)
    assert got["plain"] == "not-found"
    assert not vc._found(got)


def test_identifier_underscores_are_content(repo):
    root, rev = repo
    as_written = vc.check_quote("snake_case_name", "T-1.md:10", root, rev)
    assert vc._found(as_written)
    squashed = vc.check_quote("snakecasename", "T-1.md:10", root, rev)
    assert not vc._found(squashed)
    path = vc.check_quote("lib/a_b.py", "T-1.md:10", root, rev)
    assert vc._found(path)
    assert not vc._found(vc.check_quote("lib/ab.py", "T-1.md:10", root, rev))


def test_backticks_are_rendering(repo):
    root, rev = repo
    assert vc._found(vc.check_quote("The helper is snake_case_name in lib/a_b.py.",
                                    "T-1.md:10", root, rev))


def test_plain_helper():
    assert vc._plain("- **Chose:** A.") == "- Chose: A."
    assert vc._plain("__bold__ and *it* and `code`") == "bold and it and code"
    assert vc._plain("snake_case_name a*b") == "snake_case_name a*b"


def test_rule_quote_in_criterion_uses_the_same_comparison():
    r = vc._rule_check('criterion: "No planning or task policy."',
                       "4. **No planning or task policy.** TermLink routes …")
    assert r["quote_in_criterion"] is True
