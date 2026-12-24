"""T-5849: under claude-fw the host-key DM transition was silently off.

bin/claude-fw (T-4454) exports TERMLINK_IDENTITY_FILE=<configured RAIL_IDENTITY_FILE> once the key
file exists. identity.termlink_env returned early on any inherited selector and never set
APPLIED_MARKER, and identity.apply returned early when the inherited file already equalled the
chosen one, so dm.legacy_host_fingerprint() was None and DMs still addressed to the old host
fingerprint were never read. Reported by AEF-ontology-agent's reviewer (msg 180539ac).

An inherited selector that IS this project's configured key, with the switch on, is the
documented transition; any other inherited key is the operator's choice and stays no transition.
"""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.sidecar import dm, identity  # noqa: E402
from test_sidecar_rail_identity_t4311 import HOST_FP, _configure, project  # noqa: E402,F401


def test_claude_fw_exported_configured_key_is_the_transition(project, monkeypatch):
    key = _configure(project)                       # switch on, RAIL_IDENTITY_FILE configured
    monkeypatch.setenv("TERMLINK_IDENTITY_FILE", key)   # what claude-fw exports
    env = identity.termlink_env()
    assert env[identity.APPLIED_MARKER] == key
    identity.apply()
    assert os.environ.get(identity.APPLIED_MARKER) == key
    assert dm.legacy_host_fingerprint() == HOST_FP


def test_exported_configured_key_with_switch_off_is_no_transition(project, monkeypatch):
    key = _configure(project, switch=None)
    monkeypatch.setenv("TERMLINK_IDENTITY_FILE", key)
    assert identity.APPLIED_MARKER not in identity.termlink_env()
    identity.apply()
    assert dm.legacy_host_fingerprint() is None


def test_an_inherited_other_key_is_still_no_transition(project, monkeypatch):
    _configure(project)
    monkeypatch.setenv("TERMLINK_IDENTITY_FILE", "/operator/chosen.key")
    assert identity.APPLIED_MARKER not in identity.termlink_env()
    identity.apply()
    assert dm.legacy_host_fingerprint() is None


def test_inherited_agent_id_is_still_no_transition(project, monkeypatch):
    _configure(project)
    monkeypatch.setenv("TERMLINK_AGENT_ID", "someone")
    assert identity.APPLIED_MARKER not in identity.termlink_env()


def test_same_key_spelled_differently_is_the_transition(project, monkeypatch):
    key = _configure(project)
    spelled = str(Path(key).parent / "." / Path(key).name)   # .../.context/./rail-identity.key
    monkeypatch.setenv("TERMLINK_IDENTITY_FILE", spelled)
    assert identity.termlink_env()[identity.APPLIED_MARKER]
