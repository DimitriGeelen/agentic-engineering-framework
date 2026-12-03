"""T-5473 — main_session.ask() must read what `termlink main am-i` really prints.

T-5459's tests stubbed `main of P is vacant (generation N)`; the real tool prints
`not-main: main of P is vacant (generation N, last held by …); …`, so the old
anchored regex never matched and the vacant-main wake never ran (010 msg b0386381).

Fixtures in tests/unit/fixtures/t5473/ were captured from the installed termlink
(0.12.13+465.gee065fa89), read-only `main am-i` on 2026-12-03, nothing claimed:
  held_other.*         --session 00000000-… against this project's held lease (exit 1)
  held_me.*            --session <the current holder> (exit 0)
  vacant_never_held.*  --project zz-t5473-fixture-probe, a never-claimed lease (exit 1)
  vacant_reported_010.txt  the exact line from 010's report (vacant WITH a last holder),
                       verbatim — a live vacant-with-holder lease could not be produced safely.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

FW_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW_ROOT))

from lib.sidecar import main_session as ms  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "t5473"


def fx(name: str) -> str:
    return (FIX / name).read_text()


def runner(rc: int, json_out: str | None, text_out: str = "", json_err: str = ""):
    """A termlink double: answers --json with json_out, plain am-i with text_out."""
    calls = []

    def run(argv, **_):
        calls.append(list(argv[1:]))
        if "--json" in argv:
            if json_out is None:   # an older termlink without --json on am-i
                return subprocess.CompletedProcess(argv, 2, "", json_err)
            return subprocess.CompletedProcess(argv, rc, json_out, "")
        return subprocess.CompletedProcess(argv, rc, text_out, "")
    run.calls = calls
    return run


OLD_JSON_ERR = ("error: unexpected argument '--json' found\n\n"
                "Usage: termlink main am-i [OPTIONS]\n")


def test_fixtures_are_the_real_shapes():
    assert fx("vacant_reported_010.txt").startswith("not-main: main of 010-termlink is vacant (generation 3, last held by")
    assert fx("vacant_never_held.txt").startswith("not-main: main of zz-t5473-fixture-probe is vacant (generation 0);")
    assert json.loads(fx("vacant_never_held.json"))["state"] == "vacant"
    assert json.loads(fx("held_other.json"))["state"] == "held"
    assert json.loads(fx("held_me.json"))["verdict"] == "main"


def test_the_t5459_regex_bug_is_gone_on_the_real_text_lines():
    for name, gen in (("vacant_reported_010.txt", 3), ("vacant_never_held.txt", 0)):
        m = ms._VACANT.search(fx(name))
        assert m and int(m.group("gen")) == gen, name


def test_real_vacant_json_is_vacant_with_generation():
    d = ms.ask_detail("s", runner=runner(1, fx("vacant_never_held.json")))
    assert (d["answer"], d["vacant"], d["generation"], d["source"]) == (ms.NOT_MAIN, True, 0, "json")
    assert ms.ask("s", runner=runner(1, fx("vacant_never_held.json")))[2] is True


def test_vacant_json_names_the_last_holder():
    # Real gen-0 JSON with the last holder from 010's report filled in (the only field
    # a never-claimed lease cannot show); status JSON uses the same holder/previous keys.
    data = json.loads(fx("vacant_never_held.json"))
    data.update(generation=3, previous={"session": "10c2f139-7c28", "host": "dimitrimintdev"})
    d = ms.ask_detail("s", runner=runner(1, json.dumps(data)))
    assert (d["vacant"], d["generation"], d["last_holder"]) == (True, 3, "10c2f139-7c28")


def test_real_vacant_text_lines_are_vacant_on_a_termlink_without_json():
    for name, gen, last in (("vacant_reported_010.txt", 3, "10c2f139…@dimitrimintdev"),
                            ("vacant_never_held.txt", 0, None)):
        r = runner(1, None, fx(name), OLD_JSON_ERR)
        d = ms.ask_detail("s", runner=r)
        assert (d["answer"], d["vacant"], d["generation"], d["last_holder"], d["source"]) == \
            (ms.NOT_MAIN, True, gen, last, "text"), name
        assert [c[-1] for c in r.calls] == ["--json", "s"]   # asked JSON, then text
        a, holder, vacant = ms.ask("s", runner=runner(1, None, fx(name), OLD_JSON_ERR))
        assert (a, vacant) == (ms.NOT_MAIN, True) and "\n" not in holder


def test_text_on_the_json_call_is_still_read_as_text():
    # A stub (or wrapper) that ignores --json and prints the text line.
    a, _h, vacant = ms.ask("s", runner=runner(1, fx("vacant_reported_010.txt")))
    assert (a, vacant) == (ms.NOT_MAIN, True)


def test_held_by_another_is_unchanged():
    for r in (runner(1, fx("held_other.json")), runner(1, None, fx("held_other.txt"), OLD_JSON_ERR),
              runner(1, fx("held_other.txt"))):
        a, holder, vacant = ms.ask("s", runner=r)
        assert (a, vacant) == (ms.NOT_MAIN, False)
        assert holder.startswith("not-main: held by main 087d333f-7dd9-4211-90d2-8dfe791ceb11@")


def test_held_by_me_is_unchanged():
    for r in (runner(0, fx("held_me.json")), runner(0, None, fx("held_me.txt"), OLD_JSON_ERR)):
        a, holder, vacant = ms.ask("s", runner=r)
        assert (a, vacant) == (ms.MAIN, False)
        assert holder.startswith("main: this session is main of 999-Agentic-Engineering-Framework (generation 23)")


def test_garbage_is_not_vacant_and_says_why():
    for out in ("", "something else entirely\n", "{not json", json.dumps({"state": "weird"}),
                json.dumps([1, 2])):
        d = ms.ask_detail("s", runner=runner(1, out))
        assert d["answer"] == ms.NOT_MAIN and d["vacant"] is False and d["reason"], out
    d = ms.ask_detail("s", runner=runner(1, "something else entirely\n"))
    assert "not understood" in d["reason"] and "not understood" in d["holder"]


def test_missing_verb_and_failures_unchanged():
    missing = "error: unrecognized subcommand 'main'\n"
    r = runner(2, None, "", missing)
    assert ms.ask("s", runner=lambda argv, **k: subprocess.CompletedProcess(argv, 2, "", missing)) \
        == (ms.UNSUPPORTED, "", False)
    assert ms.ask("s", runner=lambda argv, **k: subprocess.CompletedProcess(argv, 2, "", "hub down")) \
        == (ms.UNKNOWN, "", False)
    assert ms.ask("", runner=r) == (ms.UNKNOWN, "", False)
