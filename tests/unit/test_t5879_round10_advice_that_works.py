"""T-5879 round 10 — what is printed is a step that works.

X1 an escalation that is resolved already is in no printed command, and is said to be that; X2 a verdict is
not recorded or committed beside a task file that does not show the judged criterion, and an escalation
that was is given its step by hand; X3 a resolution row that is not committed gets the one step that comes
first; X4 a row that has not the shape of a verdict takes nothing from a genuine one; X5 every printed
command runs as printed. Counting is asked in the checkout and in a fresh clone.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import t3580_round3_test as r3  # noqa: E402
from t3580_round2_test import _dispatch  # noqa: E402
from test_t5449_seat_health import KindWorker  # noqa: E402
from test_t5879_run_end_and_operator_commits import (  # noqa: E402,F401
    NOTE, TASTE, TID, _add_rows, _commit, _escalated, _git, _run, _task_file, _verdict_row, four,
    hermetic_review_env, judged, prod, repo, reported_as_counted, vl)
from test_t5879_round5_derived_from_git import RESOLVE, _resolve, _row  # noqa: E402
from test_t5879_round6_reported_as_counted import (  # noqa: E402
    APPLIED, _by_hand, _everywhere, _rel, _renumbered)
from test_t5879_round7_reported_by_the_reader import OTHER, _ids, _log, _note_under, two  # noqa: E402,F401
from test_t5879_round8_bound_to_the_criterion import (  # noqa: E402,F401
    THIRD, _commands, _digests, _refuses, _run_printed, _without_notes, _write, three)

STEP = f"Commit {APPLIED}, then run the ledger audit again"


def _settled(root, *vids, ac=1):
    """Each of `vids` raised on criterion `ac` and resolved by the verb."""
    for v in vids:
        _escalated(root, v, ac=ac)
        assert _resolve(root, ac=ac, verdict_ids=[v])["commit"]


def _verdict_ids(root):
    return sorted(v for _ac, ids in _ids(root) for v in ids)


def _all_run(root, text):
    """Every command in `text` works as printed; the ids they named."""
    printed = _commands(text)
    for _ac, _vids, args in printed:
        _run_printed(root, args)
    return sorted(v for c in printed for v in c[1])


# ── X1: resolved already ─────────────────────────────────────────────────────

def test_a_resolved_id_named_on_another_criterion_gives_no_command(three, tmp_path):
    _settled(three, "V-x")
    said = _refuses(three, "raised on criterion #1.*On #1: V-x: it is resolved already", ac=2, verdict_ids=["V-x"])
    assert _commands(said) == [] and "To resolve it there" not in said
    for r in _everywhere(three, tmp_path):
        assert _ids(r) == [(1, ["V-x"])] and vl.uncounted_resolution_lines(r) == []


def test_the_control_an_open_id_named_on_another_criterion_gives_one_that_works(three):
    _escalated(three)
    said = _refuses(three, "raised on criterion #1.*To resolve it there", ac=2, verdict_ids=["V-x"])
    assert _all_run(three, said) == ["V-x"] == _verdict_ids(three)


@pytest.mark.parametrize("named", [["V-a"], ["V-a", "V-b"]])
def test_a_resolved_id_beside_an_open_note_leaves_the_open_one(three, named):
    """V-a is resolved; the note of V-b stands under the same criterion."""
    _settled(three, "V-a")
    _escalated(three, "V-b")
    _note_under(three, 1, vid="V-b")
    said = _refuses(three, "V-a: it is resolved already", ac=1, verdict_ids=named)
    assert [c[:2] for c in _commands(said)] == [(1, ["V-b"])]
    assert _all_run(three, said) == ["V-b"] and _verdict_ids(three) == ["V-a", "V-b"]


def test_a_resolved_id_is_no_part_of_another_criterions_command(three):
    """V-a and V-b were raised on #1, V-a is resolved, and only V-b has a note; asked on #2."""
    _settled(three, "V-a")
    _escalated(three, "V-b")
    _note_under(three, 1, vid="V-b")
    assert _commands(_refuses(three, "V-a: it is resolved already", ac=2, verdict_ids=["V-a"])) == []
    said = _refuses(three, "raised on criterion #1", ac=2, verdict_ids=["V-b"])
    assert _all_run(three, said) == ["V-b"]


def test_an_open_note_not_named_gives_a_command_for_what_is_open(three):
    _settled(three, "V-a")
    for v in ("V-b", "V-c"):
        _escalated(three, v)
    _note_under(three, 1, vid="V-b")
    said = _refuses(three, "also carries the escalation note of V-b", verdict_ids=["V-c"])
    assert _all_run(three, said) == ["V-b", "V-c"] and _verdict_ids(three) == ["V-a", "V-b", "V-c"]


def test_a_row_that_names_a_resolved_and_an_open_id(three, tmp_path):
    """In a commit of another writer: the audit's command is for the open one."""
    _settled(three, "V-a")
    _escalated(three, "V-b")
    _add_rows(three, _row(verdict_ids=["V-a", "V-b"]))
    _commit(three, "T-1: by hand", APPLIED, who="Op")
    assert _all_run(three, "\n".join(vl.uncounted_resolution_lines(three))) == ["V-b"]
    for r in _everywhere(three, tmp_path):
        assert vl.uncounted_resolution_lines(r) == [] and _verdict_ids(r) == ["V-a", "V-b"]


def test_a_note_that_came_back_can_be_resolved_again(three):
    """A note under its criterion is something to take away, resolved or not: the verb does, and so the
    advice for it names a command."""
    _settled(three, "V-x")
    _note_under(three, 1)
    said = _refuses(three, "raised on criterion #1", ac=2, verdict_ids=["V-x"])
    assert _all_run(three, said) == ["V-x"] and NOTE not in _task_file(three).read_text()


# ── X2: the committed task file shows what was judged ────────────────────────

def _other_head(root, change):
    """HEAD has another task file than the working one, which stays as it was reviewed."""
    f = _task_file(root)
    was = f.read_text()
    if change is None:
        _git(root, "rm", "-q", "--cached", _rel(root, f))
        _git(root, "-c", "user.name=Op", "-c", "user.email=o@x", "commit", "-qm", "T-1: gone")
    else:
        _write(root, change(was))
        f.write_text(was)


REWORDED = [_renumbered, lambda t: t.replace("### Human\n- [ ] [REVIEW] ", "### Human\n- [ ] [REVIEW] Now ", 1), None]
NAMES = ["renumbered", "reworded", "gone"]


@pytest.mark.parametrize("change", REWORDED, ids=NAMES)
@pytest.mark.parametrize("outcome", ["amber", "escalate:sovereignty"])
def test_a_verdict_on_another_text_than_the_committed_one_is_not_recorded(prod, change, outcome):
    _dispatch(prod, "rv-1")
    _other_head(prod, change)
    text = _task_file(prod).read_bytes()
    with pytest.raises(vl.VerdictRefused, match="no criterion #1 with the text that was judged.*commit the task "
                                                "file as it is meant to be, then have the criterion judged again"):
        r3._record(prod, "rv-1", outcome)
    assert vl._read(vl.VERDICTS, prod) == [] and _task_file(prod).read_bytes() == text
    assert vl._read(vl.REFUSALS, prod)[-1]["class"] == "not-as-committed"


def test_the_control_an_edit_elsewhere_in_the_committed_file_is_no_matter(prod):
    _dispatch(prod, "rv-1")
    _other_head(prod, lambda t: t + "\nanother section\n")
    assert r3._record(prod, "rv-1", "amber")["id"]


@pytest.mark.parametrize("change", REWORDED, ids=NAMES)
def test_a_verdict_is_not_committed_when_the_text_changed_after_it_was_recorded(prod, monkeypatch, change):
    """Another session commits between the two steps."""
    _dispatch(prod, "rv-1")
    real = vl.record

    def record(*a, **kw):
        rec = real(*a, **kw)
        _other_head(prod, change)
        return rec
    monkeypatch.setattr(vl, "record", record)
    rep = prod / vl.REPORT_DIR / TID / "AC1-rv-1.md"
    rep.parent.mkdir(parents=True, exist_ok=True)
    rep.write_text("checked\n")
    with pytest.raises(vl.VerdictRefused, match="appended but NOT committed: V-.*text that was judged"):
        vl.record_and_commit(
            TID, 1, "amber", identity="reviewer-rv-1", email="reviewer+rv-1@aef.local", guidance="needs work",
            reviewer="reviewer-rv-1:claude", rung="rung-1-same-vendor-independent", dispatch_id="rv-1",
            digest=vl.criterion_digest(r3._crit(prod, 1)), evidence=[str(rep.relative_to(prod))], root=prod)
    row, = vl._read(vl.VERDICTS, prod)
    assert vl._commit_holding(prod, [row["id"]]) == ""
    assert "text that was judged" in vl.commit_error_for(prod, row["id"])


def test_when_git_cannot_say_the_verdict_is_not_committed(prod, monkeypatch):
    vl._append(vl.VERDICTS, _verdict_row("V-x", 1, _digests(prod)[1]), prod)

    def fail(root):
        raise vl.HistoryUnreadable("no answer")
    head = _git(prod, "rev-parse", "HEAD")
    with monkeypatch.context() as m:
        m.setattr(vl, "_head_checked", fail)
        sha, err = vl._commit_verdicts(prod, [], "reviewer-x", "m", ids=["V-x"], task=TID)
    assert (sha, _git(prod, "rev-parse", "HEAD")) == ("", head) and "could not be read" in err


@pytest.mark.parametrize("held_in", ["note", "row"])
def test_an_escalation_recorded_beside_another_text_names_the_step(three, tmp_path, held_in):
    """Followed as it says, the step ends: the criterion is settled and the step is not named again."""
    _escalated(three, digest=_digests(three)[2])
    if held_in == "note":
        _commit(three, "T-1: note", _rel(three, _note_under(three, 1)), who="Op")
    said = _refuses(three, r"\(now #2\).*Reword the criterion, commit the task file and have it judged again; a note "
                           "of it that is left is removed by hand", verdict_ids=["V-x"])
    assert _commands(said) == []
    _log(three, vl._row_line(_row()).strip())
    line, = vl.uncounted_resolution_lines(three)
    assert "Reword the criterion" in line and _commands(line) == []
    text = _without_notes(_task_file(three).read_text())
    _write(three, text.replace(OTHER.split("\n")[0], OTHER.split("\n")[0] + " now", 1))
    _escalated(three, "V-new", ac=2)
    _note_under(three, 2, vid="V-new")
    assert _resolve(three, ac=2)["commit"]
    for r in _everywhere(three, tmp_path):
        assert _ids(r) == [(2, ["V-new"])]
        line, = vl.uncounted_resolution_lines(r)
        assert "no criterion has the text it was raised on any more, so there is nothing to resolve" in line
        assert "Reword" not in line and _commands(line) == []


def test_an_escalation_whose_text_no_criterion_has_names_no_step(three):
    _escalated(three, digest="0" * 12)
    said = _refuses(three, "no criterion has the text it was raised on any more", verdict_ids=["V-x"])
    assert "Reword" not in said and _commands(said) == []


# ── X3: a pending row ────────────────────────────────────────────────────────

@pytest.mark.parametrize("ids", [["V-x"], ["V-x", "V-o"], ["V-o"]])
def test_a_pending_row_gets_the_one_step_that_comes_first(judged, ids):
    _escalated(judged)
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, _row(verdict_ids=ids))
    line, = vl.uncounted_resolution_lines(judged)
    said = _refuses(judged, "holds uncommitted rows", verdict_ids=["V-x"])
    for text in (line, said):
        assert STEP in text and RESOLVE not in text


def test_the_step_followed_to_its_end(judged, tmp_path):
    """Committed by another than the verb it does not count, and the audit then gives a command."""
    _escalated(judged)
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, _row())
    assert STEP in vl.uncounted_resolution_lines(judged)[0]
    _commit(judged, "T-1: by hand", APPLIED, who="Op")
    assert _all_run(judged, vl.uncounted_resolution_lines(judged)[0]) == ["V-x"]
    for r in _everywhere(judged, tmp_path):
        assert _ids(r) == [(1, ["V-x"])] and vl.uncounted_resolution_lines(r) == []


def test_the_step_followed_when_the_commit_counts(judged, tmp_path):
    """The verb's own commit, made late: nothing is left to issue, and nothing was told to be."""
    _escalated(judged)
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    row = _row(ac_digest=_digests(judged)[1])
    _add_rows(judged, row)
    assert RESOLVE not in vl.uncounted_resolution_lines(judged)[0]
    (judged / APPLIED).unlink()
    _by_hand(judged, row)
    for r in _everywhere(judged, tmp_path):
        assert _ids(r) == [(1, ["V-x"])] and vl.uncounted_resolution_lines(r) == []


def test_a_pending_row_of_another_kind_is_only_to_be_committed(judged):
    _escalated(judged)
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, {"kind": "operator-release", "task": TID, "ac": 1, "ts": "t"})
    said = _refuses(judged, "holds uncommitted rows", verdict_ids=["V-x"])
    assert "Commit that file first, then run this again" in said and _commands(said) == []


# ── X4: one check of shape ───────────────────────────────────────────────────

@pytest.mark.parametrize("junk", [
    {}, {"task": "T-2"}, {"task": TID}, {"task": TID, "outcome": vl.GREEN}, {"outcome": vl.ESCALATE},
    {"task": "T-2", "outcome": vl.ESCALATE, "ac": "1"}, {"task": ["T-2"], "outcome": {}}],
    ids=lambda j: json.dumps(j))
@pytest.mark.parametrize("first", [True, False])
def test_a_row_of_no_shape_blocks_no_genuine_escalation(three, tmp_path, junk, first):
    def add():
        with (three / vl.VERDICTS).open("a") as fh:
            fh.write(vl._row_line({"id": "V-x", **junk}))
        _commit(three, "x", str(vl.VERDICTS), who="Someone")
    if first:
        (three / vl.VERDICTS).parent.mkdir(parents=True, exist_ok=True)
        add()
    _escalated(three, again=True)
    if not first:
        add()
    assert _resolve(three, verdict_ids=["V-x"])["commit"]
    for r in _everywhere(three, tmp_path):
        assert _ids(r) == [(1, ["V-x"])] and vl.uncounted_resolution_lines(r) == []


@pytest.mark.parametrize("second", [dict(task="T-2"), dict(outcome=vl.GREEN), dict(ac=3)])
def test_the_control_a_second_verdict_of_the_id_is_still_a_conflict(three, second):
    _escalated(three)
    _escalated(three, again=True, **second)
    assert _commands(_refuses(three, "integrity fault", verdict_ids=["V-x"])) == []


# ── end to end, with the recorder's own rows ─────────────────────────────────

def test_a_recorded_escalation_resolved_once_is_not_advised_again(four, tmp_path):
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    vid = next(r["id"] for r in vl._read(vl.VERDICTS, four) if r["outcome"] == vl.ESCALATE)
    assert _resolve(four)["commit"]
    said = _refuses(four, "it is resolved already", verdict_ids=[vid])
    assert _commands(said) == []
    for r in _everywhere(four, tmp_path):
        assert _ids(r) == [(1, [vid])] and vl.uncounted_resolution_lines(r) == []
