"""Is the web terminal on, on the server under test? (T-5638)

Since T-5637 the terminal is off unless TERMINAL_ENABLED is 1: /terminal renders a
"disabled" page (HTTP 200) and every /api/sessions and /api/termlink/sessions route
answers 403 naming the setting. A terminal test that only checks for a 200 would then
pass against the disabled page and prove nothing. Tests that exercise the terminal take
the `require_terminal` fixture (conftest.py), which asks the server once and skips with
SKIP_REASON when the terminal is off.

The suite does not switch the terminal on by itself: it may be talking to an adopted,
long-running Watchtower, and a terminal is a shell for anyone who can reach the port
(T-5635). Run them on with `FW_TERMINAL_ENABLED=1` in the environment of the pytest run
that starts the test server (conftest passes its environment through).

Standalone (no conftest import) so unit tests can import it, like target.py.
"""
import urllib.error
import urllib.request

PROBE_PATH = "/api/sessions"
SKIP_REASON = (
    "web terminal is off on the server under test (TERMINAL_ENABLED=0, T-5637); "
    "these tests would only see the disabled page. Run with FW_TERMINAL_ENABLED=1 "
    "in the environment of the pytest run that starts the test server"
)


def classify(status, body):
    """'off' when the server answered the T-5637 refusal, 'on' when the session route
    answered at all otherwise, 'unknown' when nothing usable came back."""
    if status == 403 and "TERMINAL_ENABLED" in (body or ""):
        return "off"
    if status is None:
        return "unknown"
    return "on"


def probe(base_url, timeout=5):
    """Ask the server once; returns 'on', 'off' or 'unknown'."""
    try:
        with urllib.request.urlopen(f"{base_url}{PROBE_PATH}", timeout=timeout) as r:
            return classify(r.status, r.read(4096).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        try:
            body = e.read(4096).decode("utf-8", "replace")
        except Exception:
            body = ""
        return classify(e.code, body)
    except (urllib.error.URLError, OSError):
        return classify(None, "")
