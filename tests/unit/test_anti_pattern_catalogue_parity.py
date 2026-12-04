"""T-5514: every pattern the reviewer scanner runs has a catalogue entry.

Ring20 (their T-2929/T-2103) found 4 ids in SCANNED_PATTERN_IDS with no entry in
policy/anti-patterns.yaml: ac-evidence-untick, ac-negative-evidence,
worktree-handoff-durability, write-set-underdeclared. Each detector shipped
without one because nothing tied the two lists together. This test does.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.reviewer import static_scan as ss  # noqa: E402

CATALOGUE = ROOT / "policy" / "anti-patterns.yaml"
VENDORED = ROOT / ".agentic-framework" / "policy" / "anti-patterns.yaml"


def _ids(path: Path) -> set[str]:
    data = yaml.safe_load(path.read_text())
    return {p["id"] for p in data["patterns"]}


def test_every_scanned_id_has_a_catalogue_entry():
    missing = sorted(set(ss.SCANNED_PATTERN_IDS) - _ids(CATALOGUE))
    assert not missing, (
        f"scanned pattern ids with no entry in {CATALOGUE.relative_to(ROOT)}: {missing}. "
        "Add a catalogue entry for each new detector (T-5514)."
    )


def test_catalogue_entries_have_required_fields_and_resolving_detector_ref():
    data = yaml.safe_load(CATALOGUE.read_text())
    for p in data["patterns"]:
        for field in ("id", "name", "detection_confidence", "lie_severity",
                      "detector_ref", "description"):
            assert p.get(field), f"{p.get('id')}: missing {field}"
        mod_name, _, func = p["detector_ref"].partition(":")
        mod = importlib.import_module(mod_name)
        assert callable(getattr(mod, func, None)), (
            f"{p['id']}: detector_ref {p['detector_ref']} does not resolve"
        )


def test_vendored_catalogue_covers_every_scanned_id():
    # Consumers read the vendored copy; it must not lag the scanner either.
    if not VENDORED.is_file():
        pytest.skip("no vendored .agentic-framework copy in this checkout")
    missing = sorted(set(ss.SCANNED_PATTERN_IDS) - _ids(VENDORED))
    assert not missing, f"vendored catalogue lacks: {missing} (run bin/fw vendor self)"
