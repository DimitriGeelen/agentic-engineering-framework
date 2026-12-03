"""T-5480 — an operator's mention mark lets a criterion that only MENTIONS a risk keyword be
reviewer-judged (inception T-5479, GO option C, operator 2026-12-03). Modelled on
test_t5235_recorded_ruling.py. tmp_path roots only: this repo's real ledgers are never written."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import delegation_widening as dw  # noqa: E402
from lib import mention_mark as mm  # noqa: E402
from lib import shell_write_scan as sws  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.delegation import (OPERATOR_ONLY, REVIEWER_JUDGES, classify,  # noqa: E402
                            human_criteria, risk_hit)
from lib.reviewer import judge_cli  # noqa: E402

from test_t3579_verdict_ledger import (  # noqa: E402,F401  (fixtures + autouse)
    TASK, WORLD, TIER0, TASTE, _rec, _task, _lines, _humans, _text, _worker_attributed_reviewer,
    hermetic_review_env, root,
)

HOOK = ROOT / "agents" / "context" / "check-human-ac-tick.py"
# A render check that only mentions Tier 0 (T-2102 shape)
MENTION = ("- [ ] [REVIEW] The pending Tier 0 section on the approvals page reads clearly\n"
           "  **Steps:**\n  1. Open the page\n  **Expected:** the layout is tidy\n"
           "  **If not:** note it\n")
# A palette check that only mentions sovereignty (T-2025 shape)
SOV_MENTION = ("- [ ] [REVIEW] The sovereignty affordances keep a calm tone on the dark palette\n"
               "  **Steps:**\n  1. Look\n  **Expected:** calm\n  **If not:** note it\n")
# Mentions Tier 0, AND asks for a sovereignty act: a mark of the first hit leaves the second
TWO = ("- [ ] [REVIEW] The Tier 0 section reads clearly, then run fw bvp confirm on it\n"
       "  **Steps:**\n  1. Look\n  **Expected:** tidy\n  **If not:** note it\n")
MARKED = ("- [ ] [REVIEW] [OPERATOR] The Tier 0 section reads clearly\n"
          "  **Steps:**\n  1. Look\n  **Expected:** tidy\n  **If not:** note it\n")


@pytest.fixture()
def operator(monkeypatch):
    monkeypatch.delenv("CLAUDECODE", raising=False)
    monkeypatch.delenv("AI_AGENT", raising=False)


def _crit(root, ac=1):
    return next(c for c in human_criteria(_text(root)) if c.index == ac)


def _mark(root, ac=1, keyword="Tier 0", note="a section name on the page, not an approval"):
    return mm.record(root, TASK, ac, keyword, note)


def _judged(root):
    f = next((root / ".tasks" / "active").glob(f"{TASK}-*.md"))
    data = {"path": f, "text": f.read_text(), "frontmatter": {"id": TASK}}
    return judge_cli._partition(data, root, TASK)


# ── the verb and the ledger ──────────────────────────────────────────────────

def test_record_writes_an_append_only_row_bound_to_digest_and_hit(root, operator):
    _task(root, MENTION + SOV_MENTION)
    r1 = _mark(root)
    r2 = _mark(root, ac=2, keyword="sovereignty", note="a word in the label")
    assert _lines(root, mm.MARKS) == [r1, r2]
    assert r1["id"].startswith("MM-") and r1["task"] == TASK and r1["ac"] == 1
    assert r1["ac_digest"] == vl.criterion_digest(_crit(root))
    assert (r1["keyword"], r1["class"]) == ("Tier 0", "tier0-or-bypass")
    assert (r2["keyword"], r2["class"]) == ("sovereignty", "sovereignty-field")


@pytest.mark.parametrize("env", [{"CLAUDECODE": "1"}, {"AI_AGENT": "codex"}])
def test_record_refused_under_agent_control_even_with_i_am_human(root, monkeypatch, env):
    _task(root, MENTION)
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    args = ["record", TASK, "--ac", "1", "--keyword", "Tier 0", "--note", "x"]
    assert mm.main(args) == 2
    assert mm.main(args + ["--i-am-human"]) == 2
    assert not (root / mm.MARKS).exists()
    assert mm.main(args + ["--dry-run"]) == 0          # a dry run writes nothing
    assert not (root / mm.MARKS).exists()


def test_record_refuses_wrong_keyword_no_hit_and_operator_marked(root, operator):
    _task(root, MENTION + TASTE + MARKED)
    with pytest.raises(mm.Refused, match="not 'tier 0'"):
        _mark(root, keyword="tier 0")
    with pytest.raises(mm.Refused, match="no risk keyword"):
        _mark(root, ac=2)
    with pytest.raises(mm.Refused, match=r"\[OPERATOR\]"):
        _mark(root, ac=3)
    with pytest.raises(mm.Refused, match="no Human criterion 9"):
        _mark(root, ac=9)
    assert not (root / mm.MARKS).exists()


@pytest.mark.parametrize("cmd", [
    "bin/fw reviewer mention record T-1 --ac 1 --keyword 'Tier 0' --note x",
    "bin/fw reviewer mention record T-1 --ac 1 --keyword 'Tier 0' --note x --i-am-human",
    "env -u CLAUDECODE bin/fw reviewer mention record T-1 --ac 1 --keyword x --note x",
    "python3 lib/mention_mark.py record T-1 --ac 1 --keyword x --note x",
    "python3 -m lib.mention_mark record T-1 --ac 1 --keyword x --note x",
    "echo '{}' >> .context/reviews/mention-marks.jsonl",
    "sed -i 's/a/b/' .context/reviews/mention-marks.jsonl",
    "cp /tmp/x .context/reviews/mention-marks.jsonl",
])
def test_bash_text_gate_refuses_agent_writes_to_the_ledger(cmd):
    assert sws.scan(cmd, cwd=str(ROOT), project_root=str(ROOT)), cmd


@pytest.mark.parametrize("cmd", [
    "bin/fw reviewer mention record --help",
    "bin/fw reviewer mention record T-1 --ac 1 --keyword x --note x --dry-run",
    "bin/fw reviewer mention list",
    "bin/fw reviewer mention candidates --task T-1",
    "cat .context/reviews/mention-marks.jsonl",
])
def test_bash_text_gate_passes_reads_help_and_dry_run(cmd):
    assert not sws.scan(cmd, cwd=str(ROOT), project_root=str(ROOT)), cmd


@pytest.mark.parametrize("tool", ["Write", "Edit"])
def test_write_edit_guard_refuses_the_ledger(tool):
    env = {k: v for k, v in os.environ.items()
           if k not in ("CLAUDECODE", "AI_AGENT", "FW_ALLOW_HUMAN_AC_TICK")}
    env["CLAUDECODE"] = "1"
    path = "/tmp/proj/.context/reviews/mention-marks.jsonl"
    ti = {"file_path": path, "content": "{}\n"} if tool == "Write" else \
        {"file_path": path, "old_string": "a", "new_string": "b"}
    p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(
        {"tool_name": tool, "tool_input": ti}), capture_output=True, text=True, env=env)
    assert p.returncode == 2 and "mention-marks.jsonl" in p.stderr


# ── the classifier, through the one decision point ──────────────────────────

@pytest.mark.parametrize("body,kw,cls", [(MENTION, "Tier 0", "tier0-or-bypass"),
                                         (SOV_MENTION, "sovereignty", "sovereignty-field")])
def test_mark_lifts_a_mention_only_criterion_to_reviewer_judged(root, operator, body, kw, cls):
    _task(root, body)
    c = _crit(root)
    assert classify(c).cls == cls and classify(c).delegation_class == OPERATOR_ONLY
    assert risk_hit(c) == (cls, kw)
    assert dw.active_widening(root, TASK, _text(root), c) == (None, "")
    row = _mark(root, keyword=kw)
    w, why = dw.active_widening(root, TASK, _text(root), c)
    assert why == "" and w["id"] == row["id"] and w["kind"] == "mention"
    assert dw.widened_note(w) == f"mention mark ({row['id']})"
    judged, operator_only = _judged(root)
    assert [j["ac_index"] for j in judged] == [1] and operator_only == []
    assert judged[0]["widened"]["kind"] == "mention"
    brief = judge_cli._build_brief(TASK, judged)
    assert row["id"] in brief and "only mentioned" in brief and "**Measured:**" not in brief
    assert classify(c).delegation_class == OPERATOR_ONLY   # the classifier itself is unchanged


def test_mark_voided_by_an_edit_to_the_criterion(root, operator):
    f = _task(root, MENTION)
    _mark(root)
    f.write_text(f.read_text().replace("reads clearly", "reads clearly at 1024px"))
    w, why = dw.active_widening(root, TASK, _text(root), _crit(root))
    assert w is None and "edited since" in why and "mention mark MM-" in why
    judged, operator_only = _judged(root)
    assert judged == [] and len(operator_only) == 1


def test_a_second_risk_keyword_keeps_it_operator_only(root, operator):
    _task(root, TWO)
    c = _crit(root)
    assert risk_hit(c) == ("tier0-or-bypass", "Tier 0")
    row = _mark(root)
    w, why = dw.active_widening(root, TASK, _text(root), c)
    assert w is None and row["id"] in why and "sovereignty-field" in why
    judged, operator_only = _judged(root)
    assert judged == [] and len(operator_only) == 1


def test_operator_marked_is_never_affected(root, operator):
    _task(root, MARKED)
    c = _crit(root)
    (root / ".context" / "reviews").mkdir(parents=True, exist_ok=True)
    (root / mm.MARKS).write_text(json.dumps(
        {"ts": "2026-12-03T00:00:00Z", "id": "MM-0000aaaa", "task": TASK, "ac": 1,
         "ac_digest": vl.criterion_digest(c), "keyword": "Tier 0", "class": "tier0-or-bypass",
         "note": "x", "by": "op"}) + "\n")
    w, why = dw.active_widening(root, TASK, _text(root), c)
    assert w is None and "[OPERATOR]" in why
    assert classify(c).cls == "operator-marked"


def test_agent_override_wrong_keyword_or_malformed_rows_never_apply(root, operator):
    _task(root, MENTION)
    row = _mark(root)
    p = root / mm.MARKS
    p.write_text(json.dumps({**row, "id": "MM-0000beef", "by": "agent-override"}) + "\n")
    w, why = dw.active_widening(root, TASK, _text(root), _crit(root))
    assert w is None and "agent control" in why
    p.write_text(json.dumps({**row, "keyword": "pending"}) + "\n")
    w, why = dw.active_widening(root, TASK, _text(root), _crit(root))
    assert w is None and "the hit that fires is 'Tier 0'" in why
    p.write_text(json.dumps(row) + "\nnot json\n")
    w, why = dw.active_widening(root, TASK, _text(root), _crit(root))
    assert w is None and "not JSON" in why
    p.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n")
    assert dw.active_widening(root, TASK, _text(root), _crit(root))[0] is None


def test_ledger_is_append_only_against_its_committed_version(root, operator):
    _task(root, MENTION)
    row = _mark(root)
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=o", "-c",
                    "user.email=o@x", "commit", "-qm", "x"], cwd=root, check=True)
    assert dw.active_widening(root, TASK, _text(root), _crit(root))[0]["id"] == row["id"]
    (root / mm.MARKS).write_text(json.dumps({**row, "note": "changed"}) + "\n")
    w, why = dw.active_widening(root, TASK, _text(root), _crit(root))
    assert w is None and "append-only" in why


@pytest.mark.parametrize("body", [MENTION, SOV_MENTION, TWO, MARKED, TIER0, WORLD, TASTE])
def test_no_mark_means_classification_unchanged(root, operator, body):
    _task(root, body)
    c = _crit(root)
    before = classify(c)
    before_w = dw.active_widening(root, TASK, _text(root), c)
    # a ledger that names only another task changes nothing either
    (root / ".context" / "reviews").mkdir(parents=True, exist_ok=True)
    (root / mm.MARKS).write_text(json.dumps(
        {"ts": "2026-12-03T00:00:00Z", "id": "MM-0000cccc", "task": "T-1", "ac": 1,
         "ac_digest": "0" * 12, "keyword": "Tier 0", "class": "tier0-or-bypass",
         "note": "x", "by": "op"}) + "\n")
    assert classify(c) == before
    assert dw.active_widening(root, TASK, _text(root), c) == before_w


def test_delegate_report_names_the_mark(root, operator, monkeypatch):
    _task(root, MENTION)
    row = _mark(root)
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    from lib import delegation_cli  # noqa: PLC0415
    c = _crit(root)
    rows = [(c, classify(c))]
    wid = delegation_cli._widenings(TASK, _text(root), rows)
    entry = delegation_cli._refused_entry(c, rows[0][1], wid.get(1))
    assert entry["delegation_class"] == REVIEWER_JUDGES
    assert entry["mention_marked"] == row["id"] and "mention mark (MM-" in entry["reason"]


def test_green_records_and_applies_only_while_the_mark_is_valid(root, operator):
    f = _task(root, MENTION)
    with pytest.raises(vl.VerdictRefused, match="only the operator"):
        _rec(root)
    row = _mark(root)
    rec = _rec(root)
    assert rec["widened_by"] == row["id"]
    res = vl.apply(TASK, root)
    assert [t["verdict_id"] for t in res["ticked"]] == [rec["id"]]
    assert _humans(f)[0].ticked and f"mention mark ({row['id']})" in f.read_text()
    again = vl.apply(TASK, root)
    assert again["ticked"] == [] and again["recited"] == [] and again["withdrawn"] == []
    (root / mm.MARKS).write_text((root / mm.MARKS).read_text() + "torn\n")
    res = vl.apply(TASK, root)
    assert res["withdrawn"] and not _humans(f)[0].ticked


def test_candidates_list_shows_the_hit_in_context(root, operator, capsys, monkeypatch):
    _task(root, MENTION + TWO + TASTE)
    (root / ".context" / "working").mkdir(parents=True, exist_ok=True)
    (root / ".context" / "working" / "watchtower.url").write_text("http://192.168.10.107:3000\n")
    rows = mm.candidates(root)
    assert [(r["ac"], r["keyword"], r["lifts"]) for r in rows] == [(1, "Tier 0", True),
                                                                   (2, "Tier 0", False)]
    assert ">>Tier 0<<" in rows[0]["context"] and "approvals page" in rows[0]["context"]
    assert rows[0]["url"] == f"http://192.168.10.107:3000/review/{TASK}"
    assert "sovereignty-field" in rows[1]["remains"]
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    assert mm.main(["candidates", "--task", TASK]) == 0
    out = capsys.readouterr().out
    assert "hit 'Tier 0'" in out and "a mark would lift it" in out and "/review/T-9100" in out
    assert not (root / mm.MARKS).exists()          # read-only
    _mark(root)
    assert mm.candidates(root, TASK)[0]["marked"].startswith("MM-")
