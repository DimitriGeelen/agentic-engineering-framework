"""T-5102: mail_hub key in .framework.yaml — shape check, setter, getter.

TermLink format V-7: mail_hub: {id: <16 lowercase hex>, address: <host:port>}.
AEF checks shape only (no network). TermLink P-11 reads the key.
"""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "lib"))

import mail_hub  # noqa: E402

GOOD_ID = "0123456789abcdef"


def _f(value):
    return mail_hub.findings({"mail_hub": value})


def test_absent_is_silent():
    assert mail_hub.findings({"project_name": "x"}) == []
    assert mail_hub.findings({}) == []


@pytest.mark.parametrize("addr", ["hub.local:4001", "192.168.10.1:1", "[::1]:65535", "h:9100"])
def test_well_formed_is_silent(addr):
    assert _f({"id": GOOD_ID, "address": addr}) == []


@pytest.mark.parametrize("value,field", [
    ("hub:1", "mail_hub"),                                  # not a map
    (None, "mail_hub"),                                     # empty
    (["a"], "mail_hub"),
    ({"address": "h:1"}, "mail_hub.id"),                    # missing id
    ({"id": GOOD_ID}, "mail_hub.address"),                  # missing address
    ({"id": GOOD_ID, "address": "h:1", "x": 1}, "mail_hub.x"),  # extra field
    ({"id": GOOD_ID[:-1], "address": "h:1"}, "mail_hub.id"),    # 15 chars
    ({"id": GOOD_ID + "0", "address": "h:1"}, "mail_hub.id"),   # 17 chars
    ({"id": GOOD_ID.upper(), "address": "h:1"}, "mail_hub.id"), # uppercase
    ({"id": "0123456789abcdeg", "address": "h:1"}, "mail_hub.id"),  # non-hex
    ({"id": 1234567890123456, "address": "h:1"}, "mail_hub.id"),    # YAML read a number
    ({"id": GOOD_ID, "address": "hub.local"}, "mail_hub.address"),  # no port
    ({"id": GOOD_ID, "address": "hub.local:"}, "mail_hub.address"),
    ({"id": GOOD_ID, "address": ":4001"}, "mail_hub.address"),      # no host
    ({"id": GOOD_ID, "address": "h:0"}, "mail_hub.address"),        # port low
    ({"id": GOOD_ID, "address": "h:65536"}, "mail_hub.address"),    # port high
    ({"id": GOOD_ID, "address": "h:40a1"}, "mail_hub.address"),
    ({"id": GOOD_ID, "address": "::1:4001"}, "mail_hub.address"),   # unbracketed v6
    ({"id": GOOD_ID, "address": "h h:4001"}, "mail_hub.address"),
    ({"id": GOOD_ID, "address": 4001}, "mail_hub.address"),
])
def test_malformed_names_the_field(value, field):
    out = _f(value)
    assert out, value
    assert any(line.startswith(field + ":") for line in out), out


def _run(*args):
    return subprocess.run([sys.executable, os.path.join(ROOT, "lib", "mail_hub.py"), *args],
                          capture_output=True, text=True)


def test_cli_check_file(tmp_path):
    p = tmp_path / ".framework.yaml"
    p.write_text("project_name: x\n")
    assert _run("check", str(p)).returncode == 0
    p.write_text("project_name: x\nmail_hub:\n  id: abc\n  address: h:1\n")
    r = _run("check", str(p))
    assert r.returncode == 1 and "mail_hub.id:" in r.stdout
    assert _run("check", str(tmp_path / "missing.yaml")).returncode == 0


SAMPLE = """# project config — comment kept
project_name: demo
version: 1.0.0
upstream_repo: https://example.invalid/a/very/long/path/that/must/not/fold/onto/a/continuation/line/at/all
CONTEXT_WINDOW: 975000   # trailing comment
watchtower:
  port: 3001
"""


def test_set_get_round_trip_keeps_other_lines(tmp_path):
    p = tmp_path / ".framework.yaml"
    p.write_text(SAMPLE)
    r = _run("set", str(p), "--id", GOOD_ID, "--address", "hub.local:4001")
    assert r.returncode == 0, r.stderr
    text = p.read_text()
    assert text.startswith(SAMPLE)   # every pre-existing line unchanged
    r = _run("get", str(p))
    assert r.returncode == 0
    assert json.loads(r.stdout) == {"id": GOOD_ID, "address": "hub.local:4001"}
    # replace in place: still one mail_hub block, rest unchanged
    p.write_text(text + "TRAILER: 1\n")
    r = _run("set", str(p), "--id", "fedcba9876543210", "--address", "[::1]:9")
    assert r.returncode == 0, r.stderr
    new = p.read_text()
    assert new.startswith(SAMPLE) and new.endswith("TRAILER: 1\n")
    assert new.count("mail_hub:") == 1
    assert json.loads(_run("get", str(p)).stdout) == {"id": "fedcba9876543210", "address": "[::1]:9"}
    assert mail_hub.check_file(str(p)) == []


def test_all_digit_id_survives_round_trip(tmp_path):
    p = tmp_path / ".framework.yaml"
    p.write_text("project_name: x\n")
    assert _run("set", str(p), "--id", "0123456789012345", "--address", "h:1").returncode == 0
    assert mail_hub.check_file(str(p)) == []


def test_set_refuses_malformed_and_writes_nothing(tmp_path):
    p = tmp_path / ".framework.yaml"
    p.write_text(SAMPLE)
    r = _run("set", str(p), "--id", "ABC", "--address", "hub.local")
    assert r.returncode != 0
    assert "mail_hub.id:" in r.stderr and "mail_hub.address:" in r.stderr
    assert p.read_text() == SAMPLE


def test_get_absent_exits_1(tmp_path):
    p = tmp_path / ".framework.yaml"
    p.write_text(SAMPLE)
    r = _run("get", str(p))
    assert r.returncode == 1 and r.stdout == ""
