"""T-5678: web/terminal_gate.terminal_enabled() must work when web.shared.PROJECT_ROOT is a str.

Origin: node1 nightly 2026-12-09 — the approvals page context raised
TypeError: unsupported operand type(s) for /: 'str' and 'str' (T-5637's gate assumed a Path).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import web.shared as shared  # noqa: E402
from web import terminal_gate  # noqa: E402


def test_str_project_root_reads_setting_on(tmp_path, monkeypatch):
    monkeypatch.delenv("FW_TERMINAL_ENABLED", raising=False)
    (tmp_path / ".framework.yaml").write_text("TERMINAL_ENABLED: 1\n")
    monkeypatch.setattr(shared, "PROJECT_ROOT", str(tmp_path))
    assert terminal_gate.terminal_enabled() is True


def test_str_project_root_default_off(tmp_path, monkeypatch):
    monkeypatch.delenv("FW_TERMINAL_ENABLED", raising=False)
    (tmp_path / ".framework.yaml").write_text("PORT: 3000\n")
    monkeypatch.setattr(shared, "PROJECT_ROOT", str(tmp_path))
    assert terminal_gate.terminal_enabled() is False


def test_path_project_root_still_works(tmp_path, monkeypatch):
    monkeypatch.delenv("FW_TERMINAL_ENABLED", raising=False)
    (tmp_path / ".framework.yaml").write_text("TERMINAL_ENABLED: 1\n")
    monkeypatch.setattr(shared, "PROJECT_ROOT", tmp_path)
    assert terminal_gate.terminal_enabled() is True
