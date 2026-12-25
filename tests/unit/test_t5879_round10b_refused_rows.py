"""T-5879 round 10b — what happens after a refusal.

Z1 (in the round 10 file) the step for an escalation recorded beside another text ends once it is done;
Z2 a verdict row refused at commit goes with no later commit, and its receipt neither; Z3 one refused row
does not hold back the others of its batch, and each is journalled for itself; Z4 no answer from git is a
refusal of its own when a verdict is recorded; Z5 a mix of resolved and open escalations names the open
ones. Asked in the checkout and in a fresh clone.
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import t3580_round3_test as r3  # noqa: E402
from t3580_round2_test import _dispatch  # noqa: E402
from test_t5879_run_end_and_operator_commits import (  # noqa: E402,F401
    TID, _commit, _escalated, _git, _hook, _task_file, _verdict_row, hermetic_review_env, prod, repo, vl)
from test_t5879_round6_reported_as_counted import _everywhere, _rel  # noqa: E402
from test_t5879_round7_reported_by_the_reader import _note_under  # noqa: E402
from test_t5879_round8_bound_to_the_criterion import (  # noqa: E402,F401
    _commands, _digests, _refuses, _write, three)
from test_t5879_round10_advice_that_works import _all_run, _settled, _verdict_ids  # noqa: E402

FIRST = "### Human\n- [ ] [REVIEW] "


def _reword(root):
    """The committed and the working task file have another text for criterion #1."""
    return _write(root, _task_file(root).read_text().replace(FIRST, FIRST + "Now ", 1))


def _record(root, did, before_commit=None):
    """`verdict record --commit` as the worker of dispatch `did` runs it: the row, or the refusal."""
    rep = root / vl.REPORT_DIR / TID / f"AC1-{did}.md"
    rep.parent.mkdir(parents=True, exist_ok=True)
    rep.write_text(f"checked {did}\n")
    real = vl.record

    def record(*a, **kw):
        rec = real(*a, **kw)
        if before_commit:
            before_commit(root)
        return rec
    vl.record = record
    try:
        return vl.record_and_commit(
            TID, 1, "amber", identity=f"reviewer-{did}", email=f"reviewer+{did}@aef.local", guidance="needs work",
            reviewer=f"reviewer-{did}:claude", rung="rung-1-same-vendor-independent", dispatch_id=did,
            digest=vl.criterion_digest(r3._crit(root, 1)), evidence=[str(rep.relative_to(root))], root=root)
    except vl.VerdictRefused as e:
        return str(e)
    finally:
        vl.record = real


def _held_in(root, rel, key="id"):
    """The ids `rel` has at HEAD."""
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=root, capture_output=True)
    return [row[key] for row in vl._jsonl(r.stdout)] if r.returncode == 0 else []


def _on_disk(root):
    return ([r["id"] for r in vl._read(vl.VERDICTS, root)], [r["verdict_id"] for r in vl._read(vl.RECORDED, root)])


def _refused_once(root):
    """A verdict of rv-1 that was recorded and then refused at its commit; its id."""
    _dispatch(root, "rv-1")
    assert "NOT committed" in _record(root, "rv-1", _reword)
    (vid,), _receipts = _on_disk(root)
    return vid


# ── Z2: refuse, judge again, commit ──────────────────────────────────────────

def test_a_refused_row_is_left_out_of_the_next_commit(prod, tmp_path):
    old = _refused_once(prod)
    _dispatch(prod, "rv-2")
    new = _record(prod, "rv-2")["id"]
    assert _held_in(prod, vl.VERDICTS) == [new] == _held_in(prod, vl.RECORDED, "verdict_id")
    assert _on_disk(prod) == ([new, old], [new, old])               # still there, at the end
    assert not list((prod / ".context").rglob("*.held*"))
    here, clone = _everywhere(prod, tmp_path)
    led = vl.load_ledger(here)
    assert (led.faults, led.missing, [r["id"] for r in led.pending]) == ([], [], [old])
    led = vl.load_ledger(clone)
    assert (led.faults, led.missing, led.pending) == ([], [], [])


def test_the_way_out_of_a_refused_row_is_to_discard_it(prod):
    old = _refused_once(prod)
    _dispatch(prod, "rv-2")
    new = _record(prod, "rv-2")["id"]
    row, = vl.load_ledger(prod).pending
    why = vl._uncommitted_why(prod, row)
    assert row["id"] == old and f"an operator discards it: fw reviewer verdict discard {old}" in why
    assert "commit it, or" not in why and [ln for ln in vl.audit(prod)[1] if ln.startswith(f"FAIL {old}")]
    vl.discard(old, reason="judged again", root=prod, i_am_human=True)
    assert _on_disk(prod)[0] == [new] and not [ln for ln in vl.audit(prod)[1] if old in ln]


def test_a_refused_row_is_not_taken_along_when_the_text_is_back(prod):
    """Beside the right text again, but in the commit of another worker, it would never count."""
    old = _refused_once(prod)
    f = _task_file(prod)
    _write(prod, f.read_text().replace(FIRST + "Now ", FIRST, 1))
    _dispatch(prod, "rv-2")
    new = _record(prod, "rv-2")["id"]
    assert _held_in(prod, vl.VERDICTS) == [new] and _on_disk(prod)[0] == [new, old]


def test_the_control_a_workers_own_earlier_row_goes_with_its_next(prod):
    """Its first commit failed in git; the text is as judged."""
    _dispatch(prod, "rv-1")
    _hook(prod, "exit 1\n")
    assert "NOT committed" in _record(prod, "rv-1")
    (prod / ".git/hooks/pre-commit").unlink()
    _record(prod, "rv-1")
    assert len(_held_in(prod, vl.VERDICTS)) == 2 and _held_in(prod, vl.VERDICTS) == _on_disk(prod)[0]


@pytest.mark.parametrize("how", ["a hook refuses", "git cannot run"])
def test_rows_are_put_back_when_the_commit_fails(prod, monkeypatch, how):
    old = _refused_once(prod)
    _dispatch(prod, "rv-2")
    if how == "a hook refuses":
        _hook(prod, "exit 1\n")
    else:
        def fail(*a, **kw):
            raise OSError("no git")
        monkeypatch.setattr(vl, "_commit_rows_once", fail)
    assert "NOT committed" in _record(prod, "rv-2")
    ids, receipts = _on_disk(prod)
    assert sorted(ids) == sorted(receipts) and len(ids) == 2 and old in ids
    assert _held_in(prod, vl.VERDICTS) == [] and not list((prod / ".context").rglob("*.held*"))


def test_rows_of_a_killed_run_are_put_back_by_the_next(prod):
    """The files as a run leaves them that is killed while its commit is made."""
    old = _refused_once(prod)
    files = [prod / rel for rel in (vl.VERDICTS, vl.RECORDED)]
    files += [vl._held_file(p) for p in files]
    rows = {rel: {i: raw for i, raw, r in vl._pending_lines(prod, rel) if r[key] == old}
            for rel, key in ((vl.VERDICTS, "id"), (vl.RECORDED, "verdict_id"))}
    with vl._held_back(prod, rows):
        assert [p.read_bytes() for p in files[:2]] == [b"", b""] and _on_disk(prod) == ([old], [old])
        left = [p.read_bytes() for p in files]
    for p, body in zip(files, left):
        p.write_bytes(body)
    _dispatch(prod, "rv-2")
    new = _record(prod, "rv-2")["id"]
    assert _on_disk(prod) == ([new, old], [new, old]) and _held_in(prod, vl.VERDICTS) == [new]


# ── Z3: one refused row of a batch ───────────────────────────────────────────

def _batch(root, **wrong):
    """V-a on #1, V-b on #2 and V-c on #3, appended by one worker; those in `wrong` have that digest."""
    for i, v in enumerate(("V-a", "V-b", "V-c"), 1):
        vl._append(vl.VERDICTS, _verdict_row(v, i, wrong.get(v[2:], _digests(root)[i]), worker="reviewer-x"), root)
        vl._append(vl.RECORDED, {"verdict_id": v, "task": TID, "ac": i, "ts": "t", "outcome": vl.ESCALATE}, root)
    return vl._commit_verdicts(root, [], "reviewer-x", "m", ids=["V-a", "V-b", "V-c"], task=TID, dispatch_id="d")


def test_the_valid_rows_of_a_batch_are_committed_and_the_other_is_named(three):
    sha, err = _batch(three, b="0" * 12)
    assert sha == _git(three, "rev-parse", "HEAD").strip()
    assert _held_in(three, vl.VERDICTS) == ["V-a", "V-c"] == _held_in(three, vl.RECORDED, "verdict_id")
    assert err.startswith("V-b: ") and "V-a" not in err and "V-c" not in err
    assert "text that was judged" in vl.commit_error_for(three, "V-b")
    assert vl.commit_error_for(three, "V-a") == vl.commit_error_for(three, "V-c") == ""


def test_each_refused_row_is_journalled_for_itself(three):
    head = _git(three, "rev-parse", "HEAD")
    sha, err = _batch(three, a="0" * 12, b="1" * 12, c="2" * 12)
    assert sha == "" and _git(three, "rev-parse", "HEAD") == head
    for v, n in (("V-a", "0"), ("V-b", "1"), ("V-c", "2")):
        own = vl.commit_error_for(three, v)
        assert own.startswith(f"{v}: ") and n * 12 in own and own in err
    assert [r["verdict_ids"] for r in vl._read(vl.COMMIT_ERRORS, three)] == [["V-a"], ["V-b"], ["V-c"]]


def test_a_failed_commit_of_the_rest_names_both_reasons(three):
    _hook(three, "echo hook says no >&2; exit 1\n")
    sha, err = _batch(three, b="0" * 12)
    assert sha == "" and "hook says no" in err and "V-b: " in err
    assert "hook says no" in vl.commit_error_for(three, "V-a")
    assert "hook says no" not in vl.commit_error_for(three, "V-b")


def test_a_commit_made_although_git_did_not_report_it_is_found(three, monkeypatch):
    real = vl._commit_rows

    def slow(*a, **kw):
        real(*a, **kw)
        raise subprocess.TimeoutExpired("git commit", 1)
    monkeypatch.setattr(vl, "_commit_rows", slow)
    sha, err = _batch(three, b="0" * 12)
    assert sha == _git(three, "rev-parse", "HEAD").strip() and err.startswith("V-b: ")


# ── Z4: git does not answer when a verdict is recorded ───────────────────────

@pytest.mark.parametrize("error", [vl.HistoryUnreadable("no answer"), OSError("no answer"),
                                   subprocess.TimeoutExpired("git", 1)], ids=lambda e: type(e).__name__)
def test_no_answer_from_git_is_a_refusal_of_its_own(prod, monkeypatch, error):
    _dispatch(prod, "rv-1")

    def fail(*a):
        raise error
    monkeypatch.setattr(vl, "_not_as_judged", fail)
    with pytest.raises(vl.VerdictRefused, match="could not be read.*nothing was recorded") as e:
        r3._record(prod, "rv-1", "amber")
    assert "judged again" not in str(e.value) and vl._read(vl.VERDICTS, prod) == []
    assert vl._read(vl.REFUSALS, prod)[-1]["class"] == "history-unreadable"


# ── Z5: resolved and open named together ─────────────────────────────────────

@pytest.mark.parametrize("named", [["V-a", "V-c"], ["V-c", "V-a"]])
@pytest.mark.parametrize("noted", [["V-b"], []], ids=["another note", "no note"])
def test_the_open_ones_of_a_mix_are_named(three, noted, named):
    """V-a is resolved, V-c is open without a note, and V-b may have one."""
    _settled(three, "V-a")
    for v in ("V-b", "V-c"):
        _escalated(three, v)
    for v in noted:
        _note_under(three, 1, vid=v)
    said = _refuses(three, "^V-a: it is resolved already — nothing was changed. Still open there: ",
                    verdict_ids=named)
    assert "nothing to resolve" not in said
    assert _all_run(three, said) == sorted(noted + ["V-c"])
    assert _verdict_ids(three) == sorted(["V-a", *noted, "V-c"])


def test_several_resolved_ones_are_all_named(three):
    _settled(three, "V-a", "V-b")
    said = _refuses(three, "^V-a, V-b: it is resolved already — nothing to resolve on AC#1",
                    verdict_ids=["V-a", "V-b"])
    assert "Still open" not in said and _commands(said) == []


def test_one_that_is_no_escalation_is_not_called_open(three):
    _settled(three, "V-a")
    _escalated(three, "V-c")
    said = _refuses(three, "Still open there: V-c: ", verdict_ids=["V-a", "V-zz", "V-c"])
    assert "V-zz: no escalation of" in said and _all_run(three, said) == ["V-c"]
