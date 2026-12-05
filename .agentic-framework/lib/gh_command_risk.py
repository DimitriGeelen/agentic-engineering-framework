#!/usr/bin/env python3
"""T-5579: is a typed command a GitHub write, a GitHub login change or a token read?

The Tier 0 hook (agents/context/check-tier0.sh) asks this module about every command that
mentions the GitHub CLI or git credentials. Sessions that read issue and pull-request text
written by outside contributors run as the operator's user and can reach the operator's GitHub
login; text an outsider wrote can steer an agent. So a command that writes to GitHub, changes
the GitHub login or prints a token is Tier 0 (the operator approves it), and reading GitHub
stays free.

The rule is an ALLOWLIST of read forms. Anything else the GitHub CLI is asked to do, including
a subcommand or alias this module does not know, is refused: an unknown form is not proof of a
read (fail closed). A command that cannot be tokenised and still names `gh` is refused too.

Scope, the same as the rest of Tier 0 (T-2742): only the typed command text is read. A script,
a Makefile, or a word built at run time (`$X pr merge`) is not seen. Framework tools that call
`gh` from inside their own code (issue sync, intake) are not gated here.

CLI (tests and the hook):  python3 lib/gh_command_risk.py "<command>"   prints one risk per line,
exit 0 always; an empty output means no GitHub write/token form was found.
"""
from __future__ import annotations

import os
import re
import shlex
import sys

RISK_WRITE = ("GITHUB WRITE: a GitHub CLI command that changes GitHub (merge, comment, edit, "
              "create, delete, a non-GET gh api call, ...) runs with the operator's GitHub login. "
              "Sessions that read outside contributors' text must not do that unasked (T-5579). "
              "Reads (gh pr view/list/diff/checks, gh api GET) are not gated")
RISK_TOKEN = ("GITHUB TOKEN: this command prints or hands out the operator's GitHub credential "
              "(gh auth token, --show-token, git credential fill). Never run it from an agent "
              "session (T-5579)")
RISK_LOGIN = ("GITHUB LOGIN: this command changes the GitHub CLI's login, git setup, aliases or "
              "extensions (gh auth login/logout/refresh/setup-git, gh alias set, gh extension "
              "install) — operator only (T-5579)")
RISK_UNKNOWN = ("GITHUB CLI FORM NOT RECOGNISED: this gh command is not one of the known read "
                "forms, so it is treated as a possible write (fail closed, T-5579). Use a plain "
                "read form (gh pr view|list|diff|checks, gh issue view|list, gh run view|list, "
                "gh api <path> without -X/-f/-F) or ask the operator to approve it")
RISK_UNPARSED = ("GITHUB CLI COMMAND NOT PARSEABLE: the command names gh but could not be split "
                 "into words, so its GitHub effect cannot be decided (fail closed, T-5579)")

ANY = object()
#: command -> read-only subcommands (ANY: every subcommand is a read).
READ_FORMS: dict[str, object] = {
    "pr": {"view", "list", "diff", "checks", "status"},
    "issue": {"view", "list", "status"},
    "repo": {"view", "list", "clone"},
    "run": {"view", "list", "watch", "download"},
    "workflow": {"view", "list"},
    "release": {"view", "list", "download"},
    "search": ANY,
    "status": ANY,
    "browse": ANY,
    "label": {"list"},
    "ruleset": {"list", "view", "check"},
    "cache": {"list"},
    "gist": {"view", "list"},
    "variable": {"list", "get"},
    "secret": {"list"},
    "org": {"list"},
    "project": {"list", "view", "field-list", "item-list"},
    "config": {"get", "list"},
    "alias": {"list"},
    "extension": {"list", "search"},
    "attestation": {"verify", "download"},
    "completion": ANY,
    "help": ANY,
    "version": ANY,
    "auth": {"status"},
}
LOGIN_FORMS = {("auth", "login"), ("auth", "logout"), ("auth", "refresh"), ("auth", "setup-git"),
               ("auth", "switch"), ("alias", "set"), ("alias", "delete"), ("alias", "import"),
               ("extension", "install"), ("extension", "upgrade"), ("extension", "exec"),
               ("config", "set"), ("config", "clear-cache")}
#: flags that take a separate value, so the value is not read as a subcommand.
VALUE_FLAGS = {"-R", "--repo", "--hostname", "-X", "--method", "-H", "--header", "-f", "-F",
               "--field", "--raw-field", "-q", "--jq", "-t", "--template", "--input", "--cache",
               "-p", "--preview", "-L", "--limit", "-s", "--state", "-A", "--author", "-a",
               "--assignee", "-l", "--label", "-B", "--base", "-b", "--body", "-e", "--env",
               "-S", "--search", "-o", "--output", "-D", "--dir", "--json", "-j", "--job",
               "-w", "--workflow", "-c", "--commit", "-u", "--user", "--branch"}
API_FIELD_FLAGS = {"-f", "-F", "--field", "--raw-field"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "busybox"}
#: wrappers that run the next word as a command; value = flags of theirs that take a value.
WRAPPERS = {"sudo": {"-u", "-g", "-h", "-p", "-U", "-r", "-t", "-C", "-D", "-T"},
            "doas": {"-u", "-C"}, "env": {"-u", "--unset", "-C", "--chdir"},
            "command": set(), "exec": {"-a"}, "nohup": set(), "time": {"-f", "-o"},
            "nice": {"-n", "--adjustment"}, "ionice": {"-c", "-n", "-p"},
            "timeout": {"-s", "--signal", "-k", "--kill-after"},
            "stdbuf": {"-i", "-o", "-e"}, "setsid": set(), "chronic": set(), "unbuffer": set(),
            "xargs": {"-I", "-n", "-P", "-L", "-d", "-a", "-E", "-s", "--max-args",
                      "--max-procs", "--arg-file", "--delimiter"},
            "builtin": set(), "then": set(), "do": set(), "else": set(), "elif": set(),
            "if": set(), "while": set(), "until": set(), "!": set(), "{": set()}
OPS = set(";&|()") | {"&&", "||", ";;", "|&", ";&", ";;&"}
ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
GH_WORD = re.compile(r"(?<![\w.-])gh(?![\w.-])")
CREDENTIAL_HELPERS = {"git-credential-store", "git-credential-cache", "git-credential-manager",
                      "git-credential-manager-core", "git-credential-libsecret",
                      "git-credential-osxkeychain", "git-credential-gnome-keyring"}
SQ, DQ = chr(39), chr(34)


def _split(text: str) -> list[str] | None:
    text = text.replace("\n", " ; ").replace("`", " ; ")
    try:
        lx = shlex.shlex(text, posix=True, punctuation_chars=";&|()")
        lx.whitespace_split = True
        return list(lx)
    except ValueError:
        return None


def _nested(text: str) -> list[str]:
    """Command substitutions and backtick bodies anywhere in the text (quoted or not)."""
    out = re.findall(r"\$\(([^()]*(?:\([^()]*\)[^()]*)*)\)", text)
    out += re.findall(r"`([^`]*)`", text)
    return out


def _gh_args(args: list[str]) -> list[str]:
    risks: list[str] = []
    pos: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--show-token",) or (a.startswith("-") and not a.startswith("--")
                                      and a != "-" and pos[:2] == ["auth", "status"] and "t" in a[1:]):
            risks.append(RISK_TOKEN)
        if a.startswith("-"):
            if a in VALUE_FLAGS and i + 1 < len(args):
                i += 1
            i += 1
            continue
        pos.append(a)
        i += 1
    if not pos:
        return risks                       # bare `gh`, `gh --version`, `gh --help`
    cmd = pos[0]
    sub = pos[1] if len(pos) > 1 else ""
    if cmd == "api":
        return risks + _gh_api(args)
    if cmd == "auth" and sub in ("token", "git-credential"):
        return risks + [RISK_TOKEN]
    if (cmd, sub) in LOGIN_FORMS:
        return risks + [RISK_LOGIN]
    forms = READ_FORMS.get(cmd)
    if forms is None:
        return risks + [RISK_UNKNOWN]
    if forms is ANY or (not sub and cmd in ("status", "help", "version", "completion", "browse")):
        return risks
    if isinstance(forms, set) and sub in forms:
        return risks
    if sub in ("", "--help") or "--help" in args or "-h" in args:
        return risks
    return risks + [RISK_WRITE]


def _gh_api(args: list[str]) -> list[str]:
    method, fields, endpoint, field_vals = "", False, "", []
    after_api = False
    i = 0
    while i < len(args):
        a = args[i]
        nxt = args[i + 1] if i + 1 < len(args) else ""
        if a in ("-X", "--method"):
            method, i = nxt.upper(), i + 2
            continue
        m = re.fullmatch(r"(?:-X|--method=)(\S+)", a)
        if m:
            method, i = m.group(1).upper(), i + 1
            continue
        if a in API_FIELD_FLAGS:
            fields = True
            field_vals.append(nxt)
            i += 2
            continue
        m = re.fullmatch(r"(?:-f|-F|--field=|--raw-field=)(.+)", a)
        if m:
            fields = True
            field_vals.append(m.group(1))
            i += 1
            continue
        if a == "--input" or a.startswith("--input="):
            fields = True
            field_vals.append("@")
            i += 2 if a == "--input" else 1
            continue
        if a.startswith("-"):
            i += 2 if a in VALUE_FLAGS else 1
            continue
        if not after_api and a == "api":
            after_api = True
        elif after_api and not endpoint:
            endpoint = a
        i += 1
    if endpoint.strip("/") == "graphql":
        if any(v.startswith("@") or "=@" in v or re.search(r"(?i)\bmutation\b", v)
               for v in field_vals) or not field_vals:
            return [RISK_WRITE]
        return []
    if not method:
        method = "POST" if fields else "GET"
    return [] if method in ("GET", "HEAD") else [RISK_WRITE]


def _git_args(args: list[str]) -> list[str]:
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"):
            i += 2
            continue
        if a.startswith("-"):
            i += 1
            continue
        if a == "credential":
            sub = args[i + 1] if i + 1 < len(args) else ""
            return [RISK_TOKEN] if sub in ("fill", "approve", "reject", "") else []
        if a.startswith("credential-"):
            return [RISK_TOKEN]
        return []
    return []


def _classify_tokens(toks: list[str], depth: int) -> list[str]:
    risks: list[str] = []
    at_cmd, i = True, 0
    while i < len(toks):
        t = toks[i]
        if t in OPS or (t and set(t) <= set(";&|()")):
            at_cmd, i = True, i + 1
            continue
        if not at_cmd:
            i += 1
            continue
        if ASSIGN.match(t):
            i += 1
            continue
        base = os.path.basename(t)
        if base in WRAPPERS:
            vflags = WRAPPERS[base]
            i += 1
            if base == "timeout":          # timeout [opts] DURATION cmd
                while i < len(toks) and toks[i].startswith("-"):
                    i += 2 if toks[i] in vflags else 1
                i += 1
                continue
            while i < len(toks) and toks[i].startswith("-") and toks[i] != "-":
                if base == "env" and toks[i] in ("-S", "--split-string") and i + 1 < len(toks):
                    risks += classify(toks[i + 1], depth + 1)
                    i += 2
                    continue
                i += 2 if toks[i] in vflags else 1
            continue
        end = i + 1
        while end < len(toks) and toks[end] not in OPS and not set(toks[end]) <= set(";&|()"):
            end += 1
        args = toks[i + 1:end]
        if base == "gh":
            risks += _gh_args(args)
        elif base == "git":
            risks += _git_args(args)
        elif base in CREDENTIAL_HELPERS:
            risks.append(RISK_TOKEN)
        elif base in SHELLS:
            for k, a in enumerate(args):
                if re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", a) and k + 1 < len(args):
                    risks += classify(args[k + 1], depth + 1)
                    break
        elif base == "eval":
            risks += classify(" ".join(args), depth + 1)
        at_cmd, i = False, end
    return risks


def classify(command: str, depth: int = 0) -> list[str]:
    """Every GitHub write/token/login risk in `command`, deduplicated, in first-seen order."""
    if depth > 6 or not command:
        return []
    risks: list[str] = []
    toks = _split(command)
    if toks is None:
        if GH_WORD.search(command):
            risks.append(RISK_UNPARSED)
    else:
        risks += _classify_tokens(toks, depth)
    for inner in _nested(command):
        risks += classify(inner, depth + 1)
    seen: list[str] = []
    for r in risks:
        if r not in seen:
            seen.append(r)
    return seen


if __name__ == "__main__":
    for line in classify(sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()):
        print(line)
