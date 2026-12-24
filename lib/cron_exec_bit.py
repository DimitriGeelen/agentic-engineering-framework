#!/usr/bin/env python3
"""T-3380: scripts a deployed crontab invokes DIRECTLY must be executable.

Complement of ``lib/exec-bit-drift.sh`` (T-3317). That check compares on-disk
mode against the git index, so its candidate set is exactly "files the index
marks 100755". A file committed 100644 is outside that set entirely — so a cron
line that execs it dies "Permission denied" on every single run while the parity
check prints a confident PASS over the files it *can* see.

Origin: ``agents/monitor/liveness-check.sh`` was committed 100644. Cron invoked
it every minute for 34 days — 13,680 logged failures — and produced no output
the entire time. The one rail that sampled Watchtower liveness was itself dead,
which is why a 5h35m Watchtower outage went unreported. Same family as T-3105
(the audit had no check that it can itself run) and T-3302 (a green line
answering a narrower question than the reader is asking).

Only DIRECT invocation counts. ``python3 foo.py`` and ``bash foo.sh`` run fine
without the bit, and reporting them is a false positive — measured: a first pass
that ignored the interpreter reported 50 broken paths of which exactly 1 was
real.

A relative path (``./foo.sh``, ``agents/x/foo.sh``) is resolved against the last
``cd <dir>`` before it on the line; without one it is skipped. So are a bare
``foo.sh`` (the shell looks it up on PATH, not in the directory) and any path
holding an unexpanded ``$VAR``. ``flock LOCK -c '<command line>'``, the shape
``fw cron generate`` writes, is parsed as a command line of its own (T-5887:
before that the check examined no locked job on any generated crontab).

Usage:  cron_exec_bit.py [--count] <crontab-file> [<crontab-file> ...]
Prints one ``<reason>\\t<path>`` line per broken invocation; empty output means
clean. With ``--count``, prints instead how many directly-invoked scripts were
examined, so a PASS can say what it covered rather than just "clean".
Always exits 0 — the caller decides severity.
"""
import os
import re
import shlex
import sys

# Basenames that mean "the next token is a script argument, not a command".
# (flock is not one: see _flock_payload.)
INTERPRETERS = {
    "bash", "sh", "dash", "zsh", "ksh",
    "python", "python2", "python3", "env",
    "perl", "ruby", "node", "timeout", "nice", "ionice",
}

# The interpreters whose `-c` argument is itself a shell command line.
SHELLS = {"bash", "sh", "dash", "zsh", "ksh"}
# flock options that take a value (util-linux flock(1)).
_FLOCK_SHORT_VALUE = "wE"
_FLOCK_LONG_VALUE = {"--timeout", "--wait", "--conflict-exit-code"}

# Separators between independently-executed segments of a command line.
_SEPARATOR_RE = re.compile(r"&&|\|\||;|\|")
_SCRIPT_RE = re.compile(r"\.(sh|py|pl|rb)$")
# A leading environment assignment, e.g. `FOO=1 /path/script.sh`.
_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def _command_of(line):
    """Return the command portion of an /etc/cron.d line, or None.

    /etc/cron.d syntax carries a USER field: either
        m h dom mon dow USER cmd...
    or
        @reboot USER cmd...
    """
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    if stripped.startswith("@"):
        parts = stripped.split(None, 2)
        return parts[2] if len(parts) > 2 else None
    parts = stripped.split(None, 6)
    return parts[6] if len(parts) > 6 else None


def _segments(command):
    """Split a command line on && || ; | outside quotes.

    A quoted separator belongs to the string (`flock L -c 'a && b'`), so it is
    left for the recursive parse. An unterminated quote falls back to splitting
    everywhere, so a malformed line is still examined.
    """
    parts, start, i, quote = [], 0, 0, None
    while i < len(command):
        ch = command[i]
        if ch == "\\" and quote != "'":
            i += 2
            continue
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        else:
            match = _SEPARATOR_RE.match(command, i)
            if match:
                parts.append(command[start:i])
                start = i = match.end()
                continue
        i += 1
    if quote:
        return _SEPARATOR_RE.split(command)
    parts.append(command[start:])
    return parts


def _is_expansion(word):
    """True when the shell would rewrite the word, so its value is unknown."""
    return "$" in word or "`" in word or word.startswith("~")


def _after_cd(args, cwd):
    """The directory after `cd <args>`, or None when it cannot be known."""
    dirs = [a for a in args if a not in ("-L", "-P", "-e", "-@", "--")]
    if not dirs or dirs[0] == "-" or _is_expansion(dirs[0]):
        return None
    if os.path.isabs(dirs[0]):
        return os.path.normpath(dirs[0])
    return os.path.normpath(os.path.join(cwd, dirs[0])) if cwd else None


def _flock_payload(args):
    """What `flock <args>` runs: (command_line, None) or (None, argv).

    flock itself takes -c/--command only after the lock file; the option
    position and `--command=` are read too, so no spelling hides a script.
    """
    seen_lock = False
    i = 0
    while i < len(args):
        arg = args[i]
        following = args[i + 1] if i + 1 < len(args) else ""
        if arg == "--command":
            return following, None
        if arg.startswith("--command="):
            return arg.split("=", 1)[1], None
        if arg.startswith("--"):
            i += 2 if arg in _FLOCK_LONG_VALUE else 1
            continue
        if arg.startswith("-") and len(arg) > 1:
            step = 1
            for pos, flag in enumerate(arg[1:], start=2):
                if flag == "c":
                    return arg[pos:] or following, None
                if flag in _FLOCK_SHORT_VALUE:
                    step = 1 if arg[pos:] else 2
                    break
            i += step
            continue
        if seen_lock:
            return None, args[i:]
        seen_lock = True
        i += 1
    return None, []


def _shell_command_line(args):
    """The string `bash -c <string>` runs, or None (`bash script.sh`)."""
    has_c = False
    i = 0
    while i < len(args) and args[i][:1] in "-+" and len(args[i]) > 1:
        if not args[i].startswith("--"):
            has_c = has_c or "c" in args[i][1:]
            if args[i][-1] in "oO":  # -o pipefail
                i += 1
        i += 1
    return args[i] if has_c and i < len(args) else None


def _scripts_in_argv(tokens, cwd):
    """Yield the script(s) one simple command execs directly."""
    # Strip leading `VAR=value` assignment prefixes. Cron lines routinely carry
    # them (`LIVENESS_BOOT_MARKER=1 /path/x.sh`), and without this the
    # assignment IS token[0] and the script is never examined — which would
    # have missed the @reboot leg of the very incident this check exists for.
    # Caught by test 7.
    while tokens and _ASSIGN_RE.match(tokens[0]):
        tokens = tokens[1:]
    if not tokens:
        return
    candidate = tokens[0]
    name = os.path.basename(candidate)
    if name == "flock":
        line, argv = _flock_payload(tokens[1:])
        if line is not None:
            yield from _scripts_in_line(line, cwd)
        else:
            yield from _scripts_in_argv(argv, cwd)
        return
    # An interpreter in front means the exec bit is irrelevant — but the
    # string after a shell's -c is a command line that execs things itself.
    if name in INTERPRETERS:
        line = _shell_command_line(tokens[1:]) if name in SHELLS else None
        if line is not None:
            yield from _scripts_in_line(line, cwd)
        return
    if not _SCRIPT_RE.search(candidate) or _is_expansion(candidate):
        return
    if not os.path.isabs(candidate):
        # A name with no slash is looked up on PATH, not in the directory.
        if cwd is None or "/" not in candidate:
            return
        candidate = os.path.normpath(os.path.join(cwd, candidate))
    yield candidate


def _scripts_in_line(command, cwd=None):
    """Yield the scripts a shell command line started in ``cwd`` execs."""
    for segment in _segments(command):
        try:
            tokens = shlex.split(segment)
        except ValueError:
            tokens = segment.split()
        if tokens and tokens[0] == "cd":
            cwd = _after_cd(tokens[1:], cwd)
            continue
        yield from _scripts_in_argv(tokens, cwd)


def direct_invocations(cron_files):
    """Yield each distinct script path (absolute) a crontab execs directly."""
    seen = set()
    for cron_file in cron_files:
        try:
            with open(cron_file, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.read().splitlines()
        except OSError:
            continue
        for line in lines:
            for script in _scripts_in_line(_command_of(line) or ""):
                if script not in seen:
                    seen.add(script)
                    yield script


def broken_invocations(cron_files):
    """Yield (reason, path) for directly-invoked scripts that cannot run."""
    for path in direct_invocations(cron_files):
        if not os.path.exists(path):
            yield ("MISSING", path)
        elif not os.access(path, os.X_OK):
            yield ("NOEXEC", path)


def main(argv):
    args = argv[1:]
    if args and args[0] == "--count":
        print(sum(1 for _ in direct_invocations(args[1:])))
        return 0
    for reason, path in broken_invocations(args):
        print(f"{reason}\t{path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
