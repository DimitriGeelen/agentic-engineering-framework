"""T-2768 (T-2757 IW-4): the /designer placeholder names a source + LAN precondition."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from web.blueprints.designer import _placeholder  # noqa: E402


def _body(pin):
    return _placeholder(pin).get_data(as_text=True)


def test_placeholder_names_every_source_and_lan_precondition():
    body = _body({
        "version": "9.9.9",
        "sha256": "a" * 64,
    })
    assert "fw designer install" in body
    assert "fw designer sync --from-tag" in body
    assert "DESIGNER_SOURCE_ORIGIN" in body
    assert "LAN" in body
    assert "reachable from this host" in body
    assert "fw designer sync --from &lt;file&gt;" in body


def test_placeholder_does_not_print_a_legacy_pin_origin():
    """T-5896: the origin is host-local; the page names the setting, not the address."""
    body = _body({"version": "9.9.9", "sha256": "a" * 64,
                  "source_origin": "ssh://git@lan-host.example:6611/workflow-designer"})
    assert "lan-host.example" not in body
    assert "DESIGNER_SOURCE_ORIGIN" in body
