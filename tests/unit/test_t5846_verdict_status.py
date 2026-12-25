"""T-5846: `fw reviewer verdict status`, and the three JSON outputs a peer project reads.

The status answer must be the close gate's own: every fixture row is built with the helpers of the
T-3579 suite (signed dispatch, runtime completion, committed row) and `apply` is asked the same
question. The key sets are pinned here and listed in docs/reports/T-5846-peer-json-contracts.md;
changing one is a contract change for other projects' checks."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_t3579_verdict_ledger import (  # noqa: E402,F401  (fixtures: root, the autouse pair)
    ROOT, TASK, TASTE, TIER0, _commit_ledger, _dg, _rec, _task, _worker_attributed_reviewer,
    hermetic_review_env, root)
from t4095_operator_pending_test import _project, _run  # noqa: E402

from t3580_judge_cli_test import TID, _judge, repo  # noqa: E402,F401
from test_t5449_seat_health import KindWorker, four  # noqa: E402,F401

from lib import delegation_cli  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402

_REAL_RECORD = vl.record
DOC = ROOT / "docs" / "reports" / "T-5846-peer-json-contracts.md"

STATUS_KEYS = {"task", "criteria"}
STATUS_ROW = {"ac", "outcome", "reason", "verdict_id", "ac_digest_current"}
DELEGATE_KEYS = {"ts", "task", "ruling", "dry_run", "render_surface", "owner_before", "owner_after",
                 "converted", "refused", "reviewer_judgeable", "reviewer_judged_count"}
DELEGATE_READY_KEYS = {"ts", "task", "ruling", "dry_run", "class", "owner_before", "owner_after",
                       "carve_out", "converted", "refused"}
REFUSED_ROW = {"index", "title", "class", "delegation_class", "reason"}
REFUSED_OPTIONAL = {"widened_by", "widening_ruling", "ruling_recorded", "mention_marked", "widening"}
PENDING_KEYS = {"anchor_asks", "urgent_unread", "dead_letters", "round_capped", "arc_decisions",
                "arc_wake_limits", "hub_profiles", "outside_commits", "issue_replies", "inceptions",
                "inception_questions", "reviews", "runmes", "paid_proposals", "waiting_on_agent"}
PENDING_ROWS = {
    "inceptions": {"id", "name", "recommendation", "path"},
    "reviews": {"id", "name", "open_human", "path", "reasons"},
    "runmes": {"name", "state", "line"},
    "round_capped": {"task", "ac", "title", "rounds", "cap", "digest", "history"},
}


def _crits(n):
    return "".join(TASTE.replace("The summary paragraph", f"Summary paragraph {i}") for i in range(1, n + 1))


def _by_ac(res):
    return {c["ac"]: c for c in res["criteria"]}


def _hand_append(root, green, rid, ac, **over):
    """Copy a valid green onto criterion `ac` by hand: well-formed, committed, but not a verdict its
    dispatch produced for that criterion."""
    row = {**green, "id": rid, "ac": ac, "ac_digest": _dg(root, ac),
           "judgement": {**green["judgement"], "judged": f"{TASK}#AC{ac}"}, **over}
    row["verdict_sha256"] = vl.verdict_hash(row)
    assert vl._structural_fault(row) == ""      # so what refuses it is a provenance check
    vl._append(vl.VERDICTS, row, root)
    _commit_ledger(root, author="Reviewer Worker")


def _tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(root).parts}


def _cli(root, *args):
    env = {**os.environ, "PROJECT_ROOT": str(root), "FRAMEWORK_ROOT": str(ROOT),
           "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, str(ROOT / "lib/run_module.py"), *args],
                          capture_output=True, text=True, env=env, cwd=root)


# ── outcomes ─────────────────────────────────────────────────────────────────

def test_every_outcome_and_agreement_with_apply(root):
    f = _task(root, _crits(7))
    green = _rec(root, "green", ac=1)
    amber = _rec(root, "amber", ac=2)
    red = _rec(root, "red", ac=3, guidance="the second sentence is wrong")
    stale = _rec(root, "green", ac=6)
    esc = _rec(root, "escalate:sovereignty", ac=4, guidance="only the operator can choose the tone")
    # AC 5: a committed row no registered review dispatch stands behind.
    _hand_append(root, green, "V-unprovenanced", 5, dispatch_id="rv-never-registered")
    f.write_text(f.read_text().replace("Summary paragraph 6 reads", "Summary paragraph 6 still reads"))

    before = _tree(root)
    res = vl.status(TASK, root=root)
    assert _tree(root) == before
    got = _by_ac(res)
    assert {ac: c["outcome"] for ac, c in got.items()} == {
        1: "valid-green", 2: "amber", 3: "red", 4: "escalate", 5: "invalid", 6: "invalid", 7: "none"}
    assert {ac: c["verdict_id"] for ac, c in got.items()} == {
        1: green["id"], 2: amber["id"], 3: red["id"], 4: esc["id"], 5: "V-unprovenanced",
        6: stale["id"], 7: None}
    assert all(c["reason"].strip() for c in got.values())
    assert "no-provenance" in got[5]["reason"]
    assert got[6]["reason"].startswith("stale: ")
    assert "second sentence" in got[3]["reason"] and "choose the tone" in got[4]["reason"]
    assert all(c["ac_digest_current"] == _dg(root, ac) for ac, c in got.items())

    # The close gate counts exactly the valid-green one.
    applied = vl.apply(TASK, root)
    assert [t["ac"] for t in applied["ticked"]] == [1]
    # Ticked now: still reported, still valid.
    assert _by_ac(vl.status(TASK, root=root))[1]["outcome"] == "valid-green"


def test_apply_and_status_share_one_decision(root, monkeypatch):
    _task(root, TASTE)
    _rec(root)
    monkeypatch.setattr(vl, "criterion_decision",
                        lambda ctx, crit: vl.Decision(vl.INVALID, "patched: refused"))
    assert _by_ac(vl.status(TASK, root=root))[1]["reason"] == "patched: refused"
    assert vl.apply(TASK, root)["ticked"] == []


def test_uncommitted_green_is_invalid(root):
    _task(root, TASTE)
    _rec(root, commit=False)
    c = _by_ac(vl.status(TASK, root=root))[1]
    assert c["outcome"] == "invalid" and c["reason"].startswith("uncommitted: ")


def test_later_red_decides_over_earlier_green(root):
    _task(root, TASTE)
    _rec(root)
    red = _rec(root, "red")
    c = _by_ac(vl.status(TASK, root=root))[1]
    assert (c["outcome"], c["verdict_id"]) == ("red", red["id"])


def test_green_on_an_operator_only_criterion_is_invalid(root):
    _task(root, TASTE + TIER0)
    green = _rec(root, ac=1)
    _hand_append(root, green, "V-forged", 2)
    assert _by_ac(vl.status(TASK, root=root))[2]["outcome"] == "invalid"
    assert [t["ac"] for t in vl.apply(TASK, root)["ticked"]] == [1]


@pytest.mark.parametrize("vote", ["red", "amber", "escalate"])
def test_a_dissenting_panel_seat_is_the_outcome(four, monkeypatch, vote):
    """The latest vote is green but codex's still-standing vote is not: the answer is codex's vote."""
    monkeypatch.setenv("FW_REVIEW_GREEN_DEGRADED", "1")   # so run 2 goes on past the absent seat
    monkeypatch.setattr(vl, "record", _REAL_RECORD)       # the judge's worker names itself
    _judge(four, dispatcher=KindWorker(outcomes={"codex": vote}))
    real = vl.reuse_plan

    def hide_codex(root, task_id, run):                   # as in the T-5486 suite: judge on past it
        plan = real(root, task_id, run)
        for per in plan.values():
            per["*"] = {}
            per.pop("codex", None)
        return plan
    monkeypatch.setattr(vl, "reuse_plan", hide_codex)
    _judge(four, dispatcher=KindWorker(absent={"codex"}))
    rows = [r for r in vl._read(vl.VERDICTS, four) if r["ac"] == 1]
    assert rows[-1]["outcome"] == "green"                 # else this proves nothing about panels
    c = _by_ac(vl.status(TID, ac=1, root=four))[1]
    assert (c["outcome"], c["verdict_id"]) == (vote, next(r["id"] for r in rows if r["outcome"] == vote))
    assert "panel-incomplete" in c["reason"]


def test_removed_annotation_on_a_reviewer_tick_is_invalid(root):
    f = _task(root, TASTE)
    rec = _rec(root)
    vl.apply(TASK, root)
    f.write_text("\n".join(ln for ln in f.read_text().split("\n") if "Reviewer verdict:**" not in ln))
    c = _by_ac(vl.status(TASK, root=root))[1]
    assert c["outcome"] == "invalid" and c["reason"].startswith("annotation-mismatch: ")
    assert c["verdict_id"] == rec["id"]


def test_torn_line_is_invalid_and_status_still_writes_nothing(root):
    _task(root, TASTE)
    _rec(root)
    with (root / vl.VERDICTS).open("a") as fh:
        fh.write('{"task": "' + TASK + '", "ac": 1, "outco\n')
    before = _tree(root)
    c = _by_ac(vl.status(TASK, root=root))[1]
    assert c["outcome"] == "invalid" and "unparseable" in c["reason"]
    assert _tree(root) == before
    vl.apply(TASK, root)                       # control: the close path does log the diagnostic
    assert _tree(root) != before


# ── CLI and pinned shapes ────────────────────────────────────────────────────

def test_status_json_shape_and_cli(root):
    _task(root, _crits(2))
    rec = _rec(root, ac=1)
    before = _tree(root)
    r = _cli(root, "lib.verdict_ledger", "status", TASK, "--json")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert set(d) == STATUS_KEYS and d["task"] == TASK
    assert len(d["criteria"]) == 2 and all(set(c) == STATUS_ROW for c in d["criteria"])
    one = json.loads(_cli(root, "lib.verdict_ledger", "status", TASK, "--ac", "1", "--json").stdout)
    assert [(c["ac"], c["outcome"], c["verdict_id"]) for c in one["criteria"]] == [
        (1, "valid-green", rec["id"])]
    text = _cli(root, "lib.verdict_ledger", "status", TASK).stdout
    assert "AC#1  valid-green" in text and "AC#2  none" in text
    for bad in ([TASK, "--ac", "9"], ["T-9999"]):
        r = _cli(root, "lib.verdict_ledger", "status", *bad, "--json")
        assert r.returncode == 1 and r.stdout == "" and "REFUSED" in r.stderr
    assert _tree(root) == before


def test_status_outcome_vocabulary_is_pinned():
    assert vl.STATUS_OUTCOMES == ("valid-green", "amber", "red", "escalate", "none", "invalid")


def test_delegate_dry_run_json_shape(root):
    f = _task(root, TASTE + TIER0)
    d = json.loads(_cli(root, "lib.delegation_cli", "delegate", TASK, "--dry-run", "--json").stdout)
    assert set(d) == DELEGATE_KEYS
    assert [set(x) for x in d["refused"]] == [REFUSED_ROW, REFUSED_ROW]
    assert [x["delegation_class"] for x in d["refused"]] == ["REVIEWER-JUDGES", "OPERATOR-ONLY"]
    assert d["reviewer_judgeable"] == [1] and d["reviewer_judged_count"] == 1
    f.write_text(f.read_text().replace(TASTE + TIER0, ""))   # no Human criteria, Agent ones ticked
    d = json.loads(_cli(root, "lib.delegation_cli", "delegate", TASK, "--dry-run", "--json").stdout)
    assert set(d) == DELEGATE_READY_KEYS and d["class"] == "ready-to-close"


def test_delegate_optional_refused_keys():
    c = SimpleNamespace(index=1, title="t")
    cl = SimpleNamespace(cls="tier-0-or-bypass", delegation_class="OPERATOR-ONLY", reason="r")
    seen = set()
    for w in ((None, "why not"), ({"id": "SD-1", "ruling": "D-1"}, ""),
              ({"id": "RL-1", "ruling": "x", "kind": "ruling"}, ""),
              ({"id": "MM-1", "ruling": "x", "kind": "mention"}, "")):
        seen |= set(delegation_cli._refused_entry(c, cl, w)) - REFUSED_ROW
    assert seen == REFUSED_OPTIONAL


def test_operator_pending_json_shape(tmp_path, monkeypatch):
    p = _project(tmp_path)
    # One red round on T-9004's criterion with a cap of 1 puts it on the round-cap list.
    crit = vl.human_criteria((p / ".tasks/active/T-9004-ready.md").read_text())[0]
    vl._append(vl.VERDICTS, {"id": "V-1", "ts": "2026-12-01T00:00:00Z", "task": "T-9004", "ac": 1,
                             "ac_digest": vl.criterion_digest(crit), "outcome": "red",
                             "guidance": "g", "run_id": "run-1", "dispatch_id": "d-1"}, p)
    monkeypatch.setenv("FW_REVIEW_ROUND_CAP", "1")
    r = _run(p, "pending", "--json")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert set(d) == PENDING_KEYS
    assert isinstance(d["waiting_on_agent"], int)
    assert all(isinstance(d[k], list) for k in PENDING_KEYS - {"waiting_on_agent"})
    for k, keys in PENDING_ROWS.items():
        assert d[k], f"the fixture must produce a {k} row"
        assert all(set(row) == keys for row in d[k]), k


def _doc_keys(heading):
    """First-column `key` names of every table under a `## ` heading of the contract doc."""
    sec = DOC.read_text().split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    return set(re.findall(r"(?m)^\| `([^`]+)` \|", sec))


@pytest.mark.parametrize("heading,keys", [
    ("fw reviewer verdict status --json",
     STATUS_KEYS | {f"criteria[].{k}" for k in STATUS_ROW} | set(vl.STATUS_OUTCOMES)),
    ("fw task delegate --dry-run --json",
     DELEGATE_KEYS | DELEGATE_READY_KEYS | {f"refused[].{k}" for k in REFUSED_ROW | REFUSED_OPTIONAL}),
    ("fw operator pending --json",
     PENDING_KEYS | {f"{lst}[].{k}" for lst, ks in PENDING_ROWS.items() for k in ks}),
])
def test_doc_lists_exactly_the_pinned_keys(heading, keys):
    assert _doc_keys(heading) == keys
