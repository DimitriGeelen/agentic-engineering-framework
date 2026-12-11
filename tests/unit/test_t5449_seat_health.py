"""T-5449 (T-5444 GO option C, slice 2) — seat health and rung-5 re-seating.

A worker kind with REVIEW_SEAT_UNAVAILABLE_AFTER consecutive non-verdict outcomes (no verdict,
harness error, timeout, format refusal after its correction round) leaves rung-5 panels; its seat
goes to the next registry kind of a vendor not on the panel. A vote of any outcome resets the
count and never counts against a seat. The ledger recomputes the seat set at run registration
and refuses one that differs. Recovery: one probe after REVIEW_SEAT_RECOVERY_DAYS, or at once when
the kind's committed registry entry changes.
"""
import sys
from pathlib import Path

import itertools

import pytest
import yaml

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import review_seat_health as sh  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
from t3580_judge_cli_test import (  # noqa: E402,F401
    TASTE, TID, FakeWorker, _all_kinds, _git, _ident, _judge, _mk_task, _produce, repo)
from test_t5448_format_correction import MangleWorker, bad_citation, drop_rule  # noqa: E402
import _review_runtime as rt  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse)

HI = "cost_estimate:\n  blast_radius: 9\n"
FOUR = {"claude-code": "claude", "codex": "codex", "opencode": "opencode", "mistral-vibe": "vibe"}
FOUR_KINDS = set(FOUR.values())


def _rt_full_registry_text():  # T-3773: shipped registry + estate overlay, one doc
    import sys as _s
    _s.path.insert(0, str(Path(__file__).resolve().parent))
    import _review_runtime
    return _review_runtime.full_registry_text()


def _registry(extra=None):
    reg = yaml.safe_load(_rt_full_registry_text())
    for b in reg["backends"]:
        b.pop("binary", None)
        b.pop("model", None)
        if b["id"] in FOUR:
            b["worker_kind"] = b["vendor"] = FOUR[b["id"]]
            b.update((extra or {}).get(b["id"], {}))
        elif b.get("worker_kind"):
            b.pop("worker_kind")
    order = list(FOUR)
    reg["backends"].sort(key=lambda b: order.index(b["id"]) if b["id"] in FOUR else 99)
    return yaml.safe_dump(reg, sort_keys=False)


@pytest.fixture()
def four(repo, monkeypatch):
    """Four seat kinds of four vendors, registry order claude, codex, opencode, vibe."""
    rt.commit_registry(repo, _registry())
    rt.launchable(monkeypatch, FOUR_KINDS)
    monkeypatch.setattr(judge_cli, "_dispatchable_kinds", lambda r: set(FOUR_KINDS))
    monkeypatch.setattr(judge_cli, "_kind_vendors", lambda r: {k: k for k in FOUR_KINDS})
    _mk_task(repo, TASTE, extra_fm=HI)
    _produce(repo)
    return repo


@pytest.fixture()
def three(repo, monkeypatch):
    """The existing fixture panel: exactly three seat kinds, so no vendor is left to re-seat."""
    _all_kinds(monkeypatch, repo)
    _mk_task(repo, TASTE, extra_fm=HI)
    _produce(repo)
    return repo


class KindWorker(FakeWorker):
    """FakeWorker whose seats of kind `absent` exit with no verdict (signed runtime completion
    listing none), and whose seats of kind k vote `outcomes[k]` (default green)."""

    _seq = itertools.count(1)

    def __init__(self, absent=(), outcomes=None, exit_code=0):
        super().__init__("green")
        self.absent, self.outcomes, self.absent_exit = set(absent), dict(outcomes or {}), exit_code
        self.n = next(self._seq) * 1000      # dispatch ids stay unique across worker instances

    def __call__(self, *, task_id, brief, root, name, vendor, revision="", run_id="", seat=""):
        if vendor in self.absent:
            self.n += 1
            did = f"{name}-{self.n:012x}"
            self.calls.append({"name": name, "brief": brief, "did": did, "vendor": vendor})
            rt.dispatch(root, did, task_id, issuer_session="S-x", revision=revision,
                        worker_kind=vendor, run_id=run_id, seat=seat, brief=brief)
            rt.finish(root, did, self.absent_exit)
            return did
        self.behaviour = self.outcomes.get(vendor, "green")
        return super().__call__(task_id=task_id, brief=brief, root=root, name=name, vendor=vendor,
                                revision=revision, run_id=run_id, seat=seat)


def _health(root, kind, **kw):
    return next(h for h in sh.seat_health(root, **kw) if h["kind"] == kind)


def _kinds_of(res):
    return [d["kind"] for d in res["dispatches"] if d.get("dispatch_id") and not d.get("correction_of")]


_REWORK = itertools.count(1)


def _rework(root):
    """T-5486: a producer commit between judgements. Without one, a later run on an unchanged
    task reuses the earlier counted votes and re-dispatches only the empty seat; these tests are
    about seat health over independent runs, so each run reviews new work."""
    (root / "rework.txt").write_text(f"rework {next(_REWORK)}\n")
    _git(root, "add", "rework.txt")
    _git(root, "commit", "-q", "-m", f"{TID}: rework", env=_ident("Builder Bot"))


def _judge_fresh(root, **kw):
    _rework(root)
    return _judge(root, **kw)


def _fail_opencode(root, times, exit_code=0):
    for _ in range(times):
        _judge_fresh(root, dispatcher=KindWorker(absent={"opencode"}, exit_code=exit_code))


def test_three_failures_reseat_the_next_vendor(four, capsys):
    _fail_opencode(four, 2, exit_code=1)
    h = _health(four, "opencode")
    assert h["state"] == "available" and h["consecutive"] == 2
    _fail_opencode(four, 1)
    h = _health(four, "opencode")
    assert h["state"] == "unavailable" and h["consecutive"] == 3 and h["since"]
    assert h["vendor"] == "opencode" and "no verdict" in h["reason"]
    w = KindWorker()
    res = _judge_fresh(four, dispatcher=w)
    assert _kinds_of(res) == ["claude", "codex", "vibe"]          # still three vendors
    assert res["seats"] == ["claude-code", "codex", "mistral-vibe"] and not res["degraded"]
    assert "opencode" in res["seat_health"] and res["outcomes"] == {1: "green"}
    run, _ = vl._verified_run(four, res["run_id"])
    assert run["seat_kinds"] == {"claude-code": "claude", "codex": "codex", "mistral-vibe": "vibe"}
    assert list(run["seat_health"]) == ["opencode"] and run["rung"].startswith("rung-5")
    judge_cli._print_result(res)
    assert "seat kind opencode unavailable for rung-5 seating" in capsys.readouterr().out


def test_red_amber_and_escalate_votes_never_mark_a_seat_unavailable(four):
    for out in ("red", "amber", "escalate", "red"):
        w = KindWorker(outcomes={"opencode": out})
        res = _judge_fresh(four, dispatcher=w)
        assert _kinds_of(res) == ["claude", "codex", "opencode"]
    h = _health(four, "opencode")
    assert h["state"] == "available" and h["consecutive"] == 0


def test_a_verdict_resets_the_count(four):
    _fail_opencode(four, 2)
    _judge_fresh(four, dispatcher=KindWorker())                     # opencode votes green
    _fail_opencode(four, 2)
    h = _health(four, "opencode")
    assert h["state"] == "available" and h["consecutive"] == 2


def test_evidence_content_refusal_is_not_a_seat_failure(four):
    w = MangleWorker(mangle={3: [bad_citation(1)]})                # opencode: evidence refused
    _judge(four, dispatcher=w)
    assert _health(four, "opencode")["consecutive"] == 0


def test_no_other_vendor_left_is_degraded_and_the_criterion_stays_open(three):
    _fail_opencode(three, 3)
    assert _health(three, "opencode")["state"] == "unavailable"
    res = _judge_fresh(three, dispatcher=KindWorker())
    assert _kinds_of(res) == ["claude", "codex"]
    assert res["degraded"] == judge_cli.DEGRADED_SINGLE_VENDOR
    assert res["outcomes"].get(1) != "green"
    assert vl.apply(TID, three)["ticked"] == []
    run, _ = vl._verified_run(three, res["run_id"])
    assert run["rung"].startswith("rung-5")                         # never a lower rung


def test_registration_refuses_a_hand_chosen_seat_set(four):
    _judge(four, dispatcher=KindWorker())                           # healthy: nobody unavailable
    rev = vl._head_sha(four)
    seats = lambda ids: [{"seat": s, "vendor": s} for s in ids]     # noqa: E731
    reg = lambda rid, ids, **kw: rt.register_run(                   # noqa: E731
        rid, TID, acs=[1], rung="rung-5-panel", seats=seats(ids), required_vendors=3,
        revision=rev, root=four, hand_seats=False, **kw)
    with pytest.raises(ValueError, match="ledger's decision"):      # skip a healthy kind
        reg("run-pick", ["claude-code", "codex", "mistral-vibe"])
    with pytest.raises(ValueError, match="no signed record justifies"):
        reg("run-excl", ["claude-code", "codex", "mistral-vibe"], excluded_kinds=["opencode"])
    ok = reg("run-ok", ["claude-code", "codex", "opencode"])
    assert ok["seat_kinds"]["opencode"] == "opencode" and ok["excluded_kinds"] == []
    with pytest.raises(ValueError, match="the ledger's panel decision"):   # another kind in a seat
        rt.dispatch(four, "judge-swap-000000000001", TID, worker_kind="vibe",
                    run_id="run-ok", seat="opencode")
    _fail_opencode(four, 3)
    with pytest.raises(ValueError, match="unavailable kinds: opencode"):   # keep a failed kind
        reg("run-keep", ["claude-code", "codex", "opencode"])
    assert reg("run-new", ["claude-code", "codex", "mistral-vibe"])["seat_health"]


def test_a_justified_exclusion_is_signed_into_the_run(four):
    _fail_opencode(four, 1)                                         # opencode left no vote on AC1
    rev = vl._head_sha(four)
    run = rt.register_run("run-x", TID, acs=[1], rung="rung-5-panel", required_vendors=3,
                          seats=[{"seat": s, "vendor": s} for s in ("claude-code", "codex", "mistral-vibe")],
                          excluded_kinds=["opencode"], revision=rev, root=four, hand_seats=False)
    assert run["excluded_kinds"] == ["opencode"] and vl._verified_run(four, "run-x")[0]


def test_a_dispatch_that_never_started_is_not_counted(four):
    _judge(four, dispatcher=KindWorker())
    rt.register_run("run-g", TID, acs=[1], rung="rung-5-panel", required_vendors=3,
                    seats=[{"seat": s, "vendor": s} for s in ("claude-code", "codex", "opencode")],
                    revision=vl._head_sha(four), root=four, hand_seats=False)
    # Registered, never launched: no signed start, and long past its deadline below.
    rt.dispatch(four, "judge-ghost-000000000001", TID, worker_kind="opencode", run_id="run-g",
                seat="opencode")
    h = _health(four, "opencode", now=vl._clock() + 30 * 86400)
    assert h["consecutive"] == 0 and h["state"] == "available"


def test_recovery_after_the_configured_days(four, monkeypatch):
    _fail_opencode(four, 3)
    assert _health(four, "opencode")["state"] == "unavailable"
    later = vl._clock() + 8 * 86400
    h = _health(four, "opencode", now=later)
    assert h["state"] == "probe" and "seated for one probe" in h["reason"]
    rev = vl._head_sha(four)
    assert sh.expected_panel(four, rev, 3, now=later)["seats"] == ["claude-code", "codex", "opencode"]
    monkeypatch.setenv("FW_REVIEW_SEAT_RECOVERY_DAYS", "30")
    assert _health(four, "opencode", now=later)["state"] == "unavailable"


def test_a_probe_in_flight_keeps_the_kind_off_other_panels(four, monkeypatch):
    _fail_opencode(four, 3)
    res = _judge(four, dispatcher=KindWorker())                     # vibe sits; opencode off
    run_id = res["run_id"]
    real = vl._clock
    later = real() + 8 * 86400
    assert _health(four, "opencode", now=later)["state"] == "probe"
    # The probe dispatch starts (signed start) and has not completed yet.
    monkeypatch.setattr(vl, "_clock", lambda: later)
    did = "judge-probe-000000000001"
    rt.register_run("run-probe", TID, acs=[1], rung="rung-5-panel", required_vendors=3,
                    seats=[{"seat": s, "vendor": s} for s in ("claude-code", "codex", "opencode")],
                    revision=vl._head_sha(four), root=four, hand_seats=False)
    rt.dispatch(four, did, TID, worker_kind="opencode", run_id="run-probe", seat="opencode")
    assert rt.take_secret(four, did)
    h = _health(four, "opencode", now=later + 1)
    assert h["state"] == "unavailable" and "probe dispatch in flight" in h["reason"]
    assert run_id


def test_recovery_when_the_registry_entry_changes(four):
    _fail_opencode(four, 3)
    assert _health(four, "opencode")["state"] == "unavailable"
    rt.commit_registry(four, _registry({"opencode": {"name": "opencode (new harness version)"}}))
    h = _health(four, "opencode")
    assert h["state"] == "probe" and "registry entry changed" in h["reason"]
    assert _health(four, "codex")["state"] == "available"


def test_a_correction_round_counts_once_and_its_seat_is_not_unavailable(four):
    # opencode is call 3; its correction round is call 4: both refused on format.
    w = MangleWorker(mangle={3: [drop_rule(1)], 4: [drop_rule(1)]})
    res = _judge(four, dispatcher=w)
    assert len(res["corrections"]) == 1
    h = _health(four, "opencode")
    assert h["consecutive"] == 1 and "format refusal after its correction round" in h["reason"]
    ctx = vl._task_ctx(four, TID)
    run, _ = vl._verified_run(four, res["run_id"])
    why, why_not = vl._unavailable_seat(ctx, run, "opencode")
    assert why == "" and "format correction round" in why_not and "ambiguous" not in why_not


def test_thresholds_are_config_keys(four, monkeypatch):
    monkeypatch.setenv("FW_REVIEW_SEAT_UNAVAILABLE_AFTER", "1")
    _fail_opencode(four, 1)
    assert _health(four, "opencode")["state"] == "unavailable"
    monkeypatch.setenv("FW_REVIEW_SEAT_UNAVAILABLE_AFTER", "x")     # malformed: the default (3)
    assert _health(four, "opencode")["state"] == "available"
    src = (_HERE / "lib" / "config.sh").read_text()
    assert '"REVIEW_SEAT_UNAVAILABLE_AFTER|3|' in src and '"REVIEW_SEAT_RECOVERY_DAYS|7|' in src


def test_panel_seats_unit():
    b = lambda i, k: {"id": i, "kind": k}                            # noqa: E731
    reg = [b("a", "ka"), b("b", "kb"), b("c", "kc"), b("d", "kd"), b("e", "ke")]
    v = {"ka": "A", "kb": "B", "kc": "C", "kd": "B", "ke": "E"}
    ids = lambda xs: [x["id"] for x in xs]                           # noqa: E731
    assert ids(sh.panel_seats(reg, 3, {}, v)) == ["a", "b", "c"]
    assert ids(sh.panel_seats(reg, 3, {"kc": "x"}, v)) == ["a", "b", "e"]   # d is vendor B again
    assert ids(sh.panel_seats(reg, 3, {"kc": "x", "ke": "y"}, v)) == ["a", "b"]  # short: degraded
