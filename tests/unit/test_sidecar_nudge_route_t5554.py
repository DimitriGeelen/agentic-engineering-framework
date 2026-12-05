"""T-5554 — a nudge must not keep going to the inbox nobody reads.

010 T-3903 IW-2 (msg 4c2fe62d): five nudges to 150-skills-manager all sat on
the same unread project inbox, on the wrong hub. `default_nudge` copied the
original's `to`/`hub`, so every nudge went where the original already had no
reader. These tests pin the route order: the same inbox once, then the peer's
learned address (only if it is a different topic or hub), then the operator,
then hold. Each route is used once and recorded.
"""

import importlib
import json
from datetime import datetime, timedelta, timezone

import pytest

T0 = datetime(2026, 9, 22, 12, 0, 0, tzinfo=timezone.utc)
OTHER_HUB = "aaaa1111bbbb2222"


@pytest.fixture()
def sc(tmp_path, monkeypatch):
    monkeypatch.setenv("FRAMEWORK_ROOT", str(tmp_path))
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("FW_SIDECAR_AGENT_ID", "sweeper-test")
    monkeypatch.setenv("FW_SIDECAR_HUB_ID", "cacc73ea32b121dd")
    monkeypatch.setenv("FW_SIDECAR_HOST", "host107.ring20.lan")
    import lib.sidecar.outbox as outbox
    import lib.sidecar.delivery as delivery
    import lib.sidecar.inbox as inbox
    import lib.sidecar.addressing as addressing
    import lib.sidecar.retry as retry
    for m in (outbox, delivery, inbox, addressing, retry):
        importlib.reload(m)
    # A hub profile reaches the other hub; no live termlink call.
    monkeypatch.setattr(addressing, "hub_arg_for",
                        lambda hid, **_k: None if hid == "cacc73ea32b121dd" else "ring20-hub")
    return outbox, delivery, addressing, retry


def _ok_probe(_hub):
    import lib.sidecar.delivery as delivery
    return delivery.ProbeResult(True)


def _empty_reader(_topic, _cursor, _limit=None):
    return []


def _delivered(outbox, delivery, to="150-skills-manager"):
    cmid = outbox.write_message(from_id="sweeper-test", to=to, body="the question",
                                conversation_id="conv-1")
    delivery.deliver(cmid, lambda _m: None, _ok_probe, now=T0)
    # Fast-forward to attempt 4: the next attempt (5) is the first nudge rung.
    outbox.record_ack(cmid, to, None, outbox.INJECTED_NOW, attempts=4, rung=2,
                      next_retry_at=(T0 + timedelta(minutes=15)).isoformat())
    return cmid


def _learn(addressing, name="150-skills-manager", hub=OTHER_HUB):
    path = addressing.peers_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"peers": {name: {"circuit": f"{hub}/{name}",
                                                 "hub_id": hub}}}))


def _walk(outbox, retry, cmid, n, posted, notices):
    """Run the sweep at each of the next n due times; return the actions."""
    actions = []
    for _ in range(n):
        due = datetime.fromisoformat(outbox.latest_ack_state(cmid)["next_retry_at"])
        report = retry.sweep(now=due, transport=posted.append, probe=_ok_probe,
                             reader=_empty_reader,
                             operator_notice=lambda m, r, a: notices.append(a)
                             or "operator-notice-sent")
        actions += [a for a in report["actions"] if a["client_msg_id"] == cmid]
    return actions


def _topic_hub(msg):
    from lib.sidecar import termlink_transport as tl
    return tl.topic_for(msg), msg.get("hub")


def test_second_nudge_never_reuses_the_unread_inbox(sc):
    """The reproduction: two nudges, the second must not hit the same topic+hub."""
    outbox, delivery, addressing, retry = sc
    _learn(addressing)
    cmid = _delivered(outbox, delivery)
    posted, notices = [], []
    actions = _walk(outbox, retry, cmid, 2, posted, notices)

    assert [a["verb"] for a in actions] == ["escalate:nudge"] * 2
    assert len(posted) == 2
    assert _topic_hub(posted[0]) != _topic_hub(posted[1])
    assert posted[1]["to"] == f"{OTHER_HUB}/150-skills-manager"
    assert posted[1]["hub"] == "ring20-hub"
    assert [a["route"] for a in actions] == ["same-inbox", "learned-address"]


def test_route_order_then_operator_then_hold_each_once(sc):
    outbox, delivery, addressing, retry = sc
    _learn(addressing)
    cmid = _delivered(outbox, delivery)
    posted, notices = [], []
    # Normal ladder: nudge rungs 2-4 = attempts 5..10 (six nudge attempts).
    actions = _walk(outbox, retry, cmid, 6, posted, notices)

    routes = [a["route"] for a in actions]
    assert routes[:3] == ["same-inbox", "learned-address", "operator"]
    assert set(routes[3:]) == {"none"}, routes
    assert len(posted) == 2, "only two posts: the same inbox once, the learned address once"
    assert len(notices) == 1, "the operator is told once by the nudge rungs"
    errors = [r["error"] for r in outbox._read_ledger()
              if r.get("client_msg_id") == cmid
              and (r.get("error") or "").startswith("escalated:nudge")]
    assert [e.split("route=")[1].split()[0] for e in errors] == routes


def test_no_learned_address_goes_straight_to_the_operator(sc):
    outbox, delivery, _addressing, retry = sc
    cmid = _delivered(outbox, delivery)
    posted, notices = [], []
    actions = _walk(outbox, retry, cmid, 3, posted, notices)
    assert [a["route"] for a in actions] == ["same-inbox", "operator", "none"]
    assert len(posted) == 1 and len(notices) == 1


def test_learned_address_equal_to_the_original_is_not_an_alternate_route(sc):
    outbox, delivery, addressing, retry = sc
    own = "cacc73ea32b121dd"
    _learn(addressing, hub=own)
    cmid = _delivered(outbox, delivery, to=f"{own}/150-skills-manager")
    posted, notices = [], []
    actions = _walk(outbox, retry, cmid, 2, posted, notices)
    assert [a["route"] for a in actions] == ["same-inbox", "operator"]
    assert len(posted) == 1


def test_a_failed_same_inbox_nudge_is_retried_on_that_inbox(sc):
    """A route counts as used only once it worked."""
    outbox, delivery, _addressing, retry = sc
    cmid = _delivered(outbox, delivery)

    def boom(_m):
        raise delivery.TransportError("hub down")

    due = datetime.fromisoformat(outbox.latest_ack_state(cmid)["next_retry_at"])
    report = retry.sweep(now=due, transport=boom, probe=_ok_probe, reader=_empty_reader,
                         operator_notice=lambda *a: "operator-notice-sent")
    assert report["actions"][0]["route"] == "same-inbox"
    assert report["actions"][0]["reason"].startswith("nudge-failed")
    posted, notices = [], []
    actions = _walk(outbox, retry, cmid, 1, posted, notices)
    assert actions[0]["route"] == "same-inbox" and len(posted) == 1


def test_legacy_nudge_rows_without_a_route_count_as_same_inbox(sc):
    outbox, delivery, _addressing, retry = sc
    cmid = _delivered(outbox, delivery)
    outbox.record_ack(cmid, "150-skills-manager", None, outbox.INJECTED_NOW, attempts=5,
                      rung=2, error="escalated:nudge — nudge-sent",
                      next_retry_at=(T0 + timedelta(minutes=30)).isoformat())
    posted, notices = [], []
    actions = _walk(outbox, retry, cmid, 1, posted, notices)
    assert actions[0]["route"] == "operator" and posted == []
