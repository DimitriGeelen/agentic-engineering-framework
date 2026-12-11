"""T-3307 (arc-020 S1): V9 address grammar library.

Implements the address grammar ratified in
docs/reports/T-3287-identity-taxonomy-circuit-model.md (D3 + D6):

    address := "aef::" segment* leaf?
    segment := label "=" value "::"     label in {host, hub, project, session}
    leaf    := "@" agent-name "::"

    durable (correspondent):  aef::host=<fqdn>::hub=<H>::project=<path>::@<agent>::
    circuit  (actor):         ... ::session=<S-id>:: ...    (session= token present)

Key semantics carried here:
  - Correspondent/actor split (D2/D3): the durable name is the address WITHOUT
    the session= token; the circuit id is the same address WITH it.
  - hub= is optional (D6): a bare address resolves the hub via the host default
    (see AEFAddress.effective_hub).
  - IPv6 host literals are bracketed on the wire ([fe80::1]) and stored
    unbracketed in the parsed field.
  - The space-separated V4 form is the human-typed alias; it parses to the same
    tuple as V9.
  - Sparse/ladder token-drop: the ladder climbs by dropping the RIGHTMOST token
    (agent -> session -> project -> hub); a query may drop ANY token (labels are
    self-typing, so sparse stays unambiguous).
  - Slot 3 carries the PROJECT ID (T-3541; T-3534 minted it, ``pid-<16 hex>``):
        aef::host=<fqdn>::hub=<H>::project=<project-id>::@<agent>::
    D2 amended 2026-12-11: a session is bound to a project id, resolved to a
    local root on each host (lib/aef_project_root.py is that resolver).
  - Legacy PATH-form slot 3 (migration option B, operator 2026-12-11): parse()
    and serialize() still accept it until the window end (config key
    AEF_PATH_FORM_UNTIL), logging one audit WARN row per distinct value
    (reported by `fw audit`); after the window it is an AddressError.
  - Project-path elision (first/.../last-two for paths >3 segments) is
    DISPLAY-ONLY and now applies to legacy path-form values only — an id is
    the same string on the wire and on screen. serialize() never emits the
    elided form and refuses a project value carrying the elision marker — a
    collided display string re-entering the wire would re-collapse two
    projects into one correspondent. Kept for the window (legacy input);
    delete with the path-form branch when the window closes.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from pathlib import Path

SCHEME = "aef::"
TERMINATOR = "::"
ELLIPSIS = "…"  # single-char ellipsis, NOT ".." (parent-dir collision)
LABELS = ("host", "hub", "project", "session")
# Ladder climb order: rightmost token first (level 5 down to level 2).
_CLIMB_ORDER = ("agent", "session", "project", "hub")

# ── slot 3: project id, legacy path-form window (T-3541) ─────────────────
PROJECT_ID_RE = re.compile(r"pid-[0-9a-f]{16}")
PATH_FORM_WINDOW_KEY = "AEF_PATH_FORM_UNTIL"
PATH_FORM_WINDOW_DEFAULT = "2027-02-09"  # build date 2026-12-11 + 60 days
PATH_FORM_LOG_ENV = "FW_AEF_PATH_FORM_LOG"
PATH_FORM_LOG_RELPATH = Path(".context") / "working" / "aef-path-form-reads.jsonl"
_path_form_logged: set[str] = set()


class AddressError(ValueError):
    """Raised when a wire or alias string does not match the V9/V4 grammar."""


@dataclass(frozen=True)
class AEFAddress:
    """Parsed V9 address. All fields optional (sparse addresses are legal)."""

    host: str | None = None
    hub: str | None = None
    project: str | None = None
    session: str | None = None
    agent: str | None = None

    # ── correspondent/actor split (D2/D3) ────────────────────────────────
    @property
    def is_circuit(self) -> bool:
        """True when the session= token is present (actor / circuit id)."""
        return self.session is not None

    def to_durable(self) -> "AEFAddress":
        """Drop the session= token: the correspondent (durable name)."""
        return replace(self, session=None)

    def to_circuit(self, session_id: str) -> "AEFAddress":
        """Bind a live session: durable name + session = circuit id."""
        if not session_id:
            raise AddressError("session_id must be non-empty")
        return replace(self, session=session_id)

    # ── hub default resolution (D6) ──────────────────────────────────────
    def effective_hub(self, host_default=None) -> str | None:
        """Resolve the hub: own hub= token if present, else the host default.

        host_default may be a plain hub id (str), a mapping host->hub id, or a
        callable host->hub id. Returns None when the hub cannot be resolved.
        """
        if self.hub is not None:
            return self.hub
        if host_default is None:
            return None
        if callable(host_default):
            return host_default(self.host)
        if hasattr(host_default, "get"):
            return host_default.get(self.host)
        return host_default

    # ── sparse/ladder token-drop ─────────────────────────────────────────
    def climb(self) -> "AEFAddress | None":
        """Drop the rightmost present token (one ladder rung up).

        Returns None when only host remains (or nothing is left to drop):
        host is the ladder's last rung, never dropped, and a climb never
        yields an empty (unaddressable) result.
        """
        for field in _CLIMB_ORDER:
            if getattr(self, field) is not None:
                rung = replace(self, **{field: None})
                if rung == AEFAddress():
                    return None
                return rung
        return None

    def ladder(self) -> list["AEFAddress"]:
        """The full descent: self, then each successive climb() rung."""
        rungs = [self]
        cur = self.climb()
        while cur is not None:
            rungs.append(cur)
            cur = cur.climb()
        return rungs

    # ── wire and display forms ───────────────────────────────────────────
    def serialize(self, *, now: datetime | None = None) -> str:
        return serialize(self, now=now)

    def display_format(self) -> str:
        """Human-facing rendering with the project path elided (display-ONLY).

        Lossy — never a wire value; the wire serializer never emits this form.
        """
        project = elide_path(self.project) if self.project else self.project
        return _assemble(replace(self, project=project), _allow_ellipsis=True)


# ── parsing ──────────────────────────────────────────────────────────────


def parse(text: str, *, now: datetime | None = None) -> AEFAddress:
    """Parse a V9 wire address or a V4 space-separated human alias."""
    text = text.strip()
    if not text:
        raise AddressError("empty address")
    if text.startswith(SCHEME):
        return parse_v9(text, now=now)
    return parse_v4(text, now=now)


def parse_v9(text: str, *, now: datetime | None = None) -> AEFAddress:
    """Parse the canonical wire form: aef::label=value::...::@name::"""
    text = text.strip()
    if not text.startswith(SCHEME):
        raise AddressError(f"V9 address must start with {SCHEME!r}: {text!r}")
    tokens = _tokenize_v9(text[len(SCHEME):])
    if not tokens:
        raise AddressError("address carries no tokens")
    return _build(tokens, now=now)


def parse_v4(text: str, *, now: datetime | None = None) -> AEFAddress:
    """Parse the human alias: space-separated label=value tokens + @name."""
    tokens = text.split()
    if not tokens:
        raise AddressError("empty address")
    return _build(tokens, now=now)


def _tokenize_v9(body: str) -> list[str]:
    """Split on '::' terminators, ignoring '::' inside [bracketed] values."""
    tokens: list[str] = []
    start = i = 0
    depth = 0
    n = len(body)
    while i < n:
        c = body[i]
        if c == "[":
            depth += 1
            i += 1
        elif c == "]":
            if depth == 0:
                raise AddressError(f"unbalanced ']' in {body!r}")
            depth -= 1
            i += 1
        elif depth == 0 and body.startswith(TERMINATOR, i):
            tokens.append(body[start:i])
            i += 2
            start = i
        else:
            i += 1
    if depth != 0:
        raise AddressError(f"unclosed '[' in {body!r}")
    if start != n:
        raise AddressError(
            f"unterminated token {body[start:]!r} — every token ends with '::'"
        )
    return tokens


def _build(tokens: list[str], *, now: datetime | None = None) -> AEFAddress:
    fields: dict[str, str] = {}
    agent = None
    for tok in tokens:
        if agent is not None:
            raise AddressError(f"token {tok!r} after the @agent leaf")
        if not tok:
            raise AddressError("empty token")
        if tok.startswith("@"):
            name = tok[1:]
            if not name:
                raise AddressError("empty agent name in '@' leaf")
            agent = name
            continue
        label, sep, value = tok.partition("=")
        if not sep:
            raise AddressError(f"token {tok!r} is neither label=value nor @name")
        if label not in LABELS:
            raise AddressError(f"unknown label {label!r} (allowed: {LABELS})")
        if not value:
            raise AddressError(f"empty value for {label}=")
        if label in fields:
            raise AddressError(f"duplicate {label}= token")
        if label == "host":
            value = _unbracket_host(value)
        if label == "project" and ELLIPSIS in value:
            raise AddressError(
                "elided project path is display-only and cannot be parsed as "
                "an identity value — pass the full path"
            )
        if label == "project":
            check_project_slot(value, now=now)
        fields[label] = value
    return AEFAddress(agent=agent, **fields)


def _unbracket_host(value: str) -> str:
    """IPv6 literals are bracketed on the wire, stored unbracketed."""
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1]
        if not inner:
            raise AddressError("empty bracketed host literal")
        return inner
    return value


# ── serialization ────────────────────────────────────────────────────────


def serialize(addr: AEFAddress, *, now: datetime | None = None) -> str:
    """Emit the canonical V9 wire form: ``project=<project-id>``.

    A legacy path-form slot 3 is still emitted during the migration window
    (with the audit WARN) and refused after it; an elided path never is.
    """
    if addr.project and ELLIPSIS in addr.project:
        raise AddressError(
            "elided project path is display-only and must never reach the wire"
        )
    if addr.project is not None:
        check_project_slot(addr.project, now=now)
    return _assemble(addr)


def _assemble(addr: AEFAddress, _allow_ellipsis: bool = False) -> str:
    parts: list[str] = []
    if addr.host is not None:
        parts.append("host=" + _bracket_host(addr.host))
    if addr.hub is not None:
        parts.append("hub=" + addr.hub)
    if addr.project is not None:
        parts.append("project=" + addr.project)
    if addr.session is not None:
        parts.append("session=" + addr.session)
    if addr.agent is not None:
        parts.append("@" + addr.agent)
    if not parts:
        raise AddressError("cannot serialize an empty address")
    return SCHEME + TERMINATOR.join(parts) + TERMINATOR


def _bracket_host(host: str) -> str:
    """IPv6 literals (contain ':') are bracketed on the wire."""
    if ":" in host and not host.startswith("["):
        return f"[{host}]"
    return host


# ── display-only path elision (D3 sub-rule) ──────────────────────────────


def elide_path(path: str) -> str:
    """Elide a filesystem path for display: first segment + ellipsis + last two.

    Applies only to paths with >3 segments; shorter paths render unchanged.
    Lossy by design — NEVER a wire/identity value.
    """
    leading = "/" if path.startswith("/") else ""
    segments = [s for s in path.split("/") if s]
    if len(segments) <= 3:
        return path
    return leading + "/".join([segments[0], ELLIPSIS, segments[-2], segments[-1]])


# ── slot 3: project id vs legacy path-form (T-3541, migration option B) ──


def is_project_id(value: str | None) -> bool:
    """True for a T-3534 project id (``pid-<16 lowercase hex>``)."""
    return bool(value) and PROJECT_ID_RE.fullmatch(value or "") is not None


def project_id_address(project_id: str, **fields) -> AEFAddress:
    """Build an address whose slot 3 is a project id (refuses anything else)."""
    if not is_project_id(project_id):
        raise AddressError(f"{project_id!r} is not a project id (pid-<16 hex>)")
    return AEFAddress(project=project_id, **fields)


def _project_root_env() -> Path | None:
    r = os.environ.get("PROJECT_ROOT")
    return Path(r) if r else None


def path_form_window_end() -> date:
    """Last day path-form slot 3 is accepted (inclusive).

    Resolved like fw_config: env FW_AEF_PATH_FORM_UNTIL > .framework.yaml
    ``AEF_PATH_FORM_UNTIL:`` > registry default. An unparseable value is an
    AddressError naming the key — a typo must not silently move the window.
    """
    raw = os.environ.get("FW_" + PATH_FORM_WINDOW_KEY, "").strip()
    if not raw:
        root = _project_root_env()
        if root is not None:
            try:
                text = (root / ".framework.yaml").read_text(encoding="utf-8")
            except OSError:
                text = ""
            m = re.search(
                rf"^{PATH_FORM_WINDOW_KEY}:\s*['\"]?([^'\"#\n]+?)['\"]?\s*(#.*)?$",
                text, re.M,
            )
            raw = m.group(1).strip() if m else ""
    raw = raw or PATH_FORM_WINDOW_DEFAULT
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise AddressError(
            f"{PATH_FORM_WINDOW_KEY}={raw!r} is not a YYYY-MM-DD date"
        ) from exc


def path_form_log_path() -> Path | None:
    override = os.environ.get(PATH_FORM_LOG_ENV)
    if override:
        return Path(override)
    root = _project_root_env()
    if root is not None and (root / ".context").is_dir():
        return root / PATH_FORM_LOG_RELPATH
    return None


def _record_path_form(value: str, until: date, now: datetime) -> None:
    """One WARN row per distinct value per process; `fw audit` reports them."""
    if value in _path_form_logged:
        return
    _path_form_logged.add(value)
    log = path_form_log_path()
    if log is None:
        return
    row = {
        "ts": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "level": "WARN",
        "project": value,
        "window_key": PATH_FORM_WINDOW_KEY,
        "window_end": until.isoformat(),
        "pid": os.getpid(),
    }
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError:
        pass  # the WARN is advisory; an unwritable log must not break a read


def check_project_slot(value: str, *, now: datetime | None = None) -> str:
    """Gate a slot-3 value. Returns "id" or "path"; raises after the window.

    id-form passes silently. Path-form inside the window passes and records a
    WARN row; after the window it is refused with an AddressError that names
    the window key (operator ruling 2026-12-11, option B).
    """
    if is_project_id(value):
        return "id"
    now = now or datetime.now(timezone.utc)
    until = path_form_window_end()
    if now.date() > until:
        raise AddressError(
            f"path-form project={value!r} is refused: the migration window "
            f"({PATH_FORM_WINDOW_KEY}={until.isoformat()}) has closed. Slot 3 "
            "carries the project id (pid-<16 hex>, `project_id:` in "
            ".framework.yaml) — T-3541, D2 amended"
        )
    _record_path_form(value, until, now)
    return "path"


def path_form_summary(log: str | Path | None = None) -> dict:
    """Audit view of the WARN log: total rows, distinct values, one example."""
    p = Path(log) if log is not None else path_form_log_path()
    rows: list[dict] = []
    if p is not None:
        try:
            for line in p.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if isinstance(r, dict) and r.get("project"):
                    rows.append(r)
        except OSError:
            pass
    distinct = sorted({r["project"] for r in rows})
    return {
        "count": len(rows),
        "distinct": len(distinct),
        "example": ("aef::project=" + rows[-1]["project"] + "::") if rows else None,
        "window_end": path_form_window_end().isoformat(),
        "log": str(p) if p is not None else None,
    }


if __name__ == "__main__":  # `python3 lib/aef_address.py path-form-summary`
    import sys

    if sys.argv[1:2] == ["path-form-summary"]:
        print(json.dumps(path_form_summary(sys.argv[2] if len(sys.argv) > 2 else None)))
        sys.exit(0)
    print("usage: aef_address.py path-form-summary [LOG]", file=sys.stderr)
    sys.exit(2)
