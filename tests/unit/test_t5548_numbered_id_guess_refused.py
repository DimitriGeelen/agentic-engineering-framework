"""T-5548 (010 T-3903 finding 1): an unknown numbered `NNN-name` is not guessed onto this hub.

Before its peer entry was learned, every send to `150-skills-manager` landed in
inbox:<own hub>/150-skills-manager, was reported sent, and was read by nobody: the
`NNN-` numbering alone made `resolve()` call it "project address on this hub".
"""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

PEERS = {"010-termlink": {"circuit": "h0/010-termlink", "hub_id": "h0"},
         "200-elsewhere": {"circuit": "h1/200-elsewhere", "hub_id": "h1"}}


@pytest.fixture()
def addr(monkeypatch, tmp_path):
    import lib.sidecar.addressing as a
    importlib.reload(a)
    # Fixture host: our project and one sibling checkout live under tmp_path.
    ours = tmp_path / "999-us"
    ours.mkdir()
    sib = tmp_path / "055-sibling"
    sib.mkdir()
    (sib / ".framework.yaml").write_text("project: 055-sibling\n")
    (tmp_path / "077-no-framework").mkdir()      # a directory, not a project
    monkeypatch.setattr(a.circuit.outbox, "_root", lambda: ours)
    monkeypatch.setattr(a.circuit, "project_id", lambda: "999-us")
    monkeypatch.setattr(a, "load_peers", lambda: {"peers": PEERS})
    monkeypatch.setattr(a, "own_hub_id", lambda: "h0")
    monkeypatch.setattr(a, "hub_arg_for", lambda hub_id, **kw: f"profile-{hub_id}")
    monkeypatch.setattr(a, "_subagent_evidence", lambda name, runner: None)
    return a


def test_unknown_numbered_id_is_refused_not_guessed(addr):
    with pytest.raises(addr.AddressError) as e:
        addr.resolve("150-skills-manager")
    msg = str(e.value)
    assert "150-skills-manager" in msg and "nothing posted" in msg
    assert "peer directory" in msg and "--hub <profile>" in msg and "--level project" in msg


def test_a_numbered_directory_without_framework_is_still_refused(addr):
    with pytest.raises(addr.AddressError):
        addr.resolve("077-no-framework")


def test_our_own_id_resolves_here(addr):
    assert addr.resolve("999-us")["circuit"] == "h0/999-us"


def test_a_sibling_checkout_resolves_here(addr):
    got = addr.resolve("055-sibling")
    assert got["circuit"] == "h0/055-sibling" and got["how"] == "project address on this hub"


def test_a_known_peer_resolves_from_the_directory(addr):
    assert addr.resolve("010-termlink")["circuit"] == "h0/010-termlink"
    remote = addr.resolve("200-elsewhere")
    assert remote["circuit"] == "h1/200-elsewhere" and remote["hub"] == "profile-h1"


def test_explicit_level_project_keeps_its_meaning(addr):
    assert addr.resolve("150-skills-manager", level="project")["circuit"] == "h0/150-skills-manager"


def test_explicit_circuit_is_untouched(addr):
    assert addr.resolve("h1/150-skills-manager")["circuit"] == "h1/150-skills-manager"
