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

The arguments of any other command are data and are not read.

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
_WRAPPERS = {"env", "command", "nohup", "time", "exec", "nice", "sudo", "builtin"}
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
    return None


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
        words = [_dequote(w) for w in raw]
        k = 0
        while k < len(words):
            if _ASSIGN.match(words[k]):
                k += 1
            elif words[k] in _WRAPPERS:
                # Wrappers take options with arguments (sudo -u USER, nice -n N, env -u NAME).
                # Rather than model each, the wrapped command starts at the first word that
                # is fw, a shell or eval. A wrong guess here can only add a target (refuse
                # more), never hide one.
                j = k + 1
                while j < len(words) and not (
                        _is_fw(words[j]) or os.path.basename(words[j]) in _SHELLS
                        or words[j] == "eval" or words[j] in _WRAPPERS):
                    j += 1
                k = j if j < len(words) else k + 1
            else:
                break
        words = words[k:]
        if not words:
            continue
        head = os.path.basename(words[0])
        if head in _SHELLS:
            for i in range(1, len(words) - 1):
                if words[i].startswith("-") and "c" in words[i][1:] and not words[i].startswith("--"):
                    t = target(words[i + 1], depth + 1)
                    if t:
                        return t
                    break
            continue
        if head == "eval":
            t = target(" ".join(words[1:]), depth + 1)
            if t:
                return t
            continue
        t = _segment_target(words)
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
