"""T-5621: the requester can withdraw a pending Tier 0 request it caused.

A refused probe leaves a card in the operator's queue. `fw approvals withdraw`
removes ONE pending request, logged; it never approves anything. Every case runs
against a throwaway project in tmp_path; the live queue is never touched.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
FW = ROOT / "bin" / "fw"

import approval_withdraw as aw  # noqa: E402

HASH = "ab12cd34ef56" + "0" * 52
OTHER = "99887766aabb" + "1" * 52


def _card(root: Path, chash: str, preview: str = "git fetch https://example.invalid/x") -> Path:
    d = root / ".context" / "approvals"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"pending-{chash[:12]}.yaml"
    p.write_text(yaml.safe_dump({
        "timestamp": "2026-12-07T19:00:00Z", "type": "tier0", "risk": "test risk",
        "command_preview": preview, "command_hash": chash, "status": "pending",
        "origin": {"kind": "agent"}}))
    return p


@pytest.fixture()
def proj(tmp_path):
    (tmp_path / ".context" / "working").mkdir(parents=True)
    (tmp_path / ".context" / "approvals").mkdir(parents=True)
    return tmp_path


def _working(root: Path) -> Path:
    return root / ".context" / "working"


def _approval_files(root: Path) -> dict:
    w = _working(root)
    return {n: (w / n).read_bytes() if (w / n).exists() else None
            for n in (".tier0-approval", "tier0-action-approvals.json")}


def test_withdraw_by_card_id_moves_card_and_clears_pending(proj):
    _card(proj, HASH)
    w = _working(proj)
    (w / ".tier0-approval.pending").write_text(f"{HASH} 1700000000 PENDING\n")
    (w / ".tier0-action.pending.json").write_text(json.dumps({"command_hash": HASH, "actions": []}))
    before = _approval_files(proj)

    rec = aw.withdraw(str(proj), HASH[:12], reason="probe, not meant", by="agent")

    assert rec["id"] == HASH[:12]
    assert not (proj / ".context/approvals" / f"pending-{HASH[:12]}.yaml").exists()
    resolved = yaml.safe_load((proj / ".context/approvals" / f"resolved-{HASH[:12]}.yaml").read_text())
    assert resolved["status"] == "withdrawn"
    assert resolved["response"]["decision"] == "withdrawn"
    assert not (w / ".tier0-approval.pending").exists()
    assert not (w / ".tier0-action.pending.json").exists()
    assert _approval_files(proj) == before  # nothing became an approval


def test_withdraw_by_full_hash(proj):
    _card(proj, HASH)
    aw.withdraw(str(proj), HASH, reason="r", by="agent")
    assert not (proj / ".context/approvals" / f"pending-{HASH[:12]}.yaml").exists()


def test_withdraw_leaves_other_requests_pending(proj):
    _card(proj, HASH)
    _card(proj, OTHER)
    w = _working(proj)
    (w / ".tier0-approval.pending").write_text(f"{OTHER} 1700000000 PENDING\n")
    (w / ".tier0-action.pending.json").write_text(json.dumps({"command_hash": OTHER, "actions": []}))
    aw.withdraw(str(proj), HASH[:12], reason="r", by="agent")
    assert (proj / ".context/approvals" / f"pending-{OTHER[:12]}.yaml").exists()
    assert (w / ".tier0-approval.pending").exists()
    assert (w / ".tier0-action.pending.json").exists()


def test_withdrawal_is_logged(proj):
    _card(proj, HASH)
    aw.withdraw(str(proj), HASH[:12], reason="probe", by="agent")
    lines = (_working(proj) / "tier0-withdrawals.jsonl").read_text().splitlines()
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row["id"] == HASH[:12] and row["command_hash"] == HASH
    assert row["by"] == "agent" and row["reason"] == "probe"
    assert row["at"] and row["user"] is not None
    assert row["command_preview"].startswith("git fetch")


@pytest.mark.parametrize("ref", ["", "zz", "../../etc", "ab12cd34ef5", "ab12cd34ef56/x", "nothere00000"])
def test_unknown_or_malformed_refused(proj, ref):
    _card(proj, HASH)
    with pytest.raises(aw.WithdrawRefused):
        aw.withdraw(str(proj), ref, reason="r", by="agent")
    assert (proj / ".context/approvals" / f"pending-{HASH[:12]}.yaml").exists()
    assert not (_working(proj) / "tier0-withdrawals.jsonl").exists()


def test_already_resolved_refused(proj):
    d = proj / ".context/approvals"
    (d / f"resolved-{HASH[:12]}.yaml").write_text(yaml.safe_dump({"command_hash": HASH, "status": "approved"}))
    with pytest.raises(aw.WithdrawRefused, match="approved"):
        aw.withdraw(str(proj), HASH[:12], reason="r", by="agent")


def test_already_approved_by_cli_refused(proj):
    """`fw tier0 approve` (hash path) leaves the card behind; its grant must not be orphaned."""
    _card(proj, HASH)
    (_working(proj) / ".tier0-approval").write_text(f"{HASH} 1700000000\n")
    before = _approval_files(proj)
    with pytest.raises(aw.WithdrawRefused, match="approved"):
        aw.withdraw(str(proj), HASH[:12], reason="r", by="agent")
    assert (proj / ".context/approvals" / f"pending-{HASH[:12]}.yaml").exists()
    assert _approval_files(proj) == before


def test_mismatched_hash_refused(proj):
    """A full hash must match the card's own hash, not only its 12-char prefix."""
    _card(proj, HASH)
    with pytest.raises(aw.WithdrawRefused):
        aw.withdraw(str(proj), HASH[:12] + "f" * 52, reason="r", by="agent")


def test_withdrawn_card_leaves_watchtower_queue(proj, monkeypatch):
    os.environ.setdefault("PROJECT_ROOT", str(ROOT))
    sys.path.insert(0, str(ROOT))
    from web.blueprints import approvals as ap
    monkeypatch.setattr(ap, "APPROVALS_DIR", proj / ".context" / "approvals")
    _card(proj, HASH)
    assert any(a.get("command_hash") == HASH for a in ap._load_pending_approvals())
    aw.withdraw(str(proj), HASH[:12], reason="r", by="agent")
    assert not any(a.get("command_hash") == HASH for a in ap._load_pending_approvals())


def _fw(proj: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PROJECT_ROOT=str(proj), CLAUDECODE="1")
    (proj / ".framework.yaml").write_text(f"framework_root: {ROOT}\n")
    return subprocess.run([str(FW), "approvals", *args], cwd=proj, env=env,
                          capture_output=True, text=True, timeout=60)


def test_cli_withdraw_agent_allowed_and_pending_list_drops_it(proj):
    _card(proj, HASH)
    assert "git fetch https://example.invalid/x" in _fw(proj, "pending").stdout
    r =_fw(proj, "withdraw", HASH[:12], "--reason", "probe, not meant")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Withdrawn" in r.stdout
    assert not (proj / ".context/approvals" / f"pending-{HASH[:12]}.yaml").exists()
    out = _fw(proj, "pending")
    assert "git fetch https://example.invalid/x" not in out.stdout


def test_cli_withdraw_unknown_refused(proj):
    r = _fw(proj, "withdraw", "nothere00000", "--reason", "x")
    assert r.returncode == 1
    assert "Refused" in (r.stdout + r.stderr)


def test_cli_withdraw_requires_reason(proj):
    _card(proj, HASH)
    r = _fw(proj, "withdraw", HASH[:12])
    assert r.returncode != 0
    assert (proj / ".context/approvals" / f"pending-{HASH[:12]}.yaml").exists()


def test_end_to_end_block_names_withdraw_and_withdraw_clears_it(proj):
    """Drive the real hook in a sandbox: the block names the withdraw line, and
    running it empties the queue and leaves nothing approved."""
    (_working(proj) / "focus.yaml").write_text("current_task: T-5621\nfocus_session: S-FIXTURE\n")
    (proj / ".tasks" / "active").mkdir(parents=True)
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push --force origin master"}})
    env = dict(os.environ, PROJECT_ROOT=str(proj))
    r = subprocess.run([str(FW), "hook", "check-tier0"], input=payload, env=env,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 2, r.stderr
    cards = list((proj / ".context" / "approvals").glob("pending-*.yaml"))
    assert len(cards) == 1
    cid = cards[0].name[len("pending-"):-len(".yaml")]
    assert f"approvals withdraw {cid}" in r.stderr
    before = _approval_files(proj)
    w = _fw(proj, "withdraw", cid, "--reason", "fixture block")
    assert w.returncode == 0, w.stdout + w.stderr
    assert not list((proj / ".context" / "approvals").glob("pending-*.yaml"))
    assert not (_working(proj) / ".tier0-approval.pending").exists()
    assert not (_working(proj) / ".tier0-action.pending.json").exists()
    assert _approval_files(proj) == before
