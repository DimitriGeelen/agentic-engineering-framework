"""T-5879 round 6 — what an operator verb reports is what every reader later counts.

Q1 the counting rule is applied to the commit the verb made; Q2 an operator commit holds its own row
and no other, and file modes and other copies of the task file are checked before anything is written;
Q3 "cannot tell whether the note is gone" is no "gone"; Q4 the check before writing reads the row that
is written; Q5 the audit tells unverifiable history from rewritten history; Q6 without a repository
nothing pending refuses. Every operator call here also runs under `reported_as_counted`.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_t5879_run_end_and_operator_commits import (  # noqa: E402,F401
    NOTE, OP, PROBES, TID, _add_rows, _applied, _before_the_commit, _between, _commit, _commit_as_verb,
    _escalated, _files, _git, _hook, _noted, _operator, _probe, _task_file, hermetic_review_env, judged, prod, repo,
    reported_as_counted, vl)
from test_t5879_round5_derived_from_git import RESOLVE, _clone, _head, _resolve, _row, _shell_line  # noqa: E402

APPLIED = str(vl.APPLIED)


def _rel(root, f):
    return str(f.relative_to(root))


def _everywhere(root, tmp_path):
    return root, _clone(root, tmp_path)


def _uncommitted_note(root, vid="V-x"):
    """The usual case: the judge wrote the note, nobody committed it."""
    f = _noted(root, vid)
    text = f.read_text()
    f.write_text("\n".join(ln for ln in text.split("\n") if NOTE not in ln))
    _commit(root, "T-1: no note", _rel(root, f), who="Op")
    f.write_text(text)
    return f


def _refused(root, match, reason="seen"):
    """The verb refuses, and nothing at all changed."""
    def state():
        return (_head(root), _git(root, "status", "--porcelain", "-uall", "--", ".", ":!.context/locks"), _task_file(root).read_bytes(),
                _task_file(root).stat().st_mode, (root / APPLIED).read_bytes() if (root / APPLIED).exists() else None)
    was = state()
    with pytest.raises(vl.VerdictRefused, match=match):
        _resolve(root, reason)
    assert state() == was


def _counts_nowhere(root, tmp_path, res, why, way_out=RESOLVE):
    assert "commit" not in res and why in res["commit_error"] and way_out in res["commit_error"], res
    assert vl._read(vl.COMMIT_ERRORS, root)[-1]["mismatch"] == _head(root)
    for r in _everywhere(root, tmp_path):
        assert vl.operator_resolutions(r, TID) == []


# ── Q1 / Q2: the commit the verb made ────────────────────────────────────────

@pytest.mark.parametrize("line", [vl._row_line(_row(verdict_ids=["V-o"])).strip(), '{"kind":"verdict-apply","task":"T-1"}'])
@pytest.mark.parametrize("how", ["a hook", "another writer"])
def test_an_extra_row_beside_the_resolution_is_an_error(judged, tmp_path, monkeypatch, line, how):
    """The commit holds APPLIED only: nothing but the row count tells it from a genuine one."""
    _uncommitted_note(judged)
    _escalated(judged)
    with monkeypatch.context() as m:
        if how == "a hook":
            _hook(judged, _shell_line(line, vl.APPLIED))
        else:
            _before_the_commit(m, lambda: (judged / APPLIED).open("a").write(line + "\n"))
        res = _resolve(judged)
    assert _files(judged) == {APPLIED} and res["commit_error"].startswith(vl.COMMITTED_OTHER)
    _counts_nowhere(judged, tmp_path, res, "did more than add one row")


def test_the_control_the_usual_resolution_counts_everywhere(judged, tmp_path):
    f = _uncommitted_note(judged)
    assert _resolve(judged)["commit"] == _head(judged) and _files(judged) == {APPLIED}
    assert NOTE not in f.read_text()
    for r in _everywhere(judged, tmp_path):
        assert len(vl.operator_resolutions(r, TID)) == 1 and vl.uncounted_resolution_lines(r) == []


def test_an_edit_right_after_the_verb_wrote_is_reported_with_the_way_out(judged, tmp_path, monkeypatch, capsys):
    f = _noted(judged)
    _escalated(judged)
    real = vl._append

    def append(rel, row, root):
        real(rel, row, root)
        if rel == vl.APPLIED:
            f.write_text(f.read_text() + "someone's edit\n")
    with monkeypatch.context() as m:
        m.setattr(vl, "_append", append)
        res = _resolve(judged)
    assert _files(judged) == {APPLIED} and res["commit_error"].startswith(vl.COMMITTED_VOID)
    assert res["task_file_uncommitted"] == _rel(judged, f)
    # round 9: a command is printed only once the verb would take it
    _counts_nowhere(judged, tmp_path, res, "carries the escalation note", "commit them first")
    assert RESOLVE not in res["commit_error"]
    vl._print_uncommitted(res, TID)
    err = capsys.readouterr().err
    assert vl.COMMITTED_VOID in err and "NOT COMMITTED" not in err
    # the way out: commit the task file, then issue it again
    _commit(judged, "T-1: edit", _rel(judged, f), who="Op")
    assert _resolve(judged, verdict_ids=["V-x"])["commit"]
    for r in (judged, _clone(judged, tmp_path, "later")):
        assert len(vl.operator_resolutions(r, TID)) == 1


def test_a_release_commit_holds_its_own_row_only_too(prod):
    _applied(prod)
    _hook(prod, _shell_line('{"kind":"verdict-apply","task":"T-1"}', vl.APPLIED))
    r = _operator(prod, "release")
    assert r.returncode == 0 and vl.COMMITTED_OTHER in r.stderr


# ── Q2: before anything is written ───────────────────────────────────────────

def test_a_changed_file_mode_is_someone_elses_change(judged):
    f = _noted(judged)
    f.chmod(0o755)
    _refused(judged, "file mode")
    _commit(judged, "T-1: mode", _rel(judged, f), who="Op")
    assert _resolve(judged)["commit"]


def test_a_changed_mode_does_not_matter_when_the_task_file_is_not_committed(judged):
    f = _uncommitted_note(judged)
    f.chmod(0o755)
    res = _resolve(judged)
    assert res["commit"] and _files(judged) == {APPLIED} and res["task_file_uncommitted"] == _rel(judged, f)


@pytest.mark.parametrize("staged", [False, True])
def test_the_mode_is_the_indexs_when_git_ignores_the_files(judged, staged):
    f = _noted(judged)
    _git(judged, "config", "core.fileMode", "false")
    f.chmod(0o755)
    if staged:
        _git(judged, "update-index", "--chmod=+x", _rel(judged, f))
        return _refused(judged, "file mode")
    assert _resolve(judged)["commit"] and _files(judged) == {APPLIED, _rel(judged, f)}


def test_release_leaves_a_task_file_whose_mode_changed(prod):
    rel = _applied(prod)
    (prod / rel).chmod(0o755)
    r = _operator(prod, "release")
    assert r.returncode == 0 and f"NOT COMMITTED: {rel}" in r.stderr and _files(prod) == {APPLIED}


@pytest.mark.parametrize("task_file", [_noted, _uncommitted_note])
def test_another_committed_copy_with_the_note_is_refused(judged, tmp_path, task_file):
    f = task_file(judged)
    copy = judged / ".tasks/completed" / f.name
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_text(f.read_text())
    _commit(judged, "T-1: a second copy", _rel(judged, copy), who="Op")
    _refused(judged, f"{_rel(judged, copy)} carries the escalation note")
    copy.write_text(copy.read_text().replace(NOTE, "**gone ("))
    _commit(judged, "T-1: copy settled", _rel(judged, copy), who="Op")
    assert _resolve(judged)["commit"]
    for r in _everywhere(judged, tmp_path):
        assert len(vl.operator_resolutions(r, TID)) == 1


# ── Q3: "cannot tell" is not "gone" ──────────────────────────────────────────

def _renumbered(text):
    """Another criterion before the first one."""
    return text.replace("### Human\n", "### Human\n- [ ] [REVIEW] A new first criterion\n", 1)


def _by_hand(root, row, *more):
    """The row as the verb writes it, in a commit under the verb's identity."""
    (root / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(root, row)
    _commit_as_verb(root, f"{TID}: x", APPLIED, *more)


def test_a_note_under_another_number_is_still_the_note(judged, tmp_path):
    f = _noted(judged)
    f.write_text(_renumbered(f.read_text()))
    with pytest.raises(vl.VerdictRefused, match="carries the escalation note"):
        vl.operator_verb_and_commit(vl.resolve_escalation, TID, 2, "seen", judged)
    assert not (judged / APPLIED).exists()
    _by_hand(judged, _row(ac=2))
    for r in _everywhere(judged, tmp_path):
        assert vl.operator_resolutions(r, TID) == []
        assert "carries the escalation note" in vl.uncounted_resolution_lines(r)[0]


def test_a_missing_criterion_is_no_proof_that_the_note_is_gone(judged, tmp_path):
    _by_hand(judged, _row(ac=7))
    for r in _everywhere(judged, tmp_path):
        assert vl.operator_resolutions(r, TID) == [] and "cannot be told" in vl.uncounted_resolution_lines(r)[0]


def test_a_committed_file_that_is_not_text_is_no_proof_either(judged, tmp_path):
    f = _noted(judged)
    good = f.read_text()
    f.write_bytes(good.encode() + b"\xff\n")
    _commit(judged, "T-1: bytes", _rel(judged, f), who="Op")
    f.write_text(good)
    _refused(judged, "not UTF-8 text")
    _by_hand(judged, _row())
    for r in _everywhere(judged, tmp_path):
        assert vl.operator_resolutions(r, TID) == [] and "not UTF-8 text" in vl.uncounted_resolution_lines(r)[0]


@pytest.mark.parametrize("repository", [True, False])
def test_a_working_file_that_is_not_text_is_not_written_over(judged, repository):
    f = _noted(judged)
    f.write_bytes(f.read_bytes() + b"\xff\n")
    if not repository:
        (judged / ".git").rename(judged.parent / f"{judged.name}-git")
    held = f.read_bytes()
    with pytest.raises(vl.VerdictRefused, match="UTF-8"):
        _resolve(judged)
    assert f.read_bytes() == held and not (judged / APPLIED).exists()


def test_the_row_names_every_note_its_commit_removed(judged, tmp_path):
    f = _noted(judged, "V-a")
    _escalated(judged, "V-b")
    text = f.read_text()
    f.write_text(text.replace("(V-a)", "(V-b)"))            # one note removed by hand, one new
    _refused(judged, "escalation note")
    f.write_text(vl._operator_edit(text.encode(), 1, False).decode())
    _by_hand(judged, _row(verdict_ids=["V-b"]), _rel(judged, f))
    for r in _everywhere(judged, tmp_path):
        assert vl.operator_resolutions(r, TID) == []
        assert "more than the verb's own edit" in vl.uncounted_resolution_lines(r)[0]


def test_an_uncommitted_note_resolved_beside_a_committed_one_counts(judged, tmp_path):
    f = _noted(judged, "V-a")
    _escalated(judged, "V-b")
    f.write_text(f.read_text().replace(f"  {NOTE}a)", f"  {NOTE}b): look\n  {NOTE}a)"))
    assert _resolve(judged)["commit"] and _files(judged) == {APPLIED, _rel(judged, f)}
    for r in _everywhere(judged, tmp_path):
        assert [sorted(x["verdict_ids"]) for x in vl.operator_resolutions(r, TID)] == [["V-a", "V-b"]]


# ── Q4: the row that is checked is the row that is written ───────────────────

@pytest.mark.parametrize("field", ['"kind":"escalation-resolved"', '"verdict_ids":', '"ts":', '"ac":1'])
def test_a_filter_that_looks_at_one_field_is_refused_before_writing(judged, field):
    _noted(judged)
    (judged / ".gitattributes").write_text("*.jsonl filter=one\n")
    _git(judged, "config", "filter.one.clean", f"sed 's/{field}/X&/'")
    _refused(judged, "content filter")


def test_the_checked_row_is_the_written_one(judged, monkeypatch):
    _noted(judged)
    real, seen = vl._filter_fault, []
    monkeypatch.setattr(vl, "_filter_fault", lambda root, rel, body: seen.append((rel, body)) or real(root, rel, body))
    tick = iter(range(10, 60))
    monkeypatch.setattr(vl, "_now", lambda: f"2026-01-01T00:00:{next(tick)}Z")
    assert _resolve(judged)["commit"]
    assert dict(seen)[APPLIED] == (judged / APPLIED).read_bytes()


# ── Q5: unverifiable is not rewritten; origins across a merge ────────────────

def _two_resolutions(root):
    _escalated(root, "V-1")
    _escalated(root, "V-2")
    _by_hand(root, _row(verdict_ids=["V-1"]))
    _by_hand(root, _row(verdict_ids=["V-2"]))
    assert vl.uncounted_resolution_lines(root) == []


def test_a_returned_unverifiable_history_is_one_warning(judged, tmp_path):
    _two_resolutions(judged)
    shallow = tmp_path / "shallow"
    _git(tmp_path, "clone", "-q", "--depth", "1", f"file://{judged}", str(shallow))
    assert vl.history_fault(shallow, vl.APPLIED).endswith(vl._UNVERIFIABLE)         # returned, not raised
    lines = vl.uncounted_resolution_lines(shallow)
    assert len(lines) == 1 and "unverifiable history" in lines[0] and "2 resolution(s)" in lines[0]
    assert "--unshallow" in lines[0] and RESOLVE not in lines[0] and "rewritten" not in lines[0]


@pytest.mark.parametrize("committed", [True, False])
def test_a_rewritten_history_is_one_other_warning(judged, committed):
    _two_resolutions(judged)
    p = judged / APPLIED
    p.write_text(p.read_text().replace("V-1", "V-9"))
    if committed:
        _commit(judged, "rewrite", APPLIED, who="Op")
    lines = vl.uncounted_resolution_lines(judged)
    assert len(lines) == 1 and "rewritten" in lines[0] and "unverifiable" not in lines[0] and RESOLVE not in lines[0]


def test_a_broken_history_refuses_a_resolution_that_could_not_count(judged):
    _two_resolutions(judged)
    p = judged / APPLIED
    p.write_text(p.read_text().replace("V-1", "V-9"))
    _commit(judged, "rewrite", APPLIED, who="Op")
    _noted(judged)
    _refused(judged, "append-only")


@pytest.mark.parametrize("fails", ["_commits", "_changes"])
def test_a_read_failure_is_never_taken_for_no_resolution(judged, monkeypatch, fails):
    _noted(judged)
    assert _resolve(judged)["commit"]
    held = (judged / APPLIED).read_bytes()

    def fail(*a):
        raise OSError("gone")
    with monkeypatch.context() as m:
        m.setattr(vl, fails, fail)
        with pytest.raises(vl.VerdictRefused, match="could not be read"):
            vl.resolve_escalation(TID, 1, "again", judged)
        lines = vl.uncounted_resolution_lines(judged)
        assert len(lines) == 1 and "unverifiable history" in lines[0]
        assert vl.operator_resolutions(judged, TID) == []
    assert (judged / APPLIED).read_bytes() == held


@pytest.mark.parametrize("order", ["ours first", "theirs first"])
def test_merged_logs_keep_the_commit_of_each_row(judged, tmp_path, order):
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    (judged / APPLIED).write_text('{"kind":"start"}\n')
    _commit(judged, "start", APPLIED, who="Op")
    _escalated(judged, "V-main")
    _escalated(judged, "V-hand")
    main = _git(judged, "symbolic-ref", "--short", "HEAD").strip()
    _git(judged, "branch", "side")
    _by_hand(judged, _row(verdict_ids=["V-main"]))
    ours = (judged / APPLIED).read_text().split("\n")[1]
    _git(judged, "checkout", "-q", "side")
    _add_rows(judged, _row(verdict_ids=["V-hand"]))
    side = _commit(judged, f"{TID}: by hand", APPLIED, who="Someone")
    theirs = (judged / APPLIED).read_text().split("\n")[1]
    _git(judged, "checkout", "-q", main)
    # conflicts by design; the identity is passed like `_commit` does, because git refuses to start a
    # merge without one, and the test must not depend on the host's global git identity
    from test_t5879_run_end_and_operator_commits import _ident
    subprocess.run(["git", "merge", "-q", "side"], cwd=judged, capture_output=True,
                   env={**os.environ, **_ident("Op")})
    assert (judged / ".git" / "MERGE_HEAD").is_file(), "the merge did not start"
    both = [ours, theirs] if order == "ours first" else [theirs, ours]
    (judged / APPLIED).write_text("\n".join(['{"kind":"start"}', *both]) + "\n")
    _commit(judged, "merge", APPLIED, who="Op")
    for r in _everywhere(judged, tmp_path):
        assert vl.history_fault(r, vl.APPLIED) == ""
        assert [x["verdict_ids"] for x in vl.operator_resolutions(r, TID)] == [["V-main"]]
        lines = vl.uncounted_resolution_lines(r)
        assert len(lines) == 1 and "V-hand" in lines[0] and side[:9] in lines[0]
        assert "not made by the operator verb" in lines[0]


# ── Q6: no repository ────────────────────────────────────────────────────────

@pytest.mark.parametrize("pending", [b'{"kind":"x"}\n', b'{"kind":"x"}', b'{"half":', b"\xff\nnot json\n", b""])
@pytest.mark.parametrize("verb", ["release", "resolve-escalation"])
def test_nothing_pending_refuses_without_a_repository(prod, pending, verb):
    _applied(prod)
    _noted(prod)
    (prod / ".git").rename(prod.parent / f"{prod.name}-git")
    p = prod / APPLIED
    held = p.read_bytes() + pending
    p.write_bytes(held)
    r = _operator(prod, verb)
    assert r.returncode == 0 and "NOT COMMITTED" in r.stderr, r.stderr
    now = p.read_bytes()
    assert now.startswith(held) and now[len(held):].lstrip(b"\n").count(b"\n") == 1
    want = "operator-release" if verb == "release" else "escalation-resolved"
    assert json.loads(now.split(b"\n")[-2])["kind"] == want                 # a line of its own
    if verb == "release":
        assert vl.applied_ticks(prod, TID) == {}


# ── half an identity; a line ends at a newline in the history too ────────────

@pytest.mark.parametrize("half", ["AUTHOR", "COMMITTER"])
@pytest.mark.parametrize("record", [True, False])
def test_half_the_judges_identity_is_held_to_the_judges_rule(judged, tmp_path, half, record):
    old = _head(judged)
    if record:
        _probe(judged)
        rel = PROBES
    else:
        rel = str(vl.RECORDED)
        (judged / rel).parent.mkdir(parents=True, exist_ok=True)
        (judged / rel).write_text('{"verdict_id":"V-2"}\n')
    _git(judged, "add", "-f", rel)
    who = {f"GIT_{x}_{k}": v for x in ("AUTHOR", "COMMITTER") for k, v in (
        ("NAME", vl._JUDGE_IDENTITY if x == half else "Op"),
        ("EMAIL", f"{vl._JUDGE_IDENTITY}@aef.local" if x == half else "o@x"))}
    subprocess.run(["git", "commit", "-qm", f"{TID}: x", "--", rel], cwd=judged, env={**os.environ, **who}, check=True)
    for r in _everywhere(judged, tmp_path):
        assert _between(r, old) == ([] if record else [_head(judged)], "")
        assert (vl._JUDGE_IDENTITY in vl.producers(r, TID)) == (not record)


@pytest.mark.parametrize("half", ["AUTHOR", "COMMITTER"])
def test_half_the_operators_identity_resolves_nothing(judged, half):
    (judged / APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, _row())
    _git(judged, "add", "-f", APPLIED)
    who = {f"GIT_{x}_{k}": v for x in ("AUTHOR", "COMMITTER") for k, v in (
        ("NAME", OP if x == half else "Op"), ("EMAIL", f"{OP}@aef.local" if x == half else "o@x"))}
    subprocess.run(["git", "commit", "-qm", f"{TID}: x", "--", APPLIED], cwd=judged, env={**os.environ, **who}, check=True)
    assert vl.operator_resolutions(judged, TID) == []


def test_the_history_and_the_ledger_split_at_a_newline_only(judged):
    """A carriage return inside a line makes no second row, committed or not."""
    line = '{"id":"V-1","x":\r{"id":"V-2"}\r}'
    for rel in (vl.VERDICTS, vl.APPLIED):
        p = judged / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(f"{line}\n".encode())
        _commit(judged, "x", str(rel), who="Op")
        assert vl.history_fault(judged, rel) == ""
    led = vl.load_ledger(judged)
    assert [r["id"] for r, _ in led.committed] == ["V-1"] and not led.torn and not led.faults
    (judged / vl.VERDICTS).write_bytes(f'{line}\n{{"id":"V-3","x":\r1}}\n'.encode())
    assert [r["id"] for r in vl.load_ledger(judged).pending] == ["V-3"]
    (judged / vl.APPLIED).write_bytes(f"{line}\n".replace("\r", "\n").encode())     # the same pieces, other rows
    assert "unchanged" in vl.history_fault(judged, vl.APPLIED)


def test_a_checkout_with_both_line_end_bytes_is_no_rewrite(judged):
    for rel in (vl.VERDICTS, vl.APPLIED):
        p = judged / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('{"id":"V-1"}\n{"id":"V-2"}\n')
        _commit(judged, "x", str(rel), who="Op")
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        assert vl.history_fault(judged, rel) == ""
    led = vl.load_ledger(judged)
    assert [r["id"] for r, _ in led.committed] == ["V-1", "V-2"] and not led.faults and not led.pending


