"""T-5659 — a hubs.toml profile with a token_file is a credential.

termlink profiles may carry `token_file` (a hub-minted token, `termlink remote
profile add --token-file`, termlink T-3543) instead of `secret`/`secret_file`.
`_credential_gap` used to know only the latter two, so such a profile was
reported as "sets neither secret_file nor secret" and the send was refused.
Reported by aef-greenfield-test (their T-374).
"""

import importlib
import os
from pathlib import Path

import pytest

HUB = "192.168.10.122:19100"


@pytest.fixture()
def tt(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    import lib.sidecar.termlink_transport as mod
    importlib.reload(mod)
    return mod


def _gap(tt, tmp_path, **prof):
    profiles = [dict(prof, name="pool", address=HUB)]
    return tt._credential_gap(HUB, profiles, None, tmp_path / "hubs.toml")


def _file(tmp_path, name):
    p = tmp_path / name
    p.write_text("tok")
    return p


def test_readable_token_file_is_a_credential(tt, tmp_path):
    assert _gap(tt, tmp_path, token_file=str(_file(tmp_path, "pool.token"))) is None


def test_missing_token_file_gets_its_own_message(tt, tmp_path):
    gone = tmp_path / "gone.token"
    gap = _gap(tt, tmp_path, token_file=str(gone))
    assert gap is not None
    assert f"names token_file {gone}" in gap[0]
    assert "sets neither" not in gap[0]


def test_unreadable_token_file_via_access_check(tt, tmp_path, monkeypatch):
    # Root reads everything, so pin "unreadable" through os.access itself.
    p = _file(tmp_path, "locked.token")
    real = os.access
    monkeypatch.setattr(tt.os, "access",
                        lambda path, mode: False if Path(path) == p else real(path, mode))
    gap = _gap(tt, tmp_path, token_file=str(p))
    assert gap is not None
    assert f"names token_file {p}, which is missing or unreadable" in gap[0]


def test_secret_still_wins(tt, tmp_path):
    assert _gap(tt, tmp_path, secret="ab" * 32, token_file=str(tmp_path / "gone")) is None


def test_readable_secret_file_unchanged(tt, tmp_path):
    assert _gap(tt, tmp_path, secret_file=str(_file(tmp_path, "s.hex"))) is None


def test_missing_secret_file_message_unchanged(tt, tmp_path):
    gone = tmp_path / "gone.hex"
    gap = _gap(tt, tmp_path, secret_file=str(gone))
    assert f"profile pool in {tmp_path / 'hubs.toml'} names secret_file {gone}, " \
           "which is missing or unreadable" in gap[0]
    assert "token_file" not in gap[0]


def test_no_credential_message_unchanged(tt, tmp_path):
    gap = _gap(tt, tmp_path)
    assert f"profile pool in {tmp_path / 'hubs.toml'} sets neither secret_file nor secret" in gap[0]


def test_broken_secret_file_and_readable_token_file(tt, tmp_path):
    # The authenticated read (fleet doctor) decides between them; the
    # pre-check must not refuse a profile that carries a usable credential.
    assert _gap(tt, tmp_path, secret_file=str(tmp_path / "gone.hex"),
                token_file=str(_file(tmp_path, "pool.token"))) is None


def test_probe_hub_reaches_fleet_doctor_with_token_file(tt, tmp_path):
    tok = _file(tmp_path, "pool.token")
    d = tmp_path / ".termlink"
    d.mkdir()
    (d / "hubs.toml").write_text(f'[hubs.pool]\naddress = "{HUB}"\ntoken_file = "{tok}"\n')
    profiles, err = tt.hub_profiles(HUB)
    assert err is None and tt._credential_gap(HUB, profiles, err, d / "hubs.toml") is None
