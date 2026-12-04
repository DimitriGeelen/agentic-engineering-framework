"""T-5544: a dm-handled line hides a peer's DM only when it says how it was handled.

Origin: 150-skills-manager's 2026-11-21 bug report on
dm:3bba15e681b3a078:9219671e28054458 offset 4 was fixed (T-5373) and listed by
`fw sidecar alerts`, then silenced on 2026-11-25 by a BARE line in
.context/sidecar/dm-handled (commit 4537fa90e). Nobody replied on the rail; 150
heard nothing for 13 days. A bare line must not hide mail.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lib.sidecar import dm  # noqa: E402

RAIL = "dm:3bba15e681b3a078:9219671e28054458"


def _write(tmp_path, text):
    f = tmp_path / dm.HANDLED_FILE
    f.parent.mkdir(parents=True)
    f.write_text(text, encoding="utf-8")


def test_bare_line_hides_nothing(tmp_path):
    _write(tmp_path, f"{RAIL} 4\n")
    assert dm._handled(tmp_path) == set()


def test_empty_note_hides_nothing(tmp_path):
    _write(tmp_path, f"{RAIL} 4   #   \n")
    assert dm._handled(tmp_path) == set()


def test_line_with_note_hides_the_post(tmp_path):
    _write(tmp_path, f"# header\n{RAIL} 4  # fixed by T-5373, 150 told on the rail\n")
    assert dm._handled(tmp_path) == {(RAIL, 4)}


def test_bare_lines_are_reported(tmp_path):
    _write(tmp_path, f"# header\n{RAIL} 4\n{RAIL} 5  # answered\nbad line\n")
    assert dm.unexplained_handled(tmp_path) == [(RAIL, 4)]
