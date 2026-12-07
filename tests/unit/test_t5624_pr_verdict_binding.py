"""T-5624: a verdict recorded for an outside-PR task carries `pr` and `pr_head`.

T-5586 counts a pull request as reviewed only when a verdict row names its number (`pr`) and its
current head (`pr_head`). This pins the producer: the intake (T-5602) records the head it read the
pull request at (`pr_heads:`), and `verdict record` binds the row to that pull request at that head,
refusing when the head is not recorded, cannot be read now, or moved since intake.
Hermetic: the gh head read is replaced by a function; no network.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import verdict_ledger as vl  # noqa: E402
from lib import pr_review_binding as prb  # noqa: E402
import issues  # noqa: E402
import pr_intake_paths as pip  # noqa: E402
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)
from t3580_judge_cli_test import TASTE, TID, _mk_task, _produce, repo  # noqa: E402,F401
from t3580_round2_test import _crit  # noqa: E402

HEAD = "a" * 40
MOVED = "c" * 40
PR_FM = f'prs: [7]\npr_paths: ["docs/readme.md"]\npr_heads: {{"7": "{HEAD}"}}\n'


def _rec(root, did="rv-1", ac=1):
    rt.dispatch(root, did, TID, issuer_session="S-x", issuer_identity="dispatcher",
                worker_kind="claude")
    rep = root / f".context/reviews/evidence/{TID}/AC{ac}-{did}.md"
    rep.parent.mkdir(parents=True, exist_ok=True)
    rep.write_text("checked\n")
    return vl.record(TID, ac, "amber", reviewer=f"reviewer-{did}:claude", guidance="needs work",
                     rung="rung-1-same-vendor-independent", dispatch_id=did,
                     digest=vl.criterion_digest(_crit(root, ac)),
                     evidence=[str(rep.relative_to(root))], root=root)


def _rows(root):
    p = root / ".context/reviews/verdicts.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


@pytest.fixture()
def head_now(monkeypatch):
    box = {"head": HEAD}
    monkeypatch.setattr(prb, "current_head", lambda n: box["head"])
    return box


# ── the producer: a judged outside-PR task's row carries pr and pr_head ──

def test_outside_pr_verdict_row_carries_pr_and_head(repo, head_now, monkeypatch):
    _mk_task(repo, TASTE, extra_fm=PR_FM)
    _produce(repo)
    rec = _rec(repo)
    assert rec["pr"] == 7 and rec["pr_head"] == HEAD
    assert _rows(repo)[-1]["pr"] == 7 and _rows(repo)[-1]["pr_head"] == HEAD
    # the T-5586 status consumer now counts it
    monkeypatch.setenv("PROJECT_ROOT", str(repo))
    assert issues._review_row(TID, 7, HEAD) is True


# ── fail closed: no row is written ──

@pytest.mark.parametrize("now", [MOVED, "", "zz" * 20, HEAD[:12]])
def test_moved_or_unreadable_head_refuses(repo, head_now, now):
    _mk_task(repo, TASTE, extra_fm=PR_FM)
    _produce(repo)
    head_now["head"] = now
    with pytest.raises(vl.VerdictRefused, match="pull request"):
        _rec(repo)
    assert _rows(repo) == []


def test_missing_intake_head_refuses(repo, head_now):
    _mk_task(repo, TASTE, extra_fm='prs: [7]\npr_paths: ["docs/readme.md"]\n')
    _produce(repo)
    with pytest.raises(vl.VerdictRefused, match="pr_heads"):
        _rec(repo)
    assert _rows(repo) == []


# ── binding() rules (unit) ──

def _b(now, rev, head=HEAD):
    return prb.binding(now, rev, head_reader=lambda n: head)


def test_binding_no_prs_is_empty():
    assert _b({}, {}) == ({}, "")


def test_binding_ok():
    fm = {"prs": [7], "pr_heads": {"7": HEAD}}
    assert _b(fm, fm) == ({"pr": 7, "pr_head": HEAD}, "")


def test_binding_int_key_and_upper_case_head():
    fm = {"prs": [7], "pr_heads": {7: HEAD.upper()}}
    assert _b(fm, fm) == ({"pr": 7, "pr_head": HEAD}, "")


@pytest.mark.parametrize("now,rev", [
    ({"prs": [7], "pr_heads": {"7": HEAD}}, None),                       # task not at revision
    ({"prs": [7], "pr_heads": {"7": HEAD}}, {}),                         # prs added after revision
    ({"prs": [7, 8], "pr_heads": {"7": HEAD, "8": HEAD}},) * 2,          # two PRs: one row binds one
    ({"prs": [7], "pr_heads": {"7": "nothex"}},) * 2,                    # malformed intake head
    ({"prs": "7"},) * 2,                                                 # malformed prs
])
def test_binding_refuses(now, rev):
    fields, why = _b(now, rev)
    assert fields is None and why


def test_binding_moved_since_intake():
    fm = {"prs": [7], "pr_heads": {"7": HEAD}}
    fields, why = _b(fm, fm, head=MOVED)
    assert fields is None and "moved" in why


# ── negative control: a task without prs records as before ──

def test_task_without_prs_has_no_pr_fields(repo, head_now):
    _mk_task(repo, TASTE)
    _produce(repo)
    rec = _rec(repo)
    assert "pr" not in rec and "pr_head" not in rec


# ── intake records the head it read the PR at ──

def _gh(api_head, fail=False):
    def gh(args):
        if args[0] == "api" and args[1] == "--paginate":
            return SimpleNamespace(returncode=0, stdout='["docs/readme.md", ""]\n', stderr="")
        if args[0] == "api" and args[-1] == ".head.sha":
            return SimpleNamespace(returncode=1 if fail else 0, stdout=api_head + "\n", stderr="")
        if args[0] == "api":
            return SimpleNamespace(returncode=0, stdout="1\n", stderr="")
        return SimpleNamespace(returncode=0, stderr="", stdout=(
            "diff --git a/docs/readme.md b/docs/readme.md\nindex 1..2 100644\n"))
    return gh


def test_intake_records_head_when_it_did_not_move():
    r = pip.fetch("o/r", 7, _gh(HEAD), listed_head=HEAD)
    assert r["head"] == HEAD
    fields, _ = pip.merged_fields({}, [r])
    assert fields["pr_heads"] == {"7": HEAD}


@pytest.mark.parametrize("gh", [_gh(MOVED), _gh(HEAD, fail=True), _gh("1")])
def test_intake_drops_head_when_moved_or_unreadable(gh):
    r = pip.fetch("o/r", 7, gh, listed_head=HEAD)
    assert r["head"] == ""
    fields, remove = pip.merged_fields({"prs": [7], "pr_heads": {"7": HEAD}}, [r])
    assert "pr_heads" not in fields and "pr_heads" in remove


def test_intake_keeps_other_prs_heads():
    r = pip.fetch("o/r", 7, _gh(HEAD), listed_head=HEAD)
    fields, _ = pip.merged_fields({"prs": [8], "pr_heads": {"8": MOVED}}, [r])
    assert fields["pr_heads"] == {"7": HEAD, "8": MOVED}
