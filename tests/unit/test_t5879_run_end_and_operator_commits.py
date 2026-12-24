"""T-5879 — the review writes T-5852 left uncommitted are committed by the framework.

Four writers: an escalation's note in the task file, the operator verbs `verdict release` and
`verdict resolve-escalation`, the cost and probe logs, and the start row of a seat whose runtime
died before `complete`.
"""
import json
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import review_cost, review_policy, verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli, probe_vision  # noqa: E402
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401
from t3580_judge_cli_test import NOCAP, TASTE, TID, FakeWorker, _cli, _ident, _mk_task, _produce, repo  # noqa: E402,F401
from t3580_round2_test import _task_file, prod  # noqa: E402,F401
from test_t5449_seat_health import KindWorker, four  # noqa: E402,F401
from test_t5852_completion_and_apply_commit import _dirty, _files, _git, _green, _refusing_hook  # noqa: E402

COSTS = str(review_policy.COST_LEDGER)
PROBES = str(vl.VISION_PROBES)
ME = f"{vl._JUDGE_IDENTITY}|"


@pytest.fixture
def judged(repo):
    """A committed task with one reviewer-judged criterion, and someone's unrelated edit."""
    _mk_task(repo, TASTE)
    _produce(repo)
    (repo / "notes.md").write_text("committed\n")
    _git(repo, "add", "notes.md")
    _git(repo, "-c", "user.name=Op", "-c", "user.email=o@x", "commit", "-qm", "notes")
    (repo / "notes.md").write_text("someone else's edit\n")
    return repo


def _run(root, worker, **kw):
    return judge_cli.judge_with_reassign(TID, root, dispatcher=worker, capture=NOCAP, **kw)


def _only_notes_dirty(root):
    assert _dirty(root).split() == ["M", "notes.md"], _dirty(root)
    assert _git(root, "diff", "--cached", "--name-only") == ""


def _log(root, n=5):
    return _git(root, "log", f"-{n}", "--format=%an|%s").splitlines()


def _probe(root):
    p = root / PROBES
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as fh:
        fh.write('{"kind":"codex","grade":"sees"}\n')


# ── 1. operator verbs ────────────────────────────────────────────────────────

def _operator(root, verb):
    return _cli(root, verb, TID, "--ac", "1", "--reason", "seen", "--i-am-human")


def _applied(root):
    _green(root)
    assert vl.apply_and_commit(TID, root)["commit"]
    (root / "notes.md").write_text("someone else's edit\n")
    return str(_task_file(root).relative_to(root))


def test_release_commits_the_applied_log_and_the_task_file_only(prod):
    rel = _applied(prod)
    r = _operator(prod, "release")
    assert r.returncode == 0 and "NOT COMMITTED" not in r.stderr, r.stderr
    assert json.loads(r.stdout)["commit"] == _git(prod, "rev-parse", "HEAD").strip()
    assert _files(prod) == {str(vl.APPLIED), rel}
    assert _log(prod, 1)[0].startswith(f"{vl._OPERATOR_IDENTITY}|{TID}: ")
    _only_notes_dirty(prod)
    assert vl.audit(prod)[0] == 0


def test_release_leaves_and_names_a_task_file_with_someone_elses_edit(prod):
    rel = _applied(prod)
    f = _task_file(prod)
    f.write_text(f.read_text() + "\nunfinished note\n")
    r = _operator(prod, "release")
    assert r.returncode == 0 and f"NOT COMMITTED: {rel}" in r.stderr
    assert _files(prod) == {str(vl.APPLIED)}
    assert _dirty(prod, rel) and "unfinished note" in f.read_text()


def test_a_refused_release_commit_is_loud_and_the_release_stands(prod):
    _applied(prod)
    _refusing_hook(prod)
    r = _operator(prod, "release")
    assert r.returncode == 0 and "NOT COMMITTED" in r.stderr and "refused by test hook" in r.stderr
    assert vl.applied_ticks(prod, TID) == {}
    assert vl._read(vl.COMMIT_ERRORS, prod)[-1]["what"] == "released"
    assert _git(prod, "diff", "--cached", "--name-only") == ""


def test_resolve_escalation_commits_what_it_changed(judged):
    _run(judged, FakeWorker("escalate"))
    r = _operator(judged, "resolve-escalation")
    assert r.returncode == 0 and "NOT COMMITTED" not in r.stderr, r.stderr
    assert _files(judged) == {str(vl.APPLIED), str(_task_file(judged).relative_to(judged))}
    assert "Reviewer escalation" not in _task_file(judged).read_text()
    _only_notes_dirty(judged)
    assert vl.audit(judged)[0] == 0


# ── 2. the escalation note ───────────────────────────────────────────────────

def test_an_escalating_judge_run_leaves_git_status_clean(judged):
    w = FakeWorker("escalate")
    res = _run(judged, w)
    assert res["outcomes"] == {1: vl.ESCALATE} and not res["run_end"]["errors"]
    text = _git(judged, "show", f"HEAD:{_task_file(judged).relative_to(judged)}")
    assert "**Reviewer escalation (V-" in text and "\nowner: human\n" in text
    _only_notes_dirty(judged)
    # not the reviewer's commit: the reviewer is no producer, and its row still verifies
    prods = vl.producers(judged, TID)
    assert vl._JUDGE_IDENTITY in prods and not any(w.calls[0]["did"] in p for p in prods)
    code, lines = vl.audit(judged)
    assert code == 0, lines


def test_a_note_beside_someone_elses_edit_is_left_and_named(judged, capsys):
    f = _task_file(judged)
    f.write_text(f.read_text() + "\nunfinished note\n")
    res = _run(judged, FakeWorker("escalate"))
    rel = str(f.relative_to(judged))
    assert [x["path"] for x in res["run_end"]["left"]] == [rel]
    assert _dirty(judged, rel) and not _dirty(judged, ".context")
    judge_cli._print_run_end(res)
    assert f"NOT COMMITTED: {rel}" in capsys.readouterr().err


def test_a_run_that_does_not_escalate_never_touches_the_task_file(judged):
    f = _task_file(judged)
    f.write_text(f.read_text() + "\nunfinished note\n")
    res = _run(judged, FakeWorker("green"))
    assert res["run_end"]["left"] == [] and _dirty(judged, str(f.relative_to(judged)))


def test_committing_the_note_does_not_free_a_standing_escalation(four):
    """T-5486: a counted vote that is not green stands until the work changes. The note commit
    names the task and touches its file; read as producer work it would seat a fresh panel."""
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    assert any(ln.startswith(ME) and "escalation noted" in ln for ln in _log(four))
    w = KindWorker()
    res = _run(four, w)
    assert w.calls == [] and "is escalate" in res["reuse_blocked"]


def test_an_edit_carried_with_a_note_is_still_producer_work(four):
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    old = _git(four, "rev-parse", "HEAD").strip()
    f = _task_file(four)
    f.write_text(f.read_text().replace("**Reviewer escalation", "**Reviewer escalation", 1)
                 + "\n  **Reviewer escalation (V-1):** x\nnew work\n")
    _git(four, "add", str(f.relative_to(four)))
    _git(four, "-c", f"user.name={vl._JUDGE_IDENTITY}", "-c", "user.email=r@x", "commit", "-qm", f"{TID}: note")
    new = _git(four, "rev-parse", "HEAD").strip()
    assert vl._producer_commits_between(four, TID, old, new) == ([new], "")


# ── 3. the cost and probe logs ───────────────────────────────────────────────

def test_the_cost_and_probe_logs_are_committed_at_the_end_of_the_run(judged):
    assert PROBES == probe_vision.RECORD

    class Worker(FakeWorker):
        """Appends the probe row after the seat's own commit, which stages all of .context/reviews."""
        def __call__(self, **kw):
            did = super().__call__(**kw)
            _probe(kw["root"])
            return did
    res = _run(judged, Worker("green"))
    assert (judged / COSTS).is_file() and not res["cost_log_errors"]
    assert {COSTS, PROBES} <= _files(judged) and _log(judged, 1)[0].startswith(ME)
    _only_notes_dirty(judged)
    assert vl.history_fault(judged, review_policy.COST_LEDGER) == ""
    assert vl.apply(TID, judged)["ticked"]            # the verdict still counts


def test_the_log_commit_is_not_producer_work(judged):
    before = _git(judged, "rev-parse", "HEAD").strip()
    _run(judged, FakeWorker("green"))
    assert vl._producer_commits_between(judged, TID, before, _git(judged, "rev-parse", "HEAD").strip()) == ([], "")
    assert vl._JUDGE_IDENTITY not in vl.producers(judged, TID)


@pytest.mark.parametrize("spoil,why", [
    (lambda t: t.replace("reviewer-judge", "edited", 1), "changed"),
    (lambda t: t + '{"half":', "unfinished"),
    (lambda t: t + "not json\n", "not a JSON object")])
def test_only_appended_rows_of_the_cost_ledger_are_committed(judged, spoil, why):
    _run(judged, FakeWorker("green"))
    p = judged / COSTS
    p.write_text(spoil(p.read_text()))
    _probe(judged)
    out = vl.commit_run_end(TID, judged)
    assert [x["path"] for x in out["left"]] == [COSTS] and why in out["left"][0]["why"]
    assert _files(judged) == {PROBES} and _dirty(judged, COSTS)


def test_the_commit_waits_for_a_cost_row_being_written(judged):
    import threading
    _probe(judged)
    done = []
    with review_cost.append_lock(judged):
        t = threading.Thread(target=lambda: done.append(vl.commit_run_end(TID, judged)))
        t.start()
        t.join(0.5)
        assert not done
    t.join(30)
    assert done[0]["commits"]


def test_a_refused_run_end_commit_is_loud_and_changes_no_result(judged, monkeypatch, capsys):
    h = _refusing_hook(judged)
    h.write_text("#!/bin/sh\ngit diff --cached --name-only | grep -q verdicts.jsonl && exit 0\n"
                 "echo 'refused by test hook' >&2\nexit 1\n")
    monkeypatch.setenv("PROJECT_ROOT", str(judged))
    code = judge_cli.main([TID, "--json"], dispatcher=FakeWorker("green"), capture=NOCAP)
    out, err = capsys.readouterr()
    assert code == 0 and json.loads(out)["outcomes"] == {"1": "green"}
    assert "NOT COMMITTED" in err and "refused by test hook" in err
    assert vl._read(vl.COMMIT_ERRORS, judged)[-1]["what"] == "run-end"
    assert _git(judged, "diff", "--cached", "--name-only") == ""


def test_a_dry_run_commits_nothing(judged):
    _probe(judged)
    head = _git(judged, "rev-parse", "HEAD")
    assert "run_end" not in _run(judged, FakeWorker("green"), dry_run=True)
    assert _git(judged, "rev-parse", "HEAD") == head and _dirty(judged, PROBES)


# ── 4. a seat whose runtime died before `complete` ───────────────────────────

def test_the_next_judge_run_commits_a_dead_seats_start_row(judged):
    rt.dispatch(judged, "rv-dead", TID)
    assert rt.take_secret(judged, "rv-dead")                      # started; never completes
    assert _dirty(judged, str(vl.COMPLETIONS), str(vl.DISPATCHES))
    # a run with no seat commit of its own: every row is on the end-of-run commit
    _run(judged, FakeWorker(write=False))
    assert "rv-dead" in _git(judged, "show", f"HEAD:{vl.COMPLETIONS}")
    assert _dirty(judged, ".context/reviews", COSTS) == ""
    assert vl.audit(judged)[0] == 0


def test_the_sweep_takes_no_verdict_row(judged):
    """A verdict row counts by its introducing commit (T-3940): a pending one is left alone."""
    rt.dispatch(judged, "rv-dead", TID)
    for rel in (vl.VERDICTS, vl.RECORDED):
        (judged / rel).write_text('{"id":"V-x"}\n')
    vl.commit_run_end(TID, judged)
    assert _dirty(judged, str(vl.VERDICTS)) and _dirty(judged, str(vl.RECORDED))
    assert not _dirty(judged, str(vl.DISPATCHES))
