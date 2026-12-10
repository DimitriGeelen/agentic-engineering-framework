"""TERMINAL_ENABLED: whether the Watchtower web terminal runs (T-5637).

Default 0: the terminal socket handlers, the /api/sessions and
/api/termlink/sessions routes and the menu entry are off, and /terminal shows
how to turn it on. Resolution: env FW_TERMINAL_ENABLED > .framework.yaml
TERMINAL_ENABLED > 0 (lib/config.sh FW_CONFIG_REGISTRY). Read on every call, so
`fw config set TERMINAL_ENABLED 0` takes effect without a restart.
"""
import os
import re
from pathlib import Path

KEY = "TERMINAL_ENABLED"
ENDPOINT = "terminal.terminal_page"
DISABLED_REASON = (
    "The Watchtower terminal is disabled (TERMINAL_ENABLED=0). "
    "Enable it with: fw config set TERMINAL_ENABLED 1"
)


def _project_root() -> Path:
    # T-5678: PROJECT_ROOT may be a str (tests and callers set it so); a str / str raised TypeError.
    from web.shared import PROJECT_ROOT
    return Path(PROJECT_ROOT)


def terminal_enabled() -> bool:
    val = os.environ.get("FW_" + KEY)
    if val is None:
        try:
            text = (_project_root() / ".framework.yaml").read_text(
                encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        m = re.search(r"^\s*" + KEY + r"\s*:\s*(\S+)", text, re.M)
        val = m.group(1).strip("\"'") if m else ""
    return val.strip().lower() in ("1", "true", "yes", "on")


def without_terminal(groups):
    """Return nav groups with the terminal entry removed (subsections kept)."""
    def _filter(items):
        out = []
        for it in items:
            if len(it) == 2 and isinstance(it[1], list):
                out.append((it[0], _filter(it[1])))
            elif not (len(it) >= 2 and it[1] == ENDPOINT):
                out.append(it)
        return out
    return [(name, _filter(items)) for name, items in groups]
