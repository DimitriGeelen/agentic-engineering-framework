"""T-5688: a route that directly follows a `$(…)` command substitution is a page only when the
substitution yields the Watchtower URL. T-4458's If-not line `cat /proc/$(cat …/watchtower.pid)/fd/2`
made the judge capture `/fd/2` (HTTP 404) and the ledger refuse every green. The machine form
`$(cd /x && bin/fw watchtower url)/designer` (T-4624) must keep deriving `/designer`.

Hermetic: a tmp project root with its own watchtower.url."""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent))

from lib import evidence_need  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402

T4458_IF_NOT = ("**If not:** Read the server log: "
                "`cat /proc/$(cat /opt/999-Agentic-Engineering-Framework/.context/working/watchtower.pid)/fd/2 "
                "| tail -50`")


def _root(tmp_path: Path) -> Path:
    (tmp_path / ".context/working").mkdir(parents=True)
    (tmp_path / ".context/working/watchtower.url").write_text("http://192.0.2.7:3000\n")
    return tmp_path


def test_proc_fd_after_substitution_is_not_a_page():
    assert evidence_need.page_routes(T4458_IF_NOT) == []
    assert not evidence_need.names_page(T4458_IF_NOT)


def test_pwd_substitution_is_not_a_page():
    assert evidence_need.page_routes("run `ls $(pwd)/foo`") == []
    assert evidence_need.page_routes("ls $(pwd)/foo/bar and $(git rev-parse --show-toplevel)/web") == []
    assert evidence_need.route_templates("cat $(pwd)/tasks/<id>") == []


def test_judge_does_not_capture_fd_2(tmp_path):
    assert "/fd/2" not in judge_cli._criterion_pages(_root(tmp_path), T4458_IF_NOT)


def test_watchtower_url_substitution_still_derives_page(tmp_path):
    root = _root(tmp_path)
    for text in ("open $(bin/fw watchtower url)/designer",
                 "curl -sf \"$(cd /opt/x && bin/fw watchtower url)/designer\""):
        assert evidence_need.page_routes(text) == ["/designer"], text
        assert evidence_need.names_page(text)
        assert "/designer" in judge_cli._criterion_pages(root, text)


def test_watchtower_url_substitution_still_derives_template():
    text = "open $(cd /opt/x && bin/fw watchtower url)/arcs/<slug>/close"
    assert evidence_need.route_templates(text) == ["/arcs/<slug>/close"]
    assert evidence_need.names_page(text)


def test_other_routes_in_the_same_text_survive():
    text = "Open /approvals; if not: `cat /proc/$(cat x.pid)/fd/2`"
    assert evidence_need.page_routes(text) == ["/approvals"]
