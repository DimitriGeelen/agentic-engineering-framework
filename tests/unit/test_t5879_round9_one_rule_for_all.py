"""T-5879 round 9 — one rule says which criterion an escalation belongs to, and whether it is resolved.

V1 the commit that brought the verdict row in says where it was raised, and no resolution row does; V2
"no criterion has the text" and "more than one may be it" are told apart, and both refuse; V3 the verb, the
readers and the printed advice ask the same rule, so a printed command works; V4 without a verdict row
nothing is settled; V5 a note proves nothing about whose it is. The counting is asked in the checkout and in
a fresh clone.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_t5449_seat_health import KindWorker  # noqa: E402
from test_t5879_run_end_and_operator_commits import (  # noqa: E402,F401
    NOTE, TASTE, TID, _commit, _escalated, _mk_task, _produce, _run, _stands, _task_file,
    _verdict_row, four, hermetic_review_env, judged, prod, repo, reported_as_counted, vl)
from test_t5879_round5_derived_from_git import RESOLVE, _resolve, _row  # noqa: E402
from test_t5879_round6_reported_as_counted import (  # noqa: E402
    _by_hand, _everywhere, _rel, _renumbered)
from test_t5879_round7_reported_by_the_reader import OTHER, _ids, _log, _note_under, two  # noqa: E402,F401
from test_t5879_round8_bound_to_the_criterion import (  # noqa: E402,F401
    THIRD, _commands, _digests, _nowhere, _refuses, _run_printed, _without_notes, _write, three)


def _set(root, *criteria):
    """The Human criteria of the task file replaced, and committed."""
    text = _task_file(root).read_text()
    head, rest = text.split("### Human\n", 1)
    return _write(root, f"{head}### Human\n{''.join(criteria)}\n## Verification{rest.split('## Verification', 1)[1]}")


def _counts(root, tmp_path, want):
    for r in _everywhere(root, tmp_path):
        assert _ids(r) == want
        assert vl.uncounted_resolution_lines(r) == []


# ── V1 / V2: criteria with the same text ─────────────────────────────────────

@pytest.fixture
def twins(repo):
    """Two criteria with one text; V-x was raised on the second."""
    _mk_task(repo, TASTE + TASTE)
    _produce(repo)
    _escalated(repo, ac=2)
    return repo


@pytest.mark.parametrize("now,named", [
    ((OTHER, TASTE, TASTE), "#2 or #3"), ((TASTE, OTHER, TASTE), "#1 or #3"), ((TASTE,), "#1 may"),
    ((TASTE, TASTE, TASTE), "#1 or #2 or #3"), ((OTHER, TASTE), "#2 may")])
@pytest.mark.parametrize("note", [True, False])
def test_twins_that_moved_are_never_guessed(twins, tmp_path, now, named, note):
    f = _set(twins, *now)
    for ac in range(1, len(now) + 1):
        if note:
            _note_under(twins, ac)
        said = _refuses(twins, f"cannot be told which criterion.*{named}", ac=ac, verdict_ids=["V-x"])
        assert _commands(said) == []
        f.write_text(_without_notes(f.read_text()))
    for ac, dg in _digests(twins).items():
        _by_hand(twins, _row(ac=ac, ac_digest=dg))
    for r in _everywhere(twins, tmp_path):
        lines = vl.uncounted_resolution_lines(r)
        assert vl.operator_resolutions(r, TID) == [] and len(lines) == len(now)
        assert all(_commands(ln) == [] for ln in lines) and any(named in ln for ln in lines)


@pytest.mark.parametrize("now", [None, (TASTE, TASTE, OTHER)])
def test_the_control_twins_that_stand_as_they_did_are_told_by_number(twins, tmp_path, now):
    if now:
        _set(twins, *now)
    _refuses(twins, "raised on criterion #2 of", ac=1, verdict_ids=["V-x"])
    assert _resolve(twins, ac=2, verdict_ids=["V-x"])["commit"]
    _counts(twins, tmp_path, [(2, ["V-x"])])


def test_no_text_and_more_than_one_are_different_answers(twins):
    _set(twins, OTHER, THIRD)
    said = _refuses(twins, "no criterion has the text", ac=2, verdict_ids=["V-x"])
    assert "cannot be told" not in said


# ── V1: a second verdict row with the same id ────────────────────────────────

@pytest.mark.parametrize("second", [
    dict(ac=3), dict(ac=1, digest="0" * 12), dict(task="T-2"), dict(outcome=vl.GREEN)],
    ids=["another criterion", "another text", "another task", "another outcome"])
@pytest.mark.parametrize("copied", [True, False])
def test_an_id_on_two_verdicts_is_an_integrity_fault(three, tmp_path, second, copied):
    _escalated(three, ac=1)
    _escalated(three, again=True, **{"ac": 1, **second})
    if copied:
        _commit(three, "T-1: a copy", _rel(three, _note_under(three, 2)), who="Op")
    for ac in (1, 2, 3):
        assert _commands(_refuses(three, "integrity fault|also carries|no reviewer escalation", ac=ac,
                                  verdict_ids=["V-x"])) == []
    f = _task_file(three)
    f.write_text(_without_notes(f.read_text()))
    if copied:
        _commit(three, "T-1: no copy", _rel(three, f), who="Op")
    for ac in (1, 2, 3):
        _by_hand(three, _row(ac=ac, ac_digest=_digests(three)[ac]))
    _nowhere(three, tmp_path, "integrity fault")


def test_a_row_that_is_no_verdict_takes_nothing_from_a_genuine_one(three, tmp_path):
    """It has the id and names another criterion, and not the shape the recorder writes."""
    _escalated(three)
    with (three / vl.VERDICTS).open("a") as fh:
        fh.write(vl._row_line({"id": "V-x", "task": TID, "ac": 3, "outcome": vl.ESCALATE,
                               "ac_digest": _digests(three)[3]}))
    _commit(three, "x", str(vl.VERDICTS), who="Someone")
    _refuses(three, "raised on criterion #1", ac=3, verdict_ids=["V-x"])
    assert _resolve(three, verdict_ids=["V-x"])["commit"]
    _counts(three, tmp_path, [(1, ["V-x"])])


def test_a_later_row_does_not_undo_what_counted(three, tmp_path):
    _escalated(three)
    assert _resolve(three, verdict_ids=["V-x"])["commit"]
    _escalated(three, ac=3, again=True)
    _counts(three, tmp_path, [(1, ["V-x"])])


def test_a_verdict_whose_commit_shows_another_text_is_not_bound(three, tmp_path):
    _escalated(three, ac=1, digest=_digests(three)[2])
    for ac in (1, 2):
        assert _commands(_refuses(three, "no criterion #1 with the text", ac=ac, verdict_ids=["V-x"])) == []
        _by_hand(three, _row(ac=ac, ac_digest=_digests(three)[ac]))
    _nowhere(three, tmp_path, "no criterion #1 with the text")


def test_a_rewritten_verdict_ledger_shows_nothing(judged, tmp_path):
    _escalated(judged)
    p = judged / vl.VERDICTS
    p.write_text(p.read_text().replace('"guidance":"look"', '"guidance":"other"'))
    _commit(judged, "rewrite", str(vl.VERDICTS), who="Someone")
    with pytest.raises(vl.VerdictRefused, match="did not keep committed rows"):
        _resolve(judged, verdict_ids=["V-x"])
    _by_hand(judged, _row())
    for r in _everywhere(judged, tmp_path):
        assert vl.operator_resolutions(r, TID) == []
        line, = vl.uncounted_resolution_lines(r)
        assert f"{vl.VERDICTS} was rewritten" in line and "ask the operator" in line and RESOLVE not in line


def test_an_uncommitted_verdict_is_said_to_be_that(judged):
    p = judged / vl.VERDICTS
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(vl._row_line(_verdict_row("V-x", 1, _digests(judged)[1])))
    _refuses(judged, f"its row in {vl.VERDICTS} is not committed", verdict_ids=["V-x"])


# ── V1: an earlier resolution row binds nothing ──────────────────────────────

@pytest.mark.parametrize("planted", [[2], [None], [2, 3], [2, None]])
@pytest.mark.parametrize("digest", ["", None])
def test_a_resolution_row_moves_no_escalation(three, tmp_path, planted, digest):
    """V-x was raised on #1. Rows nobody counts name it with the text of another criterion, or of none."""
    _escalated(three, digest=digest)
    _log(three, *(vl._row_line(_row(ac=ac or 1, ac_digest=_digests(three).get(ac, "0" * 12))).strip()
                  for ac in planted))
    for r in _everywhere(three, tmp_path):
        assert {c[:2] == (1, ["V-x"]) for ln in vl.uncounted_resolution_lines(r) for c in _commands(ln)} == {True}
    for ac in (2, 3):
        said = _refuses(three, "raised on criterion #1", ac=ac, verdict_ids=["V-x"])
        assert [c[:2] for c in _commands(said)] == [(1, ["V-x"])]
    _run_printed(three, _commands(said)[0][2])
    assert _ids(three) == [(1, ["V-x"])] and vl.uncounted_resolution_lines(three) == []


def test_a_verdict_without_a_digest_follows_its_criterion(two, tmp_path):
    _escalated(two, ac=2, digest="")
    _write(two, _renumbered(_task_file(two).read_text()))
    for ac in (1, 2):
        _refuses(two, "raised on criterion #3", ac=ac, verdict_ids=["V-x"])
    assert _resolve(two, ac=3, verdict_ids=["V-x"])["commit"]
    _counts(two, tmp_path, [(3, ["V-x"])])


# ── V4: no verdict, nothing settled ──────────────────────────────────────────

@pytest.mark.parametrize("ids", [["V-o"], ["V-x", "V-o"]])
@pytest.mark.parametrize("note", [True, False])
def test_a_row_naming_an_id_without_a_verdict_settles_nothing(judged, tmp_path, ids, note):
    """In a commit of the very form the verb makes, its note taken away or never committed."""
    _escalated(judged)
    more = []
    if note:
        f = _note_under(judged, 1, vid="V-o")
        _commit(judged, "T-1: note", _rel(judged, f), who="Op")
        _refuses(judged, "V-o: no escalation of")
        f.write_text(_without_notes(f.read_text()))
        more = [_rel(judged, f)]
    _by_hand(judged, _row(verdict_ids=ids, ac_digest=_digests(judged)[1]), *more)
    for r in _everywhere(judged, tmp_path):
        assert vl.operator_resolutions(r, TID) == []
        line, = vl.uncounted_resolution_lines(r)
        assert "V-o: only the applied log names it, no review" in line and line in vl.audit(r)[1]
        assert [c[:2] for c in _commands(line)] == ([(1, ["V-x"])] if "V-x" in ids else [])
    _refuses(judged, "V-o: only the applied log names it", verdict_ids=["V-o"])


# ── V5: a note proves nothing ────────────────────────────────────────────────

@pytest.mark.parametrize("digest", [None, ""])
@pytest.mark.parametrize("taken", [1, 2])
def test_taking_one_of_two_notes_away_settles_nothing(two, tmp_path, digest, taken):
    """V-x was raised on #2; its note stands under both."""
    _escalated(two, ac=2, digest=digest)
    f = _note_under(two, 1, 2)
    _commit(two, "T-1: notes", _rel(two, f), who="Op")
    _refuses(two, "raised on criterion #2", ac=1)
    assert _commands(_refuses(two, "escalation note under criterion #1", ac=2)) == []
    f.write_bytes(vl._operator_edit(f.read_bytes(), taken, False))
    _by_hand(two, _row(ac=taken, ac_digest=_digests(two)[taken]), _rel(two, f))
    _nowhere(two, tmp_path, f"escalation note under criterion #{3 - taken}")


# ── V3: a printed command works as printed ───────────────────────────────────

def _audit_text(root):
    return "\n".join(vl.uncounted_resolution_lines(root))


def _plain_case(root):
    _escalated(root)
    _log(root, vl._row_line(_row()).strip())


def _with_a_copied_note(root):
    """The note of V-x, raised on #1, stands under #2 beside the escalation V-y of #2."""
    _escalated(root)
    _escalated(root, "V-y", ac=2)
    _log(root, vl._row_line(_row(ac=2, verdict_ids=["V-y"])).strip())
    _commit(root, "T-1: a copy", _rel(root, _note_under(root, 2)), who="Op")


def _without_a_digest(root):
    """V-x was raised on #1 by a verdict without a digest, and its only note stands under #2."""
    _escalated(root, digest="")
    _log(root, vl._row_line(_row()).strip())
    _commit(root, "T-1: a copy", _rel(root, _note_under(root, 2)), who="Op")


def _with_another_edit(root):
    """The note is committed, and the task file holds someone's unfinished edit."""
    _escalated(root)
    _log(root, vl._row_line(_row()).strip())
    f = _note_under(root, 1)
    _commit(root, "T-1: note", _rel(root, f), who="Op")
    f.write_text(f.read_text() + "\nunfinished\n")


def _reworded_only_here(root):
    """The criterion is reworded in the working file, and the escalation is on the committed text."""
    _escalated(root)
    _log(root, vl._row_line(_row()).strip())
    f = _task_file(root)
    f.write_text(_renumbered(f.read_text()))


def _two_criteria(root):
    _escalated(root)
    _escalated(root, "V-y", ac=2)
    _log(root, vl._row_line(_row(verdict_ids=["V-x", "V-y"])).strip())


BY_HAND = {
    _with_a_copied_note: ("a copy, remove that line by hand", _without_notes),
    _without_a_digest: ("a copy, remove that line by hand", _without_notes),
    _with_another_edit: ("commit them first", str),
    _reworded_only_here: ("Commit the task file", str)}


@pytest.mark.parametrize("case", [_plain_case, _two_criteria, *BY_HAND], ids=lambda c: c.__name__.strip("_"))
def test_every_printed_command_runs_as_printed(two, tmp_path, case):
    """Where the verb would refuse, no command is printed but the step to do by hand; after it, one is."""
    case(two)
    if case in BY_HAND:
        said, step = BY_HAND[case]
        text = _audit_text(two)
        assert said in text and _commands(text) == [], text
        _write(two, step(_task_file(two).read_text()))
    printed = _commands(_audit_text(two))
    assert printed
    for _ac, _vids, args in printed:
        _run_printed(two, args)
    for r in _everywhere(two, tmp_path):
        assert sorted(v for _ac, ids in _ids(r) for v in ids) == sorted(v for c in printed for v in c[1])
        assert vl.uncounted_resolution_lines(r) == []


def test_a_filter_the_verb_refuses_gives_no_command(judged):
    _plain_case(judged)
    (judged / ".gitattributes").write_text("*.jsonl filter=one\n")
    from test_t5852_completion_and_apply_commit import _git
    _git(judged, "config", "filter.one.clean", "sed 's/escalation-resolved/X&/'")
    text = _audit_text(judged)
    assert "content filter" in text and _commands(text) == []


# ── the audit: one odd row hides no other ────────────────────────────────────

@pytest.mark.parametrize("task", ["T-404", "T-1/**", "/etc/x", "T-1**x", "[", "T-1\x00"])
def test_a_row_of_an_unknown_task_hides_no_other_warning(judged, tmp_path, task):
    _escalated(judged)
    _log(judged, vl._row_line(_row(task=task)).strip(), vl._row_line(_row()).strip())
    for r in _everywhere(judged, tmp_path):
        lines = vl.uncounted_resolution_lines(r)
        assert len(lines) == 2 and "no active task" in lines[0]
        assert [c[:2] for c in _commands(lines[1])] == [(1, ["V-x"])]


# ── reuse of the vote, end to end ────────────────────────────────────────────

@pytest.mark.parametrize("change,ends", [
    ({}, True), ({"verdict_ids": ["V-o"]}, False), ({"ac_digest": "0" * 12}, False), ({"ac": 2}, False)])
def test_only_a_resolution_that_counts_ends_the_reuse_of_a_vote(four, change, ends):
    """Nothing is replaced here: a panel run, a commit of the verb's form, and the next judge run."""
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    vid = next(r["id"] for r in vl._read(vl.VERDICTS, four) if r["outcome"] == vl.ESCALATE)
    _by_hand(four, {**_row(verdict_ids=[vid], ac_digest=_digests(four)[1]), **change})
    assert bool(vl.operator_resolutions(four, TID)) == ends
    assert _stands(four) == (not ends)


def test_the_verb_ends_the_reuse_of_a_recorded_vote(four, tmp_path):
    """The verdict row is the recorder's own, not one of these fixtures."""
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    vid = next(r["id"] for r in vl._read(vl.VERDICTS, four) if r["outcome"] == vl.ESCALATE)
    assert NOTE in _task_file(four).read_text()
    assert _resolve(four)["commit"]
    _counts(four, tmp_path, [(1, [vid])])
    assert not _stands(four)
