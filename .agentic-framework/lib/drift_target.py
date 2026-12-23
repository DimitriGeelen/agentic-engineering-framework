#!/usr/bin/env python3
"""Focus-drift target for patterns 1 and 2, read from commands bash would RUN (T-5722).

check-active-task.sh's focus-drift gate (T-1730) asks: does this Bash command act on a
task other than the focused one? Its patterns 1 (`fw task update T-N`) and 2
(`fw context add-* --task T-N`) used to be bash regexes over the whole command string.
Bash regex cannot see quoting, so text that only MENTIONS such a command, such as an
`echo`, a grep pattern or a doc write, read as a target and was refused (codex, T-2410
panel, 2026-12-11; residual recorded under T-2833 and T-2879).

This module walks the command with the tick guard's lexer (lib/shell_write_scan.py) and
looks only at command words bash executes:

  * every top-level simple command (split on ; & | ( ) and newlines);
  * after leading VAR=val assignments and the wrappers env/command/nohup/time/exec/nice/sudo;
  * the string of `bash|sh|zsh|dash|ksh -c STRING` and the words of `eval ...`, recursively;
  * every $( ... ) and backtick body found in any word, quoted or not, recursively.

T-5759 (fail closed): only the arguments of a KNOWN data command (`_DATA_COMMANDS`: echo,
printf, grep, cat …) are data. Shell reserved words (`if`, `then`, `{`, `!` …) are skipped as
prefixes, and `timeout` is a wrapper. For any other head (`xargs`, `stdbuf`, `find -exec`, a
runner this module does not know), the words are searched for an embedded fw or git command.
T-5722 had read every unmodelled command's arguments as data, which let real cross-task commands
under `timeout`, `if … then` or `{ … }` through (claude-code seat, T-2410 panel, 2026-12-12).

Output contract (CLI): prints the target id, or nothing when there is none, exit 0.
Exit 3 means the command could not be parsed (a heredoc, unbalanced quoting) or recursion
ran too deep. The caller then falls back to its old regex, so an unparseable command fails
closed exactly as before.
"""
from __future__ import annotations

import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shell_write_scan import ParseError, _lex_spans, _top_words  # noqa: E402

_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
#: T-5745: each wrapper with the short and long options that take a SEPARATE value word. The
#: wrapped command is the first word after the wrapper that is not an assignment, not an option
#: and not such an option's value (T-5722 skipped to the next fw/shell word instead, which read
#: past `env echo` into echo's arguments: codex, T-2410 panel). A long option written `--x=v`
#: carries its own value.
_WRAPPERS: dict[str, set[str]] = {
    "env": {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"},
    "sudo": {"-u", "--user", "-g", "--group", "-C", "--close-from", "-h", "--host",
             "-p", "--prompt", "-U", "--other-user", "-r", "--role", "-t", "--type",
             "-D", "--chdir", "-T", "--command-timeout", "-R", "--chroot"},
    "nice": {"-n", "--adjustment"},
    "time": {"-f", "--format", "-o", "--output"},
    "exec": {"-a"},
    "nohup": set(),
    "command": set(),
    "builtin": set(),
    # T-5759: timeout DURATION; -s/--signal and -k/--kill-after take values.
    "timeout": {"-s", "--signal", "-k", "--kill-after"},
}
#: T-5759: words that open or continue a compound command; the command follows them.
_RESERVED = {"if", "then", "elif", "else", "while", "until", "do", "!", "{", "}", "fi", "done"}
#: T-5759: commands whose arguments are text, never a command they run. Only these are read as
#: data; every other head is searched for an embedded fw/git command (fail closed).
_DATA_COMMANDS = {"echo", "printf", "grep", "egrep", "fgrep", "rg", "cat", "head", "tail",
                  "less", "more", "wc", "true", ":", "false", "test", "["}
#: env -S / --split-string runs its value as a command line.
_ENV_SPLIT = {"-S", "--split-string"}
_GIT_GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path",
                          "--config-env"}
_COMMIT_ID = re.compile(r"^(T-[0-9]+):")
_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
_TASK_ID = re.compile(r"^(T-[0-9]+)")
_CTX_ADD = re.compile(r"^add-[a-z-]+$")
_MAX_DEPTH = 6


class Unparseable(Exception):
    pass


def _dequote(word: str) -> str:
    """The word as bash passes it, for plain quoting; the raw word when shlex cannot read it."""
    try:
        parts = shlex.split(word, posix=True)
    except ValueError:
        return word
    return parts[0] if len(parts) == 1 else word


def _is_fw(word: str) -> bool:
    return os.path.basename(word) == "fw"


def _segment_target(words: list[str]) -> str | None:
    """Pattern 1 / pattern 2 on ONE executed simple command (already dequoted)."""
    if len(words) >= 4 and _is_fw(words[0]) and words[1] == "task" and words[2] == "update":
        m = _TASK_ID.match(words[3])
        if m:
            return m.group(1)
    if len(words) >= 3 and _is_fw(words[0]) and words[1] == "context" and _CTX_ADD.match(words[2]):
        for i in range(3, len(words)):
            w = words[i]
            if w == "--task" and i + 1 < len(words):
                m = _TASK_ID.match(words[i + 1])
                if m:
                    return m.group(1)
            elif w.startswith("--task="):
                m = _TASK_ID.match(w[len("--task="):])
                if m:
                    return m.group(1)
    return _commit_target(words)


def _commit_target(words: list[str]) -> str | None:
    """T-5745, pattern 3 on ONE executed simple command: `git [global opts] commit … -m "T-N: …"`.
    The id comes from the commit's own message value, never from other text."""
    # T-5839 (832 msg 3bb80c22): `fw git commit …` in any launcher spelling (fw, bin/fw,
    # .agentic-framework/bin/fw) is the same commit — and the form our own guidance prints.
    # Without this the helper answered "no target", the hook trusted that and skipped the
    # regexes, and a cross-task commit spelled the fw way passed the gate (fail-open).
    if len(words) >= 2 and _is_fw(words[0]) and words[1] == "git":
        words = words[1:]
    if not words or os.path.basename(words[0]) != "git":
        return None
    i = 1
    while i < len(words) and words[i].startswith("-"):
        w = words[i]
        i += 2 if (w in _GIT_GLOBAL_WITH_VALUE) else 1
    if i >= len(words) or words[i] != "commit":
        return None
    args = words[i + 1:]
    j = 0
    while j < len(args):
        w, msg = args[j], None
        if w == "--":
            break
        if w in ("-m", "--message"):
            msg = args[j + 1] if j + 1 < len(args) else None
            j += 1
        elif w.startswith("--message="):
            msg = w[len("--message="):]
        elif w.startswith("-") and not w.startswith("--") and "m" in w[1:]:
            # A short-option cluster: the value follows `m` in the same word, or is the next word.
            rest = w[w.index("m", 1) + 1:]
            if rest:
                msg = rest
            else:
                msg = args[j + 1] if j + 1 < len(args) else None
                j += 1
        if msg is not None:
            m = _COMMIT_ID.match(msg.lstrip("'\""))
            if m:
                return m.group(1)
        j += 1
    return None


def _skip_wrapper(words: list[str], k: int, depth: int) -> tuple[int, str | None]:
    """(index of the wrapped command, a target found in `env -S <string>`) for the wrapper at k."""
    takes_value = _WRAPPERS[words[k]]
    is_env = words[k] == "env"
    j = k + 1
    while j < len(words):
        w = words[j]
        if is_env and _ASSIGN.match(w):
            j += 1
        elif w == "--":
            j += 1
            break
        elif w.startswith("-"):
            if is_env and w in _ENV_SPLIT and j + 1 < len(words):
                return len(words), target(words[j + 1], depth + 1)
            if is_env and w.startswith("--split-string="):
                return len(words), target(w.split("=", 1)[1], depth + 1)
            j += 2 if w in takes_value else 1
        else:
            break
    if words[k] == "timeout" and j < len(words):
        j += 1  # T-5759: the DURATION positional precedes the command
    return j, None


def target(command: str, depth: int = 0) -> str | None:
    """First drift target found in an executed position of `command`, else None.

    Raises Unparseable when the lexer cannot read the text, so the caller fails closed."""
    if depth > _MAX_DEPTH:
        raise Unparseable("nesting too deep")
    try:
        segs = _top_words(command)
    except ParseError as e:
        raise Unparseable(str(e)) from e

    for seg in segs:
        raw = [w[2] for w in seg]
        # Substitutions run wherever they sit, including inside double quotes.
        for w in raw:
            try:
                _, subs = _lex_spans(w)
            except ParseError as e:
                raise Unparseable(str(e)) from e
            for x, y in subs:
                t = target(w[x:y], depth + 1)
                if t:
                    return t
        t = _command_target([_dequote(w) for w in raw], depth)
        if t:
            return t
    return None


#: OpenSSH ssh(1) options that take a value (`-p 22` or `-p22`); every other letter is a flag.
_SSH_VALUE_OPTS = set("BbcDEeFIiJLlmOoPpQRSWw")


def _ssh_remote_words(words: list[str]) -> list[str]:
    """The remote command words of `ssh [opts] host [cmd…]` (words[0] is ssh); [] when none."""
    i = 1
    while i < len(words):
        w = words[i]
        if w == "--":
            i += 1
            break
        if not w.startswith("-") or w == "-":
            break
        j = 1
        while j < len(w):                  # bundled flags (-tv), then maybe a value option
            if w[j] in _SSH_VALUE_OPTS:
                if j == len(w) - 1:
                    i += 1                 # value is the next word (-p 22)
                break                      # else the value is the rest of this word (-p22)
            j += 1
        i += 1
    return words[i + 1:]                   # words[i] is the host


def _command_target(words: list[str], depth: int, scan: bool = True) -> str | None:
    """The target of one executed simple command (dequoted words), fail closed (T-5759)."""
    k = 0
    while k < len(words):
        if _ASSIGN.match(words[k]) or words[k] in _RESERVED:
            k += 1
        elif words[k] in _WRAPPERS:
            k, t = _skip_wrapper(words, k, depth)
            if t:
                return t
        else:
            break
    words = words[k:]
    if not words:
        return None
    head = os.path.basename(words[0])
    if head in _SHELLS:
        for i in range(1, len(words) - 1):
            if words[i].startswith("-") and "c" in words[i][1:] and not words[i].startswith("--"):
                return target(words[i + 1], depth + 1)
        return None
    if head == "eval":
        return target(" ".join(words[1:]), depth + 1)
    if head == "ssh":
        # T-5845 (832 T-1906): ssh joins the words after the host and runs them in the remote
        # shell, exactly as `sh -c` runs its string, and the host may be this machine or a pool
        # worker on the same repo. Skip the options and the host, then read the rest as a line.
        rest = _ssh_remote_words(words)
        return target(" ".join(rest), depth + 1) if rest else None
    t = _segment_target(words)
    if t or head in _DATA_COMMANDS or head in ("fw", "git") or not scan:
        return t
    # T-5759: a head this module does not model (xargs, stdbuf, find -exec, a runner it does
    # not know) may run a command given in its arguments. Search them, fail closed.
    for i in range(1, len(words)):
        if os.path.basename(words[i]) in ("fw", "git", "eval") or os.path.basename(words[i]) in _SHELLS \
                or words[i] in _WRAPPERS:
            t = _command_target(words[i:], depth, scan=False)
            if t:
                return t
    return None


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: drift_target.py COMMAND", file=sys.stderr)
        return 2
    try:
        t = target(argv[1])
    except (Unparseable, RecursionError):
        return 3
    if t:
        sys.stdout.write(t)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
