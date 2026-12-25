"""T-5883 (010-termlink T-1415): a reviewer seat that cannot observe an outcome is not an operator
escalation. An escalate names one of the operator's risk classes (`escalate:tier0`,
`escalate:secret-account`, `escalate:sovereignty`); any other is recorded as not-evaluated, with the
seat's words kept, and the panel follows its other seats.

`Escalate` (capital) in a worker's outcome is a bare escalate: the fixture `example_vote` gives a
class only to the plain lower-case word."""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t3580_judge_cli_test import TID, _judge, repo  # noqa: E402,F401
from test_t3579_verdict_ledger import (  # noqa: E402,F401  (fixtures: root, the autouse pair)
    TASK, TASTE, _lines, _rec, _task, _worker_attributed_reviewer, hermetic_review_env, root)
from test_t5449_seat_health import KindWorker, four  # noqa: E402,F401

from lib import verdict_format as vf  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.delegation import human_criteria  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402

_REAL_RECORD = vl.record
CLASSES = ["tier0", "secret-account", "sovereignty"]
BARE = "Escalate"
CODEX_TEXT = "have an authorized human/operator obtain the outputs"


@pytest.fixture
def panel(four, monkeypatch):
    monkeypatch.setattr(vl, "record", _REAL_RECORD)      # the judge's worker names itself
    return four


def _brief(kind="claude", **crit):
    return judge_cli._build_brief(TID, [{"index": 1, "ac_index": 1, "body": "x", "render": False,
                                         **crit}], kind=kind, revision="abc")


def _rows(root, kind):
    dids = {d["dispatch_id"] for d in vl._read(vl.DISPATCHES, root) if d.get("worker_kind") == kind}
    return [r for r in vl._read(vl.VERDICTS, root) if r["dispatch_id"] in dids]


def _task_text(root):
    return vl._find_task(root, TID)[0].read_text()


def _good(root):
    ctx = vl._task_ctx(root, TID)
    return vl.satisfying_verdict(ctx, next(c for c in human_criteria(ctx.text) if c.index == 1))


# ── 1. the brief ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind", ["claude", "codex"])
def test_the_brief_ties_escalate_to_the_three_risks(kind):
    b = _brief(kind)
    for want in (
        "- **escalate:<class>:** ONLY when the criterion itself needs the human for one of the three "
        "risks above. Name which one: `escalate:tier0`, `escalate:secret-account`, "
        "`escalate:sovereignty`, in that order, and say why.",
        "you have no access to the system",
        "Not being able to observe, run or reach something is never a reason to escalate",
        "Output recorded in the task (a runme log quoted verbatim, a Measured block) is evidence for "
        "you to judge",
        "- An escalate names exactly one risk class: ",
    ):
        assert want in b, want
    assert "needs the human. Say why." not in b
    if kind == "codex":
        assert ("Each vote is one of: green | amber | red | escalate:tier0 | escalate:secret-account | "
                "escalate:sovereignty | not-evaluated") in b


@pytest.mark.parametrize("crit,want", [
    ({"widened": {"id": "W-1", "ruling": "D-1"}}, "return amber, red or not-evaluated, naming what is missing"),
    ({"widened": {"id": "RL-1", "kind": "ruling", "ruling": "yes"}}, "return amber or not-evaluated"),
    ({"widened": {"id": "MM-1", "kind": "mention", "keyword": "tier 0"}}, "escalate, naming its risk class"),
    ({"class": judge_cli.OUTCOME_CLASS}, "is not yours: `escalate:secret-account`"),
    ({"class": judge_cli.OUTCOME_CLASS}, "recorded in the task (a runme log quoted verbatim, a Measured "
                                         "block naming its command) is command evidence too"),
    ({"class": judge_cli.OUTCOME_CLASS}, "return not-evaluated and say so; never escalate for that"),
])
def test_missing_evidence_is_never_red_or_escalate(crit, want):
    b = _brief(**crit)
    assert want in b and "red or escalate" not in b


# ── 2. the format ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw,want", [
    ("escalate:tier0", ("escalate", "tier0")), ("Escalate: Sovereignty", ("escalate", "sovereignty")),
    ("escalate", ("escalate", "")), ("escalate:", ("escalate", "")),
    ("escalate:cannot-observe", ("escalate", "")), ("escalate:tier0|sovereignty", ("escalate", "")),
    ("green", ("green", "")), ("green:tier0", ("green:tier0", "")), ("escalated", ("escalated", "")),
])
def test_split_vote(raw, want):
    assert vf.split_vote(raw) == want


@pytest.mark.parametrize("cls", CLASSES)
def test_a_classed_escalate_parses_as_one(cls):
    parsed, problems = vf.parse_vote(vf.example_vote(TID, {1: f"escalate:{cls}"}), task=TID, expected_acs=[1])
    c = vf.accepted(parsed, problems)[1]["criterion"]
    assert not problems and (c["vote"], c["escalate_class"]) == ("escalate", cls)
    assert parsed["header"]["vote"] == "escalate" and "vote_as_cast" not in c


@pytest.mark.parametrize("cast", [BARE, "escalate:cannot-observe"])
def test_an_unclassed_escalate_is_not_evaluated_with_its_text(cast):
    text = vf.example_vote(TID, {1: "green", 2: cast}, guidance=CODEX_TEXT)
    parsed, problems = vf.parse_vote(text, task=TID, expected_acs=[1, 2])
    got = vf.accepted(parsed, problems)
    c = got[2]["criterion"]
    assert not problems and got[1]["criterion"]["vote"] == "green"
    assert (c["vote"], c["vote_as_cast"], c["guidance"]) == ("not-evaluated", cast, CODEX_TEXT)
    assert "names no operator risk class" in c["downgrade"] and "escalate_class" not in c


def test_a_word_that_is_no_vote_is_still_refused():
    _p, problems = vf.parse_vote(vf.example_vote(TID, {1: "escalated"}), task=TID, expected_acs=[1])
    assert "escalate:tier0" in vf.problem_text(problems, 1)


def test_old_free_text_verdicts_still_parse():
    block = "1. [AC] x\nVERDICT: {}\nWHY: w\nGUIDANCE: g\n"
    for v in ("green", "amber", "red", "escalate", "not-evaluated", "escalate:tier0"):
        assert vl.parse_harness_verdicts(block.format(v))[1]["outcome"] == v
    assert vl.parse_harness_verdicts(block.format("maybe")) == {}


# ── 3. the ledger ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("cls", CLASSES)
def test_a_classed_escalate_routes_to_the_operator(root, cls):
    f = _task(root, TASTE, owner="agent")
    rec = _rec(root, f"escalate:{cls}", guidance="a person has to decide this")
    assert (rec["outcome"], rec["escalate_class"]) == ("escalate", cls)
    assert "owner: human" in f.read_text() and f"risk class {cls}: a person has to decide" in f.read_text()
    assert _lines(root, vl.APPLIED)[-1]["kind"] == "escalate"
    assert vl.status(TASK, root=root)["criteria"][0]["outcome"] == "escalate"


def test_an_unclassed_escalate_is_recorded_not_evaluated_and_routes_nobody(root):
    f = _task(root, TASTE, owner="agent")
    before = f.read_text()
    rec = _rec(root, "escalate", guidance=CODEX_TEXT)
    assert (rec["outcome"], rec["downgraded_from"], rec["vote_as_cast"]) == ("not-evaluated", "escalate", "escalate")
    assert rec["guidance"].endswith(CODEX_TEXT) and rec["downgrade"] in rec["guidance"]
    assert f.read_text() == before and _lines(root, vl.APPLIED) == []
    assert vl._structural_fault(_lines(root, vl.VERDICTS)[-1]) == ""
    assert vl.status(TASK, root=root)["criteria"][0]["outcome"] == "none"


def test_an_escalate_without_guidance_is_still_refused(root):
    _task(root, TASTE)
    with pytest.raises(vl.VerdictRefused):
        _rec(root, "escalate", guidance="")


def test_the_new_row_fields_must_agree_with_the_row(root):
    _task(root, TASTE)
    esc = _rec(root, "escalate:tier0")
    old = {k: v for k, v in esc.items() if k != "escalate_class"}
    assert vl._structural_fault(esc) == "" == vl._structural_fault(old)      # an old row still holds
    for cls in ("cannot-observe", ["tier0"], None):
        assert "risk class" in vl._structural_fault({**esc, "escalate_class": cls})
    assert "downgraded" in vl._structural_fault({**esc, "downgraded_from": "escalate"})


@pytest.mark.parametrize("report,outcome,ok", [
    ("escalate:tier0", "escalate:tier0", True), ("escalate:tier0", "escalate", True),
    ("escalate:tier0", "escalate:sovereignty", False), ("escalate:tier0", "not-evaluated", False),
    (BARE, "escalate", True), (BARE, "not-evaluated", True), (BARE, "escalate:tier0", False),
    ("green", "escalate", False),
])
def test_a_report_and_the_recorded_outcome_must_agree(tmp_path, report, outcome, ok):
    p = tmp_path / "r.md"
    p.write_text(vf.example_vote(TID, {1: report}))
    st, why = vl.check_vote_report(p, task=TID, ac=1, outcome=outcome)
    assert (st is not None) == ok and bool(why) != ok


def test_the_cli_takes_an_unknown_class_as_a_plain_escalate():
    assert [vl._outcome_arg(v) for v in ("escalate:nope", "ESCALATE:tier0", "green", "yellow")] == [
        "escalate", "escalate:tier0", "green", "yellow"]


# ── 4. the panel ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind", ["codex", "claude"])      # printed by the seat / recorded by it
def test_an_unclassed_escalate_beside_greens_follows_the_panel(panel, kind):
    res = _judge(panel, dispatcher=KindWorker(outcomes={kind: BARE}))
    row = _rows(panel, kind)[-1]
    assert (row["outcome"], row["downgraded_from"]) == ("not-evaluated", "escalate")
    assert res["outcomes"] == {1: "green"} and len(res["dispatches"]) == 3   # it did not stop the panel
    assert _good(panel)[0] is not None and "Reviewer escalation" not in _task_text(panel)
    assert [t["ac"] for t in vl.apply(TID, panel)["ticked"]] == [1]


def test_too_few_evaluating_seats_still_do_not_close(panel):
    """The panel rules for not-evaluated apply unchanged: one green of three is not enough."""
    res = _judge(panel, dispatcher=KindWorker(outcomes={"codex": BARE, "opencode": BARE}))
    assert res["outcomes"] == {1: "not-evaluated"} and _good(panel)[0] is None
    assert "Reviewer escalation" not in _task_text(panel)


def test_a_classed_escalate_wins_over_a_green(panel):
    w = KindWorker(outcomes={"codex": "escalate:tier0"})
    res = _judge(panel, dispatcher=w)
    assert [c["vendor"] for c in w.calls] == ["claude", "codex"]              # it stops the panel
    assert res["outcomes"] == {1: "escalate"} and _good(panel)[0] is None
    assert "Reviewer escalation" in _task_text(panel) and "risk class tier0" in _task_text(panel)
    assert vl.apply(TID, panel)["ticked"] == []
    w = KindWorker()                                                          # and it is carried on
    assert "is escalate" in _judge(panel, dispatcher=w)["reuse_blocked"] and w.calls == []


def test_an_escalate_from_before_the_class_is_not_carried_into_a_new_run(panel, monkeypatch):
    """010's T-1415: its recorded codex escalates name no class. They still stand until the review is
    run again; then codex votes afresh, and no older codex vote is used in its place."""
    real = vl._append

    def as_before(path, row, root):
        if path == vl.VERDICTS:
            row = copy.deepcopy(row)
            row.pop("escalate_class", None)
            ((row.get("structured") or {}).get("criterion") or {}).pop("escalate_class", None)
        return real(path, row, root)
    with monkeypatch.context() as m:
        m.setattr(vl, "_append", as_before)
        assert _judge(panel, dispatcher=KindWorker(outcomes={"codex": "escalate"}))["outcomes"] == {1: "escalate"}
    assert "escalate_class" not in _rows(panel, "codex")[-1]
    assert vl.status(TID, root=panel)["criteria"][0]["outcome"] == "escalate"
    w = KindWorker()
    res = _judge(panel, dispatcher=w)
    assert "codex" in [c["vendor"] for c in w.calls] and not res.get("reuse_blocked")
    assert res["outcomes"] == {1: "green"} and _good(panel)[0] is not None
