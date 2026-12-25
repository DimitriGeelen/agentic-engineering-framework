"""T-5879 round 7 — the operator verb reports what the readers count, and resolves only what was named.

R1 the answer after the commit is the whole reader's, history included, for the very row written;
R2 a resolution issued again names its escalations, and no other row's; R3 a note is reported with its
line, and one under another identifiable criterion is that criterion's own; R4 one line splitter, one
reading of a task file, and a link is no regular file; R5 without a repository the verb works and the
audit says so. Every operator call here runs under `reported_as_counted`, which compares by row (R6).
"""
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_t5879_run_end_and_operator_commits import (  # noqa: E402,F401
    NOTE, OP, TASTE, TID, _add_rows, _agrees, _applied, _before_the_commit, _cli, _commit, _commit_as_verb, _escalated, _files,
    _git, _hook, _mk_task, _noted, _operator, _produce, _task_file, hermetic_review_env, judged, prod, repo,
    reported_as_counted, review_cost, vl)
from test_t5879_round5_derived_from_git import RESOLVE, _clone, _head, _resolve, _row, _shell_line  # noqa: E402
from test_t5879_round6_reported_as_counted import (  # noqa: E402
    APPLIED, _by_hand, _everywhere, _refused, _rel, _uncommitted_note)


def _ids(root):
    return [(r["ac"], r["verdict_ids"]) for r in vl.operator_resolutions(root, TID)]


def _log(root, *lines):
    """A committed applied.jsonl with these lines."""
    (root / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    (root / APPLIED).write_bytes("".join(f"{ln}\n" for ln in lines).encode())
    return _commit(root, "log", APPLIED, who="Op")


def _post_hook(root, script):
    h = root / ".git/hooks/post-commit"
    h.parent.mkdir(exist_ok=True)
    h.write_text("#!/bin/sh\n[ -f .git/hooked ] && exit 0\ntouch .git/hooked\n" + script)
    h.chmod(0o755)


def _no_repository(root):
    (root / ".git").rename(root.parent / f"{root.name}-git")


# ── R1: the readers' own answer ──────────────────────────────────────────────

def test_a_commit_that_differs_only_in_the_reason_counts_and_says_so(judged, tmp_path, capsys):
    _uncommitted_note(judged)
    _hook(judged, f"sed -i 's/\"reason\":\"seen\"/\"reason\":\"other words\"/' {APPLIED}\ngit add -f {APPLIED}\n")
    res = _resolve(judged)
    assert res["commit"] == _head(judged) and "commit_error" not in res
    assert res["commit_note"].startswith(vl.COMMITTED_COUNTS) and "'other words'" in res["commit_note"]
    assert RESOLVE not in res["commit_note"] and "ssue it again" not in res["commit_note"]
    assert vl._read(vl.COMMIT_ERRORS, judged)[-1]["mismatch"] == _head(judged)
    for r in _everywhere(judged, tmp_path):
        assert [x["reason"] for x in vl.operator_resolutions(r, TID)] == ["other words"]
        assert vl.uncounted_resolution_lines(r) == []
    vl._print_uncommitted(res, TID)
    err = capsys.readouterr().err
    assert vl.COMMITTED_COUNTS in err and "NOT COMMITTED" not in err
    with pytest.raises(vl.VerdictRefused, match="nothing to resolve"):
        _resolve(judged)


@pytest.mark.parametrize("ids,counts", [(["V-o"], False), (["V-x", "V-o"], True)])
def test_a_commit_that_resolves_other_escalations_is_reported_as_that(judged, ids, counts):
    """The verb's row replaced by another of its form: it counts, for what it names."""
    _uncommitted_note(judged)
    _escalated(judged, "V-o")
    old, new = (json.dumps(v, separators=(",", ":")) for v in (["V-x"], ids))
    _hook(judged, f"sed -i 's/{old[1:-1]}/{new[1:-1]}/' {APPLIED}\ngit add -f {APPLIED}\n")
    res = _resolve(judged)
    assert _ids(judged) == [(1, ids)]
    if counts:
        assert res["commit"] == _head(judged) and "AC#1 (V-x, V-o)" in res["commit_note"]
        return
    assert "commit" not in res and "resolves AC#1 (V-o), not AC#1 (V-x)" in res["commit_error"]
    assert "--verdict-id V-x " in res["commit_error"]


def test_a_log_rewritten_and_restored_meanwhile_is_reported(judged, tmp_path, monkeypatch):
    """The verb's own commit is as checked; the history before it is not append-only."""
    _uncommitted_note(judged)
    _log(judged, '{"kind":"start"}')
    p = judged / APPLIED

    def rewrite_and_restore():
        ours = p.read_bytes()
        p.write_text('{"kind":"other"}\n')
        _commit(judged, "rewrite", APPLIED, who="Op")
        p.write_text('{"kind":"start"}\n')
        _commit(judged, "restore", APPLIED, who="Op")
        p.write_bytes(ours)
    with monkeypatch.context() as m:
        _before_the_commit(m, rewrite_and_restore)
        res = _resolve(judged)
    assert "commit" not in res and res["commit_error"].startswith(vl.COMMITTED_VOID)
    assert "append-only" in res["commit_error"] and "does not help" in res["commit_error"]
    assert RESOLVE not in res["commit_error"]
    for r in _everywhere(judged, tmp_path):
        assert vl.operator_resolutions(r, TID) == [] and "rewritten" in vl.uncounted_resolution_lines(r)[0]


def test_a_log_changed_after_the_commit_is_reported(judged, tmp_path):
    _uncommitted_note(judged)
    _log(judged, '{"kind":"start"}')
    _post_hook(judged, f"sed -i 's/start/other/' {APPLIED}\n")
    res = _resolve(judged)
    assert "commit" not in res and "committed rows unchanged" in res["commit_error"]
    assert "restore the committed rows" in res["commit_error"] and RESOLVE not in res["commit_error"]
    assert vl.operator_resolutions(judged, TID) == []
    assert _ids(_clone(judged, tmp_path)) == [(1, ["V-x"])]
    _git(judged, "checkout", "-q", "--", APPLIED)           # the way out it names
    assert _ids(judged) == [(1, ["V-x"])] and vl.uncounted_resolution_lines(judged) == []


def test_history_that_cannot_be_read_after_the_commit_is_unknown(judged, monkeypatch):
    _uncommitted_note(judged)
    real, on = vl._commit_rows_once, []
    ask = vl.history_fault
    monkeypatch.setattr(vl, "_commit_rows_once", lambda *a, **kw: (real(*a, **kw), on.append(1))[0])
    monkeypatch.setattr(vl, "history_fault", lambda *a: vl.Unreadable(f"x — {vl._UNVERIFIABLE}") if on else ask(*a))
    res = _resolve(judged)
    assert "commit" not in res and res["commit_error"].startswith(vl.RUN_UNKNOWN) and RESOLVE not in res["commit_error"]


def test_a_second_commit_a_hook_makes_does_not_hide_the_one_that_counts(judged, tmp_path):
    """It runs with the verb's own identity in its environment."""
    _uncommitted_note(judged)
    _post_hook(judged, "echo x > hooked.txt\ngit add hooked.txt\ngit commit -qm hooked -- hooked.txt\n")
    res = _resolve(judged)
    assert _files(judged) == {"hooked.txt"}
    assert res["commit"] == _git(judged, "rev-parse", "HEAD^").strip() and _head(judged)[:9] in res["commit_note"]
    for r in _everywhere(judged, tmp_path):
        assert _ids(r) == [(1, ["V-x"])]


# ── R2: only what the operator named ─────────────────────────────────────────

def test_issuing_again_after_a_foreign_row_resolves_the_named_escalation_only(judged, tmp_path):
    _uncommitted_note(judged)
    _escalated(judged)
    _hook(judged, _shell_line(vl._row_line(_row(verdict_ids=["V-o"])).strip(), vl.APPLIED))
    res = _resolve(judged)
    assert "--verdict-id V-x " in res["commit_error"] and "V-o" not in res["commit_error"].split("Issue it again")[1]
    (judged / ".git/hooks/pre-commit").unlink()
    with pytest.raises(vl.VerdictRefused) as e:             # not named: listed, each with its own command
        _resolve(judged)
    assert "--verdict-id V-x --reason" in str(e.value) and "V-o: only the applied log names it" in str(e.value)
    assert "--verdict-id V-o" not in str(e.value)           # round 8: no review, so no command
    # the printed command itself, run as printed
    cmd = shlex.split(res["commit_error"].split("Issue it again: `")[1].split("`")[0])
    args = cmd[cmd.index("resolve-escalation"):]
    r = _cli(judged, *args, "--i-am-human")
    assert r.returncode == 0 and "commit_error" not in json.loads(r.stdout), r.stderr
    for root in _everywhere(judged, tmp_path):
        assert _ids(root) == [(1, ["V-x"])]
        lines = vl.uncounted_resolution_lines(root)
        assert len(lines) == 1 and "V-o: only the applied log names it" in lines[0] and RESOLVE not in lines[0]


@pytest.mark.parametrize("named", [["V-z"], ["V-x", "V-z"]])
def test_an_id_that_is_no_escalation_of_the_criterion_is_refused(judged, named):
    f = _uncommitted_note(judged)
    held = f.read_bytes()
    with pytest.raises(vl.VerdictRefused, match="V-z"):
        _resolve(judged, verdict_ids=named)
    assert f.read_bytes() == held and not (judged / APPLIED).exists()


def test_a_resolved_id_is_not_resolved_twice(judged):
    _uncommitted_note(judged)
    assert _resolve(judged, verdict_ids=["V-x"])["commit"]
    with pytest.raises(vl.VerdictRefused, match="nothing to resolve"):
        _resolve(judged, verdict_ids=["V-x"])


def test_a_note_that_would_go_along_must_be_named_too(judged):
    f = _uncommitted_note(judged)
    _escalated(judged, "V-y")
    f.write_text(f.read_text().replace(f"  {NOTE}x)", f"  {NOTE}y): look\n  {NOTE}x)"))
    held = f.read_bytes()
    with pytest.raises(vl.VerdictRefused, match="escalation note of V-y.*--verdict-id V-x --verdict-id V-y "):
        _resolve(judged, verdict_ids=["V-x"])
    assert f.read_bytes() == held
    assert _resolve(judged, verdict_ids=["V-x", "V-y"])["commit"] and set(_ids(judged)[0][1]) == {"V-x", "V-y"}


def test_an_escalation_only_the_verdict_ledger_knows_can_be_named(judged):
    _escalated(judged, "V-9", digest="")
    with pytest.raises(vl.VerdictRefused, match="nothing to resolve"):
        _resolve(judged)                                    # nobody tried to resolve it: not brought up
    assert _resolve(judged, verdict_ids=["V-9"])["commit"] and _ids(judged) == [(1, ["V-9"])]


def test_an_id_for_the_shell_reaches_no_command(judged):
    """Round 8: it has not the form of a verdict id, so its row is malformed."""
    _log(judged, vl._row_line(_row(verdict_ids=["V-x; echo $(id)"])).strip())
    assert vl.uncounted_resolution_lines(judged) == []
    line = vl.resolution_fault_lines(judged)[0]
    assert "verdict ids" in line and "echo" not in line


# ── R3: where the note is, and whose it is ───────────────────────────────────

OTHER = ("- [ ] [REVIEW] The closing paragraph reads clearly\n"
         "  **Steps:**\n  1. Read it\n  **Expected:** no open ends\n  **If not:** note it\n")


@pytest.fixture
def two(repo):
    """A committed task with two reviewer-judged criteria."""
    _mk_task(repo, TASTE + OTHER)
    _produce(repo)
    return repo


def _note_under(root, *acs, vid="V-x"):
    f = _task_file(root)
    for ac in acs:
        lines = f.read_text().split("\n")
        crit = next(c for c in vl.human_criteria(f.read_text()) if c.index == ac)
        lines.insert(crit.start + 1, f"  {NOTE}{vid[2:]}): look")
        f.write_text("\n".join(lines))
    return f


@pytest.mark.parametrize("committed", [True, False])
@pytest.mark.parametrize("raised", [1, 2])
def test_an_id_under_two_criteria_is_resolved_once_the_copy_is_gone(two, tmp_path, committed, raised):
    """Round 9: it was raised on one of them, and the note under the other is a copy. Neither is resolved
    while both stand; before, each was."""
    _escalated(two, ac=raised)
    f = _note_under(two, 1, 2)
    if committed:
        _commit(two, "T-1: notes", _rel(two, f), who="Op")
    for ac in (1, 2):
        with pytest.raises(vl.VerdictRefused, match=f"criterion #{3 - raised} .*a copy, remove that line by hand" if
                           ac == raised else f"raised on criterion #{raised} .*, not on #{ac}"):
            _resolve(two, ac=ac)
    crit = next(c for c in vl.human_criteria(f.read_text()) if c.index != raised)
    f.write_text(vl._without_escalations(f.read_text(), crit)[0])
    if committed:
        _commit(two, "T-1: no copy", _rel(two, f), who="Op")
    assert _resolve(two, ac=raised)["commit"] and NOTE not in f.read_text()
    for r in _everywhere(two, tmp_path):
        assert _ids(r) == [(raised, ["V-x"])] and vl.uncounted_resolution_lines(r) == []


def test_a_renumbered_criterion_is_not_another_one(two, tmp_path):
    """HEAD has the note under #1; in the working file that criterion is #2 now, and HEAD has a #2 too."""
    _escalated(two)
    f = _note_under(two, 1)
    _commit(two, "T-1: note", _rel(two, f), who="Op")
    committed = f.read_text()
    f.write_text(committed.replace("### Human\n", "### Human\n- [ ] [REVIEW] A new first criterion\n", 1))
    line = next(i for i, ln in enumerate(committed.split("\n"), 1) if NOTE in ln)
    with pytest.raises(vl.VerdictRefused, match=rf"under criterion #1 \(line {line}\).*commit them first"):
        _resolve(two, ac=2)
    crit = next(c for c in vl.human_criteria(f.read_text()) if c.index == 2)
    _by_hand(two, _row(ac=2, ac_digest=vl.criterion_digest(crit)))
    for r in _everywhere(two, tmp_path):
        assert vl.operator_resolutions(r, TID) == []


@pytest.mark.parametrize("digest", [True, False])
def test_a_note_elsewhere_is_in_the_way(two, digest):
    """Round 9: always. Rounds 7 and 8 let it pass when the row or a review showed whose it was."""
    text = _note_under(two, 2).read_text()
    row = _row(ac_digest=vl.criterion_digest(vl.human_criteria(text)[0])) if digest else _row()
    assert "under criterion #2 (line" in vl._note_fault(text.encode(), row)
    assert vl._note_fault(text.encode(), {**row, "verdict_ids": ["V-other"]}) == ""       # the control


@pytest.mark.parametrize("task_file", ["note committed", "note not committed"])
def test_a_copied_note_line_is_named_with_its_line(judged, task_file):
    f = _noted(judged) if task_file == "note committed" else _uncommitted_note(judged)
    copy = f"\n## Notes\n{NOTE}x): copied\n"
    if task_file == "note committed":
        f.write_text(f.read_text() + copy)
        _commit(judged, "T-1: a copy", _rel(judged, f), who="Op")
        shown = f.read_text()
    else:                                                   # HEAD has the copy, and not the note itself
        noted = f.read_text()
        _git(judged, "checkout", "-q", "--", _rel(judged, f))
        f.write_text(f.read_text() + copy)
        shown = f.read_text()
        _commit(judged, "T-1: a copy", _rel(judged, f), who="Op")
        f.write_text(noted + copy)
    line = max(i for i, ln in enumerate(shown.split("\n"), 1) if NOTE in ln)
    if task_file == "note not committed":                   # the working file is named, its note is a line more
        line += 1
    _refused(judged, rf"outside the Human criteria \(line {line}\).*a copy, remove that line by hand")
    f.write_text("\n".join(ln for ln in f.read_text().split("\n") if "copied" not in ln))
    _commit(judged, "T-1: no copy", _rel(judged, f), who="Op")
    if task_file == "note committed":
        assert _resolve(judged)["commit"]


def test_a_malformed_digest_is_a_malformed_row(judged):
    _log(judged, vl._row_line(_row(ac_digest=3)).strip())
    assert vl.operator_resolutions(judged, TID) == [] and "digest" in vl.resolution_fault_lines(judged)[0]


# ── R4: one splitter, one reading, regular files only ────────────────────────

def test_every_reader_of_the_logs_splits_with_one_function(judged, monkeypatch):
    assert vl._split_lines is review_cost.split_lines
    body = b'{"a":1}\n{"x":\r{"b":2}\r}\r\n\n{"c":3}\n'
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    (judged / APPLIED).write_bytes(body)
    want = [{"a": 1}, {"x": {"b": 2}}, {"c": 3}]           # one line, one row; never the piece inside it
    assert vl._read(vl.APPLIED, judged) == vl._jsonl(body) == review_cost.read_jsonl(judged / APPLIED)[0] == want
    assert [vl._parse(ln) for ln in vl._log_lines(judged / APPLIED)] == want
    calls = []
    monkeypatch.setattr(vl, "_split_lines", lambda b: calls.append(b) or b.split(b"\n"))
    for read in (lambda: vl._read(vl.APPLIED, judged), lambda: vl._jsonl(body), lambda: vl._nonblank(body),
                 lambda: vl._foreign_row(vl.VISION_PROBES, body), lambda: vl._added_fault(b"", body)):
        calls.clear()
        read()
        assert calls


@pytest.mark.parametrize("odd", ['{"x":\r1}', '{"x":\r\r1}\r', "\r", ""])
def test_the_audit_names_the_right_commit_after_an_odd_line(judged, tmp_path, odd):
    _escalated(judged, "V-1")
    _escalated(judged, "V-2")
    _log(judged, odd, '{"kind":"start"}')
    _by_hand(judged, _row(verdict_ids=["V-1"]))
    _add_rows(judged, _row(verdict_ids=["V-2"]))
    who = _commit(judged, f"{TID}: by hand", APPLIED, who="Someone")
    for r in _everywhere(judged, tmp_path):
        assert _ids(r) == [(1, ["V-1"])]
        lines = vl.uncounted_resolution_lines(r)
        assert len(lines) == 1 and "V-2" in lines[0] and who[:9] in lines[0]


@pytest.mark.parametrize("repository", [True, False])
@pytest.mark.parametrize("ends", [b"\r\n", b"\r"])
@pytest.mark.parametrize("verb", ["release", "resolve-escalation"])
def test_both_verbs_work_on_a_task_file_with_other_line_ends(prod, tmp_path_factory, verb, ends, repository):
    rel = _applied(prod)
    f = _noted(prod)
    f.write_bytes(f.read_bytes().replace(b"\n", ends))
    _commit(prod, "T-1: line ends", rel, who="Op")
    if not repository:
        _no_repository(prod)
    r = _operator(prod, verb)
    assert r.returncode == 0, r.stderr
    gone = "**Reviewer verdict:**" if verb == "release" else NOTE
    assert gone not in f.read_text() and ("NOT COMMITTED" in r.stderr) == (not repository)
    if repository:
        assert _files(prod) == {APPLIED, rel}
        if verb != "release":
            for root in _everywhere(prod, tmp_path_factory.mktemp("c")):
                assert _ids(root) == [(1, ["V-x"])]


@pytest.mark.parametrize("filemode", ["true", "false"])
def test_a_link_is_no_regular_file_whatever_its_bits(judged, tmp_path, filemode):
    f = _noted(judged)
    f.chmod(0o755)
    _commit(judged, "T-1: mode", _rel(judged, f), who="Op")
    _git(judged, "config", "core.fileMode", filemode)
    assert vl._mode_to_commit(judged, _rel(judged, f)) == "100755"
    kept = tmp_path.parent / f"{tmp_path.name}-kept.md"
    kept.write_bytes(f.read_bytes())
    f.unlink()
    f.symlink_to(kept)
    assert vl._mode_to_commit(judged, _rel(judged, f)) == ""
    _refused(judged, "other uncommitted changes")


# ── R5: no repository ────────────────────────────────────────────────────────

@pytest.mark.parametrize("note", ["present", "absent"])
def test_without_a_repository_history_refuses_nothing(judged, note):
    f = _uncommitted_note(judged)
    _escalated(judged)
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, _row())
    if note == "absent":
        f.write_text("\n".join(ln for ln in f.read_text().split("\n") if NOTE not in ln))
    _no_repository(judged)
    if note == "absent":
        with pytest.raises(vl.VerdictRefused, match="--verdict-id V-x "):       # to be named, as anywhere
            _resolve(judged)
    res = _resolve(judged, verdict_ids=["V-x"] if note == "absent" else [])
    assert res["resolved"] and res["verdict_ids"] == ["V-x"] and res["commit_error"]
    assert len(vl._read(vl.APPLIED, judged)) == 2 and NOTE not in f.read_text()


def test_the_audit_without_a_repository_says_so(judged):
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, _row(), _row(verdict_ids=["V-y"]))
    _no_repository(judged)
    lines = vl.uncounted_resolution_lines(judged)
    assert len(lines) == 1 and "no repository" in lines[0] and "none of its 2 counts" in lines[0]
    assert not any(w in lines[0] for w in ("fsck", "unshallow", "rewritten", RESOLVE))
    assert lines[0] in vl.audit(judged)[1]


# ── R6: the comparison itself ────────────────────────────────────────────────

def test_the_comparison_is_by_row_not_by_number(judged):
    """One more resolution counts, but it is not the one that is reported."""
    before = []
    _escalated(judged, "V-other")
    _by_hand(judged, _row(verdict_ids=["V-other"]))
    res = {"resolved": True, "ac": 1, "verdict_ids": ["V-x"], "commit": _head(judged)}
    with pytest.raises(AssertionError):
        _agrees(judged, before, res)
    _agrees(judged, before, {**res, "verdict_ids": ["V-other"]})
    for wrong in ({"commit": "0" * 40}, {"ac": 2}):
        with pytest.raises(AssertionError):
            _agrees(judged, before, {**res, "verdict_ids": ["V-other"], **wrong})
    with pytest.raises(AssertionError):
        _agrees(judged, before, {**res, "verdict_ids": ["V-other"]}, "another reason")
