#!/usr/bin/env python3
"""T-5592: would a typed command bring an outside pull request's code onto this host?

Operator ruling 2026-12-05 (T-5577, decision 1): agents never bring an outside pull request's
code onto this host. They may read a PR's description and diff as text; only the isolated test
host holds or runs PR code. A PR's code sitting in this checkout is one commit and one push away
from `bleeding-edge`, so the Tier 0 hook (agents/context/check-tier0.sh) asks this module about
every command that could fetch, download, save or apply it, and refuses what it flags. The
operator can still approve one exact command (Tier 0 approval, logged).

Flagged (each a separate risk line):
  * any git subcommand naming a pull-request ref (`pull/N/head`, `refs/pull/*`,
    `merge-requests/N/head`), except `git ls-remote` (lists ref names, fetches no code) and the
    text of `-m` messages; `gh pr checkout`; any gh/curl/wget argument naming a PR ref (source
    archives such as `tarball/refs/pull/7/head`);
  * `gh run download` (a PR run's artifacts are built from PR code);
  * PR text (gh pr diff|view, gh api .../pulls..., a PR URL fetched with curl/wget) saved to a
    file, or piped into anything but a read-only filter (head, grep, less, jq, ...), or used in a
    command or process substitution; wget saves by default;
  * this repository pointed at another remote URL: `git fetch|pull <URL>`, `git remote
    add|set-url` (a contributor's fork is fetched that way). `git remote set-url --push`
    (also with --add/--delete) is not flagged: it sets only the push URL (T-5605).
Fail closed: a command that names a PR ref, a PR URL or `gh pr` and cannot be split into words
is refused (RISK_UNPARSED).

Scope, the same as the rest of Tier 0 (T-2742): only the typed command text is read. A script,
a Makefile, or a word built at run time is not seen, and a contributor's fork cloned into
another directory by URL is not recognisable as PR code from the text.

CLI (tests):  python3 lib/pr_code_fetch.py "<command>"   prints one risk per line, exit 0.
"""
from __future__ import annotations

import os
import re
import shlex
import sys

ROUTE = ("Allowed: read the PR as text in this session (gh pr view N, gh pr diff N, optionally "
         "piped to head/grep/less); PR code is fetched, built and run only on the isolated test "
         "host. Operator-only bypass: the operator approves this exact command (Tier 0, logged)")
RISK_REF = ("PULL REQUEST CODE: this command fetches, checks out or names a pull-request ref "
            "(pull/N/head, refs/pull/*), which brings an outside PR's code onto this host "
            "(operator ruling 2026-12-05, T-5592). " + ROUTE)
RISK_CHECKOUT = ("PULL REQUEST CODE: gh pr checkout puts an outside PR's code in this checkout "
                 "(T-5592). " + ROUTE)
RISK_ARTIFACT = ("PULL REQUEST CODE: gh run download fetches a workflow run's artifacts, which "
                 "for a pull-request run are built from PR code (T-5592). " + ROUTE)
RISK_DOWNLOAD = ("PULL REQUEST CODE: this downloads a pull request's patch, diff or source "
                 "archive to a file (T-5592). " + ROUTE)
RISK_SAVE = ("PULL REQUEST CODE: this saves a pull request's text (diff, patch, description) to "
             "a file, where it can be applied later (T-5592). " + ROUTE)
RISK_APPLY = ("PULL REQUEST CODE: this feeds a pull request's text into a command that is not a "
              "read-only filter (git apply/am, patch, a shell, tee, xargs, ...) (T-5592). " + ROUTE)
RISK_SUBST = ("PULL REQUEST CODE: a pull request's text is used inside a command or process "
              "substitution, i.e. as another command's input or arguments (T-5592). " + ROUTE)
RISK_FOREIGN = ("PULL REQUEST CODE: this points the repository at another remote URL (git "
                "fetch|pull <URL>, git remote add|set-url); a contributor's fork is fetched that "
                "way (T-5592). Fetch only the configured remotes by name. " + ROUTE)
RISK_UNPARSED = ("PULL REQUEST CODE UNPARSEABLE: the command names a pull-request ref, PR URL or "
                 "gh pr but could not be split into words, so whether it brings PR code here "
                 "cannot be decided (fail closed, T-5592). " + ROUTE)

#: pull-request refs as git and the GitHub/GitLab archive endpoints spell them.
PR_REF = re.compile(r"(?:^|[/:+*])(?:refs/)?(?:pull|pull-requests|merge-requests)/"
                    r"[^/\s]+/(?:head|merge|from)\b")
#: a URL that serves a pull request's content (web page, patch/diff, API object, archive).
PR_URL = re.compile(r"(?i)(?:github\.com/[^/\s]+/[^/\s]+/pulls?/\d+"
                    r"|api\.github\.com/repos/[^/\s]+/[^/\s]+/pulls/\d+"
                    r"|patch-diff\.githubusercontent\.com/"
                    r"|codeload\.github\.com/\S*(?:pull|merge-requests)/)")
PR_FILE_URL = re.compile(r"(?i)(?:/pulls?/\d+(?:/commits/[0-9a-f]+)?\.(?:patch|diff)\b"
                         r"|patch-diff\.githubusercontent\.com/"
                         r"|codeload\.github\.com/)")
#: words worth a fail-closed refusal when the command cannot be tokenised.
PR_HINT = re.compile(r"(?:pull|pull-requests|merge-requests)/|\bgh\s+(?:pr|run|api)\b"
                     r"|patch-diff\.|codeload\.")
URL_ARG = re.compile(r"(?i)^(?:https?|ssh|git|ftps?)://|^[\w.-]+@[\w.-]+:")

DOWNLOADERS = {"curl", "wget", "wget2", "aria2c", "http", "https", "xh", "lwp-download", "fetch"}
#: consumers that only display or filter text on stdout (no file write, no execution).
INERT = {"head", "tail", "grep", "egrep", "fgrep", "rg", "less", "more", "most", "cat", "wc",
         "sort", "uniq", "cut", "diffstat", "nl", "column", "jq", "tr", "fold", "fmt", "bat",
         "batcat", "colordiff", "strings", "od", "hexdump"}
SAFE_SINKS = {"/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "busybox", "fish"}
WRAPPERS = {"sudo": {"-u", "-g", "-h", "-p", "-U", "-r", "-t", "-C", "-D", "-T"},
            "doas": {"-u", "-C"}, "env": {"-u", "--unset", "-C", "--chdir"},
            "command": set(), "exec": {"-a"}, "nohup": set(), "time": {"-f", "-o"},
            "nice": {"-n", "--adjustment"}, "ionice": {"-c", "-n", "-p"},
            "timeout": {"-s", "--signal", "-k", "--kill-after"},
            "stdbuf": {"-i", "-o", "-e"}, "setsid": set(), "chronic": set(), "unbuffer": set(),
            "builtin": set(), "then": set(), "do": set(), "else": set(), "elif": set(),
            "if": set(), "while": set(), "until": set(), "!": set(), "{": set()}
ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
PIPE_OPS = {"|", "|&"}
#: git options before the subcommand that take a separate value.
GIT_GLOBAL_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env",
                    "--exec-path"}
#: git subcommands where a PR-ref-looking word is text, not a ref to fetch.
GIT_TEXT_SUBS = {"ls-remote", "commit", "tag", "notes", "grep", "log", "help", "shortlog"}
GIT_MSG_FLAGS = {"-m", "--message", "-F", "--file", "--grep", "--author"}
FETCH_VALUE = {"--depth", "--deepen", "--shallow-since", "--shallow-exclude", "-j", "--jobs",
               "--upload-pack", "--refmap", "-o", "--server-option", "--negotiation-tip",
               "--recurse-submodules-default", "-X", "--strategy-option", "-s", "--strategy"}
GH_VALUE = {"-R", "--repo", "--hostname", "-X", "--method", "-H", "--header", "-f", "-F",
            "--field", "--raw-field", "-q", "--jq", "-t", "--template", "--input", "--cache",
            "-p", "--preview", "-L", "--limit", "-s", "--state", "-n", "--name", "-D", "--dir",
            "--json", "-b", "--branch", "-c", "--color"}


def _prep(text: str) -> str:
    # fd duplications carry no file (2>&1, >&2, 1>&-); drop them so `&` is not read as an op.
    return re.sub(r"\d*>&(?:\d+|-)", " ", text)


def _split(text: str) -> list[str] | None:
    text = _prep(text).replace("\n", " ; ").replace("`", " ; ")
    try:
        lx = shlex.shlex(text, posix=True, punctuation_chars=";&|()")
        lx.whitespace_split = True
        return list(lx)
    except ValueError:
        return None


def _substitutions(text: str) -> list[str]:
    """Bodies of $(...), `...`, <(...) and >(...) anywhere in the text."""
    nest = r"\(([^()]*(?:\([^()]*\)[^()]*)*)\)"
    return (re.findall(r"[$<>]" + nest, text) + re.findall(r"`([^`]*)`", text))


def _is_op(t: str) -> bool:
    return bool(t) and set(t) <= set(";&|()")


def _pipelines(toks: list[str]) -> list[list[list[str]]]:
    """Split tokens into pipelines of stages (each stage a raw token list)."""
    pipes: list[list[list[str]]] = []
    cur: list[list[str]] = [[]]
    for t in toks:
        if t in PIPE_OPS:
            cur.append([])
        elif _is_op(t):
            pipes.append(cur)
            cur = [[]]
        else:
            cur[-1].append(t)
    pipes.append(cur)
    return [[s for s in p if s] for p in pipes if any(p)]


def _unwrap(stage: list[str]) -> tuple[str, list[str], list[str]]:
    """(base command, its args, redirect targets) after assignments and wrappers."""
    words: list[str] = []
    targets: list[str] = []
    i = 0
    while i < len(stage):
        t = stage[i]
        m = re.fullmatch(r"(?:\d*|&)(>>?|<<?<?)(.*)", t)
        if m:
            target = m.group(2)
            if not target and i + 1 < len(stage):
                i += 1
                target = stage[i]
            if m.group(1).startswith(">"):
                targets.append(target)
            i += 1
            continue
        words.append(t)
        i += 1
    i = 0
    while i < len(words):
        t = words[i]
        if ASSIGN.match(t):
            i += 1
            continue
        base = os.path.basename(t)
        if base in WRAPPERS:
            vflags = WRAPPERS[base]
            i += 1
            if base == "timeout":
                while i < len(words) and words[i].startswith("-"):
                    i += 2 if words[i] in vflags else 1
                i += 1
                continue
            while i < len(words) and words[i].startswith("-") and words[i] != "-":
                i += 2 if words[i] in vflags else 1
            continue
        return base, words[i + 1:], targets
    return "", [], targets


def _positional(args: list[str], value_flags: set[str]) -> list[str]:
    pos, i = [], 0
    while i < len(args):
        a = args[i]
        if a.startswith("-") and a != "-":
            i += 2 if a in value_flags else 1
            continue
        pos.append(a)
        i += 1
    return pos


def _git(args: list[str]) -> list[str]:
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in GIT_GLOBAL_VALUE else 1
    if i >= len(args):
        return []
    sub, rest = args[i], args[i + 1:]
    risks: list[str] = []
    if sub not in GIT_TEXT_SUBS:
        j = 0
        while j < len(rest):
            a = rest[j]
            if a in GIT_MSG_FLAGS:
                j += 2
                continue
            if re.match(r"--(?:message|grep|author|file)=", a):
                j += 1
                continue
            if PR_REF.search(a):
                risks.append(RISK_REF)
                break
            j += 1
    if sub in ("fetch", "pull"):
        pos = _positional(rest, FETCH_VALUE)
        if pos and URL_ARG.search(pos[0]):
            risks.append(RISK_FOREIGN)
    elif sub == "remote":
        pos = _positional(rest, {"-t", "-m", "--track", "--master"})
        if pos and pos[0] == "add":
            risks.append(RISK_FOREIGN)
        elif pos and pos[0] == "set-url" and not _push_url_only(rest[rest.index("set-url") + 1:]):
            risks.append(RISK_FOREIGN)
    return risks


# T-5605: `git remote set-url --push` writes remote.<name>.pushurl only; fetch and pull keep
# remote.<name>.url, so no outside code can arrive through it. git permutes options, so
# `--push` may sit anywhere before `--`. Anything else is refused (fail closed): a missing
# --push, `--no-push` (it undoes --push), abbreviations (`--pu`), `--opt=value`, `--`, any
# other option, or a positional count set-url itself would reject.
SET_URL_PUSH_OPTS = {"--push", "--add", "--delete"}


def _push_url_only(args: list[str]) -> bool:
    opts = [a for a in args if a.startswith("-")]
    pos = [a for a in args if not a.startswith("-")]
    return ("--push" in opts and all(o in SET_URL_PUSH_OPTS for o in opts)
            and 2 <= len(pos) <= 3)


def _gh(args: list[str]) -> tuple[list[str], bool]:
    """(direct risks, whether this stage emits PR text)."""
    pos = _positional(args, GH_VALUE)
    cmd = pos[0] if pos else ""
    sub = pos[1] if len(pos) > 1 else ""
    risks: list[str] = []
    if any(PR_REF.search(a) for a in args):
        risks.append(RISK_REF)
    if cmd == "pr" and sub == "checkout":
        risks.append(RISK_CHECKOUT)
    if cmd == "run" and sub == "download":
        risks.append(RISK_ARTIFACT)
    source = (cmd == "pr" and sub in ("diff", "view")) or \
             (cmd == "api" and any(re.search(r"(?:^|/)pulls(?:/|$)", p) for p in pos[1:]))
    return risks, source


def _downloader(base: str, args: list[str]) -> tuple[list[str], bool]:
    risks: list[str] = []
    urls = [a for a in args if PR_URL.search(a) or PR_FILE_URL.search(a) or PR_REF.search(a)]
    if not urls:
        return risks, False
    if any(PR_REF.search(u) for u in urls):
        risks.append(RISK_REF)                       # a source archive of a PR ref
    if any(PR_FILE_URL.search(u) for u in urls) and _saves(base, args):
        risks.append(RISK_DOWNLOAD)
    return risks, True


def _saves(base: str, args: list[str]) -> bool:
    if base in ("curl",):
        for k, a in enumerate(args):
            if a in ("-O", "--remote-name", "--remote-name-all", "-J", "--remote-header-name"):
                return True
            if a in ("-o", "--output"):
                return (args[k + 1] if k + 1 < len(args) else "") not in ("-",) + tuple(SAFE_SINKS)
            if a.startswith("--output="):
                return a.split("=", 1)[1] not in ("-",) + tuple(SAFE_SINKS)
            if re.fullmatch(r"-[a-zA-Z]*[oO][a-zA-Z]*", a) and not a.startswith("--"):
                if "O" in a:
                    return True
                if a.endswith("o"):
                    nxt = args[k + 1] if k + 1 < len(args) else ""
                    return nxt not in ("-",) + tuple(SAFE_SINKS)
        return False
    if base in ("wget", "wget2"):
        for k, a in enumerate(args):
            if a in ("-O", "--output-document"):
                return (args[k + 1] if k + 1 < len(args) else "") not in ("-",) + tuple(SAFE_SINKS)
            if a.startswith("--output-document="):
                return a.split("=", 1)[1] not in ("-",) + tuple(SAFE_SINKS)
            m = re.fullmatch(r"-[a-zA-Z]*O(.*)", a)
            if m and not a.startswith("--"):
                tgt = m.group(1) or (args[k + 1] if k + 1 < len(args) else "")
                return tgt not in ("-",) + tuple(SAFE_SINKS)
        return True                                  # wget writes a file by default
    return True                                      # other downloaders: assume a file


def _stage(stage: list[str], depth: int) -> tuple[list[str], bool, str, list[str], list[str]]:
    """(risks, emits PR text, base, args, redirect targets) for one pipeline stage."""
    base, args, targets = _unwrap(stage)
    risks: list[str] = []
    source = False
    if base == "git":
        risks += _git(args)
    elif base == "gh":
        r, source = _gh(args)
        risks += r
    elif base in DOWNLOADERS:
        r, source = _downloader(base, args)
        risks += r
    elif base in SHELLS:
        for k, a in enumerate(args):
            if re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", a) and k + 1 < len(args):
                risks += classify(args[k + 1], depth + 1)
                break
    elif base == "eval":
        risks += classify(" ".join(args), depth + 1)
    elif base == "xargs":
        risks += classify(" ".join(_positional(args, {"-I", "-n", "-P", "-L", "-d", "-a",
                                                      "-E", "-s"})), depth + 1)
    return risks, source, base, args, targets


def _emits_pr_text(text: str, depth: int) -> bool:
    toks = _split(text)
    if toks is None:
        return bool(PR_HINT.search(text))
    for pipe in _pipelines(toks):
        for stage in pipe:
            if _stage(stage, depth + 1)[1]:
                return True
    for inner in _substitutions(text):
        if _emits_pr_text(inner, depth + 1):
            return True
    return False


def _pipeline_risks(pipe: list[list[str]], depth: int) -> list[str]:
    risks: list[str] = []
    tainted = False
    for stage in pipe:
        r, source, base, args, targets = _stage(stage, depth)
        risks += r
        if tainted and base not in INERT:
            risks.append(RISK_APPLY)
        if tainted and base == "jq" and any(a in ("--rawfile", "--slurpfile") for a in args):
            risks.append(RISK_APPLY)
        tainted = tainted or source
        if tainted and any(t not in SAFE_SINKS for t in targets):
            risks.append(RISK_SAVE)
    return risks


def classify(command: str, depth: int = 0) -> list[str]:
    """Every PR-code risk in `command`, deduplicated, in first-seen order."""
    if depth > 6 or not command:
        return []
    risks: list[str] = []
    toks = _split(command)
    if toks is None:
        if PR_HINT.search(command) or PR_URL.search(command):
            risks.append(RISK_UNPARSED)
    else:
        for pipe in _pipelines(toks):
            risks += _pipeline_risks(pipe, depth)
    for inner in _substitutions(command):
        if _emits_pr_text(inner, depth + 1):
            risks.append(RISK_SUBST)
        risks += classify(inner, depth + 1)
    seen: list[str] = []
    for r in risks:
        if r not in seen:
            seen.append(r)
    return seen


if __name__ == "__main__":
    for line in classify(sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()):
        print(line)
