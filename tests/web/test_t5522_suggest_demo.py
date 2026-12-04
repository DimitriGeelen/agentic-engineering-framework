"""T-5522: the arc close form pre-fills a repo path over a URL.

A Watchtower /file/ URL is fetched and its page body judged; the page wraps the
file in ~40KB of markup. The repo path is validated as the file itself, so it is
the better pre-fill even when the URL appears first in the evidence text.
"""

import sys

sys.path.insert(0, ".")

from web.blueprints.arcs import _suggest_demo  # noqa: E402


def test_repo_path_preferred_over_earlier_url():
    ev = ("- live: http://192.168.1.5:3000/file/docs/reports/arc-015-demo.md\n"
          "- file: docs/reports/arc-015-demo.md\n")
    assert _suggest_demo(ev) == "docs/reports/arc-015-demo.md"


def test_url_used_when_no_repo_path():
    assert _suggest_demo("see https://example.org/demo.") == "https://example.org/demo"


def test_first_repo_path_wins():
    assert _suggest_demo("docs/reports/a.md and docs/reports/b.md") == "docs/reports/a.md"


def test_empty_evidence():
    assert _suggest_demo("") == ""
    assert _suggest_demo(None) == ""
