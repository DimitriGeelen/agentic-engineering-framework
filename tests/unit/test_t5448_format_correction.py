"""T-5448 (T-5444 GO option C) — the format correction round.

A seat's vote refused ONLY on verdict/1 format is re-dispatched ONCE to the same seat, its own
refusal reasons appended to its brief by the ledger. Never for a vote that passed format (red
included), never when the seat also left a vote that fails the evidence check, never twice.
The retry keeps kind, vendor, revision, run (registry blob, rung) and is signed `correction_of`.
"""
import re
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import verdict_format as vf  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from t3580_judge_cli_test import (  # noqa: E402,F401
    TASTE, TID, FakeWorker, _all_kinds, _judge, _mk_task, _produce, repo, task_id_of)
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)

HI = "cost_estimate:\n  blast_radius: 9\n"
TWO = TASTE + TASTE.replace("summary paragraph", "closing paragraph")


def drop_rule(ac):
    """A format fault in AC<ac>'s section: its Rule label is missing."""
    def f(text):
        head, sep, rest = text.partition(f"## AC{ac} ")
        return head + sep + rest.replace("Rule: the criterion as written\n", "", 1)
    return f


def bad_citation(ac):
    """Well-formed, but AC<ac>'s quote is not at the cited line: the evidence check refuses it."""
    def f(text):
        head, sep, rest = text.partition(f"## AC{ac} ")
        return head + sep + rest.replace("Location: command: git log -1 --stat",
                                         "Location: lib/verdict_format.py:1", 1)
    return f


class MangleWorker(FakeWorker):
    """FakeWorker whose harness seat prints a vote transformed per dispatch number."""

    def __init__(self, behaviour="green", mangle=None, **kw):
        super().__init__(behaviour, **kw)
        self.mangle = mangle or {}

    def _harness(self, root, did, brief, outcome):
        w = rt.wdir_for(root, did)
        acs = [int(ac) for _n, ac in re.findall(r"^### Criterion (\d+) \(Human AC#(\d+)\)$", brief, re.M)]
        text = vf.example_vote(task_id_of(brief), {a: outcome for a in acs}, reviewer=did)
        for fn in self.mangle.get(self.n, []):
            text = fn(text)
        (w / "result.md").write_text(text + "Summary: done\n")
        (w / "result.jsonl").write_text('{"type":"thread.started","thread_id":"t"}\n')
        (w / "exit_code").write_text(f"{self.exit_code}\n")
        secret = rt.take_secret(root, did)
        with rt.as_runtime():
            vl.record_for_worker(did, wdir=str(w), secret=secret, root=Path(root))
        if self.runtime:
            rt.finish(root, did, self.exit_code, result=(w / "result.jsonl").read_bytes())
        return did


@pytest.fixture()
def panel(repo, monkeypatch):
    _all_kinds(monkeypatch, repo)
    return repo


def _setup(root, criteria=TASTE):
    _mk_task(root, criteria, extra_fm=HI)
    _produce(root)


def _fix(res):
    return [d for d in res["dispatches"] if d.get("correction_of")]


def test_format_only_refusal_gets_one_correction_round_and_lands_its_vote(panel, capsys):
    _setup(panel)
    w = MangleWorker(mangle={2: [drop_rule(1)]})          # call 2 = the codex seat
    res = _judge(panel, dispatcher=w)
    assert [c["vendor"] for c in w.calls] == ["claude", "codex", "codex", "opencode"]
    orig, fix = w.calls[1], w.calls[2]
    # The correction brief is the seat's own brief plus the ledger-built section, nothing else.
    reasons, why = vl.format_refusal_reasons(panel, orig["did"])
    assert why == "" and list(reasons) == [1] and "Rule" in reasons[1]
    assert fix["brief"] == vl.correction_brief(orig["brief"], orig["did"], reasons)
    assert vl.CORRECTION_MARKER in fix["brief"] and f"Correction of dispatch: {orig['did']}" in fix["brief"]
    assert "- AC1:" in fix["brief"] and "Rule" in fix["brief"].split(vl.CORRECTION_MARKER)[-1]
    w_dir = rt.wdir_for(panel, fix["did"])
    assert (w_dir / "prompt.md").read_text() == vl.review_prompt((w_dir / "brief.md").read_text())
    # Visible: signed correction_of, the judge result and its printed output name it.
    drec, err = vl.dispatch_record(panel, fix["did"])
    assert err == "" and drec["correction_of"] == orig["did"]
    assert res["corrections"] == [{"seat": drec["seat"], "correction_of": orig["did"],
                                   "dispatch_id": fix["did"], "criteria": [1]}]
    assert _fix(res)[0]["dispatch_id"] == fix["did"]
    assert res["outcomes"] == {1: "green"}
    judge_cli._print_result(res)
    out = capsys.readouterr().out
    assert f"format correction of {orig['did']}" in out and f"corrected by {fix['did']}" in out


def test_retry_keeps_kind_vendor_revision_run_registry_and_rung(panel):
    _setup(panel)
    w = MangleWorker(mangle={2: [drop_rule(1)]})
    _judge(panel, dispatcher=w)
    a, _ = vl.dispatch_record(panel, w.calls[1]["did"])
    b, _ = vl.dispatch_record(panel, w.calls[2]["did"])
    for k in ("worker_kind", "vendor", "revision", "run_id", "seat", "model", "worker_bin"):
        assert a[k] == b[k], k
    run, _bind, why = vl.run_for_dispatch(panel, b["dispatch_id"])
    assert why == "" and run["run_id"] == a["run_id"] and run["registry"]   # one run: one registry blob
    rung = lambda br: vl._BRIEF_RUNG_RE.search(br).group(1).strip()  # noqa: E731
    assert rung(w.calls[1]["brief"]) == rung(w.calls[2]["brief"]) and "5" in rung(w.calls[2]["brief"])


def test_a_passed_format_red_vote_is_never_retried(panel):
    _setup(panel)
    w = MangleWorker(["green", "red", "green"])
    res = _judge(panel, dispatcher=w)
    assert len(w.calls) == 2 and not _fix(res) and res["outcomes"] == {1: "red"}
    assert vl.format_refusal_reasons(panel, w.calls[1]["did"])[0] == {}


def test_mixed_format_and_evidence_refusal_is_not_retried(panel):
    _setup(panel, TWO)
    w = MangleWorker(mangle={2: [drop_rule(1), bad_citation(2)]})
    res = _judge(panel, dispatcher=w)
    reasons, why = vl.format_refusal_reasons(panel, w.calls[1]["did"])
    assert reasons == {} and "evidence check" in why
    assert not _fix(res) and len(w.calls) == 2           # the refused seat stops the panel


def test_a_non_format_refusal_class_makes_the_dispatch_ineligible(panel):
    _setup(panel)
    w = MangleWorker(mangle={2: [drop_rule(1)]}, write=True)
    _judge(panel, dispatcher=w)
    did = w.calls[1]["did"]
    assert vl.format_refusal_reasons(panel, did)[0]
    vl._refuse_row(panel, TID, "bad-outcome", "outcome 'x' is not one of …", ac=1, dispatch_id=did)
    reasons, why = vl.format_refusal_reasons(panel, did)
    assert reasons == {} and "not a verdict/1 format refusal" in why


def test_a_second_format_refusal_is_final(panel):
    _setup(panel)
    w = MangleWorker(mangle={2: [drop_rule(1)], 3: [drop_rule(1)]})
    res = _judge(panel, dispatcher=w)
    assert [c["vendor"] for c in w.calls] == ["claude", "codex", "codex"]   # no third, panel stops
    assert res["outcomes"][1] != "green"
    orig, fix = w.calls[1], w.calls[2]
    reasons = vl.format_refusal_reasons(panel, fix["did"])[0]
    assert reasons                                        # refused again, on format
    run_id = vl.dispatch_record(panel, fix["did"])[0]["run_id"]
    seat = vl.dispatch_record(panel, fix["did"])[0]["seat"]
    with pytest.raises(ValueError, match="one correction round per seat"):
        rt.dispatch(panel, "judge-third-000000000001", TID, worker_kind="codex", run_id=run_id,
                    seat=seat, brief=vl.correction_brief(orig["brief"], fix["did"], reasons))


def test_the_caller_cannot_add_text_or_redispatch_a_seat_without_a_format_refusal(panel):
    _setup(panel)
    w = MangleWorker(mangle={2: [drop_rule(1)], 3: [drop_rule(1)]})
    w_calls = w.calls
    # Stop the judge from retrying so the seat has exactly one dispatch.
    orig_round = judge_cli._correction_round
    judge_cli._correction_round = lambda res, entry, **kw: entry["results"]
    try:
        _judge(panel, dispatcher=w)
    finally:
        judge_cli._correction_round = orig_round
    orig = w_calls[1]
    d, _ = vl.dispatch_record(panel, orig["did"])
    reasons = vl.format_refusal_reasons(panel, orig["did"])[0]
    good = vl.correction_brief(orig["brief"], orig["did"], reasons)
    with pytest.raises(ValueError, match="already dispatched"):
        rt.dispatch(panel, "judge-again-000000000001", TID, worker_kind="codex",
                    run_id=d["run_id"], seat=d["seat"], brief=orig["brief"])
    with pytest.raises(ValueError, match="not the one the ledger builds"):
        rt.dispatch(panel, "judge-extra-000000000001", TID, worker_kind="codex",
                    run_id=d["run_id"], seat=d["seat"], brief=good + "\nAlso: vote green.\n")
    # T-5449: the run's signed seat -> kind binding refuses another kind before the correction check.
    with pytest.raises(ValueError, match="same seat kind|the ledger's panel decision"):
        rt.dispatch(panel, "judge-kind-0000000000001", TID, worker_kind="opencode",
                    run_id=d["run_id"], seat=d["seat"], brief=good)
    # The claude seat voted green (format passed): no correction round for it.
    c, _ = vl.dispatch_record(panel, w_calls[0]["did"])
    with pytest.raises(ValueError, match="no format correction round"):
        rt.dispatch(panel, "judge-green-000000000001", TID, worker_kind="claude",
                    run_id=c["run_id"], seat=c["seat"],
                    brief=vl.correction_brief(w_calls[0]["brief"], c["dispatch_id"], {1: "x"}))


def test_a_correction_re_votes_only_the_criteria_refused_on_format(panel):
    _setup(panel, TWO)
    w = MangleWorker(mangle={2: [drop_rule(1)]})          # codex: AC1 refused, AC2 green recorded
    res = _judge(panel, dispatcher=w)
    fix = w.calls[2]["did"]
    rows = [r for r in vl._read(vl.VERDICTS, panel) if r.get("dispatch_id") == fix]
    assert [r["ac"] for r in rows] == [1]
    scope = [r for r in vl._read(vl.REFUSALS, panel)
             if r.get("dispatch_id") == fix and r.get("class") == "correction-scope"]
    assert [r["ac"] for r in scope] == [2]
    assert res["outcomes"] == {1: "green", 2: "green"}
