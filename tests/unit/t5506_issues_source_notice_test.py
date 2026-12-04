"""T-5506 (T-5007 GO): sync records a relayed issue's source project; at fixed / released AEF
tells that project once per stage over the sidecar.

In-process. GitHub (`_gh`) and the sidecar (`_sidecar_send`, `_peer_known`) are stubbed: these
tests never reach GitHub and never send a real sidecar message.
"""
import argparse
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import issues  # noqa: E402


@pytest.fixture
def env(tmp_path, monkeypatch):
    led = tmp_path / "issues"
    monkeypatch.setenv("FW_ISSUES_DIR", str(led))
    monkeypatch.setenv("FW_ISSUES_REPO", "o/r")

    def no_github(*a, **k):
        raise AssertionError(f"GitHub called in a test: {a}")

    monkeypatch.setattr(issues, "_gh", no_github)
    monkeypatch.setattr(issues, "_task_slugs", lambda: [])
    monkeypatch.setattr(issues, "_settle_replies", lambda *a, **k: [])
    monkeypatch.setattr(issues, "_pr_process", lambda *a, **k: [])
    monkeypatch.setattr(issues, "_sweep", lambda *a, **k: None)
    monkeypatch.setattr(issues, "_be_tag", lambda c: "v1.9.0-be.97" if c else "")
    sent = []
    monkeypatch.setattr(issues, "_sidecar_send",
                        lambda to, body, conv: (sent.append((to, body, conv)) or (True, "HUB_ACCEPTED")))
    peers = {"010-termlink"}
    monkeypatch.setattr(issues, "_peer_known", lambda name: name in peers)
    return led, sent, peers


def _rows(p: Path) -> list:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _sync(monkeypatch, open_issues, dry_run=False):
    monkeypatch.setattr(issues, "_list_open_issues", lambda: open_issues)
    return issues.cmd_sync(argparse.Namespace(dry_run=dry_run))


def _relay_body(src: str) -> str:
    return issues.relay_issue(src, "bug", "fw upgrade fails", "It fails.\n")["body"]


# ── parsing ──────────────────────────────────────────────────────────────────

def test_parser_reads_the_line_the_relay_writes():
    assert issues.relay_source(_relay_body("010-termlink")) == "010-termlink"


def test_parser_absent_or_malformed_line():
    assert issues.relay_source("Plain body.\nsource project: x") == ""   # not the first line
    assert issues.relay_source("") == ""
    assert issues.relay_source("source project: bad name; rm -rf") == ""
    assert issues.relay_source("source project: ../etc") == ""


# ── intake ───────────────────────────────────────────────────────────────────

def _issue(n, author, body):
    return {"number": n, "title": "fw upgrade fails", "body": body, "author": {"login": author},
            "labels": [], "comments": []}


def test_sync_records_source_on_owner_issue(env, monkeypatch, capsys):
    led, _, _ = env
    _sync(monkeypatch, [_issue(7, "o", _relay_body("010-termlink"))])
    rows = _rows(led / "intake.jsonl")
    assert rows and rows[0]["source_project"] == "010-termlink"
    assert "relayed for 010-termlink" in capsys.readouterr().out


def test_sync_issue_without_line_unchanged(env, monkeypatch):
    led, _, _ = env
    _sync(monkeypatch, [_issue(8, "o", "An internal note.")])
    rows = _rows(led / "intake.jsonl")
    assert rows and "source_project" not in rows[0]
    assert set(rows[0]) == {"issue", "stage", "class", "type", "body_hash", "title", "author", "ts"}


def test_sync_ignores_line_on_outside_issue(env, monkeypatch):
    """Only the owner's account files relayed issues; an outsider cannot steer a notice."""
    led, _, _ = env
    monkeypatch.setattr(issues, "_stage_comment", lambda *a, **k: None)
    _sync(monkeypatch, [_issue(9, "stranger", _relay_body("010-termlink"))])
    assert not any("source_project" in r for r in _rows(led / "intake.jsonl"))


# ── notices ──────────────────────────────────────────────────────────────────

def _seed(led: Path, n=7, src="010-termlink", stages=("fixed-on-bleeding-edge",)):
    led.mkdir(parents=True, exist_ok=True)
    rows = [{"issue": n, "stage": "received+classified", "class": "internal", "source_project": src}]
    for st in stages:
        r = {"issue": n, "stage": st, "tasks": ["T-9001"]}
        r.update({"commit": "abc1234"} if st != "released" else {"version": "v1.9.0"})
        rows.append(r)
    (led / "intake.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_one_notice_at_fixed_then_one_at_released_never_again(env, monkeypatch):
    led, sent, _ = env
    _seed(led)
    issues.notify_sources()
    issues.notify_sources()
    assert len(sent) == 1
    to, body, conv = sent[0]
    assert to == "010-termlink" and conv == "github-issue-7"
    assert "#7" in body and "T-9001" in body and "v1.9.0-be.97" in body
    with open(led / "intake.jsonl", "a") as f:
        f.write(json.dumps({"issue": 7, "stage": "released", "tasks": ["T-9001"],
                            "version": "v1.9.0"}) + "\n")
    issues.notify_sources()
    _sync(monkeypatch, [])           # sync re-runs the scan too
    issues.notify_sources()
    assert len(sent) == 2 and "v1.9.0" in sent[1][1] and "released" in sent[1][1]
    notes = _rows(led / "source-notices.jsonl")
    assert [(r["stage"], r["status"]) for r in notes] == [("fixed-on-bleeding-edge", "sent"),
                                                         ("released", "sent")]


def test_fixed_waits_for_a_be_tag(env, monkeypatch):
    led, sent, _ = env
    monkeypatch.setattr(issues, "_be_tag", lambda c: "")
    _seed(led)
    assert any(ln.startswith("WAIT") for ln in issues.notify_sources())
    assert sent == [] and _rows(led / "source-notices.jsonl") == []


def test_unknown_peer_recorded_not_sent_and_listed(env, capsys):
    led, sent, peers = env
    _seed(led, src="077-nowhere")
    issues.notify_sources()
    issues.notify_sources()
    assert sent == []
    notes = _rows(led / "source-notices.jsonl")
    assert len(notes) == 1 and notes[0]["status"] == "no-peer" and notes[0]["delivered"] is False
    issues.cmd_source_notices(argparse.Namespace(send=False, dry_run=False))
    out = capsys.readouterr().out
    assert "077-nowhere" in out and "1 not delivered" in out
    peers.add("077-nowhere")          # once the peer is known, the notice goes out once
    issues.notify_sources()
    issues.notify_sources()
    assert len(sent) == 1
    assert issues.undelivered_source_notices() == []


def test_issue_without_source_gets_no_notice(env):
    led, sent, _ = env
    led.mkdir(parents=True)
    (led / "intake.jsonl").write_text(json.dumps({"issue": 3, "stage": "released", "version": "v1.9.0"}) + "\n")
    issues.notify_sources()
    assert sent == [] and not (led / "source-notices.jsonl").exists()


def test_source_falls_back_to_relay_ledger(env):
    led, sent, _ = env
    led.mkdir(parents=True)
    (led / "intake.jsonl").write_text(json.dumps({"issue": 5, "stage": "released", "tasks": ["T-1"],
                                                  "version": "v1.9.0"}) + "\n")
    (led / "relayed.jsonl").write_text(json.dumps({"issue": 5, "source_project": "010-termlink"}) + "\n")
    issues.notify_sources()
    assert len(sent) == 1 and sent[0][0] == "010-termlink"


def test_dry_run_sends_and_writes_nothing(env):
    led, sent, _ = env
    _seed(led)
    lines = issues.notify_sources(dry_run=True)
    assert any("would notify" in ln for ln in lines)
    assert sent == [] and not (led / "source-notices.jsonl").exists()
