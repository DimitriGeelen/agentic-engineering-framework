"""T-5879 — the review writes T-5852 left uncommitted: what the framework commits, and what it leaves.

Committed: what the operator verbs `verdict release` and `verdict resolve-escalation` changed, the
cost and probe logs, and the start row of a seat whose runtime died before `complete`. Left and
named: an escalation's note in the task file. Round 3 also narrows what counts as a review record
and which resolutions may end the reuse of a vote.
"""
import json
import os
import subprocess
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
        fh.write('{"kind":"codex","binary":"codex","grade":"sees","image_sha256":"0","ts":"2026-01-01"}\n')


# ── 1. operator verbs ────────────────────────────────────────────────────────

def _counted(root):
    """(commit, row) of every resolution that counts; [] when the readers take none."""
    try:
        got = vl._resolutions_by_commit(root, TID)
    except vl.HistoryUnreadable:
        got = []
    assert [r for _c, r in got] == vl.operator_resolutions(root, TID)
    return got


def _agrees(root, before, res, reason="seen"):
    """Rounds 6 and 7: a resolution is reported as committed exactly when the readers count its row: the
    one of the reported commit, for this criterion and these escalations, and with the operator's reason
    unless the report says that the content differs. Otherwise nothing new counts under the ids asked
    for. A state reported as unknown claims nothing."""
    if not res.get("resolved") or res.get("commit_error", "").startswith(vl.RUN_UNKNOWN):
        return
    new = [x for x in _counted(root) if x not in before]
    mine = [(c, r) for c, r in new if r["ac"] == res["ac"] and set(res["verdict_ids"]) <= set(r["verdict_ids"])]
    if not res.get("commit"):
        assert mine == [] and res["commit_error"], (res, new)
        return
    assert "commit_error" not in res and new == mine and [c for c, _r in new] == [res["commit"]], (res, new)
    if "commit_note" not in res:
        assert (new[0][1]["verdict_ids"], new[0][1]["reason"]) == (res["verdict_ids"], reason.strip())


@pytest.fixture(autouse=True)
def reported_as_counted(monkeypatch):
    real = vl.operator_verb_and_commit

    def verb(v, task, ac, reason, root, **named):
        before = _counted(root)
        res = real(v, task, ac, reason, root, **named)
        _agrees(root, before, res, reason)
        return res
    monkeypatch.setattr(vl, "operator_verb_and_commit", verb)


def _operator(root, verb, *more):
    before = _counted(root)
    r = _cli(root, verb, TID, "--ac", "1", "--reason", "seen", "--i-am-human", *more)
    if r.returncode == 0:
        _agrees(root, before, json.loads(r.stdout))
    return r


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
    # the note was never committed, so removing it leaves the task file as HEAD has it
    assert _files(judged) == {str(vl.APPLIED)}
    assert "Reviewer escalation" not in _task_file(judged).read_text()
    _only_notes_dirty(judged)
    assert vl.audit(judged)[0] == 0


# ── 2. the escalation note ───────────────────────────────────────────────────

def test_an_escalation_note_is_left_uncommitted_and_named(judged, capsys):
    rel = str(_task_file(judged).relative_to(judged))
    w = FakeWorker("escalate")
    res = _run(judged, w)
    end = res["run_end"]
    assert res["outcomes"] == {1: vl.ESCALATE} and not end["errors"] and [x["path"] for x in end["left"]] == [rel]
    judge_cli._print_run_end(res)
    assert f"NOT COMMITTED: {rel}" in capsys.readouterr().err
    assert NOTE in _task_file(judged).read_text() and NOTE not in _git(judged, "show", f"HEAD:{rel}")
    assert _dirty(judged, ".context") == "" and _git(judged, "diff", "--cached", "--name-only") == ""
    prods = vl.producers(judged, TID)
    assert not any(vl._JUDGE_IDENTITY in p or w.calls[0]["did"] in p for p in prods)
    assert vl.audit(judged)[0] == 0


def test_a_run_that_does_not_escalate_never_names_the_task_file(judged):
    f = _task_file(judged)
    f.write_text(f.read_text() + "\nunfinished note\n")
    res = _run(judged, FakeWorker("green"))
    assert res["run_end"]["left"] == [] and _dirty(judged, str(f.relative_to(judged)))


def test_an_escalation_stands_until_the_task_file_is_committed(four):
    """T-5486: a counted vote that is not green stands until the work changes. The framework's own
    commits do not change it; a commit of the task file does, the note alone included."""
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    w = KindWorker()
    assert "is escalate" in _run(four, w)["reuse_blocked"] and w.calls == []
    old = _git(four, "rev-parse", "HEAD").strip()
    new = _commit(four, f"{TID}: reviewer escalation noted", str(_task_file(four).relative_to(four)))
    assert _between(four, old) == ([new], "") and vl._JUDGE_IDENTITY in vl.producers(four, TID)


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
    with review_cost.append_lock(judged / COSTS):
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


# ── round 3: what is a review record, and what is work ───────────────────────

NOTE = "**Reviewer escalation (V-"


def _commit(root, msg, *paths, who=vl._JUDGE_IDENTITY):
    _git(root, "add", "-A", "--", *paths)
    # by environment: a dispatched worker's own GIT_AUTHOR_* would win over -c user.name
    subprocess.run(["git", "commit", "-qm", msg], cwd=root, env={**os.environ, **_ident(who)}, check=True)
    return _git(root, "rev-parse", "HEAD").strip()


def _between(root, old, new="HEAD"):
    return vl._producer_commits_between(root, TID, old, _git(root, "rev-parse", new).strip())


def _evidence(root):
    return next(p for p in (root / vl.REPORT_DIR / TID).glob("*.md"))


def _rewrite(p, body="rewritten\n"):
    p.write_text(body)
    return p


def _new(root, rel, mode=0o644):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("#!/bin/sh\n")
    p.chmod(mode)
    return p


def _deleted(p):
    p.unlink()
    return p


def _link(p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.symlink_to("/etc/hostname")
    return p


WORK = {
    "evidence rewritten": lambda r: _rewrite(_evidence(r)),
    "evidence deleted": lambda r: _deleted(_evidence(r)),
    "applied log rewritten": lambda r: _rewrite(r / vl.APPLIED, '{"kind":"other"}\n'),
    "register row edited": lambda r: _rewrite(r / vl.RECORDED, (r / vl.RECORDED).read_text().replace("red", "rad")),
    "register deleted": lambda r: _deleted(r / vl.RECORDED),
    "register torn": lambda r: _rewrite(r / vl.RECORDED, (r / vl.RECORDED).read_text() + '{"half":'),
    "register made executable": lambda r: (os.chmod(r / vl.RECORDED, 0o755), r / vl.RECORDED)[1],
    "a script beside the registers": lambda r: _new(r, ".context/reviews/tool.py"),
    "an executable among the evidence": lambda r: _new(r, f"{vl.REPORT_DIR}/{TID}/run.sh", 0o755),
    "a link among the evidence": lambda r: _link(r / vl.REPORT_DIR / TID / "x.md"),
    "an odd name in the image store": lambda r: _new(r, f"{vl.REPORT_DIR}/blobs/tool.webp"),
}


def _applied_history(root):
    """A committed applied log, so that there is something to rewrite."""
    _add_rows(root, {"kind": "verdict-apply", "task": "T-1"})
    _commit(root, "earlier apply", str(vl.APPLIED))


@pytest.mark.parametrize("name", WORK)
def test_a_reviews_only_commit_that_does_more_than_add_records_is_work(four, name):
    _run(four, KindWorker(outcomes={"codex": "red"}))
    _applied_history(four)
    old = _git(four, "rev-parse", "HEAD").strip()
    p = WORK[name](four)
    new = _commit(four, f"{TID}: records", str(p.relative_to(four)), who="Mover")
    assert all(f.startswith(".context/reviews/") for f in _files(four))
    assert _between(four, old) == ([new], "") and "Mover" in vl.producers(four, TID)


@pytest.mark.parametrize("name", ["evidence rewritten", "applied log rewritten"])
def test_such_a_commit_ends_the_reuse_of_earlier_votes(four, name):
    _run(four, KindWorker(absent={"opencode"}))
    _applied_history(four)
    p = WORK[name](four)
    _commit(four, f"{TID}: records", str(p.relative_to(four)), who="Mover")
    w = KindWorker()
    assert not _run(four, w).get("reused") and len(w.calls) == 3


def test_the_operators_rulings_and_marks_are_registers():
    from lib import mention_mark, recorded_ruling
    assert {mention_mark.MARKS, recorded_ruling.RULINGS} <= vl._REGISTERS


def test_added_rows_and_new_evidence_are_a_review_record(judged):
    _run(judged, FakeWorker("green"))
    old = _git(judged, "rev-parse", "HEAD").strip()
    with (judged / vl.RECORDED).open("a") as fh:
        fh.write('{"verdict_id":"V-2"}\n')
    _new(judged, f"{vl.REPORT_DIR}/{TID}/AC1-x.md")
    _new(judged, f"{vl.REPORT_DIR}/blobs/{'a' * 64}.webp")
    _commit(judged, f"{TID}: reviewer verdict", ".context/reviews", who="Some Reviewer")
    assert len(_files(judged)) == 3
    assert _between(judged, old) == ([], "") and "Some Reviewer" not in vl.producers(judged, TID)


def test_moves_merges_and_odd_messages_are_producer_work(judged):
    old = _git(judged, "rev-parse", "HEAD").strip()
    (judged / ".context/reviews").mkdir(parents=True, exist_ok=True)
    _git(judged, "checkout", "-q", "--", "notes.md")
    _git(judged, "mv", "notes.md", ".context/reviews/notes.md")
    moved = _commit(judged, f"{TID}: file it", who="Mover")
    assert _between(judged, old) == ([moved], "") and "Mover" in vl.producers(judged, TID)
    (judged / "work.txt").write_text("work\n")
    odd = _commit(judged, f"{TID}: work \x1e and \x1d more", "work.txt")
    assert _between(judged, moved) == ([odd], "")
    _git(judged, "checkout", "-qb", "side")
    (judged / ".context/reviews/a.txt").write_text("a\n")
    _commit(judged, "side record", ".context/reviews/a.txt")
    _git(judged, "checkout", "-q", "-")
    _git(judged, "-c", "user.name=M", "-c", "user.email=m@x", "merge", "-q", "--no-ff", "side",
         "-m", f"{TID}: merge")
    assert _between(judged, odd) == ([_git(judged, "rev-parse", "HEAD").strip()], "")


def test_a_cost_commit_that_rewrites_history_is_producer_work(judged):
    _run(judged, FakeWorker("green"))
    p, old = judged / COSTS, _git(judged, "rev-parse", "HEAD").strip()
    whole = p.read_text()
    p.write_text(whole + '{"task":"T-1"}\n')
    _commit(judged, f"{TID}: a cost", COSTS, who="Honest Logger")
    assert _between(judged, old) == ([], "") and "Honest Logger" not in vl.producers(judged, TID)
    for i, body in enumerate((whole.replace("reviewer-judge", "edited", 1), "")):
        at = _git(judged, "rev-parse", "HEAD").strip()
        p.write_text(body)
        new = _commit(judged, f"{TID}: a cost", COSTS, who=f"Rewriter {i}")
        assert _between(judged, at) == ([new], "") and f"Rewriter {i}" in vl.producers(judged, TID)


# ── round 2: what a commit may hold ──────────────────────────────────────────

@pytest.mark.parametrize("rel,row", [
    (COSTS, {"task": TID}),
    (PROBES, {"kind": "codex", "binary": "x", "image_sha256": "0", "ts": "t", "grade": "excellent"}),
    (str(vl.RUNS), {"kind": "bind", "run_id": "r", "task": TID, "ts": "t", "sig": "s"}),
    (str(vl.REFUSALS), {"task": TID, "class": ["x"], "reason": "r", "ts": "t", "gate": vl.GATE})])
def test_a_row_its_writer_does_not_append_is_left_and_named(judged, rel, row):
    _run(judged, FakeWorker("green"))
    with (judged / rel).open("a") as fh:
        fh.write(json.dumps(row) + "\n")
    head = _git(judged, "rev-parse", "HEAD")
    out = vl.commit_run_end(TID, judged)
    assert [x["path"] for x in out["left"]] == [rel] and "not one its writer appends" in out["left"][0]["why"]
    assert _git(judged, "rev-parse", "HEAD") == head and _dirty(judged, rel)


def test_nothing_is_committed_during_a_merge(judged):
    _probe(judged)
    (judged / ".git/MERGE_HEAD").write_text(_git(judged, "rev-parse", "HEAD"))
    head = _git(judged, "rev-parse", "HEAD")
    assert "merge" in vl.commit_run_end(TID, judged)["errors"][0]
    assert _git(judged, "rev-parse", "HEAD") == head


# ── round 2: operator verbs ──────────────────────────────────────────────────

@pytest.mark.parametrize("verb", ["release", "resolve-escalation"])
def test_an_operator_verb_refuses_a_rewritten_or_torn_applied_log(prod, verb):
    rel = _applied(prod)
    p, f = prod / vl.APPLIED, prod / rel
    if verb == "resolve-escalation":                        # refused before it looks for a note
        assert NOTE not in f.read_text()
    whole, task, head = p.read_bytes(), f.read_bytes(), _git(prod, "rev-parse", "HEAD")
    for body in (whole.replace(b'"ac"', b'"xx"', 1), whole + b'{"half":'):
        p.write_bytes(body)
        r = _operator(prod, verb)
        assert r.returncode == 1 and "REFUSED" in r.stderr and str(vl.APPLIED) in r.stderr, r.stderr
        assert (p.read_bytes(), f.read_bytes(), _git(prod, "rev-parse", "HEAD")) == (body, task, head)


@pytest.mark.parametrize("verb", ["release", "resolve-escalation"])
def test_an_operator_verb_refuses_while_rows_of_another_step_are_pending(prod, verb):
    """Round 4: it would write a row that no commit of its own could carry."""
    f = prod / _applied(prod)
    if verb == "resolve-escalation":
        _noted(prod)
    p, head = prod / vl.APPLIED, _git(prod, "rev-parse", "HEAD")
    with p.open("a") as fh:
        fh.write('{"kind":"operator-release","task":"T-1","ac":3}\n')
    held, task = p.read_bytes(), f.read_bytes()
    r = _operator(prod, verb)
    assert r.returncode == 1 and "REFUSED" in r.stderr and "operator-release T-1 AC#3" in r.stderr, r.stderr
    assert (p.read_bytes(), f.read_bytes(), _git(prod, "rev-parse", "HEAD")) == (held, task, head)
    _commit(prod, "T-1: pending rows", str(vl.APPLIED), who="Op")
    r = _operator(prod, verb)
    assert r.returncode == 0 and "NOT COMMITTED" not in r.stderr, r.stderr


def test_a_row_written_while_the_verb_runs_is_not_committed(prod):
    _applied(prod)
    head = _git(prod, "rev-parse", "HEAD")

    def verb(*a):
        res = vl.release(*a)
        with (prod / vl.APPLIED).open("a") as fh:
            fh.write('{"kind":"verdict-apply","task":"T-1"}\n')
        return res
    res = vl.operator_verb_and_commit(verb, TID, 1, "seen", prod)
    assert "changed while the verb ran" in res["commit_error"] and _git(prod, "rev-parse", "HEAD") == head


def test_git_failing_after_the_verb_wrote_is_a_failed_commit_not_a_refusal(prod, monkeypatch):
    _applied(prod)

    def verb(*a):
        res = vl.release(*a)
        monkeypatch.setattr(vl, "_git_raw", lambda *x: (_ for _ in ()).throw(vl.HistoryUnreadable("no answer")))
        return res
    res = vl.operator_verb_and_commit(verb, TID, 1, "seen", prod)
    assert res["released"] and res["commit_error"] and vl.applied_ticks(prod, TID) == {}


def test_a_verb_works_without_a_repository_but_not_in_one_git_cannot_read(prod):
    _applied(prod)
    gd = prod / ".git"
    head = (gd / "HEAD").read_text()
    (gd / "HEAD").write_text("garbage\n")
    r = _operator(prod, "release")
    assert r.returncode == 1 and "REFUSED" in r.stderr and vl.applied_ticks(prod, TID)
    (gd / "HEAD").write_text(head)
    gd.rename(prod.parent / f"{prod.name}-git")
    r = _operator(prod, "release")
    assert r.returncode == 0 and "NOT COMMITTED" in r.stderr and vl.applied_ticks(prod, TID) == {}


@pytest.mark.parametrize("change", [
    {"kind": "operator-release"}, {"verdict_ids": ["V-other"]}, {"verdict_id": "V-other"}, {"ts": "2020"}])
def test_a_replaced_row_is_not_committed_as_the_operators(prod, change):
    """Same task, criterion and reason: only the exact bytes the verb wrote are its row."""
    _applied(prod)
    head, p = _git(prod, "rev-parse", "HEAD"), prod / vl.APPLIED

    def verb(*a):
        res = vl.release(*a)
        rows = p.read_text().splitlines()
        last = json.loads(rows[-1])
        new = {**last, **change} if last | change != last else {**last, "x": 1}
        p.write_text("\n".join([*rows[:-1], json.dumps(new, separators=(",", ":"), sort_keys=True)]) + "\n")
        return res
    res = vl.operator_verb_and_commit(verb, TID, 1, "seen", prod)
    assert res["released"] and "changed while the verb ran" in res["commit_error"]
    assert _git(prod, "rev-parse", "HEAD") == head
    last = vl._read(vl.COMMIT_ERRORS, prod)[-1]
    assert last["what"] == "released" and "changed while the verb ran" in last["error"]


def test_a_resolved_escalation_seats_a_new_panel(four):
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    r = _operator(four, "resolve-escalation")
    assert r.returncode == 0 and "NOT COMMITTED" not in r.stderr, r.stderr
    assert "row" not in json.loads(r.stdout) and len(vl.operator_resolutions(four, TID)) == 1
    w = KindWorker()
    res = _run(four, w)
    assert len(w.calls) == 3 and not res.get("reused") and "reuse_blocked" not in res
    assert res["outcomes"][1] == vl.GREEN


# ── round 3: which resolutions end reuse ─────────────────────────────────────

def _resolution(root, **change):
    vid = next(r["id"] for r in vl._read(vl.VERDICTS, root) if r["outcome"] == vl.ESCALATE)
    return {"ts": "2026-01-01T00:00:00Z", "task": TID, "kind": "escalation-resolved", "ac": 1,
            "verdict_ids": [vid], "reason": "seen", **change}


def _add_rows(root, *rows):
    with (root / vl.APPLIED).open("a") as fh:
        fh.writelines(vl._row_line(r) for r in rows)


def _stands(root):
    """The escalation still blocks: the next judge run dispatches nobody."""
    w = KindWorker()
    res = _run(root, w)
    return w.calls == [] and "is escalate" in res.get("reuse_blocked", "")


OP = "verdict-operator"
#: (rows to add, committer or None, other files in the commit, message)
FORGED = {
    "uncommitted": ([{}], None, [], ""),
    "another committer": ([{}], "Builder Bot", [], f"{TID}: x"),
    "two rows in one commit": ([{}, {}], OP, [], f"{TID}: x"),
    "beside another review file": ([{}], OP, [f"{vl.REPORT_DIR}/{TID}/AC1-new.md"], f"{TID}: x"),
    "no task named": ([{}], OP, [], "x"),
    "another criterion": ([{"ac": 2}], OP, [], f"{TID}: x"),
    "another verdict": ([{"verdict_ids": ["V-other"]}], OP, [], f"{TID}: x"),
    "ids not a list": ([{"verdict_ids": 5}], OP, [], f"{TID}: x"),
    "ids of a wrong type": ([{"verdict_ids": [["V-1"]]}], OP, [], f"{TID}: x"),
    "criterion of a wrong type": ([{"ac": [1]}], OP, [], f"{TID}: x"),
    "lists of a wrong type": ([{"reason": None, "ticked": 5, "withdrawn": 5, "recited": 5}], OP, [], f"{TID}: x"),
}


def _commit_as_verb(root, msg, *paths, who=OP):
    _git(root, "add", "-f", "--", *paths)
    env = {**os.environ, "GIT_AUTHOR_NAME": who, "GIT_COMMITTER_NAME": who,
           "GIT_AUTHOR_EMAIL": f"{who}@aef.local", "GIT_COMMITTER_EMAIL": f"{who}@aef.local"}
    subprocess.run(["git", "commit", "-qm", msg, "--", *paths], cwd=root, env=env, check=True)


@pytest.mark.parametrize("name", FORGED)
def test_a_resolution_the_operator_verb_did_not_commit_changes_nothing(four, name):
    rows, who, extra, msg = FORGED[name]
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    _add_rows(four, *[_resolution(four, **r) for r in rows])
    for e in extra:
        _new(four, e)
    if who:
        _commit_as_verb(four, msg, str(vl.APPLIED), *extra, who=who)
    assert _stands(four)
    code, lines = vl.audit(four)                             # and no reader of the log crashes on it
    malformed = [ln for ln in lines if "malformed escalation-resolved" in ln]
    assert code == 0 and bool(malformed) == ("type" in name or "not a list" in name), lines


def test_a_line_that_is_no_object_does_not_crash_a_reader(four):
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    with (four / vl.APPLIED).open("a") as fh:
        fh.write('5\n["escalation-resolved"]\nnull\n')
    assert _stands(four) and vl.audit(four)[0] == 0


def test_the_control_the_same_row_committed_as_the_verb_does_ends_reuse(four):
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    _add_rows(four, _resolution(four))
    _commit_as_verb(four, f"{TID}: x", str(vl.APPLIED))
    assert not _stands(four)


# ── the append check and the cost lock ──────────────────────────────

def _fault(root):
    try:
        return vl._append_state(root, vl.VISION_PROBES, vl._head_checked(root))[2]
    except vl.HistoryUnreadable as e:
        return f"git cannot say ({e})"


def test_a_project_below_the_top_of_its_repository_is_checked_against_its_own_history(judged, tmp_path):
    top = tmp_path / "top"
    sub = top / "project"
    (sub / PROBES).parent.mkdir(parents=True)
    _git(tmp_path, "init", "-q", str(top))
    _probe(sub)
    _commit(top, "probe", ".")
    (sub / PROBES).write_text('{"kind":"edited"}\n')
    assert "changed" in _fault(sub)


def test_the_append_check_refuses_when_git_cannot_answer_or_history_is_torn(judged):
    assert _fault(judged) == ""          # absent on both sides
    _probe(judged)
    assert _fault(judged) == ""          # absent at HEAD: all of it is new
    p = judged / PROBES
    p.write_text(p.read_text() + '{"half":')
    _commit(judged, "torn", PROBES)
    p.write_text(p.read_text() + '1}\n')
    assert "unfinished" in _fault(judged)
    oid = _git(judged, "rev-parse", f"HEAD:{PROBES}").strip()
    (judged / ".git/objects" / oid[:2] / oid[2:]).unlink()
    assert "git cannot say" in _fault(judged)
    (judged / ".git" / _git(judged, "symbolic-ref", "HEAD").strip()).write_text("garbage\n")
    assert "git cannot say" in _fault(judged)


def _locked(path):
    import fcntl
    with path.open("a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
    return False


def test_every_path_to_a_cost_ledger_takes_one_lock_and_the_old_one_while_it_exists(tmp_path, monkeypatch):
    real, alias = tmp_path / "real", tmp_path / "alias"
    (real / ".context/costs").mkdir(parents=True)
    alias.symlink_to(real)
    new, old = real / ".context/locks/review-costs.lock", real / ".context/costs/.reviews.lock"
    monkeypatch.setenv("PROJECT_ROOT", str(alias))
    with review_cost._ledger_lock():                        # as log_cost takes it
        assert _locked(new) and not old.exists()
    old.touch()
    with review_cost.append_lock(real / COSTS):             # as the judge takes it
        assert _locked(new) and _locked(old)
    assert not _locked(new) and not _locked(old)


# ── round 4: what was checked is what is committed (N1) ──────────────────────

def _noted(root, vid="V-x"):
    """An escalation raised on criterion 1 (`_escalated`), and its note there, committed."""
    _escalated(root, vid)
    f = _task_file(root)
    crit = next(c for c in vl.human_criteria(f.read_text()) if c.index == 1)
    lines = f.read_text().split("\n")
    lines.insert(crit.start + 1, f"  {NOTE}{vid[2:]}): look")
    f.write_text("\n".join(lines))
    _commit(root, "T-1: note", str(f.relative_to(root)), who="Op")
    return f


def _verdict_row(vid, ac, digest, **change):
    """A verdict row of the shape the recorder writes."""
    row = {"id": vid, "task": TID, "ac": ac, "ac_digest": digest, "outcome": vl.ESCALATE, "rung": "rung-1",
           "reviewer": "Some Reviewer", "dispatch_id": "rv-x", "evidence": [], "guidance": "look", **change}
    state = vl._STATE[row["outcome"]]
    return {**row, "verdict": state, "judgement": {
        "contract": "judge_verdict/1", "judge": row["reviewer"], "state": state,
        "judged": f"{row['task']}#AC{row['ac']}"}}


def _escalated(root, vid="V-x", ac=1, digest=None, again=False, **change):
    """The committed verdict that raised `vid` on criterion `ac` (its present text, unless given). One that
    is there already is not raised twice, unless `again`."""
    p = root / vl.VERDICTS
    if not again and any(r.get("id") == vid for r in vl._read(vl.VERDICTS, root)):
        return _git(root, "rev-parse", "HEAD").strip()
    crit = next(c for c in vl.human_criteria(_task_file(root).read_text()) if c.index == ac)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as fh:
        fh.write(vl._row_line(_verdict_row(vid, ac, vl.criterion_digest(crit) if digest is None else digest, **change)))
    return _commit(root, "verdict", str(vl.VERDICTS), who="Some Reviewer")


def _hook(root, script):
    h = root / ".git/hooks/pre-commit"
    h.parent.mkdir(exist_ok=True)
    h.write_text("#!/bin/sh\n" + script)
    h.chmod(0o755)


def _parent(root):
    return _git(root, "rev-parse", "HEAD^").strip()


def _before_the_commit(monkeypatch, write):
    """`write()` runs after every check and before git reads the files."""
    real = vl._commit_rows_once

    def once(*a, **kw):
        write()
        return real(*a, **kw)
    monkeypatch.setattr(vl, "_commit_rows_once", once)


def _cost_row(root):
    with (root / COSTS).open("a") as fh:
        fh.write(json.dumps({"task": TID, "backend": "b", "class": "internal", "purpose": "p",
                             "metering": "m", "ts": "t"}) + "\n")


def test_a_foreign_row_appended_after_the_check_makes_the_commit_work(judged, monkeypatch, capsys):
    (judged / COSTS).parent.mkdir(parents=True, exist_ok=True)
    _cost_row(judged)
    with monkeypatch.context() as m:
        _before_the_commit(m, lambda: (judged / COSTS).open("a").write('{"task":"T-1"}\n'))
        end = vl.commit_run_end(TID, judged)
    assert end["commits"] == [] and end["errors"][0].startswith(vl.COMMITTED_OTHER) and COSTS in end["errors"][0]
    judge_cli._print_run_end({"run_end": end})
    assert "NOT COMMITTED" not in capsys.readouterr().err
    head = _git(judged, "rev-parse", "HEAD").strip()
    last = vl._read(vl.COMMIT_ERRORS, judged)[-1]
    assert (last["mismatch"], last["what"]) == (head, "run-end")
    assert _between(judged, _parent(judged)) == ([head], "") and vl._JUDGE_IDENTITY in vl.producers(judged, TID)
    # the control: the same content, committed as checked, is a review record
    _cost_row(judged)
    assert vl.commit_run_end(TID, judged)["commits"] and _between(judged, head) == ([], "")


def test_a_file_a_hook_adds_to_the_commit_is_detected(judged):
    _probe(judged)
    row = '{"verdict_id":"V-2"}'
    _hook(judged, f"echo '{row}' >> {vl.RECORDED}\ngit add -f {vl.RECORDED}\n")
    end = vl.commit_run_end(TID, judged)
    assert _files(judged) == {PROBES, str(vl.RECORDED)}
    assert end["commits"] == [] and str(vl.RECORDED) in end["errors"][0]
    assert _between(judged, _parent(judged))[0] == [_git(judged, "rev-parse", "HEAD").strip()]


@pytest.mark.parametrize("how", ["before git reads it", "by a hook"])
def test_a_task_file_edit_after_the_check_voids_the_resolution(judged, monkeypatch, how):
    f = _noted(judged)
    rel = f.relative_to(judged)
    if how == "by a hook":
        _hook(judged, f"echo 'an edit' >> {rel}\ngit add {rel}\n")
    else:
        _before_the_commit(monkeypatch, lambda: f.write_text(f.read_text() + "an edit\n"))
    res = vl.operator_verb_and_commit(vl.resolve_escalation, TID, 1, "seen", judged)
    head = _git(judged, "rev-parse", "HEAD").strip()
    assert "an edit" in _git(judged, "show", f"HEAD:{rel}") and _files(judged) == {str(rel), str(vl.APPLIED)}
    assert res["resolved"] and "commit" not in res and str(rel) in res["commit_error"]
    assert vl._read(vl.COMMIT_ERRORS, judged)[-1]["mismatch"] == head
    assert vl.operator_resolutions(judged, TID) == []
    assert ["by more than the verb's own edit" in ln for ln in vl.uncounted_resolution_lines(judged)] == [True]


def test_the_control_an_undisturbed_resolution_counts(judged):
    _noted(judged)
    res = vl.operator_verb_and_commit(vl.resolve_escalation, TID, 1, "seen", judged)
    assert res["commit"] == _git(judged, "rev-parse", "HEAD").strip() and len(_files(judged)) == 2
    assert len(vl.operator_resolutions(judged, TID)) == 1 and vl.uncounted_resolution_lines(judged) == []


def test_a_commit_made_although_git_reported_an_error_is_checked_too(judged, monkeypatch):
    _probe(judged)
    real = vl._commit_rows_once
    monkeypatch.setattr(vl, "_commit_rows_once", lambda *a, **kw: (real(*a, **kw), ("", "a late error"))[1])
    head = _git(judged, "rev-parse", "HEAD")
    end = vl.commit_run_end(TID, judged)
    assert _git(judged, "rev-parse", "HEAD") != head and len(end["commits"]) == 1 and not end["errors"]
    _probe(judged)

    def late(*a, **kw):
        with (judged / PROBES).open("a") as fh:
            fh.write('{"kind":"other"}\n')
        real(*a, **kw)
        raise OSError("gone")
    monkeypatch.setattr(vl, "_commit_rows_once", late)
    assert vl.commit_run_end(TID, judged)["errors"][0].startswith(vl.COMMITTED_OTHER)


def test_another_writers_commit_on_top_is_not_mistaken_for_ours(judged, monkeypatch):
    _probe(judged)
    real = vl._commit_rows_once

    def once(*a, **kw):
        real(*a, **kw)
        (judged / "work.txt").write_text("work\n")
        return _commit(judged, f"{TID}: work", "work.txt", who="Builder Bot"), ""
    monkeypatch.setattr(vl, "_commit_rows_once", once)
    end = vl.commit_run_end(TID, judged)
    assert end["commits"] == [_parent(judged)] and not end["errors"]


# ── N2: a resolution that does not count is a WARN ───────────────────────────

@pytest.mark.parametrize("who,rows,why", [
    (None, 1, "not committed"), ("Builder Bot", 1, "not made by the operator verb"), (OP, 2, "more than add one row")])
def test_the_audit_warns_about_a_resolution_that_does_not_count(judged, who, rows, why):
    row = {"ts": "2026-01-01T00:00:00Z", "task": TID, "kind": "escalation-resolved", "ac": 1,
           "verdict_ids": ["V-x"], "reason": "seen"}
    (judged / vl.APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, *[{**row, "reason": str(i)} for i in range(rows)])
    if who:
        _commit_as_verb(judged, f"{TID}: x", str(vl.APPLIED), who=who)
    code, lines = vl.audit(judged)
    hits = [ln for ln in lines if "does not count" in ln]
    assert code == 0 and len(hits) == rows and all(ln.startswith("WARN") and why in ln for ln in hits), lines


# ── N3: malformed nested entries ─────────────────────────────────────────────

@pytest.mark.parametrize("bad", [[], {}, ["x"], None])
@pytest.mark.parametrize("field", ["task", "ac", "verdict_id"])
def test_a_malformed_nested_entry_is_skipped_with_a_warning(tmp_path, field, bad):
    (tmp_path / vl.APPLIED).parent.mkdir(parents=True)
    entry = {"ac": 1, "verdict_id": "V-x", "green_degraded": "why", "widened_by": "W-1"}
    good = {"kind": "verdict-apply", "task": TID, "ts": "2026-01-01T00:00:00Z", "ticked": [entry]}
    broken = {**good, "task": bad} if field == "task" else {**good, "ticked": [{**entry, field: bad}, "x"]}
    _add_rows(tmp_path, broken, good)
    assert len(vl.green_degraded_lines(tmp_path)) == 2 and len(vl.widened_lines(tmp_path)) == 1
    _git(tmp_path, "init", "-q")
    lines = vl.audit(tmp_path)[1]
    assert sum("malformed ticked/recited entry" in ln for ln in lines) == (1 if field == "task" else 2), lines


# ── N4: a line ends at a newline and nowhere else ────────────────────────────

INNER = json.dumps({"kind": "codex", "binary": "x", "image_sha256": "0", "ts": "t", "grade": "sees"})
ODD = {"a carriage return": f'{{"x":\r{INNER}\r}}', "a line separator": f'{{"x":\u2028{INNER}\u2028}}',
       "a separator in a string": INNER.replace('"x"', '"a\u2028b"'),
       "a next-line in a string": INNER.replace('"x"', '"a\u0085b"'),
       "a carriage return in a string": INNER.replace('"x"', '"a\rb"'), "a list": f"[{INNER}]"}


@pytest.mark.parametrize("name", ODD)
def test_an_odd_line_is_a_fault_and_never_read_as_its_pieces(judged, name):
    line = (ODD[name] + "\n").encode()
    assert vl._jsonl(line) == [r for r in [vl._parse(ODD[name])] if r]      # whole or not at all
    assert vl._added_fault(b"", line)
    p = judged / PROBES
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(line)
    head = _git(judged, "rev-parse", "HEAD")
    assert [x["path"] for x in vl.commit_run_end(TID, judged)["left"]] == [PROBES]
    assert _git(judged, "rev-parse", "HEAD") == head


def test_the_shape_check_faults_a_line_that_is_no_object():
    assert vl._foreign_row(vl.VISION_PROBES, (INNER + "\n").encode()) == ""
    for line in (b"5\n", b"\n", b"not json\n", b"\xff\n", ODD["a line separator"].encode() + b"\n"):
        assert "not a JSON object" in vl._foreign_row(vl.VISION_PROBES, line)


# ── N5: every commit has its paths ───────────────────────────────────────────

def test_a_short_path_list_is_an_error_not_a_dropped_commit(judged, monkeypatch):
    old = _git(judged, "rev-parse", "HEAD").strip()
    (judged / "work.txt").write_text("work\n")
    _commit(judged, f"{TID}: work", "work.txt")
    monkeypatch.setattr(vl, "_commit_paths", lambda *a, **kw: [])
    commits, err = _between(judged, old)
    assert commits == [] and "cannot list the commits" in err


# ── N6: a project below the top of its repository ────────────────────────────

@pytest.fixture
def below(tmp_path):
    top = tmp_path / "top"
    sub = top / "a" / "project"
    sub.mkdir(parents=True)
    _git(tmp_path, "init", "-q", str(top))
    _mk_task(sub, TASTE)
    _commit(top, "start", ".", who="Op")
    return sub


def test_review_records_are_recognised_in_a_project_below_the_top(below):
    old = _git(below, "rev-parse", "HEAD").strip()
    _probe(below)
    _new(below, f"{vl.REPORT_DIR}/{TID}/AC1-x.md")
    rec = _commit(below, f"{TID}: records", ".context/reviews", who="Some Reviewer")
    assert _between(below, old) == ([], "") and "Some Reviewer" not in vl.producers(below, TID)
    _probe(below)
    (below.parent / "x.txt").write_text("outside the project\n")
    work = _commit(below, f"{TID}: records", ".", "../x.txt", who="Mover")
    assert _between(below, rec) == ([work], "") and "Mover" in vl.producers(below, TID)
    # the same register path at the top of the repository is not this project's register
    top = below.parent.parent
    _probe(top)
    other = _commit(top, f"{TID}: records", PROBES, who="Neighbour")
    assert _between(below, work) == ([other], "")


def test_an_operator_resolution_counts_in_a_project_below_the_top(below):
    _noted(below)
    res = vl.operator_verb_and_commit(vl.resolve_escalation, TID, 1, "seen", below)
    assert res.get("commit") and len(vl.operator_resolutions(below, TID)) == 1
    _probe(below)
    assert vl.commit_run_end(TID, below)["commits"]
    p = below / vl.APPLIED
    p.write_text(p.read_text().replace("seen", "edited"))
    _commit(below, "rewrite", str(vl.APPLIED), who="Op")
    assert "append-only" in vl.history_fault(below, vl.APPLIED) and vl.operator_resolutions(below, TID) == []
