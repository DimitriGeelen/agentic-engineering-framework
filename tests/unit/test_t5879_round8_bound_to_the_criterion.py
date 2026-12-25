"""T-5879 round 8 — a resolution is bound to the criterion its escalations were raised on.

T1 the digest in the row is that of the criterion it names, and an escalation belongs to the criterion
the verdict ledger says; T2 an escalation that no note and no review shows is not resolved, and no
command for it is printed; T3 a printed command names only what is still open; T4 a verdict id has the
form of one; T5 no failure in the audit's own questions escapes it, and logs are read as bytes. Each case
asks both sides: what the readers count, in the checkout and in a clone, and what the verb reports.
"""
import json
import re
import shlex
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_t5449_seat_health import KindWorker  # noqa: E402
from test_t5879_run_end_and_operator_commits import (  # noqa: E402,F401
    NOTE, TASTE, TID, _add_rows, _agrees, _cli, _commit, _counted, _escalated, _hook, _mk_task, _noted, _produce,
    _run, _stands, _task_file, four, hermetic_review_env, judged, prod, repo, reported_as_counted, vl)
from test_t5879_round5_derived_from_git import RESOLVE, _clone, _head, _resolve, _row  # noqa: E402
from test_t5879_round6_reported_as_counted import (  # noqa: E402
    APPLIED, _by_hand, _everywhere, _rel, _renumbered, _uncommitted_note)
from test_t5879_round7_reported_by_the_reader import (  # noqa: E402,F401
    OTHER, _ids, _log, _no_repository, _note_under, two)

THIRD = "- [ ] [REVIEW] The examples read clearly\n  **Steps:**\n  1. Read them\n  **Expected:** they do\n"


def _digests(root):
    return {c.index: vl.criterion_digest(c) for c in vl.human_criteria(_task_file(root).read_text())}


def _write(root, text, msg="T-1: text"):
    f = _task_file(root)
    f.write_text(text)
    _commit(root, msg, _rel(root, f), who="Op")
    return f


def _without_notes(text):
    return "\n".join(ln for ln in text.split("\n") if NOTE not in ln)


def _refuses(root, match, **named):
    """The verb refuses and writes nothing; its message."""
    def state():
        p = root / APPLIED
        return _task_file(root).read_bytes(), p.read_bytes() if p.exists() else None
    was = state()
    with pytest.raises(vl.VerdictRefused, match=match) as e:
        _resolve(root, **named)
    assert state() == was
    return str(e.value)


def _commands(text):
    """Each printed command: (criterion, verdict ids, the arguments as the shell gives them)."""
    out = []
    for cmd in re.findall(rf"`(cd [^`]*{RESOLVE}[^`]*)`", text):
        args = shlex.split(cmd)
        args = args[args.index("resolve-escalation"):]
        out.append((int(args[args.index("--ac") + 1]),
                    [args[i + 1] for i, a in enumerate(args) if a == "--verdict-id"], args))
    return out


def _run_printed(root, args):
    before = _counted(root)
    r = _cli(root, *args, "--i-am-human")
    assert r.returncode == 0, r.stderr
    res = json.loads(r.stdout)
    assert res.get("commit") == _head(root), res
    _agrees(root, before, res, "…")


def _nowhere(root, tmp_path, why):
    """No clone counts anything, and each says why."""
    for r in _everywhere(root, tmp_path):
        assert vl.operator_resolutions(r, TID) == []
        assert why in vl.uncounted_resolution_lines(r)[0], vl.uncounted_resolution_lines(r)


# ── T1: the digest is that of the criterion with the number ──────────────────

@pytest.fixture
def three(repo):
    _mk_task(repo, TASTE + OTHER + THIRD)
    _produce(repo)
    return repo


@pytest.mark.parametrize("digest_of", [2, 3, None])
@pytest.mark.parametrize("note", [True, False])
def test_a_digest_of_another_criterion_does_not_count(three, tmp_path, digest_of, note):
    """AC#1 is named; the digest is another criterion's, or nobody's."""
    if note:
        _commit(three, "T-1: note", _rel(three, _note_under(three, 2)), who="Op")
    _by_hand(three, _row(ac_digest=_digests(three).get(digest_of, "0" * 12)))
    _nowhere(three, tmp_path, "escalation note under criterion #2" if note else "digest is not that of criterion #1")


def test_the_control_the_criterions_own_digest_counts(three, tmp_path):
    _by_hand(three, _row(ac_digest=_digests(three)[1]))
    for r in _everywhere(three, tmp_path):
        assert _ids(r) == [(1, ["V-x"])]


def test_a_row_with_a_digest_needs_a_committed_task_file(judged, tmp_path):
    row, f = _row(ac_digest=_digests(judged)[1]), _uncommitted_note(judged)
    text = f.read_text()
    f.unlink()
    _commit(judged, "T-1: gone", _rel(judged, f), who="Op")
    f.write_text(text)
    _refuses(judged, "no file of .* is committed.*Commit the task file")
    _by_hand(judged, row)
    _nowhere(judged, tmp_path, "no file of")


def test_the_verb_refuses_while_the_committed_criterion_is_another(two, tmp_path):
    """Numbered anew in the working file only, and no note is committed: the row could not count."""
    _escalated(two)
    f = _note_under(two, 1)
    held = _renumbered(f.read_text())
    f.write_text(held)
    _refuses(two, "as committed, the row's digest is not that of criterion #2.*but of #1.*Commit the task file", ac=2)
    _write(two, _without_notes(held))
    f.write_text(held)
    assert _resolve(two, ac=2)["commit"]
    for r in _everywhere(two, tmp_path):
        assert _ids(r) == [(2, ["V-x"])]


# ── T1: an escalation belongs to the criterion it was raised on ──────────────

@pytest.fixture
def renumbered(judged):
    """V-x was raised on #1 and its resolution voided; then another criterion was put above. The note is
    committed under what is #2 now."""
    _escalated(judged)
    _log(judged, vl._row_line(_row(ac_digest=_digests(judged)[1])).strip())
    _write(judged, _renumbered(_noted(judged).read_text()))
    return judged


@pytest.mark.parametrize("note", ["there", "gone"])
def test_a_renumbered_criterion_keeps_its_escalation(renumbered, tmp_path, note):
    root = renumbered
    if note == "gone":
        _write(root, _without_notes(_task_file(root).read_text()))
    said = _refuses(root, "V-x was raised on criterion #2 of .*, not on #1", verdict_ids=["V-x"])
    assert [c[:2] for c in _commands(said)] == [(2, ["V-x"])]
    _by_hand(root, _row(ac_digest=_digests(root)[1]))       # what the verb would have written
    why = "under criterion #2" if note == "there" else "raised on criterion #2, not on #1"
    for r in _everywhere(root, tmp_path):
        assert vl.operator_resolutions(r, TID) == []
        lines = vl.uncounted_resolution_lines(r)
        assert len(lines) == 2 and why in lines[1]
        assert [c[:2] for ln in lines for c in _commands(ln)] == [(2, ["V-x"])] * 2     # where it is now
    _run_printed(root, _commands(said)[0][2])
    for r in (root, _clone(root, tmp_path, "later")):
        assert _ids(r) == [(2, ["V-x"])]
        assert [c for ln in vl.uncounted_resolution_lines(r) for c in _commands(ln)] == []


def test_without_a_name_only_the_criterions_own_escalations_are_listed(renumbered):
    _write(renumbered, _without_notes(_task_file(renumbered).read_text()))
    assert _commands(_refuses(renumbered, "carries no reviewer escalation", ac=1)) == []
    said = _refuses(renumbered, "Name the ones you resolve", ac=2)
    assert [c[:2] for c in _commands(said)] == [(2, ["V-x"])]


@pytest.mark.parametrize("recorded", [True, False])
def test_a_note_elsewhere_blocks_unless_the_review_shows_whose_it_is(two, tmp_path, recorded):
    """V-x is resolved on #1, and a note of it stands under #2 as well."""
    _escalated(two, digest=None if recorded else "")
    _commit(two, "T-1: a copy", _rel(two, _note_under(two, 2)), who="Op")
    if recorded:
        assert _resolve(two, verdict_ids=["V-x"])["commit"]
    else:
        _refuses(two, r"escalation note under criterion #2 \(line", verdict_ids=["V-x"])
        _by_hand(two, _row(ac_digest=_digests(two)[1]))
    for r in _everywhere(two, tmp_path):
        assert _ids(r) == ([(1, ["V-x"])] if recorded else [])
        assert bool(vl.uncounted_resolution_lines(r)) == (not recorded)


def test_an_earlier_row_binds_an_escalation_whose_verdict_names_no_text(judged):
    """The verdict row has no digest; an earlier resolution row has one."""
    _escalated(judged, digest="")
    _log(judged, vl._row_line(_row(ac_digest=_digests(judged)[1])).strip())
    _write(judged, _renumbered(_task_file(judged).read_text()))
    said = _refuses(judged, "raised on criterion #2", verdict_ids=["V-x"])
    assert [c[:2] for c in _commands(said)] == [(2, ["V-x"])] == \
        [c[:2] for c in _commands(vl.uncounted_resolution_lines(judged)[0])]
    _run_printed(judged, _commands(said)[0][2])
    assert _ids(judged) == [(2, ["V-x"])]


def test_without_any_recorded_text_an_uncommitted_note_elsewhere_blocks_too(two):
    _escalated(two, digest="")
    f = _note_under(two, 2)
    _refuses(two, r"carries the escalation note under criterion #2 \(line", verdict_ids=["V-x"])
    f.write_text(_without_notes(f.read_text()))
    assert _resolve(two, verdict_ids=["V-x"])["commit"]


def test_a_note_under_the_wrong_criterion_is_refused_as_a_copy(two, tmp_path):
    _escalated(two)
    f = _note_under(two, 2)
    _commit(two, "T-1: a copy", _rel(two, f), who="Op")
    said = _refuses(two, "raised on criterion #1 .*, not on #2; its note under #2 is a copy", ac=2)
    assert [c[:2] for c in _commands(said)] == [(1, ["V-x"])]
    f.write_text(_without_notes(f.read_text()))             # the verb's own edit, made by hand
    _by_hand(two, _row(ac=2, ac_digest=_digests(two)[2]), _rel(two, f))
    _nowhere(two, tmp_path, "V-x was raised on criterion #1, not on #2")


@pytest.mark.parametrize("committed_note", [True, False])
def test_a_reworded_criterion_still_gets_its_note_resolved(judged, tmp_path, committed_note):
    """The usual answer to an escalation is to reword the criterion. The old text stays unsettled."""
    old = _digests(judged)[1]
    _escalated(judged)
    f = _noted(judged) if committed_note else _uncommitted_note(judged)
    noted = f.read_text().replace("The summary paragraph", "The first paragraph")
    _write(judged, noted if committed_note else _without_notes(noted))
    f.write_text(noted)
    assert _digests(judged)[1] != old and _resolve(judged)["commit"]
    for r in _everywhere(judged, tmp_path):
        assert _ids(r) == [(1, ["V-x"])] and vl.uncounted_resolution_lines(r) == []
    _refuses(judged, "V-x: it is resolved already", verdict_ids=["V-x"])
    _write(judged, f.read_text().replace("The first paragraph", "The summary paragraph"))
    assert _digests(judged)[1] == old and _resolve(judged, verdict_ids=["V-x"])["commit"]


def test_an_escalation_on_a_text_that_is_gone_has_nothing_to_resolve(judged):
    _escalated(judged)
    _log(judged, vl._row_line(_row()).strip())
    _write(judged, _task_file(judged).read_text().replace("The summary paragraph", "The first paragraph"))
    assert _commands(_refuses(judged, "none has that text any more", verdict_ids=["V-x"])) == []
    line = vl.uncounted_resolution_lines(judged)[0]
    assert "none has that text any more" in line and _commands(line) == []


def test_criteria_with_the_same_text_are_told_apart_by_number(repo, tmp_path):
    _mk_task(repo, TASTE + TASTE)
    _produce(repo)
    _escalated(repo, ac=2)
    said = _refuses(repo, "raised on criterion #2", ac=1, verdict_ids=["V-x"])
    assert [c[:2] for c in _commands(said)] == [(2, ["V-x"])]
    _by_hand(repo, _row(ac_digest=_digests(repo)[1]))
    _nowhere(repo, tmp_path, "raised on criterion #2, not on #1")
    _run_printed(repo, _commands(said)[0][2])
    assert _ids(repo) == [(2, ["V-x"])]


@pytest.mark.parametrize("change,ends", [
    ({}, True), ({"ac_digest": None}, True), ({"ac": 2}, True), ({"ac_digest": "0" * 12}, False),
    ({"ac": 2, "ac_digest": None}, False)])
def test_reuse_ends_by_the_text_a_resolution_is_about(four, monkeypatch, change, ends):
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    vid = next(r["id"] for r in vl._read(vl.VERDICTS, four) if r["outcome"] == vl.ESCALATE)
    row = _row(verdict_ids=[vid], ac_digest=_digests(four)[1]) | change
    row = {k: v for k, v in row.items() if v is not None}
    monkeypatch.setattr(vl, "operator_resolutions", lambda *a: [row])
    assert _stands(four) == (not ends)


# ── T2: what no note and no review shows ─────────────────────────────────────

FOREIGN = [_row(verdict_ids=["V-o"]),
           {"ts": "t", "task": TID, "kind": "escalate", "ac": 1, "verdict_id": "V-o"}]


@pytest.mark.parametrize("repository", [True, False])
@pytest.mark.parametrize("row", FOREIGN, ids=["a resolution", "an escalate row"])
def test_an_id_only_the_applied_log_names_is_refused(judged, tmp_path, row, repository):
    _log(judged, vl._row_line(row).strip())
    if repository:
        for r in _everywhere(judged, tmp_path):
            lines = vl.uncounted_resolution_lines(r)
            assert len(lines) == (row["kind"] == "escalation-resolved")
            for ln in lines:
                assert "V-o: only the applied log names it, no review" in ln and RESOLVE not in ln
    else:
        _no_repository(judged)
    for named in ([], ["V-o"]):
        said = _refuses(judged, "V-o: only the applied log names it, no review", verdict_ids=named)
        assert "nothing to resolve" in said and RESOLVE not in said
    assert vl.operator_resolutions(judged, TID) == []


def test_such_an_id_cannot_ride_along(judged, tmp_path):
    _log(judged, vl._row_line(FOREIGN[0]).strip())
    _uncommitted_note(judged)
    _refuses(judged, "V-o: only the applied log names it", verdict_ids=["V-x", "V-o"])
    assert _resolve(judged)["commit"]
    for r in _everywhere(judged, tmp_path):
        assert _ids(r) == [(1, ["V-x"])]


def test_the_message_about_pending_rows_prints_no_command_for_it(judged):
    _escalated(judged)
    _uncommitted_note(judged)
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, _row(verdict_ids=["V-o", "V-x"]))
    said = _refuses(judged, "holds uncommitted rows")
    assert "V-o: only the applied log names it" in said and [c[:2] for c in _commands(said)] == [(1, ["V-x"])]
    line = vl.uncounted_resolution_lines(judged)[0]
    assert "not committed" in line and [c[:2] for c in _commands(line)] == [(1, ["V-x"])]


@pytest.mark.parametrize("change", [{"outcome": vl.GREEN}, {"task": "T-2"}])
def test_another_verdict_is_no_escalation_of_the_task(judged, change):
    p = judged / vl.VERDICTS
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(vl._row_line({"id": "V-g", "task": TID, "ac": 1, "outcome": vl.ESCALATE,
                               "ac_digest": _digests(judged)[1], **change}))
    _refuses(judged, "V-g: no escalation of", verdict_ids=["V-g"])


def test_nothing_is_advised_for_a_task_that_is_closed(judged):
    _escalated(judged)
    _log(judged, vl._row_line(_row()).strip())
    assert _commands(vl.uncounted_resolution_lines(judged)[0])
    f = _task_file(judged)
    to = judged / ".tasks/completed" / f.name
    to.parent.mkdir(parents=True, exist_ok=True)
    f.rename(to)
    line = vl.uncounted_resolution_lines(judged)[0]
    assert "no active task" in line and not _commands(line)


# ── T3: a printed command names what is still open ───────────────────────────

def test_the_audits_command_works_after_a_partial_resolution(judged, tmp_path):
    for v in ("V-x", "V-y"):
        _escalated(judged, v)
    _log(judged, vl._row_line(_row(verdict_ids=["V-x", "V-y"])).strip())
    assert [c[1] for c in _commands(vl.uncounted_resolution_lines(judged)[0])] == [["V-x", "V-y"]]
    assert _resolve(judged, verdict_ids=["V-x"])["commit"]
    lines = vl.uncounted_resolution_lines(judged)
    assert len(lines) == 1 and [c[1] for c in _commands(lines[0])] == [["V-y"]]
    _run_printed(judged, _commands(lines[0])[0][2])
    for r in _everywhere(judged, tmp_path):
        assert sorted(_ids(r)) == [(1, ["V-x"]), (1, ["V-y"])] and vl.uncounted_resolution_lines(r) == []


def test_a_row_narrowed_in_its_commit_is_advised_for_the_rest(judged, tmp_path):
    for v in ("V-x", "V-y"):
        _escalated(judged, v)
    f = _uncommitted_note(judged)
    f.write_text(f.read_text().replace(f"  {NOTE}x)", f"  {NOTE}x): look\n  {NOTE}y)"))
    _hook(judged, f"sed -i 's/\"V-x\",\"V-y\"/\"V-x\"/' {APPLIED}\ngit add -f {APPLIED}\n")
    res = _resolve(judged)
    (judged / ".git/hooks/pre-commit").unlink()
    assert "commit" not in res and _ids(judged) == [(1, ["V-x"])]
    assert [c[:2] for c in _commands(res["commit_error"])] == [(1, ["V-y"])]
    _run_printed(judged, _commands(res["commit_error"])[0][2])
    for r in _everywhere(judged, tmp_path):
        assert sorted(_ids(r)) == [(1, ["V-x"]), (1, ["V-y"])]


def test_a_command_names_the_notes_that_would_go_along(judged):
    """The verb asks for every note under the criterion to be named, so the command names them."""
    _escalated(judged, "V-y")
    _log(judged, vl._row_line(_row(verdict_ids=["V-y"])).strip())
    _uncommitted_note(judged)
    cmd = _commands(vl.uncounted_resolution_lines(judged)[0])[0]
    assert cmd[1] == ["V-y", "V-x"]
    _run_printed(judged, cmd[2])


# ── T4: the form of a verdict id ─────────────────────────────────────────────

ODD = ["V-x\nWARN forged", "V-x\x1b[2J", "-x", "--reason", "", "V-", "x", "V-x y", "V-é", "V-x\n", "v-x"]


@pytest.mark.parametrize("odd", ODD)
def test_an_id_of_another_form_is_refused_and_never_printed(judged, tmp_path, odd):
    assert _refuses(judged, "not a verdict id", verdict_ids=[odd]).isprintable()
    _by_hand(judged, _row(verdict_ids=["V-1", odd]))
    for r in _everywhere(judged, tmp_path):
        assert vl.operator_resolutions(r, TID) == [] and vl.uncounted_resolution_lines(r) == []
        lines = vl.resolution_fault_lines(r)
        assert len(lines) == 1 and lines[0].isprintable()


def test_a_note_with_such_an_id_is_refused(judged):
    f = _noted(judged)
    f.write_text(f.read_text().replace("(V-x)", "(V-é)"))
    assert ascii("V-é") in _refuses(judged, "not a verdict id")


def test_a_task_name_from_the_log_cannot_forge_a_line(judged):
    _log(judged, vl._row_line(_row(task="T-1\nWARN forged")).strip())
    lines = vl.uncounted_resolution_lines(judged)
    assert len(lines) == 1 and lines[0].isprintable()
    _add_rows(judged, _row(task="T-1\x1b[2J", kind="x\ny"))
    _noted(judged)
    assert _refuses(judged, "uncommitted rows").isprintable()


def test_the_ids_the_recorder_gives_have_the_form(four):
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    ids = [r["id"] for r in vl._read(vl.VERDICTS, four)]
    assert ids and all(map(vl._is_verdict_id, ids))


# ── T5: failures inside the audit, and bytes ─────────────────────────────────

@pytest.mark.parametrize("error", [OSError("gone"), vl.HistoryUnreadable("no answer")])
def test_a_failed_repository_check_is_one_warning(judged, monkeypatch, error):
    _log(judged, vl._row_line(_row()).strip())

    def fail(*a):
        raise error
    monkeypatch.setattr(vl, "_has_repository", fail)
    lines = vl.uncounted_resolution_lines(judged)
    assert len(lines) == 1 and "unverifiable history" in lines[0]
    assert lines[0] in vl.audit(judged)[1]


@pytest.mark.parametrize("reader", ["batch", "per call"])
def test_a_committed_log_is_read_as_its_bytes(judged, monkeypatch, reader):
    if reader == "per call":
        monkeypatch.setattr(vl, "_catfile_show", lambda *a: None)
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    for body in (b'{"a":"\xc3\xa9"}\r\n{"b":\r1}\n', b'{"a":"\xff"}\n'):
        (judged / APPLIED).write_bytes(body)
        sha = _commit(judged, "log", APPLIED, who="Op")
        assert vl._show_bytes(judged, f"{sha}:{APPLIED}") == (0, body)


def test_bytes_that_are_no_text_in_a_committed_log_are_unverifiable_not_a_crash(judged, tmp_path):
    _log(judged, vl._row_line(_row()).strip())
    p = judged / APPLIED
    p.write_bytes(p.read_bytes() + b'{"x":"\xff"}\n')
    _commit(judged, "bytes", APPLIED, who="Op")
    for r in _everywhere(judged, tmp_path):
        assert vl.history_fault(r, vl.APPLIED).endswith(vl._UNVERIFIABLE)
        lines = vl.uncounted_resolution_lines(r)
        assert len(lines) == 1 and "unverifiable history" in lines[0] and lines[0] in vl.audit(r)[1]
        assert vl.operator_resolutions(r, TID) == []
    _noted(judged)
    _refuses(judged, "not UTF-8|unverifiable")


def test_bytes_that_are_no_text_in_the_acknowledgements_fail_the_audit(judged):
    p = judged / vl.ACKS
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b'{"kind":"\xff"}\n')
    _commit(judged, "acks", str(vl.ACKS), who="Op")
    acks, lines = vl._committed_acks(judged)
    assert acks == [] and lines[0].startswith("FAIL acknowledgement integrity")
