"""T-5879 round 10c — the rows a verdict commit holds back.

AA1 a history read that fails while rows are held back is a named, journalled refusal; AA2 the advice for an
uncommitted row follows from what a commit of it would do now, not from the journal; AA3 held rows are seen
by every reader, are restored by the next holder of the ledger lock, and never leave a receipt without its
row, wherever the run is killed. Asked in the checkout and in a fresh clone.
"""
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from t3580_round2_test import _dispatch, rt  # noqa: E402
from test_t5879_run_end_and_operator_commits import (  # noqa: E402,F401
    TID, _git, _hook, _task_file, _verdict_row, hermetic_review_env, prod, repo, vl)
from test_t5879_round6_reported_as_counted import _everywhere  # noqa: E402
from test_t5879_round8_bound_to_the_criterion import _digests, _write, three  # noqa: E402,F401
from test_t5879_round10b_refused_rows import FIRST, _held_in, _on_disk, _record, _refused_once, _reword  # noqa: E402

LOGS = ((vl.VERDICTS, "id"), (vl.RECORDED, "verdict_id"))
NO_ANSWER = [vl.HistoryUnreadable("no answer"), OSError("no answer"), subprocess.TimeoutExpired("git", 1)]


def _append(root, vid, ac, worker):
    vl._append(vl.VERDICTS, _verdict_row(vid, ac, _digests(root)[ac], worker=worker), root)
    vl._append(vl.RECORDED, {"verdict_id": vid, "task": TID, "ac": ac, "ts": "t", "outcome": vl.ESCALATE}, root)


def _two(root):
    """V-old, left uncommitted by another worker, and V-new, whose worker is about to commit."""
    _append(root, "V-old", 1, "reviewer-old")
    _append(root, "V-new", 2, "reviewer-new")


def _commit_new(root):
    with vl._ledger_lock(root):
        return vl._commit_verdicts(root, [], "reviewer-new", "m", ids=["V-new"], task=TID, dispatch_id="d")


def _raw(root):
    """The ids in the two files themselves."""
    return [[r[key] for r in vl._jsonl((root / rel).read_bytes())] for rel, key in LOGS]


def _held_files(root):
    return [p for rel, _key in LOGS if (p := vl._held_file(root / rel)).exists()]


def _advice(root, vid):
    row, = [r for r in vl.load_ledger(root).pending if r["id"] == vid]
    return vl._uncommitted_why(root, row).rpartition(" — ")[2]


def _discard_only(vid):
    return f'an operator discards it: fw reviewer verdict discard {vid} --reason "…"'


# ── AA1: no answer from git while rows are held back ─────────────────────────

@pytest.mark.parametrize("error", NO_ANSWER, ids=lambda e: type(e).__name__)
def test_a_failure_while_rows_are_held_is_a_journalled_refusal(three, monkeypatch, error):
    _two(three)
    head = _git(three, "rev-parse", "HEAD")

    def fail(*a, **kw):
        assert _held_files(three)
        raise error
    monkeypatch.setattr(vl, "_commit_rows", fail)
    sha, err = _commit_new(three)
    assert sha == "" and type(error).__name__ in err
    assert vl.commit_error_for(three, "V-new") == err and vl.commit_error_for(three, "V-old") == ""
    assert _git(three, "rev-parse", "HEAD") == head and not _held_files(three)
    assert [sorted(ids) for ids in _raw(three)] == [["V-new", "V-old"]] * 2


def test_git_is_not_asked_for_the_rows_again_once_they_were_checked(three, monkeypatch):
    """Every further question would fail."""
    _two(three)
    real, asked = vl._pending_lines, []

    def once(root, rel):
        asked.append(rel)
        if asked.count(rel) > 1:
            raise vl.HistoryUnreadable("no answer")
        return real(root, rel)
    monkeypatch.setattr(vl, "_pending_lines", once)
    sha, err = _commit_new(three)
    assert sha and not err and sorted(asked) == sorted(rel for rel, _key in LOGS)
    assert _held_in(three, vl.VERDICTS) == ["V-new"]


def test_rows_that_cannot_be_held_are_not_committed(three, monkeypatch):
    _two(three)

    def full(*a, **kw):
        raise OSError("disk full")
    monkeypatch.setattr(vl, "_swap", full)
    sha, err = _commit_new(three)
    assert sha == "" and "OSError" in err and vl.commit_error_for(three, "V-new") == err
    assert _held_in(three, vl.VERDICTS) == [] and _raw(three) == [["V-old", "V-new"]] * 2


def test_when_head_does_not_answer_either_the_state_is_unknown_and_journalled(three, monkeypatch):
    _two(three)

    def fail(*a, **kw):
        raise vl.HistoryUnreadable("no answer")
    monkeypatch.setattr(vl, "_commit_rows", fail)
    monkeypatch.setattr(vl, "_commit_holding", fail)
    sha, err = _commit_new(three)
    assert sha == "" and err.startswith(vl.COMMIT_UNKNOWN) and vl.commit_error_for(three, "V-new") == err


def test_the_caller_is_told_that_the_row_is_there(prod, monkeypatch):
    """So that it does not record a second one."""
    old = _refused_once(prod)
    _dispatch(prod, "rv-2")

    def fail(*a, **kw):
        raise vl.HistoryUnreadable("no answer")
    monkeypatch.setattr(vl, "_commit_rows", fail)
    said = _record(prod, "rv-2")
    ids, receipts = _on_disk(prod)
    new, = set(ids) - {old}
    assert f"verdict {new} appended but NOT committed" in said and sorted(ids) == sorted(receipts)


# ── AA2: the advice is what holds now ────────────────────────────────────────

def test_a_text_that_changed_after_a_failed_commit_leaves_only_the_discard(prod, tmp_path):
    """The journal knows only git's error. The advice is followed to the end."""
    _dispatch(prod, "rv-1")
    _hook(prod, "echo hook says no >&2; exit 1\n")
    assert "hook says no" in _record(prod, "rv-1")
    rt.finish(prod, "rv-1")
    (prod / ".git/hooks/pre-commit").unlink()
    (old,), _receipts = _on_disk(prod)
    assert _advice(prod, old) == f"its worker commits it, or {_discard_only(old)}"
    _reword(prod)
    _dispatch(prod, "rv-2")
    new = _record(prod, "rv-2")["id"]
    assert _held_in(prod, vl.VERDICTS) == [new]
    assert "hook says no" in vl.commit_error_for(prod, old) and _advice(prod, old) == _discard_only(old)
    line, = [ln for ln in vl.audit(prod)[1] if ln.startswith(f"FAIL {old}")]
    assert _discard_only(old) in line and "commits it, or" not in line
    vl.discard(old, reason="judged again", root=prod, i_am_human=True)
    for r in _everywhere(prod, tmp_path):
        led = vl.load_ledger(r)
        assert (led.faults, led.missing, led.pending) == ([], [], [])


def test_a_text_that_is_back_can_be_committed_by_its_worker(prod):
    old = _refused_once(prod)
    assert _advice(prod, old) == _discard_only(old)
    _write(prod, _task_file(prod).read_text().replace(FIRST + "Now ", FIRST, 1))
    assert _advice(prod, old) == f"its worker commits it, or {_discard_only(old)}"


@pytest.mark.parametrize("error", NO_ANSWER, ids=lambda e: type(e).__name__)
def test_without_an_answer_from_git_only_the_discard_is_named(three, monkeypatch, error):
    _two(three)
    row = vl.load_ledger(three).pending[0]

    def fail(*a):
        raise error
    monkeypatch.setattr(vl, "_not_as_judged", fail)
    why = vl._uncommitted_why(three, row)
    assert why.endswith(f" — {_discard_only('V-old')}") and "could not be read" in why


def test_the_refusal_to_acknowledge_gives_the_same_advice(three, monkeypatch):
    _two(three)
    monkeypatch.setattr(vl, "_completed_task", lambda *a: True)
    row = vl.load_ledger(three).pending[0]
    with pytest.raises(vl.VerdictRefused) as e:
        vl.acknowledge("V-old", fixed_by="T-2", reason="x", root=three)
    assert vl._uncommitted_why(three, row) in str(e.value)


# ── AA3: wherever the run is killed ──────────────────────────────────────────

def _killed(root, at):
    """`_commit_new` in a process of its own that is killed: at its commit, or before or after the nth
    replacement of a file, or before a held file is removed."""
    pid = os.fork()
    if pid:
        _pid, status = os.waitpid(pid, 0)
        assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
        return

    def die(*a, **kw):
        os.kill(os.getpid(), signal.SIGKILL)
    try:
        when, n = at
        if when == "commit":
            vl._commit_rows_once = die
        elif when == "unlink":
            real, count = Path.unlink, [0]

            def unlink(self, *a, **kw):
                if self.name.endswith(".held"):
                    count[0] += 1
                    if count[0] == n:
                        die()
                return real(self, *a, **kw)
            Path.unlink = unlink
        else:
            real, count = vl.os.replace, [0]

            def replace(src, dst):
                if Path(dst).name.startswith(("verdicts.jsonl", "recorded.jsonl")):
                    count[0] += 1
                    if (when, count[0]) == ("before", n):
                        die()
                    real(src, dst)
                    if (when, count[0]) == ("after", n):
                        die()
                else:
                    real(src, dst)
            vl.os.replace = replace
        _commit_new(root)
    finally:
        os._exit(1)


#: Four replacements hold the two rows back, two restore them; then each held file is removed.
POINTS = [("commit", 0), *((w, n) for n in range(1, 7) for w in ("before", "after")), ("unlink", 1), ("unlink", 2)]


@pytest.mark.parametrize("at", POINTS, ids=lambda at: f"{at[0]}-{at[1]}")
def test_a_killed_run_loses_no_row(three, tmp_path, at):
    _two(three)
    _killed(three, at)
    rows, receipts = _raw(three)
    assert set(receipts) <= set(rows)                       # in the files themselves
    # seen before anything is restored
    left = _held_files(three)
    assert [sorted(ids) for ids in _on_disk(three)] == [["V-new", "V-old"]] * 2
    led = vl.load_ledger(three)
    assert (led.faults, led.missing, led.torn) == ([], [], []) and "V-old" in [r["id"] for r in led.pending]
    _code, said = vl.audit(three)
    assert [ln for ln in said if "V-old" in ln and "FAIL" in ln]
    assert _held_files(three) == left                       # a reader restores nothing
    # whoever takes the lock next restores
    with vl._ledger_lock(three):
        assert not _held_files(three) and [sorted(ids) for ids in _raw(three)] == [["V-new", "V-old"]] * 2
    vl.discard("V-old", reason="judged again", root=three, i_am_human=True)
    with vl._ledger_lock(three):
        pass
    assert _raw(three)[0] == ["V-new"]                      # it does not come back
    if not _held_in(three, vl.VERDICTS):
        assert _commit_new(three)[1] == ""
    for r in _everywhere(three, tmp_path):
        led = vl.load_ledger(r)
        assert (led.faults, led.torn, led.pending) == ([], [], [])
        assert [r["id"] for r, _intro in led.committed] == ["V-new"]


def test_discard_finds_a_row_of_a_killed_run(three):
    """It is the first to take the lock."""
    _two(three)
    _killed(three, ("commit", 0))
    assert _raw(three) == [["V-new"]] * 2
    vl.discard("V-old", reason="judged again", root=three, i_am_human=True)
    assert _raw(three)[0] == ["V-new"] and not _held_files(three)
    assert vl.load_ledger(three).missing == []


def test_an_append_restores_the_rows_of_a_killed_run(three):
    _two(three)
    _killed(three, ("commit", 0))
    _append(three, "V-next", 3, "reviewer-next")
    assert [sorted(ids) for ids in _raw(three)] == [["V-new", "V-next", "V-old"]] * 2 and not _held_files(three)


def test_the_commit_restores_without_the_lock_being_taken_anew(three):
    _two(three)
    with vl._ledger_lock(three):
        _killed_files(three)
        sha, err = vl._commit_verdicts(three, [], "reviewer-new", "m", ids=["V-new"], task=TID, dispatch_id="d")
    assert sha and not err and not _held_files(three)
    assert _raw(three) == [["V-new", "V-old"]] * 2


def _killed_files(root):
    """The files as they stand while V-old is held back."""
    files = [root / rel for rel, _key in LOGS]
    files += [vl._held_file(p) for p in files]
    rows = {rel: {i: raw for i, raw, r in vl._pending_lines(root, rel) if r[key] == "V-old"} for rel, key in LOGS}
    with vl._held_back(root, rows):
        left = [p.read_bytes() for p in files]
    for p, body in zip(files, left):
        p.write_bytes(body)


def test_a_nested_lock_does_not_restore_while_the_commit_is_made(three, monkeypatch):
    """The commit's own journal and refusals are written under the same lock."""
    _two(three)
    real, seen = vl._commit_rows_once, []

    def once(root, *a, **kw):
        vl._append(vl.COMMIT_ERRORS, {"ts": "t", "verdict_ids": [], "error": "x"}, root)
        led = vl.load_ledger(root)
        seen.append((_raw(root), [r["id"] for r in led.pending], led.missing))
        return real(root, *a, **kw)
    monkeypatch.setattr(vl, "_commit_rows_once", once)
    assert _commit_new(three)[1] == "" and _held_in(three, vl.VERDICTS) == ["V-new"]
    assert seen == [([["V-new"]] * 2, ["V-new", "V-old"], [])]


def test_held_rows_stand_where_no_commit_takes_them_along(three):
    _two(three)
    assert {vl._held_file(three / rel).parent for rel, _key in LOGS} == {three / ".context/locks"}


def test_a_line_that_was_cut_off_keeps_the_restored_rows_whole(three):
    """The log does not end with a line end."""
    _two(three)
    _killed(three, ("commit", 0))
    with (three / vl.VERDICTS).open("ab") as fh:
        fh.write(b'{"id": "V-cu')
    assert _on_disk(three)[0] == ["V-new", "V-old"]
    with vl._ledger_lock(three):
        assert _raw(three)[0] == ["V-new", "V-old"]
