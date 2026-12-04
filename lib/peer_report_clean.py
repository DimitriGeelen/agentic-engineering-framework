#!/usr/bin/env python3
"""T-5505 (T-5007 GO): remove host detail from a peer project's report before it goes public.

ONE shared cleaning function. The AEF relay (`fw issues relay`) calls it today, and a later
per-peer bot path will call the same function on the peer's side. It therefore takes text in
and gives text out and knows nothing about GitHub.

    cleaned, removed = clean(text)

``removed`` lists what was taken out as ``[{"kind": ..., "count": N}, ...]``. It holds kinds
and counts only, never the removed values: the summary is printed and logged, and a value
copied into it would leak the very detail the clean exists to remove.

Kinds, in the order they are applied:

  secret  tokens and keys (GitHub, OpenAI-style ``sk-``, AWS, Slack, JWT, PEM private-key
          blocks, ``Bearer``), values of ``password=`` / ``token:`` style assignments,
          credentials inside URLs, long mixed-case-and-digit strings
  email   e-mail addresses
  path    absolute paths outside the repo (POSIX, ``~/``, Windows drive paths). A path under a
          known repo root, or one that runs through ``.agentic-framework/``, is cut back to its
          repo-relative part instead. A few generic tool paths (``/usr/bin/env``, ``/bin/sh``,
          ``/dev/null``) are kept: they name no host
  ip      IPv4 and IPv6 addresses, loopback and unspecified addresses excepted
  host    local-only host names (``.local``, ``.lan``, ``.internal``, ...), this machine's own
          hostname, ``user@host`` shell prompts and ssh targets, ``host:``/``hostname=`` values,
          and any name passed in ``extra_names``
  user    this machine's login name, ``/home/<name>`` owners (via path), ``user:``/``account=``
          values

What it cannot catch: a host or account name written as a plain word with nothing around it
that marks it as one, unless the caller passes it in ``extra_names``. The clean is a filter
against the common shapes, not a proof that no host detail remains.
"""
from __future__ import annotations

import getpass
import ipaddress
import re
import socket
from typing import Iterable

KINDS = ("secret", "email", "path", "ip", "host", "user")
PLACEHOLDER = {k: f"[{k}]" for k in KINDS}

# ── secret ────────────────────────────────────────────────────────────────────
_PEM_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
                     re.S)
_TOKEN_RE = re.compile(
    r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|sk-(?:[A-Za-z0-9_-]{2,}-)?[A-Za-z0-9_-]{20,}"
    r"|(?:AKIA|ASIA)[0-9A-Z]{16}"
    r"|xox[abposr]-[A-Za-z0-9-]{10,}"
    r"|glpat-[A-Za-z0-9_-]{20,}"
    r"|eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})")
_BEARER_RE = re.compile(r"(?i)\b(bearer|token|basic)(\s+)([A-Za-z0-9._~+/=-]{16,})")
_ASSIGN_SECRET_RE = re.compile(
    r"(?i)\b([\w.-]*(?:password|passwd|passphrase|secret|token|api[_-]?key|access[_-]?key"
    r"|private[_-]?key|client[_-]?secret|auth)[\w.-]*)(\s*[:=]\s*)(['\"]?)([^\s'\",;]{4,})\3")
_URL_CRED_RE = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^\s/@:]+:[^\s/@]+@")
# A long run of letters and digits with upper, lower AND digit in it. Commit shas (lowercase
# hex) and ordinary identifiers do not qualify.
_BLOB_RE = re.compile(r"(?<![\w/.-])[A-Za-z0-9+/_-]{32,}={0,2}(?![\w/.-])")

# ── email ─────────────────────────────────────────────────────────────────────
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")

# ── path ──────────────────────────────────────────────────────────────────────
_PATH_LEAD = r"(?:(?<=^)|(?<=[\s'\"`(\[{<=,:;|>]))"
_POSIX_PATH_RE = re.compile(_PATH_LEAD + r"(~?/[A-Za-z0-9._@%+~-][^\s'\"`)\]}<>,;|]*)", re.M)
_WIN_PATH_RE = re.compile(r"\b[A-Za-z]:\\[^\s'\"`<>|]+")
_KEEP_PATHS = re.compile(r"^/(?:usr/(?:local/)?bin/[\w.+-]+|bin/[\w.+-]+|dev/null|dev/stdin|dev/stdout"
                         r"|dev/stderr)$")
_VENDOR_ANCHOR = "/.agentic-framework/"

# ── ip ────────────────────────────────────────────────────────────────────────
_IPV4_RE = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w]|\.\d)")
# Candidates only; ipaddress decides (so a clock time like 12:30:45 is kept).
_IPV6_RE = re.compile(r"(?<![\w:])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?![\w:])")

# ── host / user ───────────────────────────────────────────────────────────────
_LOCAL_HOST_RE = re.compile(
    r"\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:local|lan|internal|localdomain|corp|home|home\.arpa"
    r"|intranet|private)\b", re.I)
_PROMPT_RE = re.compile(r"(?<![\w.@-])([a-z_][a-z0-9_.-]{0,31})@([A-Za-z0-9][A-Za-z0-9.-]{0,252})"
                        r"(?=:[~/]|\s*[\]$#>]|:\S*\$)")
_SSH_RE = re.compile(r"\b(ssh|scp|rsync|sftp)(\s+(?:-\S+\s+)*)([a-z_][a-z0-9_.-]{0,31})@"
                     r"([A-Za-z0-9][A-Za-z0-9.-]{0,252})")
_HOST_ASSIGN_RE = re.compile(r"(?i)\b(host(?:name)?|server|node|machine)(\s*[:=]\s*|\s+)"
                             r"(['\"]?)([A-Za-z0-9][A-Za-z0-9.-]*[A-Za-z0-9])\3(?=[\s,;)]|$)", re.M)
_USER_ASSIGN_RE = re.compile(r"(?i)\b(user(?:name)?|login|account|owner)(\s*[:=]\s*)(['\"]?)"
                             r"([A-Za-z0-9_.-]{2,64})\3(?=[\s,;)]|$)", re.M)
# Words that "host x" / "server x" phrasing captures but that name nothing.
_HOST_STOPWORDS = {"is", "was", "the", "a", "an", "and", "or", "to", "of", "in", "on", "for", "side",
                   "name", "names", "process", "machine", "detail", "details", "key", "keys",
                   "mode", "list", "running", "that", "this", "it", "with", "has", "had", "be",
                   "port", "path", "address", "not", "only", "localhost", "itself", "from"}
_COMMON_LOGINS = {"root", "admin", "user", "ubuntu", "debian", "pi", "test", "guest", "nobody",
                  "runner", "build", "agent", "claude", "git"}


class _Counter:
    def __init__(self):
        self.n = {k: 0 for k in KINDS}

    def sub(self, kind: str, regex, repl, text: str) -> str:
        def fn(m):
            out = repl(m) if callable(repl) else repl
            if out != m.group(0):
                self.n[kind] += 1
            return out
        return regex.sub(fn, text)


def _is_secret_blob(s: str) -> bool:
    core = s.rstrip("=")
    return (any(c.isupper() for c in core) and any(c.islower() for c in core)
            and sum(c.isdigit() for c in core) >= 3)


def _clean_path(p: str, roots: list) -> str:
    trail = ""
    while p and p[-1] in ".:":  # sentence punctuation is not part of the path
        trail = p[-1] + trail
        p = p[:-1]
    if not p or p in ("/", "~", "~/"):
        return p + trail
    if _KEEP_PATHS.match(p):
        return p + trail
    for r in roots:
        if p == r:
            return "." + trail
        if p.startswith(r + "/"):
            return p[len(r) + 1:] + trail
    i = p.find(_VENDOR_ANCHOR)
    if i >= 0:
        return p[i + 1:] + trail
    if p.count("/") < 2 and not p.startswith("~"):
        # "/x" alone: a command option (`/help`), a fraction, a URL route — not a host path.
        return p + trail
    return PLACEHOLDER["path"] + trail


def _ip_repl(m) -> str:
    s = m.group(0)
    try:
        ip = ipaddress.ip_address(s)
    except ValueError:
        return s
    if ip.is_loopback or ip.is_unspecified:
        return s
    return PLACEHOLDER["ip"]


def _own_names() -> tuple:
    hosts = set()
    for h in (socket.gethostname(), socket.getfqdn()):
        h = (h or "").strip()
        if h and h.lower() not in ("localhost", "localhost.localdomain"):
            hosts.add(h)
            hosts.add(h.split(".")[0])
    users = set()
    try:
        u = getpass.getuser()
    except Exception:  # no login name on this process (container, cron): nothing to add
        u = ""
    if u and len(u) >= 3 and u.lower() not in _COMMON_LOGINS:
        users.add(u)
    return {h for h in hosts if len(h) >= 3}, users


def clean(text: str, *, repo_roots: Iterable[str] = (), extra_names: Iterable[str] = (),
          include_own: bool = True) -> tuple:
    """Return ``(cleaned_text, removed)``. ``removed``: ``[{"kind", "count"}]``, kinds only.

    ``repo_roots``: absolute repo roots whose paths are cut back to repo-relative.
    ``extra_names``: host or account names the caller knows (replaced as ``[host]``).
    ``include_own``: also remove this machine's hostname and login name (default on).
    """
    text = text or ""
    c = _Counter()
    roots = sorted({str(r).rstrip("/") for r in repo_roots if r and str(r).startswith("/")},
                   key=len, reverse=True)

    # secret
    text = c.sub("secret", _PEM_RE, PLACEHOLDER["secret"], text)
    text = c.sub("secret", _URL_CRED_RE, lambda m: m.group(1) + PLACEHOLDER["secret"] + "@", text)
    text = c.sub("secret", _TOKEN_RE, PLACEHOLDER["secret"], text)
    text = c.sub("secret", _BEARER_RE, lambda m: m.group(1) + m.group(2) + PLACEHOLDER["secret"], text)
    text = c.sub("secret", _ASSIGN_SECRET_RE,
                 lambda m: m.group(0) if m.group(4).startswith("[") else
                 m.group(1) + m.group(2) + m.group(3) + PLACEHOLDER["secret"] + m.group(3), text)
    text = c.sub("secret", _BLOB_RE,
                 lambda m: PLACEHOLDER["secret"] if _is_secret_blob(m.group(0)) else m.group(0), text)

    # user@host prompts and ssh targets (before paths: `root@box:/srv/x$`; before e-mail,
    # which would otherwise take `ssh deploy@box.example.com` as an address)
    text = c.sub("host", _SSH_RE, lambda m: m.group(1) + m.group(2) + PLACEHOLDER["user"] + "@"
                 + PLACEHOLDER["host"], text)
    text = c.sub("host", _PROMPT_RE, PLACEHOLDER["user"] + "@" + PLACEHOLDER["host"], text)

    # email (before host/user: an address holds both)
    text = c.sub("email", _EMAIL_RE, PLACEHOLDER["email"], text)

    # path
    text = c.sub("path", _WIN_PATH_RE, PLACEHOLDER["path"], text)
    text = c.sub("path", _POSIX_PATH_RE, lambda m: _clean_path(m.group(1), roots), text)

    # ip
    text = c.sub("ip", _IPV4_RE, _ip_repl, text)
    text = c.sub("ip", _IPV6_RE, _ip_repl, text)

    # host
    text = c.sub("host", _LOCAL_HOST_RE, PLACEHOLDER["host"], text)
    text = c.sub("host", _HOST_ASSIGN_RE,
                 lambda m: m.group(0) if (m.group(4).lower() in _HOST_STOPWORDS
                                          or (m.group(2).strip() == "" and "-" not in m.group(4)
                                              and "." not in m.group(4)
                                              and not any(ch.isdigit() for ch in m.group(4))))
                 else m.group(1) + m.group(2) + m.group(3) + PLACEHOLDER["host"] + m.group(3), text)
    hosts, users = _own_names() if include_own else (set(), set())
    hosts |= {n.strip() for n in extra_names if n and len(n.strip()) >= 2}
    for h in sorted(hosts, key=len, reverse=True):
        text = c.sub("host", re.compile(r"(?<![\w.-])" + re.escape(h) + r"(?![\w-])", re.I),
                     PLACEHOLDER["host"], text)

    # user
    text = c.sub("user", _USER_ASSIGN_RE,
                 lambda m: m.group(0) if m.group(4).startswith("[") else
                 m.group(1) + m.group(2) + m.group(3) + PLACEHOLDER["user"] + m.group(3), text)
    for u in sorted(users, key=len, reverse=True):
        text = c.sub("user", re.compile(r"(?<![\w.-])" + re.escape(u) + r"(?![\w-])", re.I),
                     PLACEHOLDER["user"], text)

    removed = [{"kind": k, "count": c.n[k]} for k in KINDS if c.n[k]]
    return text, removed


def summary(removed: list) -> str:
    """``"2 path, 1 ip"`` or ``"nothing"`` — kinds and counts only."""
    return ", ".join(f"{r['count']} {r['kind']}" for r in removed) or "nothing"


if __name__ == "__main__":  # `python3 lib/peer_report_clean.py < report.txt` — debugging aid
    import json
    import sys
    out, rem = clean(sys.stdin.read())
    sys.stdout.write(out)
    print("\n# removed: " + json.dumps(rem), file=sys.stderr)
