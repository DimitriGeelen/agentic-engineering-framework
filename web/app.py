#!/usr/bin/env python3
"""
Watchtower — Agentic Engineering Framework Web UI

Flask application serving the Watchtower command center with htmx-powered
SPA-like navigation and Pico CSS styling.

Usage:
    python3 web/app.py [--port PORT]
    fw serve [--port PORT]
    gunicorn -w 2 -b 0.0.0.0:5050 web.wsgi:application

Environment:
    PROJECT_ROOT  — Project directory (default: auto-detect from app.py location)
    FW_PORT       — Port number (default: 3000)
    FW_SECRET_KEY — Required in production (gunicorn). Auto-generated in dev.
"""

import argparse
import datetime
import logging
import os
import re
import secrets
import signal
import sys

from flask import Flask, abort, jsonify, render_template, request, session

from web.config import Config
from web.warmup import WARMUP_STATE, start_cache_warmup, warm_before_serve
from web.shared import APP_DIR, NAV_ITEMS, NAV_GROUPS, PROJECT_ROOT, build_ambient

log = logging.getLogger(__name__)

# T-4061 (arc-001 F-9): werkzeug writes one access-log line per request with the
# full request target, query string included, so a GET ?q=<query> put the query
# text in the log. The filter rewrites q= / query= values before any handler
# formats the record. POST bodies never reach the log line.
_QUERY_PARAM_RE = re.compile(r"([?&](?:q|query)=)[^\s&\"]*")


class QueryRedactFilter(logging.Filter):
    """Redact search/ask query values from request-log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = _QUERY_PARAM_RE.sub(r"\1[redacted]", message)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


logging.getLogger("werkzeug").addFilter(QueryRedactFilter())


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

def _resolve_secret_key(project_root) -> tuple[str, str]:
    """Three-source resolver: env → file → generate-and-persist.

    Returns (key, source_label) so the caller can log the provenance
    without logging the key itself. Persisted file is chmod 0600.

    T-1302/T-1306: prevents CSRF breakage after every Watchtower restart.
    T-4062: an EXISTING key file is tightened too. The 0600 used to apply only
    to a file this function generated, so a file left group- or world-readable
    (or carrying a POSIX ACL grant) stayed that way indefinitely.
    """
    if Config.SECRET_KEY:
        return Config.SECRET_KEY, "env"

    from pathlib import Path as _Path
    key_file = _Path(project_root) / ".context" / "working" / ".fw-secret-key"
    if key_file.is_file():
        _tighten_secret_key_file(key_file)
        key = key_file.read_text().strip()
        if key:
            return key, "file"

    key = secrets.token_hex(32)
    key_file.parent.mkdir(parents=True, exist_ok=True)
    # T-4062: create at 0600 from the start — write_text() would create it at
    # the umask's mode and only then chmod, leaving a window where it is readable.
    fd = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(key)
    os.chmod(key_file, 0o600)
    return key, "generated"


def _tighten_secret_key_file(key_file) -> None:
    """T-4062: force an existing secret-key file to owner-only access.

    chmod 0600 clears group/other mode bits. A POSIX ACL grant survives a chmod
    that leaves the group bits at zero, so it is removed with `setfacl -b` (the
    owner-only mode is then the whole policy). Where setfacl is not installed the
    grant cannot be removed here; say so and name the file rather than pass silently.
    """
    import shutil
    import subprocess

    key_file = str(key_file)
    if os.stat(key_file).st_mode & 0o077:
        log.warning("Tightening %s to 0600 (was group/world-accessible)", key_file)
        os.chmod(key_file, 0o600)
    if shutil.which("setfacl"):
        result = subprocess.run(
            ["setfacl", "-b", key_file], capture_output=True, text=True, check=False
        )
        if result.returncode != 0:
            log.warning(
                "setfacl -b failed on %s (rc=%d): %s",
                key_file, result.returncode, result.stderr.strip(),
            )
    else:
        log.warning(
            "setfacl not installed — cannot verify %s has no POSIX ACL grant; "
            "check with getfacl and run setfacl -b if needed", key_file,
        )


def session_cookie_name(port) -> str:
    """T-3065: the cookie slot is named for the port actually being served.

    One definition of the naming rule, called from two places, because the port
    is not knowable at the same moment in both. `create_app()` runs at import
    (module-level `app` below) and can only see the environment; the `--port`
    flag does not exist until `main()` parses it. T-2278 named the cookie from
    `Config.PORT` alone, which reads FW_PORT-or-3000 once at import and is never
    updated by the flag — so `fw serve --port 3012` served 3012 and emitted
    `fw_session_3000`, colliding with a :3000 instance in the one slot the
    scoping exists to split apart.
    """
    return f"fw_session_{port}"


def apply_session_cookie_name(app, port) -> None:
    """Re-scope an already-built app's cookie slot to its real listen port.

    Safe to call any time before the first request — Flask reads
    SESSION_COOKIE_NAME per-request, not at construction.
    """
    app.config["SESSION_COOKIE_NAME"] = session_cookie_name(port)


def create_app() -> Flask:
    """Create and configure the Watchtower Flask application."""
    app = Flask(
        __name__,
        template_folder=str(APP_DIR / "templates"),
        static_folder=str(APP_DIR / "static"),
    )

    # Secret key: env wins; else persisted file; else generate+persist (T-1306)
    app.secret_key, _key_source = _resolve_secret_key(PROJECT_ROOT)
    if _key_source != "env":
        log.warning(
            "FW_SECRET_KEY not set — using %s key at "
            "PROJECT_ROOT/.context/working/.fw-secret-key. "
            "Set FW_SECRET_KEY for production deployment.",
            _key_source,
        )

    # T-2278 (T-2277 Leg A): port-scoped session cookie name.
    # Multiple Watchtower instances on the same host share Flask's default
    # SESSION_COOKIE_NAME="session" — RFC 6265 ignores port when scoping
    # cookies, so visits across instances overwrite each other's session
    # cookie, breaking CSRF on every cross-tab POST (403 Forbidden).
    # Scoping the name by port allocates a distinct browser cookie slot
    # per instance.
    #
    # T-3065: this is the ENVIRONMENT-only default. `Config.PORT` is read once at
    # import and knows nothing about `--port`, so this line alone was false for
    # every flag-started instance. `main()` calls apply_session_cookie_name()
    # with the resolved port; do not treat this line as the whole guarantee.
    apply_session_cookie_name(app, Config.PORT)

    # -------------------------------------------------------------------
    # CSRF protection
    # -------------------------------------------------------------------

    def generate_csrf_token():
        """Return the current CSRF token, creating one if needed."""
        if "_csrf_token" not in session:
            session["_csrf_token"] = secrets.token_hex(32)
        return session["_csrf_token"]

    @app.before_request
    def csrf_protect():
        """Validate CSRF token on state-changing requests."""
        if request.method in ("POST", "PATCH", "PUT", "DELETE"):
            # Skip CSRF for health endpoint only
            if request.endpoint == "health":
                return
            # T-409: Search endpoints use JSON + fetch (same-origin only)
            if request.path.startswith("/search/") and request.is_json:
                return
            # T-2529: the vendored 832 Workflow Designer gallery client (served
            # read-only at /designer) POSTs to /api/save|/api/delete with no CSRF
            # token — its gallery-server contract predates AEF's CSRF layer (T-1343)
            # and we cannot edit the foreign build to inject one. Exempt its
            # mutating endpoints: same-origin fetches from the served /designer
            # page, trusted-LAN dashboard threat model, recoverable map data.
            # (GET /api/list|/api/versions|/api/version never reach here — CSRF
            # only fires on state-changing methods.)
            if (request.endpoint or "").startswith("designer_api."):
                return
            # T-5262: the project's csrf-exemption entries, applied only to endpoints
            # whose startup probe proved they refuse requests without a valid
            # credential (web/project_extensions.py). The probe's own requests carry
            # a per-startup secret in the WSGI environ, never settable by a client.
            from web import project_extensions as _pext_csrf
            if request.endpoint and request.endpoint in _pext_csrf.exempt_endpoints(app):
                return
            if _pext_csrf.probe_request(app, request.environ):
                return
            # T-1343 / G-048: /api/* blanket exemption removed. State-mutating
            # /api/* endpoints now require X-CSRF-Token header or _csrf_token
            # form field (read-only GET /api/* are untouched — CSRF only fires
            # on POST/PATCH/PUT/DELETE).
            token = (
                request.form.get("_csrf_token")
                or request.headers.get("X-CSRF-Token")
            )
            if not token or token != session.get("_csrf_token"):
                abort(403, description="CSRF token missing or invalid")

    app.jinja_env.globals["csrf_token"] = generate_csrf_token

    # Dynamic version from git tags (T-386)
    import subprocess as _sp
    try:
        _ver = _sp.check_output(
            ["git", "describe", "--tags", "--always"],
            cwd=str(PROJECT_ROOT), stderr=_sp.DEVNULL, text=True,
        ).strip()
    except Exception:
        _ver = "dev"
    app.jinja_env.globals["fw_version"] = _ver

    # T-5303: the one builder for printed fw commands — `{{ fw_cmd("doctor") }}`
    # gives `cd <project root> && <bin/fw | .agentic-framework/bin/fw> doctor`,
    # the same text as lib/paths.sh _emit_user_command and lib/fw_command.py.
    _fwroot = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _fwroot not in sys.path:
        sys.path.insert(0, _fwroot)
    from lib.fw_command import user_command as _fw_user_command
    app.jinja_env.globals["fw_cmd"] = lambda args="": _fw_user_command(args, str(PROJECT_ROOT))

    # Project name from directory basename (T-854, T-865: strip leading number prefix)
    import re as _re
    _raw_name = os.path.basename(
        os.path.normpath(str(PROJECT_ROOT))
    ).replace("-", " ").replace("_", " ")
    app.jinja_env.globals["project_name"] = _re.sub(r'^\d+\s*', '', _raw_name).strip()

    # Jinja2 filter: convert project path to Watchtower URL (T-376)
    from web.search_utils import path_to_link
    app.jinja_env.filters["path_to_link"] = path_to_link

    # Jinja2 filter: auto-link T-XXX task references (T-851)
    from web.shared import linkify_tasks
    from markupsafe import Markup
    app.jinja_env.filters["linkify_tasks"] = lambda text: Markup(linkify_tasks(text))

    # Jinja2 global: arc dual-form display "arc-NNN · slug" (T-1969)
    from web.blueprints.arcs import arc_display
    app.jinja_env.globals["arc_display"] = arc_display

    # T-5140: the site nav reaches every template, not only render_page's. Four
    # pages render a base.html template through render_template (/bvp,
    # /reviewer/audit, /reviewer/overrides, /escalation-drift) and drew an empty
    # nav on a full load. A view's own value still wins: Flask merges explicit
    # render arguments over context-processor values.
    @app.context_processor
    def _site_nav_context():
        from web.shared import NAV_FULL_LOAD_ENDPOINTS  # T-5146
        from web.project_extensions import nav_groups as _merged_nav  # T-5261
        return {"nav_groups": _merged_nav(NAV_GROUPS, app), "nav_items": NAV_ITEMS,
                "nav_full_load": NAV_FULL_LOAD_ENDPOINTS}

    # -------------------------------------------------------------------
    # Register blueprints (centralized in __init__.py — T-431/A2)
    # -------------------------------------------------------------------

    from web.blueprints import register_blueprints
    register_blueprints(app)

    # T-5260: the project's own pages (`page` entries in .framework-extensions.yaml),
    # after the framework's. A broken or colliding page is skipped, never fatal.
    from web import project_extensions as _pext
    from web.shared import FRAMEWORK_ROOT as _fw_root
    _pext_entries, _pext_err = _pext.load_register(PROJECT_ROOT, _fw_root)
    if _pext_err:
        _pext._state(app)["register_error"] = _pext_err
        logging.getLogger(__name__).warning(
            "project extensions: register not loaded, no project pages: %s", _pext_err)
    _pext.load_project_pages(app, PROJECT_ROOT, _fw_root, entries=_pext_entries)
    # T-5261: the project's menu entries (`nav`), merged for rendering only:
    # NAV_GROUPS itself stays the framework's list.
    _pext.build_project_nav(app, PROJECT_ROOT, _fw_root, NAV_GROUPS, entries=_pext_entries)
    # (state saved at the end of create_app, after the T-5262 CSRF probe)

    # -------------------------------------------------------------------
    # Flask-SocketIO for web terminal (T-964)
    # -------------------------------------------------------------------

    from flask_socketio import SocketIO, emit, join_room
    from web import terminal as term_mgr

    socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")
    app.extensions["socketio"] = socketio

    # Map SocketIO sid → set of session_ids (multi-session per connection)
    _client_sessions = {}

    # T-5637: the socket exists only for the terminal, so with TERMINAL_ENABLED=0
    # the connection is refused and every handler that spawns, attaches or writes
    # does nothing. Checked per event, so a connection opened while it was 1 gets
    # nothing once it is 0.
    from web.terminal_gate import terminal_enabled as _terminal_enabled

    @socketio.on("connect")
    def handle_connect():
        """Track the WebSocket connection (refused while the terminal is off)."""
        from flask import request as req
        if not _terminal_enabled():
            return False
        _client_sessions[req.sid] = set()

    @socketio.on("disconnect")
    def handle_disconnect():
        """Kill all PTYs owned by this WebSocket connection."""
        from flask import request as req
        for session_id in list(_client_sessions.get(req.sid, [])):
            term_mgr.kill_pty(session_id)
        _client_sessions.pop(req.sid, None)

    @socketio.on("create_session")
    def handle_create_session(data):
        """Spawn a new PTY for a named terminal session."""
        if not _terminal_enabled():
            return
        from flask import request as req
        session_id = data.get("session_id", req.sid)
        join_room(session_id)
        term_mgr.spawn_pty(session_id)
        _client_sessions.setdefault(req.sid, set()).add(session_id)

    @socketio.on("close_session")
    def handle_close_session(data):
        """Kill a specific terminal session."""
        from flask import request as req
        session_id = data.get("session_id")
        if session_id:
            if term_mgr.is_termlink_session(session_id):
                term_mgr.detach_termlink(session_id)
            else:
                term_mgr.kill_pty(session_id)
            _client_sessions.get(req.sid, set()).discard(session_id)

    @socketio.on("attach_termlink")
    def handle_attach_termlink(data):
        """Attach to an existing TermLink session for observation (T-966)."""
        if not _terminal_enabled():
            return
        from flask import request as req
        session_id = data.get("session_id")
        tl_name = data.get("tl_name")
        if session_id and tl_name:
            join_room(session_id)
            term_mgr.attach_termlink(session_id, tl_name)
            _client_sessions.setdefault(req.sid, set()).add(session_id)

    @socketio.on("pty_input")
    def handle_pty_input(data):
        """Forward browser keystrokes to the PTY."""
        if not _terminal_enabled():
            return
        session_id = data.get("session_id")
        if session_id:
            if term_mgr.is_termlink_session(session_id):
                term_mgr.write_termlink(session_id, data.get("input", ""))
            else:
                term_mgr.write_pty(session_id, data.get("input", ""))

    @socketio.on("resize")
    def handle_resize(data):
        """Resize the PTY to match the browser terminal dimensions."""
        if not _terminal_enabled():
            return
        session_id = data.get("session_id")
        rows = data.get("rows", 24)
        cols = data.get("cols", 80)
        if session_id:
            term_mgr.resize_pty(session_id, rows, cols)

    def _pty_output_loop():
        """Background thread: poll all PTYs and emit output to clients."""
        import time
        tl_poll_counter = 0
        while True:
            # Poll local PTYs (10ms)
            for session_id in list(term_mgr._sessions.keys()):
                output = term_mgr.read_pty(session_id)
                if output:
                    socketio.emit("pty_output", {
                        "session_id": session_id,
                        "output": output.decode("utf-8", errors="replace"),
                    }, to=session_id)
            # Poll TermLink sessions less frequently (every 200ms = every 20th loop)
            tl_poll_counter += 1
            if tl_poll_counter >= 20:
                tl_poll_counter = 0
                for session_id in list(term_mgr._termlink_sessions.keys()):
                    output = term_mgr.read_termlink(session_id)
                    if output:
                        socketio.emit("pty_output", {
                            "session_id": session_id,
                            "output": output,
                        }, to=session_id)
            time.sleep(0.01)  # 10ms poll interval

    import threading
    _output_thread = threading.Thread(target=_pty_output_loop, daemon=True)
    _output_thread.start()

    # -------------------------------------------------------------------
    # Health endpoint
    # -------------------------------------------------------------------

    @app.route("/health")
    def health():
        """Health check for load balancers and deployment verification.

        Returns JSON with component status. HTTP 200 when the webapp is
        responsive — Ollama is an optional embedding integration, its
        absence reports as `package-not-installed` or `unreachable` in
        the body but does NOT mark the webapp itself unhealthy. (T-746:
        was crashing /health with ModuleNotFoundError when ollama package
        wasn't installed, surfacing as "watchtower down" in consumer
        dashboards. Builds on T-1010 timeout fix.)
        """
        result = {"app": "ok"}
        healthy = True

        # Check Ollama connectivity — optional, never fails health
        # 3s timeout prevents /health from hanging (T-1010)
        import concurrent.futures
        try:
            import ollama as ollama_client
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(ollama_client.list)
                future.result(timeout=3)
            result["ollama"] = "ok"
        except ModuleNotFoundError:
            result["ollama"] = "package-not-installed"
        except (concurrent.futures.TimeoutError, Exception):
            result["ollama"] = "unreachable"

        # Check embedding index (lightweight — never trigger rebuild)
        #
        # T-3012: "a handle is open" was the entire basis for reporting `ok`, so
        # this said ok for a five-month-old index (T-3004). Age now comes from
        # index_freshness(), which reads the T-3011 corpus manifest — and is
        # reported alongside the status rather than folded into it, so a caller
        # that only understands `status` is unaffected while one that wants the
        # age can have it.
        try:
            from web.embeddings import DB_PATH, _db, index_freshness
            if _db is not None:
                num = _db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
                result["embeddings"] = {"status": "ok", "chunks": num}
            elif DB_PATH.exists():
                result["embeddings"] = {"status": "stale"}
            else:
                result["embeddings"] = {"status": "no_index"}
            fresh = index_freshness()
            result["embeddings"]["index_age_seconds"] = fresh["age_seconds"]
            result["embeddings"]["freshness_source"] = fresh["source"]
        except Exception:
            result["embeddings"] = {"status": "unavailable"}

        # Test infrastructure counts (T-1008)
        try:
            from web.shared import FRAMEWORK_ROOT
            tests = {}
            pw_dir = FRAMEWORK_ROOT / "tests" / "playwright"
            if pw_dir.exists():
                tests["playwright"] = len(list(pw_dir.glob("test_*.py")))
            unit_dir = FRAMEWORK_ROOT / "tests" / "unit"
            if unit_dir.exists():
                tests["unit"] = len(list(unit_dir.glob("*.bats")))
            int_dir = FRAMEWORK_ROOT / "tests" / "integration"
            if int_dir.exists():
                tests["integration"] = len(list(int_dir.glob("*.bats")))
            web_test = FRAMEWORK_ROOT / "web" / "test_app.py"
            if web_test.exists():
                tests["web"] = 1
            result["tests"] = tests
        except Exception:
            result["tests"] = {"status": "unavailable"}

        # T-4854: a watchdog probing right after a restart reads the warm-up here;
        # /health never reads the corpus, so it does not wait for the cold build.
        result["warmup"] = {k: WARMUP_STATE[k] for k in ("state", "started_at", "finished_at")}

        code = 200 if healthy else 503
        return jsonify(result), code

    # -------------------------------------------------------------------
    # Identity endpoint (T-1284 B1)
    # -------------------------------------------------------------------

    _started_at = datetime.datetime.now(datetime.timezone.utc).isoformat()

    @app.route("/api/_identity")
    def identity():
        return jsonify({
            "service": "watchtower",
            "version": _ver,
            "project_root": str(PROJECT_ROOT),
            "started_at": _started_at,
            # T-2782: the Playwright fixture adopts an already-listening server rather
            # than starting its own. To bound how stale an adopted server may be it has
            # to be able to recycle one, and to recycle a process it did not spawn it
            # needs the pid. `started_at` alone answers "how old" but not "which one".
            "pid": os.getpid(),
            # T-4363: a probe that lands during the startup warm-up can tell a
            # deliberate cold build from a slow server.
            "warmup": {k: WARMUP_STATE[k] for k in ("state", "started_at", "finished_at")},
        })

    # -------------------------------------------------------------------
    # Error handlers
    # -------------------------------------------------------------------

    def _error_context():
        """Common context for error pages."""
        return {
            "nav_groups": _pext.nav_groups(NAV_GROUPS, app),
            "nav_items": NAV_ITEMS,
            "active_endpoint": None,
            "ambient": build_ambient(),
            "project_root": str(PROJECT_ROOT),
        }

    @app.errorhandler(403)
    def forbidden(e):
        # T-2309 (P-003 fix): distinguish CSRF token failures from generic 403s.
        # CSRF failures are recoverable by reloading the page — the generic
        # "Forbidden" template offers no Reload action and is indistinguishable
        # from a real permission denial. csrf_protect() raises with description
        # starting with "CSRF token" (see line 120). Branch on that prefix to
        # render a friendly Session-expired template with a Reload button.
        description = (
            str(e.description) if hasattr(e, "description") else str(e)
        )
        is_csrf = description.startswith("CSRF token")
        if is_csrf:
            return render_template(
                "_wrapper.html",
                _content_template="_error_csrf.html",
                page_title="Session expired",
                error_message=description,
                **_error_context(),
            ), 403
        return render_template(
            "_wrapper.html",
            _content_template="_error.html",
            page_title="Forbidden",
            error_title="403 Forbidden",
            error_message=description,
            **_error_context(),
        ), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template(
            "_wrapper.html",
            _content_template="_error.html",
            page_title="Not Found",
            error_title="404 Not Found",
            error_message="The requested page does not exist.",
            **_error_context(),
        ), 404

    @app.errorhandler(500)
    def internal_error(e):
        return render_template(
            "_wrapper.html",
            _content_template="_error.html",
            page_title="Server Error",
            error_title="500 Internal Server Error",
            error_message="An unexpected error occurred. Check the server logs.",
            **_error_context(),
        ), 500

    # T-5262: the project's CSRF exemptions, each proven by a startup probe. Last,
    # so every route, before_request hook and error handler is in place when the
    # probe requests run (web/project_extensions.py probe_csrf_exemptions).
    _pext.probe_csrf_exemptions(app, _pext_entries)
    _pext.save_state(app, PROJECT_ROOT, _pext_entries)

    return app


# Module-level app for backward compat (python3 web/app.py, existing imports)
app = create_app()

# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------


def main():
    from web.shared import FRAMEWORK_ROOT, PROJECT_ROOT

    parser = argparse.ArgumentParser(
        description="Watchtower — Agentic Engineering Framework Web UI",
    )
    parser.add_argument(
        "--port", "-p",
        type=int,
        default=Config.PORT,
        help="Port to listen on (default: 3000, env: FW_PORT)",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        default=False,
        help="Enable Flask debug mode",
    )
    args = parser.parse_args()

    host = Config.HOST
    port = args.port

    # T-3065: the flag is the last word on which port we serve, so it must also
    # be the last word on which cookie slot we occupy. Without this the name is
    # stuck at FW_PORT-or-3000 and two instances collide (see T-2278 comment in
    # create_app). Must run before run(), which it does — nothing serves yet.
    apply_session_cookie_name(app, port)

    def handle_sigint(sig, frame):
        print("\nShutting down Watchtower...")
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_sigint)

    # T-4363: build the corpus caches off the request thread, so the first
    # request (an operator's, or fw doctor's 5 s smoke probe) is not the cold build.
    # T-4854: WATCHTOWER_WARM_BEFORE_SERVE=1 finishes it before the port binds.
    start_cache_warmup(app, wait=warm_before_serve())

    print("Watchtower running at http://{}:{}".format(host, port))
    print("  Project root: {}".format(PROJECT_ROOT))
    print("  Framework:    {}".format(FRAMEWORK_ROOT))
    print()

    try:
        socketio = app.extensions.get("socketio")
        if socketio:
            socketio.run(app, host=host, port=port, debug=args.debug, allow_unsafe_werkzeug=True)
        else:
            app.run(host=host, port=port, debug=args.debug, threaded=True)
    except OSError as exc:
        if "Address already in use" in str(exc) or "address already in use" in str(exc):
            print(
                "\nERROR: Port {} is already in use.".format(port),
                file=sys.stderr,
            )
            print(
                "  Try: fw serve --port {}".format(port + 1),
                file=sys.stderr,
            )
            sys.exit(1)
        raise


if __name__ == "__main__":
    main()
