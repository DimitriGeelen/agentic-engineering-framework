"""T-5491 — a criterion that MENTIONS two risk keywords needs one mark per hit, and the verbs
must agree on the NEXT unmarked hit. Before the fix `record` bound only to the raw first hit,
so the second could never be marked and the criterion could never be lifted. tmp_path roots
only: this repo's real ledgers are never written."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import delegation_widening as dw  # noqa: E402
from lib import mention_mark as mm  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.delegation import OPERATOR_ONLY, classify, human_criteria, risk_hit  # noqa: E402

from test_t3579_verdict_ledger import (  # noqa: E402,F401  (fixtures + autouse)
    TASK, _task, _text, hermetic_review_env, root,
)

# The T-2240 shape: a wording check that names two bypass mechanisms
TWO_MENTIONS = ("- [ ] [REVIEW] The block message reads cleanly and names both "
                "`FW_SKIP_SELF_VENDOR_CHECK=1` and `git push --no-verify`\n"
                "  **Steps:**\n  1. Read it\n  **Expected:** tidy\n  **If not:** note it\n")
FIRST, SECOND = "FW_SKIP_SELF_VENDOR_CHECK", "--no-verify"


@pytest.fixture()
def operator(monkeypatch):
    monkeypatch.delenv("CLAUDECODE", raising=False)
    monkeypatch.delenv("AI_AGENT", raising=False)


def _crit(root, ac=1):
    return next(c for c in human_criteria(_text(root)) if c.index == ac)


def _mark(root, keyword, dry_run=False):
    return mm.record(root, TASK, 1, keyword, "only named in a message", dry_run=dry_run)


def test_shape_two_hits_in_order(root, operator):
    _task(root, TWO_MENTIONS)
    c = _crit(root)
    assert risk_hit(c) == ("tier0-or-bypass", FIRST)
    assert risk_hit(mm.without_hit(c, FIRST)) == ("tier0-or-bypass", SECOND)


def test_record_accepts_the_next_hit_and_refuses_any_other_word(root, operator):
    _task(root, TWO_MENTIONS)
    with pytest.raises(mm.Refused, match=f"is '{FIRST}'"):      # no mark yet: first hit only
        _mark(root, SECOND, dry_run=True)
    first = _mark(root, FIRST)
    ch = mm.chain(root, TASK, _crit(root))
    assert [r["id"] for r in ch["applied"]] == [first["id"]] and ch["hit"] == SECOND
    for word in (FIRST, "git push", "x"):                        # already-marked or other word
        with pytest.raises(mm.Refused, match=f"is '{SECOND}'.*already marked"):
            _mark(root, word, dry_run=True)
    assert _mark(root, SECOND, dry_run=True)["keyword"] == SECOND
    # one mark covers one hit: still operator-only after the first mark alone
    w, why = dw.active_widening(root, TASK, _text(root), _crit(root))
    assert w is None and SECOND in why and first["id"] in why
    second = _mark(root, SECOND)
    assert second["ac_digest"] == first["ac_digest"] == vl.criterion_digest(_crit(root))
    w, why = dw.active_widening(root, TASK, _text(root), _crit(root))
    assert w is not None and w["id"] == second["id"] and why == ""
    with pytest.raises(mm.Refused, match="already reviewer-judged: nothing to mark"):
        _mark(root, SECOND, dry_run=True)
    assert classify(_crit(root)).delegation_class == OPERATOR_ONLY   # classifier unchanged


def test_candidates_names_the_next_hit_and_lifts_only_when_nothing_remains(root, operator):
    _task(root, TWO_MENTIONS)
    rows = mm.candidates(root, TASK)
    assert [(r["keyword"], r["lifts"]) for r in rows] == [(FIRST, False)]
    assert SECOND in rows[0]["remains"]
    first = _mark(root, FIRST)
    rows = mm.candidates(root, TASK)
    assert [(r["keyword"], r["lifts"], r["already"], r["marked"]) for r in rows] == \
        [(SECOND, True, [first["id"]], "")]
    second = _mark(root, SECOND)
    assert mm.candidates(root, TASK)[0]["marked"] == second["id"]


def test_a_mark_on_an_old_digest_does_not_count(root, operator):
    f = _task(root, TWO_MENTIONS)
    first = _mark(root, FIRST)
    f.write_text(f.read_text().replace("reads cleanly", "reads cleanly at 1024px"))
    ch = mm.chain(root, TASK, _crit(root))
    assert ch["applied"] == [] and ch["hit"] == FIRST
    assert any(first["id"] in w and "edited since" in w for w in ch["ignored"])
    with pytest.raises(mm.Refused, match=f"is '{FIRST}'"):
        _mark(root, SECOND, dry_run=True)
    assert _mark(root, FIRST, dry_run=True)["keyword"] == FIRST


def test_an_agent_override_row_never_starts_the_chain(root, operator):
    _task(root, TWO_MENTIONS)
    first = _mark(root, FIRST)
    p = root / mm.MARKS
    p.write_text(json.dumps({**first, "by": "agent-override"}) + "\n")
    ch = mm.chain(root, TASK, _crit(root))
    assert ch["applied"] == [] and ch["hit"] == FIRST
    with pytest.raises(mm.Refused, match=f"is '{FIRST}'"):
        _mark(root, SECOND, dry_run=True)


def test_recording_stays_operator_only(root, monkeypatch):
    _task(root, TWO_MENTIONS)
    monkeypatch.setenv("CLAUDECODE", "1")
    with pytest.raises(mm.Refused, match="operator's act"):
        _mark(root, FIRST)
    assert _mark(root, FIRST, dry_run=True)["dry_run"] is True
    assert not (root / mm.MARKS).exists()
