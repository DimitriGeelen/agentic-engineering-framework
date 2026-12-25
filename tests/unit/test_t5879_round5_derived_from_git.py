"""T-5879 round 5 — what a framework commit counts as is decided from the commit, not from a local mark.

P1 same answer in every clone; P2 a failed read-back says so; P3 a concurrent append of whole rows is
no work; P4 a resolution that does not count can be issued again; P5 lines end at a newline, and a
pending copy of a counted row is named; P6 content filters are refused before anything is written.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_t5879_run_end_and_operator_commits import (  # noqa: E402,F401
    COSTS, INNER, NOTE, OP, PROBES, TID, _add_rows, _applied, _before_the_commit, _between, _commit,
    _commit_as_verb, _cost_row, _escalated, _files, _git, _hook, _new, _noted, _operator, _parent, _probe, _refusing_hook,
    _resolution, _run, _stands, _task_file, below, four, hermetic_review_env, judge_cli, judged, prod, repo,
    reported_as_counted, review_cost, vl)
from test_t5449_seat_health import KindWorker  # noqa: E402

RESOLVE = "reviewer verdict resolve-escalation"


def _clone(root, tmp_path, name="clone"):
    """A fresh clone: the same history, none of the uncommitted files."""
    to = tmp_path / name
    _git(tmp_path, "clone", "-q", f"file://{root}", str(to))
    assert not (to / vl.COMMIT_ERRORS).exists()
    return to


def _head(root):
    return _git(root, "rev-parse", "HEAD").strip()


def _resolve(root, reason="seen", ac=1, **named):
    return vl.operator_verb_and_commit(vl.resolve_escalation, TID, ac, reason, root, **named)


def _row(**change):
    return {"ts": "2026-01-01T00:00:00Z", "task": TID, "kind": "escalation-resolved", "ac": 1,
            "verdict_ids": ["V-x"], "reason": "seen", **change}


def _shell_line(line, rel):
    return f"cat >> {rel} <<'EOF'\n{line}\nEOF\ngit add -f {rel}\n"


# ── P1: every clone gives the same answer ────────────────────────────────────

@pytest.mark.parametrize("where", ["at the end", "in the criterion", "another note removed", "nothing"])
def test_a_resolution_counts_alike_in_a_clone(judged, tmp_path, where):
    f = _noted(judged)
    rel = f.relative_to(judged)
    crit = next(c for c in vl.human_criteria(f.read_text()) if c.index == 1)
    if where == "another note removed":                 # a note outside the criterion, which the verb leaves
        f.write_text(f.read_text() + f"\n## Notes\n{NOTE}other): look\n")
        _commit(judged, "T-1: another note", str(rel), who="Op")
    script = {"at the end": f"echo 'an edit' >> {rel}\n",
              "in the criterion": f"sed -i '{crit.start + 1}s/$/ edited/' {rel}\n",
              "another note removed": f"sed -i '/{NOTE.strip().replace('*', '[*]')}other/d' {rel}\n",
              "nothing": ""}[where]
    if script:
        _hook(judged, script + f"git add {rel}\n")
    before = f.read_text()
    res = _resolve(judged)
    now = _git(judged, "show", f"HEAD:{rel}")
    gone = [ln for ln in before.split("\n") if ln not in now.split("\n")]
    assert len(gone) == {"at the end": 1, "nothing": 1}.get(where, 2), gone     # the case is the one named
    assert ("an edit" in now) == (where == "at the end")
    clone = _clone(judged, tmp_path)
    want = 0 if script else 1
    for root in (judged, clone):
        assert len(vl.operator_resolutions(root, TID)) == want
        assert len(vl.uncounted_resolution_lines(root)) == 1 - want
    assert bool(res.get("commit")) == (not script)


@pytest.mark.parametrize("line", [
    vl._row_line(_row(verdict_ids=["V-other"])).strip(), '{"kind":"other"}'])
def test_a_second_row_in_the_verbs_commit_voids_it_in_a_clone_too(judged, tmp_path, line):
    _noted(judged)
    _hook(judged, _shell_line(line, vl.APPLIED))
    assert _resolve(judged)["commit_error"].startswith(vl.COMMITTED_OTHER)
    for root in (judged, _clone(judged, tmp_path)):
        assert vl.operator_resolutions(root, TID) == []


def test_a_row_not_as_the_verb_writes_it_does_not_count(judged):
    (judged / vl.APPLIED).parent.mkdir(parents=True, exist_ok=True)
    (judged / vl.APPLIED).write_text(json.dumps(_row()) + "\n")          # other separators and order
    _commit_as_verb(judged, f"{TID}: x", str(vl.APPLIED))
    assert vl.operator_resolutions(judged, TID) == []


def test_a_resolution_that_leaves_the_committed_note_does_not_count(judged):
    f = _noted(judged)
    (judged / vl.APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, _row())
    _commit_as_verb(judged, f"{TID}: x", str(vl.APPLIED))
    assert vl.operator_resolutions(judged, TID) == []
    assert str(f.relative_to(judged)) in vl.uncounted_resolution_lines(judged)[0]


@pytest.mark.parametrize("rel,line", [
    (COSTS, '{"task":"T-1"}'), (str(vl.RECORDED), '{"verdict_id":"V-2"}'),
    (str(vl.APPLIED), '{"kind":"other"}'), (f"{vl.REPORT_DIR}/{TID}/AC1-x.md", "words"),
    (PROBES, f'{{"x":\r{INNER}\r}}')])
def test_a_run_end_commit_a_hook_changed_is_work_in_a_clone_too(judged, tmp_path, rel, line):
    _cost_row_dir(judged)
    old = _head(judged)
    _hook(judged, f"mkdir -p {Path(rel).parent}\n" + _shell_line(line, rel))
    assert vl.commit_run_end(TID, judged)["errors"][0].startswith(vl.COMMITTED_OTHER)
    for root in (judged, _clone(judged, tmp_path)):
        assert _between(root, old) == ([_head(judged)], "") and vl._JUDGE_IDENTITY in vl.producers(root, TID)


def _cost_row_dir(root):
    (root / COSTS).parent.mkdir(parents=True, exist_ok=True)
    _cost_row(root)


def test_the_local_mark_decides_nothing(judged):
    _probe(judged)
    old = _head(judged)
    sha = vl.commit_run_end(TID, judged)["commits"][0]
    _noted(judged)
    res = _resolve(judged)
    for m in (sha, res["commit"]):
        vl._append(vl.COMMIT_ERRORS, {"mismatch": m}, judged)
    assert sha not in _between(judged, old)[0] and vl._JUDGE_IDENTITY not in vl.producers(judged, TID)
    assert len(vl.operator_resolutions(judged, TID)) == 1


# ── P2: the commit cannot be read back ───────────────────────────────────────

@pytest.mark.parametrize("error", [
    OSError("gone"), subprocess.TimeoutExpired(["git", "rev-list"], 60), vl.HistoryUnreadable("no answer")])
@pytest.mark.parametrize("fails", ["_commits", "_changes"])
def test_a_failed_read_back_says_the_state_is_unknown(judged, monkeypatch, capsys, fails, error):
    _probe(judged)
    _noted(judged)
    real, on = vl._commit_rows_once, []
    ask = getattr(vl, fails)
    monkeypatch.setattr(vl, "_commit_rows_once", lambda *a, **kw: (real(*a, **kw), on.append(1))[0])
    monkeypatch.setattr(vl, fails, lambda *a: (_ for _ in ()).throw(error) if on else ask(*a))
    head = _head(judged)
    end = vl.commit_run_end(TID, judged)
    assert _head(judged) != head and end["commits"] == [] and end["errors"][0].startswith(vl.RUN_UNKNOWN)
    judge_cli._print_run_end({"run_end": end})
    err = capsys.readouterr().err
    assert vl.RUN_UNKNOWN in err and "NOT COMMITTED" not in err
    on.clear()
    res = _resolve(judged)
    assert res["resolved"] and res["commit_error"].startswith(vl.RUN_UNKNOWN)
    vl._print_uncommitted(res, TID)
    err = capsys.readouterr().err
    assert vl.RUN_UNKNOWN in err and "NOT COMMITTED" not in err


def test_an_unwritable_journal_changes_no_answer(judged, monkeypatch, tmp_path):
    f = _noted(judged)
    _hook(judged, f"echo x >> {f.relative_to(judged)}\ngit add {f.relative_to(judged)}\n")
    (judged / vl.COMMIT_ERRORS).mkdir(parents=True)
    assert "could not be written" in _resolve(judged)["commit_error"]
    assert vl.operator_resolutions(judged, TID) == []


# ── P3: another writer's rows between the check and the commit ───────────────

def test_whole_rows_appended_meanwhile_are_no_work(judged, tmp_path, monkeypatch):
    _cost_row_dir(judged)
    old = _head(judged)
    with monkeypatch.context() as m:
        _before_the_commit(m, lambda: _cost_row(judged))
        end = vl.commit_run_end(TID, judged)
    assert end == {"commits": [_head(judged)], "left": [], "errors": []}
    assert _git(judged, "show", f"HEAD:{COSTS}").count("\n") == 2 and not (judged / vl.COMMIT_ERRORS).exists()
    for root in (judged, _clone(judged, tmp_path)):
        assert _between(root, old) == ([], "") and vl._JUDGE_IDENTITY not in vl.producers(root, TID)


def test_a_half_written_row_is_not_taken_for_a_whole_one(judged, monkeypatch):
    _cost_row_dir(judged)
    _before_the_commit(monkeypatch, lambda: (judged / COSTS).open("a").write('{"half":'))
    assert vl.commit_run_end(TID, judged)["errors"][0].startswith(vl.COMMITTED_OTHER)
    assert _between(judged, _parent(judged))[0] == [_head(judged)]


# ── P4: a resolution that does not count is issued again ─────────────────────

@pytest.mark.parametrize("committed_note", [True, False])
def test_a_refused_commit_then_issued_again_counts(four, tmp_path, committed_note):
    _run(four, KindWorker(outcomes={"claude": "escalate"}))
    if committed_note:
        _commit(four, "T-1: note", str(_task_file(four).relative_to(four)), who="Op")
    h = _refusing_hook(four)
    r = _operator(four, "resolve-escalation")
    assert "NOT COMMITTED" in r.stderr and NOTE not in _task_file(four).read_text()
    h.unlink()
    r = _operator(four, "resolve-escalation")                     # the row is pending: the step is named
    step = f"Commit {vl.APPLIED}, then run the ledger audit again"          # round 10: that step and no other
    assert r.returncode == 1 and step in r.stderr and RESOLVE not in r.stderr
    line = vl.uncounted_resolution_lines(four)[0]
    assert "not committed" in line and step in line and RESOLVE not in line
    _commit(four, "T-1: by hand", str(vl.APPLIED), who="Op")
    line = vl.uncounted_resolution_lines(four)[0]
    assert "not made by the operator verb" in line and RESOLVE in line
    assert vl.operator_resolutions(four, TID) == [] and (committed_note or _stands(four))
    vid = next(r["id"] for r in vl._read(vl.VERDICTS, four) if r["outcome"] == vl.ESCALATE)
    r = _operator(four, "resolve-escalation")                     # round 7: only what the operator names
    assert r.returncode == 1 and f"--verdict-id {vid} " in r.stderr and "no review" not in r.stderr
    r = _operator(four, "resolve-escalation", "--verdict-id", vid)
    assert r.returncode == 0 and "NOT COMMITTED" not in r.stderr, r.stderr
    for root in (four, _clone(four, tmp_path)):
        assert len(vl.operator_resolutions(root, TID)) == 1 and vl.uncounted_resolution_lines(root) == []
    r = _operator(four, "resolve-escalation")                     # and there is nothing left to issue
    assert r.returncode == 1 and "nothing to resolve" in r.stderr


def test_a_voided_commit_is_issued_again(judged):
    f = _noted(judged)
    _escalated(judged)
    _hook(judged, f"echo x >> {f.relative_to(judged)}\ngit add {f.relative_to(judged)}\n")
    _resolve(judged)
    (judged / ".git/hooks/pre-commit").unlink()
    _git(judged, "checkout", "-q", "--", str(f.relative_to(judged)))
    assert _resolve(judged, verdict_ids=["V-x"])["commit"] and len(vl.operator_resolutions(judged, TID)) == 1


def test_nothing_is_issued_again_when_the_log_was_rewritten(judged):
    _noted(judged)
    _resolve(judged)
    p = judged / vl.APPLIED
    p.write_text(p.read_text().replace("seen", "edited"))
    _commit(judged, "rewrite", str(vl.APPLIED), who="Op")
    held = p.read_bytes()
    with pytest.raises(vl.VerdictRefused, match="append-only"):
        _resolve(judged)
    assert p.read_bytes() == held


def test_a_committed_note_beside_other_edits_is_refused_before_writing(judged):
    f = _noted(judged)
    f.write_text(f.read_text() + "unfinished\n")
    text = f.read_bytes()
    with pytest.raises(vl.VerdictRefused, match="other uncommitted changes"):
        _resolve(judged)
    assert f.read_bytes() == text and not (judged / vl.APPLIED).exists()
    _commit(judged, "T-1: finished", str(f.relative_to(judged)), who="Op")
    assert _resolve(judged)["commit"] and len(vl.operator_resolutions(judged, TID)) == 1


# ── P5: lines, fragments and occurrences ─────────────────────────────────────

def test_a_reader_splits_at_a_newline_only(tmp_path):
    (tmp_path / vl.APPLIED).parent.mkdir(parents=True)
    inner = vl._row_line(_row()).strip()
    for sep in ("\r", "\u2028", "\x85", "\x0c", "\x1e"):
        (tmp_path / vl.APPLIED).write_bytes(f'{{"x":{sep}{inner}{sep}}}\n{{"y":1}}\r\n'.encode())
        assert [r for r in vl._read(vl.APPLIED, tmp_path) if "kind" in r] == []
        assert {"y": 1} in vl._read(vl.APPLIED, tmp_path)
    p = tmp_path / "costs.jsonl"
    p.write_bytes(f'{{"x":\u2028{INNER}\u2028}}\n{INNER}\n\xff\n'.encode("latin-1", "replace"))
    recs, bad = review_cost.read_jsonl(p)
    assert len(recs) == 1 and 3 in bad


def test_an_unfinished_line_is_no_row_where_rows_are_validated():
    body = INNER.encode()
    assert vl._jsonl(body) == [] and len(vl._jsonl(body + b"\n" + body)) == 1
    assert "unfinished" in vl._foreign_row(vl.VISION_PROBES, body)
    assert "unfinished" in vl._foreign_row(vl.VISION_PROBES, body + b"\n" + body)


def test_a_copy_of_a_counted_row_is_named_while_it_is_pending(judged):
    _noted(judged)
    _resolve(judged)
    assert vl.uncounted_resolution_lines(judged) == []
    p = judged / vl.APPLIED
    p.write_bytes(p.read_bytes() * 2)
    lines = vl.uncounted_resolution_lines(judged)
    assert len(lines) == 1 and "not committed" in lines[0]
    _commit(judged, "by hand", str(vl.APPLIED), who="Op")         # settled by the row that counts
    assert vl.uncounted_resolution_lines(judged) == []


@pytest.mark.parametrize("fails", ["_applied_origins", "_tree_entry", "history_fault", "_not_the_verbs_commit"])
@pytest.mark.parametrize("error", [OSError("gone"), vl.HistoryUnreadable("no answer")])
def test_a_history_failure_during_the_audit_is_a_warning(judged, monkeypatch, fails, error):
    (judged / vl.APPLIED).parent.mkdir(parents=True, exist_ok=True)
    _add_rows(judged, _row())
    _commit(judged, f"{TID}: x", str(vl.APPLIED), who="Op")
    monkeypatch.setattr(vl, "operator_resolutions", lambda *a: [])
    monkeypatch.setattr(vl, fails, lambda *a: (_ for _ in ()).throw(error))
    lines = vl.uncounted_resolution_lines(judged)
    assert len(lines) == 1 and lines[0].startswith("WARN") and "unverifiable history" in lines[0]


# ── P6: content filters, no repository, pairing by id ────────────────────────

FILTERS = {
    "ident": lambda r: (r / ".gitattributes").write_text("*.md ident\n*.jsonl ident\n"),
    "clean": lambda r: ((r / ".gitattributes").write_text("*.md filter=up\n*.jsonl filter=up\n"),
                        _git(r, "config", "filter.up.clean", "tr a-z A-Z")),
}


@pytest.mark.parametrize("name", FILTERS)
def test_a_content_filter_is_refused_before_anything_is_written(judged, name):
    f = _noted(judged)
    f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n") + b"$Id: x$\r\n")
    _commit(judged, "T-1: text", str(f.relative_to(judged)), who="Op")
    text, head = f.read_bytes(), _head(judged)
    FILTERS[name](judged)
    with pytest.raises(vl.VerdictRefused, match="content filter"):
        _resolve(judged)
    assert f.read_bytes() == text and not (judged / vl.APPLIED).exists() and _head(judged) == head


@pytest.mark.parametrize("crlf", [None, "input", "true"])
def test_a_task_file_with_other_line_ends_is_committed_as_the_verb_writes_it(judged, tmp_path, crlf):
    """The verb writes newlines, which autocrlf stores as they are."""
    f = _noted(judged)
    if crlf:
        _git(judged, "config", "core.autocrlf", crlf)
    f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
    if not crlf:
        _commit(judged, "T-1: text", str(f.relative_to(judged)), who="Op")
    assert _resolve(judged)["commit"] and str(f.relative_to(judged)) in _files(judged)
    for root in (judged, _clone(judged, tmp_path)):
        assert len(vl.operator_resolutions(root, TID)) == 1


def test_a_filter_the_reason_text_meets_is_refused_too(judged):
    _noted(judged)
    (judged / ".gitattributes").write_text("*.jsonl ident\n")
    with pytest.raises(vl.VerdictRefused, match="content filter"):
        _resolve(judged, "see $Id: 1$")
    assert _resolve(judged, "seen")["commit"]


def test_a_filtered_run_end_log_is_left_and_named(judged):
    _probe(judged)
    FILTERS["clean"](judged)
    end = vl.commit_run_end(TID, judged)
    assert [x["path"] for x in end["left"]] == [PROBES] and "content filter" in end["left"][0]["why"]


def test_filters_are_found_in_a_project_below_the_top(below):
    _noted(below)
    (below / ".gitattributes").write_text(".context/reviews/*.jsonl filter=up\n")
    _git(below, "config", "filter.up.clean", "tr a-z A-Z")
    with pytest.raises(vl.VerdictRefused, match="content filter"):
        _resolve(below)


def test_two_verbs_run_without_a_repository(prod):
    _applied(prod)
    _noted(prod)
    _escalated(prod)
    (prod / ".git").rename(prod.parent / f"{prod.name}-git")
    for verb in ("release", "resolve-escalation"):
        r = _operator(prod, verb)
        assert r.returncode == 0 and "NOT COMMITTED" in r.stderr, r.stderr
    r = _operator(prod, "resolve-escalation")                     # round 7: nothing counts here, so it stands
    assert r.returncode == 1 and "--verdict-id V-x " in r.stderr


def test_paths_belong_to_the_commit_they_are_asked_for(judged, monkeypatch):
    old = _head(judged)
    _new(judged, f"{vl.REPORT_DIR}/{TID}/AC1-x.md")
    _commit(judged, f"{TID}: records", ".context/reviews", who="Some Reviewer")
    (judged / "work.txt").write_text("work\n")
    work = _commit(judged, f"{TID}: work", "work.txt")
    real = vl._commit_paths
    monkeypatch.setattr(vl, "_commit_paths", lambda *a, **kw: real(*a, **kw)[::-1])     # a list out of order
    assert _between(judged, old) == ([work], "")


def test_the_operator_identity_is_the_one_the_verb_commits_under():
    assert OP == vl._OPERATOR_IDENTITY and _resolution and _files
