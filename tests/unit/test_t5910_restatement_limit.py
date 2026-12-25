"""T-5910 — a PROPOSED RESTATEMENT is held to the limit `restatement accept` enforces.

Origin: 010-termlink, 2026-12-25 (msg 1e607426, their T-1426). A seat proposed a 1,233-character
restatement; the operator accepted it as written and was refused (limit 400). Now the brief states
the limit, `record` marks a longer proposal needs-shorter-form, and `list` says so before the
operator tries. The recording tests go through the real `vl.record` on the T-3579 harness.
"""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli, restatement_cli as rc  # noqa: E402
import test_t3579_verdict_ledger as base  # noqa: E402
from test_t3579_verdict_ledger import root, _worker_attributed_reviewer  # noqa: E402,F401
from _review_runtime import hermetic_review_env  # noqa: E402,F401


def _amber(root, n, outcome="amber"):
    """Record a verdict whose restatement is exactly `n` characters; returns the ledger row."""
    base._task(root, base.TASTE)
    base._produce(root)
    guidance = f"The count is out of date.\nPROPOSED RESTATEMENT: {'x' * n}\nThe evidence meets it."
    base._rec(root, outcome=outcome, guidance=guidance)
    return base._lines(root, vl.VERDICTS)[-1]


def _task_text(root):
    return next((root / ".tasks" / "active").glob(f"{base.TASK}-*.md")).read_text()


def _brief():
    crit = [{"index": 1, "ac_index": 1, "body": "- [ ] [REVIEW] x", "render": False,
             "title": "x", "digest": "d"}]
    return judge_cli._build_brief("T-9", crit, rung=3, kind="claude", revision="abc")


def test_brief_states_the_limit_from_the_one_constant(monkeypatch):
    assert f"at most {rc.MAX_LEN} characters" in _brief()
    monkeypatch.setattr(rc, "MAX_LEN", 377)      # a copied number would not follow
    assert "at most 377 characters" in _brief()


@pytest.mark.parametrize("n", [401, 1233])
def test_over_limit_is_recorded_listed_and_refused_as_needing_a_shorter_form(root, monkeypatch, n, capsys):
    monkeypatch.delenv("CLAUDECODE", raising=False)
    row = _amber(root, n)
    mark = row["restatement"]
    assert (mark["status"], mark["length"], mark["limit"]) == (rc.NEEDS_SHORTER, n, rc.MAX_LEN)
    assert f"{n} characters (limit 400)" in mark["reason"] and "--text" in mark["reason"]
    assert row["outcome"] == "amber" and "x" * n in row["guidance"]      # the vote is kept whole

    [item] = rc.pending(root)
    assert item["needs_shorter_form"] == mark["reason"]
    assert rc.main(["list"]) == 0
    assert "NEEDS A SHORTER FORM" in capsys.readouterr().out
    [crit] = vl.status(base.TASK, 1, root)["criteria"]
    assert rc.NEEDS_SHORTER in crit["reason"]

    before = _task_text(root)
    for dry in (True, False):
        with pytest.raises(rc.Refused, match="needs a shorter form.*--text"):
            rc.accept(root, row["id"], dry_run=dry)
    assert _task_text(root) == before and not (root / rc.DECISIONS).exists()

    rc.accept(root, row["id"], text_override="[REVIEW] The short form")
    assert "- [ ] [REVIEW] The short form\n" in _task_text(root)


def test_at_the_limit_is_unmarked_and_accepted_as_written(root, monkeypatch, capsys):
    monkeypatch.delenv("CLAUDECODE", raising=False)
    row = _amber(root, 400)
    assert "restatement" not in row
    assert rc.pending(root)[0]["needs_shorter_form"] == ""
    assert rc.main(["list"]) == 0
    assert "NEEDS A SHORTER FORM" not in capsys.readouterr().out
    rc.accept(root, row["id"])
    assert "x" * 400 in _task_text(root)


def test_only_an_amber_is_marked(root):
    assert "restatement" not in _amber(root, 1233, outcome="red")


def test_a_row_recorded_before_the_mark_is_listed_the_same(root):
    row = _amber(root, 1233)
    row.pop("restatement")
    (root / vl.VERDICTS).write_text(json.dumps(row) + "\n")
    assert "1233 characters" in rc.pending(root)[0]["needs_shorter_form"]


def test_the_row_hash_covers_the_mark(root):
    row = _amber(root, 1233)
    bare = {k: v for k, v in row.items() if k != "restatement"}
    assert vl.verdict_hash(row) != vl.verdict_hash(bare)
