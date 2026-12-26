"""T-5958 — `fw sidecar alerts --mark-seen` marks only the ids the agent names.

It used to mark every row the same call listed. A message stored after the agent
last read its mail was marked shown unread (`--mark-seen >/dev/null`) and the
receiver then withheld it for good. Two peer messages were lost that way.
"""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace

import pytest

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

from lib.sidecar import adapter, alerts, outbox, receiver, seen  # noqa: E402
import lib.sidecar_cli as cli  # noqa: E402

A = "aaaaaaaa-1111-4ad8-9d56-000000000001"
B = "bbbbbbbb-2222-4ad8-9d56-000000000002"


@pytest.fixture
def proj(tmp_path, monkeypatch):
    root = tmp_path / "t5958"
    (root / ".context").mkdir(parents=True)
    (root / ".framework.yaml").write_text("project_name: t5958\n")
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    monkeypatch.setenv("FW_SIDECAR_REGISTRY_DIR", str(tmp_path / "registry"))
    monkeypatch.setenv("FW_SIDECAR_HUB_ID", "cacc73ea32b121dd")
    monkeypatch.delenv("FW_SIDECAR_AGENT_ID", raising=False)
    monkeypatch.delenv("FW_REVIEW_WORKER", raising=False)
    monkeypatch.setattr(adapter, "_claude_ancestor_pid", lambda *a, **k: None)
    # hermetic: no hub. The receiver store is the route the losses happened on.
    monkeypatch.setattr(cli.addressing, "orphan_inboxes", lambda **_: [])
    monkeypatch.setattr(cli, "_host_shared_lines", lambda: [])
    monkeypatch.setattr(cli, "_issue_reply_lines", lambda: [])
    monkeypatch.setattr(alerts.inbox, "pending", lambda **_: [])
    monkeypatch.setattr(alerts.dm, "unacted", lambda **_: [])
    monkeypatch.setattr(alerts, "inbox_lock",
                        lambda: {"state": "unbound", "detail": "", "lines": []})
    return root


def _store(mid, body="hello"):
    env = {"client_msg_id": mid, "from": "832-Workflow-designer", "conversation_id": "c", "body": body}
    assert receiver.store_message(mid, env)[0]


def _alerts(mark=None, limit=10, as_json=False):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.cmd_alerts(SimpleNamespace(limit=limit, json=as_json, mark_seen=mark))
    return rc, out.getvalue(), err.getvalue()


def _unseen():
    return {r["id"] for r in alerts.collect(limit=0)}


def test_race_message_stored_after_the_read_stays_unseen(proj):
    _store(A)
    _, listing, _ = _alerts()
    assert A[:12] in listing
    _store(B)                                  # arrives while the agent works
    rc, out, err = _alerts([A[:12]])
    assert (rc, err) == (0, "")
    assert B[:12] in out, "the late message is listed by the marking call"
    assert B[:12] in _alerts()[1] and A[:12] not in _alerts()[1]
    assert seen.withheld([A, B]) == {A: "already shown"}, "the receiver still delivers B"


def test_bare_flag_marks_nothing_and_says_how(proj):
    _store(A)
    rc, _, err = _alerts([])
    assert rc == 2
    assert "NOTHING marked seen" in err and "--mark-seen <id>" in err
    assert _unseen() == {A} and seen.shown() == {}


@pytest.mark.parametrize("want", [A, A[:12], A[:8]])
def test_full_id_and_prefix_mark_one(proj, want):
    _store(A), _store(B)
    assert _alerts([want])[0] == 0
    assert _unseen() == {B}


def test_unknown_and_short_ids_are_refused_while_a_good_one_is_marked(proj):
    _store(A), _store(B)
    rc, _, err = _alerts(["cccccccc-333", B[:5], A[:12]])
    assert rc == 2
    assert "cccccccc-333: no unseen message has this id" in err
    assert f"{B[:5]}: too short" in err
    assert _unseen() == {B}


def test_ambiguous_prefix_marks_neither_and_the_listing_prints_full_ids(proj):
    one, two = "peer-report-2026-a", "peer-report-2026-b"
    _store(one), _store(two)
    listing = _alerts()[1]
    assert one in listing and two in listing
    rc, _, err = _alerts(["peer-report-2"])
    assert rc == 2 and "ambiguous" in err
    assert _unseen() == {one, two}


def test_prefix_of_a_message_already_gone_never_falls_through_to_a_newer_one(proj):
    old, new = "peer-report-2026-a", "peer-report-2026-b"
    _store(old)
    printed = old[:12]                         # what the agent saw, unique then
    assert printed in _alerts()[1]
    seen.mark_shown([(old, receiver.read_message(old))], by="hook")
    _store(new)
    rc, _, err = _alerts([printed])
    assert rc == 2 and "ambiguous" in err
    assert _unseen() == {new}


def test_id_outside_the_limit_page_can_be_named(proj):
    _store(A), _store(B)
    assert _alerts([A, B], limit=1)[0] == 0
    assert _unseen() == set()


def test_unsafe_id_can_be_named_as_printed(proj, monkeypatch):
    # hub ids are peer-written and may hold anything; the listing prints a token.
    monkeypatch.setattr(alerts.inbox, "pending", lambda **_: (
        [] if seen.shown() else [{"client_msg_id": "evil id; rm", "from": "p", "body": "x"}]))
    rc, out, _ = _alerts()
    token = next(w for w in out.split() if w.startswith("invalid-"))
    assert _alerts([token])[0] == 0
    assert "evil id; rm" in seen.shown()


def _withheld(as_json=True):
    out = io.StringIO()
    with redirect_stdout(out):
        rc = cli.main(["held-unsurfaced", "--withheld"] + (["--json"] if as_json else []))
    assert rc == 0
    return json.loads(out.getvalue()) if as_json else out.getvalue()


def test_withheld_lists_bulk_marked_mail_until_it_is_named(proj):
    _store(A, "lost\nmore"), _store(B)
    seen.mark_shown([(A, receiver.read_message(A))], by="alerts")   # the old bulk mark
    rows = _withheld()
    assert [(r["id"], r["answered"], r["marked_by"]) for r in rows] == [(A, False, "alerts")]
    assert A in _withheld(as_json=False)
    assert "withheld, maybe never read: 1 message(s)" in _alerts()[1]
    assert _alerts([A[:12]])[0] == 0           # read now, named, off the list
    assert _withheld() == [] and "maybe never read" not in _alerts()[1]


def test_withheld_keeps_bulk_marked_mail_answered_later_but_not_other_answers(proj):
    """aeebab31: withheld 'already shown', escalated, answered hours later."""
    _store(A), _store(B)
    seen.mark_shown([(A, receiver.read_message(A))], by="alerts")
    seen.mark_shown([(B, receiver.read_message(B))], by="hook")
    for mid in (A, B):
        outbox.write_message(from_id="me", to="832-Workflow-designer", body="r",
                             conversation_id="c", in_reply_to=mid)
    assert [(r["id"], r["answered"]) for r in _withheld()] == [(A, True)]


def test_withheld_excludes_unseen_named_printed_and_handed_over_mail(proj):
    for mid in ("m-unseen", "m-named", "m-inbox", "m-handed"):
        _store(mid)
    for mid, by in (("m-named", seen.NAMED), ("m-inbox", "inbox-cli"), ("m-handed", "alerts")):
        seen.mark_shown([(mid, receiver.read_message(mid))], by=by)
    receiver.mark_handed_over("m-handed", evidence="t")
    assert _withheld() == []


def test_held_unsurfaced_default_is_unchanged(proj):
    _store(A)
    seen.mark_shown([(A, receiver.read_message(A))], by="alerts")
    out = io.StringIO()
    with redirect_stdout(out):
        assert cli.main(["held-unsurfaced", "--json"]) == 0
    assert json.loads(out.getvalue()) == []


def test_resume_texts_are_identical_and_use_the_id_form():
    a = (FW_ROOT / ".claude/commands/resume.md").read_text(encoding="utf-8")
    b = (FW_ROOT / "lib/templates/resume-md.md").read_text(encoding="utf-8")
    assert a == b
    assert "--mark-seen <id>" in a and "--mark-seen`" not in a
