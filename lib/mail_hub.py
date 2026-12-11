#!/usr/bin/env python3
"""mail_hub — the .framework.yaml key naming the TermLink hub that carries
this project's mail (T-5102, TermLink request P-46, format V-7).

    mail_hub:
      id: 0123456789abcdef      # 16 lowercase hex characters (the hub id)
      address: hub.local:4001   # host:port, port 1-65535 ([v6]:port allowed)

AEF owns the key and checks its SHAPE only: no network, no hub lookup.
TermLink's reader P-11 reads it. One decision point for every surface:
`fw doctor` (WARN), `fw audit --section structure` (FAIL),
`fw config set-mail-hub` (refuses) and `fw config get mail_hub`.

CLI:
    mail_hub.py check FILE                         findings, one per line; exit 1 if any
    mail_hub.py set FILE --id HEX --address H:P    write the key; refuses a malformed value
    mail_hub.py get FILE                           the value as JSON; exit 1 when absent
"""
import json
import os
import re
import sys

KEY = "mail_hub"
FIELDS = ("id", "address")
_ID_RE = re.compile(r"[0-9a-f]{16}")
_HOST_RE = re.compile(r"[A-Za-z0-9._-]+")
_V6_RE = re.compile(r"\[[0-9A-Fa-f:.]+\]")
FORMAT = "mail_hub: {id: <16 lowercase hex>, address: <host:port>}"


def _address_problem(addr):
    if not isinstance(addr, str):
        return "must be a string host:port (YAML read %s)" % type(addr).__name__
    host, sep, port = addr.rpartition(":")
    if not sep or not port:
        return "must be host:port with a port (got %r)" % addr
    if not host:
        return "must name a host before the port (got %r)" % addr
    if not (_HOST_RE.fullmatch(host) or _V6_RE.fullmatch(host)):
        return ("host must be a name or IPv4 address, or an IPv6 address in "
                "brackets (got %r)" % addr)
    if not port.isdigit() or not 1 <= int(port) <= 65535:
        return "port must be a number 1-65535 (got %r)" % addr
    return None


def value_findings(value):
    """Findings for one mail_hub value; each line starts with the field name."""
    if not isinstance(value, dict):
        got = "empty" if value is None else type(value).__name__
        return ["%s: must be a map with id and address (got %s); format %s"
                % (KEY, got, FORMAT)]
    out = []
    for extra in sorted(str(k) for k in value if k not in FIELDS):
        out.append("%s.%s: unknown field (only id and address)" % (KEY, extra))
    if "id" not in value:
        out.append("%s.id: missing (16 lowercase hex characters)" % KEY)
    else:
        hid = value["id"]
        if not isinstance(hid, str):
            out.append("%s.id: must be a quoted string of 16 lowercase hex "
                       "characters (YAML read %s)" % (KEY, type(hid).__name__))
        elif not _ID_RE.fullmatch(hid):
            out.append("%s.id: must be exactly 16 lowercase hex characters "
                       "(got %r)" % (KEY, hid))
    if "address" not in value:
        out.append("%s.address: missing (host:port)" % KEY)
    else:
        problem = _address_problem(value["address"])
        if problem:
            out.append("%s.address: %s" % (KEY, problem))
    return out


def findings(data):
    """Findings for a parsed .framework.yaml mapping. Absent key: none."""
    if not isinstance(data, dict) or KEY not in data:
        return []
    return value_findings(data[KEY])


def _load(path):
    import yaml
    with open(path) as f:
        return yaml.safe_load(f)


def check_file(path):
    """Findings for a file. A missing or unparsable file is not this check's
    business (other checks report it): no findings."""
    if not os.path.isfile(path):
        return []
    try:
        data = _load(path)
    except Exception:
        return []
    return findings(data)


def _render(hid, address):
    # Quoted scalars: an all-digit id must stay a string, not become a number.
    return "%s:\n  id: %s\n  address: %s\n" % (KEY, json.dumps(hid), json.dumps(address))


def set_value(path, hid, address):
    """Write mail_hub into PATH, changing only its own lines. Raises ValueError
    with the findings when the value is malformed (nothing is written)."""
    problems = value_findings({"id": hid, "address": address})
    if problems:
        raise ValueError("\n".join(problems))
    with open(path) as f:
        lines = f.read().splitlines(keepends=True)
    rendered = _render(hid, address)
    key_re = re.compile(r"^" + KEY + r"[ \t]*:([ \t]|$)")
    start = next((n for n, l in enumerate(lines) if key_re.match(l)), None)
    if start is None:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines.append(rendered)
    else:
        end = start + 1
        while end < len(lines) and (not lines[end].strip() or lines[end][0] in " \t"):
            end += 1
        # trailing blank/comment lines belong to what follows
        while end > start + 1 and (not lines[end - 1].strip()
                                   or lines[end - 1].lstrip().startswith("#")):
            end -= 1
        lines[start:end] = [rendered]
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.writelines(lines)
    os.replace(tmp, path)


def _main(argv):
    if len(argv) < 2 or argv[0] not in ("check", "set", "get"):
        print((__doc__ or "").strip(), file=sys.stderr)
        return 2
    cmd, path = argv[0], argv[1]
    if cmd == "check":
        out = check_file(path)
        for line in out:
            print(line)
        return 1 if out else 0
    if cmd == "get":
        data = _load(path) if os.path.isfile(path) else None
        if not isinstance(data, dict) or KEY not in data:
            return 1
        print(json.dumps(data[KEY], sort_keys=True))
        return 0
    # set
    import argparse
    ap = argparse.ArgumentParser(prog="fw config set-mail-hub")
    ap.add_argument("--id", required=True)
    ap.add_argument("--address", required=True)
    args = ap.parse_args(argv[2:])
    if not os.path.isfile(path):
        print("No config file found at %s" % path, file=sys.stderr)
        return 1
    try:
        set_value(path, args.id, args.address)
    except ValueError as e:
        print("Refused: malformed mail_hub, nothing written", file=sys.stderr)
        print(str(e), file=sys.stderr)
        return 1
    print("Set mail_hub = {id: %s, address: %s}" % (args.id, args.address))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
