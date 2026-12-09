"""T-5654 (832's T-1565): `ack T-XXX --ac N --commit <sha>` records the operator's tick
against criterion N's text AS OF <sha>.

832's commit held the operator's Watchtower tick together with an agent edit of the
criterion's Steps block. The audit keys a tick on title AND body, and the criterion was
later replaced, so plain `ack` (reads the current text) could never produce the key the
audit computes for that commit. The --commit form reads the historical text, refuses
unless that commit really ticks box N, and is exactly as operator-only as `ack`.

Everything runs in a throwaway git repo; the real ledgers are never touched.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parents[2] / "lib"
sys.path.insert(0, str(LIB))
import human_ac_ticks as hat  # noqa: E402

TID = "T-9654"
REL = f".tasks/active/{TID}-x.md"
OTHER = "[REVIEW] The operator approves the wording\n  **Steps:** read it\n"


def crit(step):
    return f"[REVIEW] The operator approves the design\n  **Steps:**\n  1. {step}\n"


def body(a, b, step="open the page"):
    return (f"---\nid: {TID}\n---\n## Acceptance Criteria\n### Agent\n- [x] built\n"
            f"### Human\n- [{a}] {crit(step)}- [{b}] {OTHER}## Verification\n")


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          text=True).stdout.strip()


def commit(root, text, msg, rel=REL):
    f = root / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", msg)
    return git(root, "rev-parse", "HEAD")


def ack(root, *args, agent=False, human_flag=False):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "AI_AGENT")}
    env["PROJECT_ROOT"] = str(root)
    if agent:
        env["CLAUDECODE"] = "1"
    argv = [sys.executable, str(LIB / "human_ac_ticks.py"), "ack", TID, *args]
    if human_flag:
        argv.append("--i-am-human")
    return subprocess.run(argv, env=env, capture_output=True, text=True, cwd=root)


def rows(root):
    p = root / hat.LEDGER
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def fails(root):
    rc, lines = hat.audit(root, since="2000-01-01")
    return rc, [ln for ln in lines if ln.startswith("FAIL")], lines


def tick_of(root):
    """The fixture's tick + edit commit (HEAD~1)."""
    return git(root, "rev-parse", "HEAD~1")


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "op@example.invalid")
    git(tmp_path, "config", "user.name", "Op")
    commit(tmp_path, body(" ", " "), f"{TID}: created")
    # the 832 shape: one commit ticks box 1 AND edits step 1 of its Steps block
    commit(tmp_path, body("x", " ", step="open the NEW page"), f"{TID}: tick + edit")
    # ...and the criterion is later replaced, so the current text no longer has it
    commit(tmp_path, body("x", " ", step="something else entirely"), f"{TID}: replaced")
    return tmp_path


def test_the_tick_fails_and_plain_ack_cannot_fix_it(repo):
    rc, f, _ = fails(repo)
    assert rc == 2 and len(f) == 1 and tick_of(repo)[:10] in f[0]
    r = ack(repo, "--ac", "1")
    assert r.returncode == 0, r.stderr
    rc, f, _ = fails(repo)
    assert rc == 2 and len(f) == 1, "plain ack keys on the CURRENT text, not the ticked one"


def test_ack_at_commit_records_the_historical_text_and_audit_passes(repo):
    r = ack(repo, "--ac", "1", "--commit", tick_of(repo)[:9])
    assert r.returncode == 0, r.stderr
    (row,) = rows(repo)
    assert row["commit"] == tick_of(repo)
    assert row["via"] == "operator-ack" and row["task"] == TID
    assert "open the NEW page" in row["criterion"]
    key = hat.boxes(hat._human_section(git(repo, "show", f"{tick_of(repo)}:{REL}")))[0][0]
    assert key.endswith("1. open the NEW page")  # the Steps block is part of the key
    assert row["digest"] == hat.key_digest(TID, key)
    rc, f, lines = fails(repo)
    assert (rc, f) == (0, []), lines


def test_fail_hint_names_the_commit_form(repo):
    _, f, _ = fails(repo)
    assert f"--commit {tick_of(repo)[:12]}" in f[0]


@pytest.mark.parametrize("what", ["unknown", "not-ticking", "box-open"])
def test_refusals_write_nothing(repo, what):
    replaced = git(repo, "rev-parse", "HEAD")
    sha, ac = {"unknown": ("deadbeefdeadbeef", "1"),
               "not-ticking": (replaced, "1"),      # box 1 already ticked in its parent
               "box-open": (tick_of(repo), "2")}[what]  # box 2 is not ticked there
    r = ack(repo, "--ac", ac, "--commit", sha)
    assert r.returncode != 0 and "REFUSED" in r.stderr, (r.stdout, r.stderr)
    assert rows(repo) == []


def test_criterion_number_out_of_range_refused(repo):
    r = ack(repo, "--ac", "7", "--commit", tick_of(repo))
    assert r.returncode != 0 and rows(repo) == []


def test_agent_refused_exactly_like_ack(repo):
    r = ack(repo, "--ac", "1", "--commit", tick_of(repo), agent=True)
    assert r.returncode == 2 and "REFUSED" in r.stderr
    plain = ack(repo, "--ac", "1", agent=True)
    assert plain.returncode == 2
    assert rows(repo) == []


def test_agent_override_parity_with_ack(repo):
    # whatever ack does with --i-am-human under agent control, --commit does the same
    plain = ack(repo, "--ac", "1", agent=True, human_flag=True)
    at = ack(repo, "--ac", "1", "--commit", tick_of(repo), agent=True, human_flag=True)
    assert plain.returncode == at.returncode
    assert [r["by"] for r in rows(repo)] in ([], ["agent-override", "agent-override"])


def test_tick_made_while_the_file_moves_to_completed(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "op@example.invalid")
    git(tmp_path, "config", "user.name", "Op")
    commit(tmp_path, body(" ", " "), f"{TID}: created")
    (tmp_path / REL).unlink()
    sha = commit(tmp_path, body("x", " ", step="edited"), f"{TID}: close",
                 rel=f".tasks/completed/{TID}-x.md")
    assert fails(tmp_path)[0] == 2
    r = ack(tmp_path, "--ac", "1", "--commit", sha)
    assert r.returncode == 0, r.stderr
    rc, f, lines = fails(tmp_path)
    assert (rc, f) == (0, []), lines
