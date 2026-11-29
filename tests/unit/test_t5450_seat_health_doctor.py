"""T-5450 — `fw doctor` reviewer seat health view (lib/review_seat_doctor.py).

all available → one OK; one kind unavailable → WARN with kind, vendor, reason, since and probe
due; probe state named; seat_health raising → one WARN, no crash; no review ledger → nothing.
The view is read-only: it writes no file under the project.
"""
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))

from lib import review_seat_doctor as doc  # noqa: E402
from lib import review_seat_health as sh  # noqa: E402

NOW = 1_800_000_000  # 2027-01-15T08:00:00Z
DAY = 86400


def _h(kind, vendor, state="available", consecutive=0, since="", reason=""):
    return {"kind": kind, "vendor": vendor, "state": state, "consecutive": consecutive,
            "since": since, "reason": reason}


@pytest.fixture()
def proj(tmp_path, monkeypatch):
    (tmp_path / ".context" / "reviews").mkdir(parents=True)
    (tmp_path / doc.LEDGER).write_text("")
    monkeypatch.setattr(sh, "recovery_days", lambda root: 7)
    return tmp_path


def _snapshot(root):
    return sorted((str(p.relative_to(root)), p.stat().st_mtime_ns) for p in root.rglob("*"))


def test_all_available_is_one_ok(proj, monkeypatch):
    monkeypatch.setattr(sh, "seat_health", lambda root, now=None, revision="": [
        _h("claude", "anthropic"), _h("codex", "openai"), _h("opencode", "zai")])
    rows = doc.report(proj, NOW)
    assert rows == [("OK", "Reviewer seat health: all 3 review kind(s) available")]


def test_unavailable_kind_warns_with_details(proj, monkeypatch):
    before = _snapshot(proj)
    monkeypatch.setattr(sh, "seat_health", lambda root, now=None, revision="": [
        _h("claude", "anthropic"),
        _h("codex", "openai", "unavailable", 3, "2027-01-14T08:00:00Z",
           "3 consecutive non-verdict outcomes; last: no verdict (dispatch D-9)")])
    monkeypatch.setattr(sh, "_events", lambda root, now: {
        "codex": [{"class": sh.FAIL, "epoch": NOW - 3 * DAY},
                  {"class": sh.FAIL, "epoch": NOW - DAY}]})
    rows = doc.report(proj, NOW)
    levels = [r[0] for r in rows]
    assert levels.count("WARN") == 1 and "OK" not in levels
    text = "\n".join(r[1] for r in rows)
    assert "codex (openai) is unavailable" in text
    assert "3 consecutive non-verdict outcome(s)" in text
    assert "since 2027-01-14T08:00:00Z" in text
    assert "no verdict (dispatch D-9)" in text
    # probe due = last failure (NOW - 1 day) + 7 days
    assert f"probe due: {doc._iso(NOW + 6 * DAY)}" in text
    assert "REVIEW_SEAT_RECOVERY_DAYS=7" in text
    assert "1 of 2 review kind(s) available" in text
    assert _snapshot(proj) == before  # read-only


def test_probe_state_is_named(proj, monkeypatch):
    monkeypatch.setattr(sh, "seat_health", lambda root, now=None, revision="": [
        _h("vibe", "mistral", "probe", 3, "2027-01-01T00:00:00Z",
           "3 consecutive; 7 day(s) since its last failure — seated for one probe")])
    rows = doc.report(proj, NOW)
    text = "\n".join(r[1] for r in rows)
    assert rows[0][0] == "WARN" and "vibe (mistral) is seated for one recovery probe" in text
    assert "probe: due now" in text


def test_probe_due_degrades_when_events_unreadable(proj, monkeypatch):
    monkeypatch.setattr(sh, "seat_health", lambda root, now=None, revision="": [
        _h("codex", "openai", "unavailable", 3, "2027-01-14T08:00:00Z", "r")])

    def boom(root, now):
        raise RuntimeError("torn")
    monkeypatch.setattr(sh, "_events", boom)
    text = "\n".join(r[1] for r in doc.report(proj, NOW))
    assert "probe due: 7 day(s) after its last failure" in text


def test_seat_health_raising_is_one_warn(proj, monkeypatch):
    def boom(root, now=None, revision=""):
        raise ValueError("ledger torn")
    monkeypatch.setattr(sh, "seat_health", boom)
    rows = doc.report(proj, NOW)
    assert rows == [("WARN", "Reviewer seat health: seat_health() failed (ValueError: ledger torn) "
                             "— seat state unknown")]


def test_empty_registry_is_warn_not_ok(proj, monkeypatch):
    monkeypatch.setattr(sh, "seat_health", lambda root, now=None, revision="": [])
    rows = doc.report(proj, NOW)
    assert len(rows) == 1 and rows[0][0] == "WARN"


def test_no_review_ledger_is_silent(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("must not be called")
    monkeypatch.setattr(sh, "seat_health", boom)
    assert doc.report(tmp_path, NOW) == []


def test_main_never_crashes(proj, monkeypatch, capsys):
    def boom(root, now=None):
        raise KeyError("x")
    monkeypatch.setattr(doc, "report", boom)
    assert doc.main(["x", str(proj)]) == 0
    assert capsys.readouterr().out.startswith("WARN\tReviewer seat health: check failed")


def test_cli_no_ledger_prints_nothing(tmp_path):
    out = subprocess.run([sys.executable, str(_HERE / "lib" / "review_seat_doctor.py"), str(tmp_path)],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0 and out.stdout == ""
