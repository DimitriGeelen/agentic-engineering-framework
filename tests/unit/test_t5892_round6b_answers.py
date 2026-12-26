"""T-5892 round 6b — what the close rests on: every note of something unreadable counts, "missing" is checked
against the history, a call that cannot run is no answer, and nothing is written before the last decision."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo, walk  # noqa: F401
from test_t5892_round3_history import LEDGER, head
from test_t5892_round4_completeness import CRITERION, with_criterion
from test_t5892_round5_repository import F, NOTE, REL, SHOT, counted, identity, state  # noqa: F401
from test_t5892_round6_unread import ABSENT, box, fresh, untouched

from lib import commit_records
from lib import verdict_ledger as vl

RAISED = [subprocess.TimeoutExpired(["git"], 1), FileNotFoundError(2, "No such file", "git"),
          PermissionError(13, "Permission denied", "git")]
KINDS = ["timeout", "no-git", "denied"]


def git_raises(monkeypatch, exc, *words: str, asked: str = "") -> list:
    """From now on running `git <words> …` raises `exc`; with `asked`, only when its arguments or input hold that."""
    fresh()
    real, hit = subprocess.run, []

    def run(cmd, *a, **kw):
        argv = [str(c) for c in cmd] if isinstance(cmd, (list, tuple)) else [str(cmd)]
        given = kw.get("input") or b""
        given = given if isinstance(given, str) else given.decode("utf-8", "replace")
        if argv[0] == "git" and argv[1:1 + len(words)] == list(words) and asked in " ".join(argv) + given:
            hit.append(argv)
            raise exc
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    return hit


def says_missing(monkeypatch, rev: str) -> list:
    """git finds nothing for `rev`: the look-up fails, and the listing says "missing", exit 0, in silence."""
    fresh()
    real, hit = subprocess.run, []

    def run(cmd, *a, **kw):
        argv = [str(c) for c in cmd] if isinstance(cmd, (list, tuple)) else [str(cmd)]
        if argv[:3] == ["git", "cat-file", "-e"] and rev in argv[-1]:
            return subprocess.CompletedProcess(argv, 128, b"", b"")
        if argv[:3] == ["git", "cat-file", "--batch-check"] and rev.encode() in (kw.get("input") or b""):
            hit.append(argv)
            return subprocess.CompletedProcess(argv, 0, kw["input"].rstrip(b"\n") + b" missing\n", b"")
        return real(cmd, *a, **kw)
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(commit_records, "_run", run)
    return hit


def only_criterion(root):
    ctx = vl._task_ctx(root, TID)
    return ctx, vl.human_criteria(ctx.text)[0]


# ── a note of something unreadable, without a fault (Y1) ─────────────────────


@pytest.mark.parametrize("look", [1, 2])
@pytest.mark.parametrize("which", ["ticked", "open"])
def test_a_note_without_a_fault_is_unreadable(counted, monkeypatch, which, look):  # noqa: F811
    repo, _rev = counted  # noqa: F811
    box(repo, monkeypatch, which)
    before, real, seen = state(repo), vl._panel_eval, []

    def noting(ctx, *a):
        seen.append(1)
        got = real(ctx, *a)
        assert not got[0]
        if len(seen) >= look:
            vl._note_unreadable(ctx, vl.Unreadable("one vote could not be read"))
        return got
    monkeypatch.setattr(vl, "_panel_eval", noting)
    res = vl.apply(TID, repo.path)
    assert untouched(repo, before, res) and res["unreadable"] == "one vote could not be read" and len(seen) >= look


def test_every_reader_of_the_decision_sees_it(counted, monkeypatch):  # noqa: F811
    repo, _rev = counted  # noqa: F811
    ctx, crit = only_criterion(repo.path)
    assert vl.criterion_decision(ctx, crit).outcome == vl.VALID_GREEN

    def noting(ctx, *a):
        vl._note_unreadable(ctx, vl.Unreadable("no answer"))
        return "", {}, []
    monkeypatch.setattr(vl, "_panel_eval", noting)
    d = vl.criterion_decision(ctx, crit)
    assert d.outcome == vl.INVALID and isinstance(d.unreadable, vl.Unreadable)
    for got in (vl.satisfying_verdict(ctx, crit), vl._as_close(d._replace(stale=True)),
                vl._as_close(d._replace(outcome=vl.VALID_GREEN))):
        assert got == (None, "no answer") and isinstance(got[1], vl.Unreadable)
    assert vl.status(TID, root=repo.path)["criteria"][0]["outcome"] == vl.INVALID


# ── torn ledger lines are recorded last (Y2) ─────────────────────────────────


def tree(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(root).parts}


def torn_rows(root: Path) -> list[dict]:
    return [r for r in vl._read(vl.REFUSALS, root) if r.get("class") == "torn-ledger-line"]


@pytest.fixture()
def two(repo, monkeypatch):  # noqa: F811
    """Two criteria, each judged green at a revision of its own: (repo, the two revisions, a function that
    commits the task file with the given boxes)."""
    second = CRITERION.split("\n", 1)[1].replace("The text reads well", "The summary reads well")
    text = with_criterion().replace("## Verification", second.format(box=" ") + "## Verification")
    crits = vl.human_criteria(text)
    assert len(crits) == 2
    shots = [SHOT, SHOT + ".2"]
    revs = [repo.commit(f"{TID}: work\n", {REL: text, F: "1\n", **{s: "1\n" for s in shots}}),
            repo.commit("T-2: other\n", {"src/b.py": "1\n"})]
    body = ""
    for n, (crit, rev) in enumerate(zip(crits, revs), 1):
        who = vl.worker_identity(f"d-{n}")
        body += json.dumps({
            "id": f"V-{n}", "task": TID, "ac": n, "ac_digest": vl.criterion_digest(crit), "outcome": "green",
            "verdict": vl._STATE["green"], "reviewer": who, "worker": who, "rung": "rung-1", "dispatch_id": f"d-{n}",
            "revision": rev, "evidence": [shots[n - 1]],
            "evidence_sha256": {shots[n - 1]: vl._hash_path(repo.path / shots[n - 1])},
            "judgement": {"contract": "judge_verdict/1", "judge": who, "state": vl._STATE["green"],
                          "judged": f"{TID}#AC{n}"}}) + "\n"
        repo.commit("T-2: verdict\n", {LEDGER: body}, who=f"{who} <{who}@x>")
    monkeypatch.setattr(vl, "dispatch_record", lambda _root, did: (
        {"revision": revs[int(did[-1]) - 1], "task": TID, "task_type": vl.REVIEW_TASK_TYPE}, ""))
    for check in ("_completion_fault", "_strength_fault", "_run_fault"):
        monkeypatch.setattr(vl, check, lambda *a, **kw: None)
    monkeypatch.setattr(vl, "_step_down_of", lambda *a: "")

    def boxes(ticked: bool) -> None:
        lines = text.split("\n")
        for crit in reversed(crits if ticked else []):
            lines[crit.start] = lines[crit.start].replace("[ ]", "[x]")
            lines.insert(crit.end, NOTE.replace("V-1", f"V-{crit.index}"))
        note = {"task": TID, "kind": "verdict-apply", "ticked": [{"ac": n, "verdict_id": f"V-{n}"} for n in (1, 2)]}
        repo.commit("T-2: boxes\n", {REL: "\n".join(lines),
                                     **({str(vl.APPLIED): json.dumps(note) + "\n"} if ticked else {})})
    return repo, revs, boxes


def after_the_first_look(monkeypatch, then) -> None:
    real = vl._unreadable_history

    def look(ctx):
        why = real(ctx)
        assert not why
        then()
        return why
    monkeypatch.setattr(vl, "_unreadable_history", look)


@pytest.mark.parametrize("exc", RAISED, ids=KINDS)
@pytest.mark.parametrize("ticked", [False, True], ids=["open", "ticked"])
def test_a_later_criterion_that_fails_undoes_the_earlier_decision(two, monkeypatch, ticked, exc):
    repo, revs, boxes = two  # noqa: F811
    boxes(ticked)
    decided, hit, real = [], [], vl._answer
    # open boxes are decided from the top, ticks are looked at from the bottom
    last = 1 if ticked else 2
    if ticked:
        repo.write({SHOT + ".2": "changed\n"})              # the first decision is a withdrawal

    def answer(ctx, crit, *torn):
        got = real(ctx, crit, *torn)
        decided.append((crit.index, got[0] is not None, isinstance(got[1], vl.Unreadable)))
        return got
    monkeypatch.setattr(vl, "_answer", answer)
    before = tree(repo.path)
    with monkeypatch.context() as m:
        after_the_first_look(m, lambda: hit.append(git_raises(m, exc, "cat-file", "-e", asked=revs[last - 1])))
        res = vl.apply(TID, repo.path)
    assert decided == [(3 - last, not ticked, False), (last, False, True)] and hit[0]
    assert isinstance(res["unreadable"], vl.Unreadable) and tree(repo.path) == before
    assert not any(res[k] for k in ("ticked", "withdrawn", "recited", "not_applied"))
    fresh()
    res = vl.apply(TID, repo.path)                          # and git answering again, both are decided
    assert "unreadable" not in res
    assert [t["ac"] for t in res["ticked"]] == ([] if ticked else [1, 2])
    assert [w["ac"] for w in res["withdrawn"]] == ([2] if ticked else [])


def test_a_torn_line_is_not_recorded_when_a_later_criterion_cannot_be_read(two, monkeypatch):
    repo, _revs, boxes = two  # noqa: F811
    boxes(False)
    torn = vl.Decision(vl.INVALID, "an unparseable line", torn=('{"task": "' + TID,))
    unread = vl.Decision(vl.INVALID, "unknown", unreadable=vl.Unreadable("no answer"))
    answers = {1: torn, 2: unread}
    monkeypatch.setattr(vl, "criterion_decision", lambda _ctx, c: answers[c.index])
    monkeypatch.setattr(vl, "_unreadable_history", lambda ctx: "")
    before = tree(repo.path)
    assert vl.apply(TID, repo.path)["unreadable"] == "no answer" and tree(repo.path) == before
    answers[2] = torn
    res = vl.apply(TID, repo.path)
    assert "unreadable" not in res and len(res["not_applied"]) == 2 and len(torn_rows(repo.path)) == 1


def test_a_torn_line_beside_a_green_is_recorded_too(counted, monkeypatch):  # noqa: F811
    repo, _rev = counted  # noqa: F811
    real = vl.criterion_decision
    monkeypatch.setattr(vl, "criterion_decision", lambda *a: real(*a)._replace(torn=("{torn",)))
    assert not vl.apply(TID, repo.path)["withdrawn"] and len(torn_rows(repo.path)) == 1


def test_a_torn_line_in_the_ledger_is_recorded_once(two):
    repo, _revs, boxes = two  # noqa: F811
    boxes(False)
    with open(repo.path / LEDGER, "a", encoding="utf-8") as fh:
        fh.write('{"task": "' + TID + '", "ac\n')
    for _ in range(2):
        res = vl.apply(TID, repo.path)
        assert not res["ticked"] and len(res["not_applied"]) == 2 and len(torn_rows(repo.path)) == 1


# ── "missing" (Y3) ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("late", [False, True], ids=["first-look", "second-look"])
@pytest.mark.parametrize("which", ["ticked", "open"])
def test_missing_is_no_answer_for_a_commit_the_history_holds(counted, monkeypatch, which, late):  # noqa: F811
    repo, rev = counted  # noqa: F811
    box(repo, monkeypatch, which)
    before, hit = state(repo), []

    def fail():
        hit.append(says_missing(monkeypatch, rev))
    after_the_first_look(monkeypatch, fail) if late else fail()
    assert untouched(repo, before, vl.apply(TID, repo.path)) and hit[0]


def test_missing_is_an_answer_for_one_it_does_not_hold(repo, monkeypatch):  # noqa: F811
    assert not vl._is_commit(repo.path, ABSENT) and not vl._is_commit(repo.path, "")
    assert not vl._is_commit(repo.path, repo.git("rev-parse", "HEAD^{tree}").strip())
    says_missing(monkeypatch, head(repo))
    assert not commit_records.is_commit(repo.path, head(repo))
    with pytest.raises(vl.HistoryUnreadable):
        vl._is_commit(repo.path, head(repo))


@pytest.mark.parametrize("exc", RAISED, ids=KINDS)
def test_missing_is_no_answer_when_the_history_cannot_be_walked(repo, monkeypatch, exc):  # noqa: F811
    hit = git_raises(monkeypatch, exc, "rev-list")
    with pytest.raises(vl.HistoryUnreadable):
        vl._is_commit(repo.path, ABSENT)
    assert hit


# ── calls that cannot run at all (Y4) ────────────────────────────────────────


@pytest.mark.parametrize("late", [False, True], ids=["first-look", "second-look"])
@pytest.mark.parametrize("which", ["ticked", "open"])
@pytest.mark.parametrize("words", [("cat-file", "-e"), ("merge-base", "--is-ancestor")], ids=["object", "ancestry"])
@pytest.mark.parametrize("exc", RAISED, ids=KINDS)
def test_a_call_that_cannot_run_writes_nothing(counted, monkeypatch, exc, words, which, late):  # noqa: F811
    repo, rev = counted  # noqa: F811
    box(repo, monkeypatch, which)
    before, hit = state(repo), []

    def fail():
        hit.append(git_raises(monkeypatch, exc, *words, asked=rev))
    after_the_first_look(monkeypatch, fail) if late else fail()
    assert untouched(repo, before, vl.apply(TID, repo.path)) and hit[0]


@pytest.mark.parametrize("exc", RAISED, ids=KINDS)
def test_nor_does_the_second_way_to_ask(counted, monkeypatch, exc):  # noqa: F811
    """The first look-up answers "no", and the one that tells "no" from a failure cannot run."""
    repo, rev = counted  # noqa: F811
    before = state(repo)
    says_missing(monkeypatch, rev)
    hit = git_raises(monkeypatch, exc, "cat-file", "--batch-check", asked=rev)
    assert untouched(repo, before, vl.apply(TID, repo.path)) and hit


@pytest.mark.parametrize("exc", RAISED, ids=KINDS)
@pytest.mark.parametrize("words, asked", [
    (("cat-file", "-e"), "{old}"), (("merge-base",), ""), (("rev-list",), "{old}..{new}"),
    (("cat-file", "--batch"), "{new}"), (("diff-tree",), "{new}")], ids=["object", "ancestry", "list", "read", "paths"])
def test_a_range_that_cannot_be_asked_for_says_so(repo, monkeypatch, words, asked, exc):  # noqa: F811
    old, new = head(repo), repo.commit(f"{TID}: work\n", {F: "1\n"})
    hit = git_raises(monkeypatch, exc, *words, asked=asked.format(old=old, new=new))
    got, why = vl._producer_commits_between(repo.path, TID, old, new)
    assert hit and got == [] and isinstance(why, vl.Unreadable)
