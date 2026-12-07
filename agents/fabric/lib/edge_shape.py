#!/usr/bin/env python3
"""Flag (and optionally normalise) fabric card edges that are not {target, type}.

T-5532. Every reader of `.fabric/components/*.yaml` (traverse.sh, query.sh,
drift.sh's stale-edge pass, enrich.py's reverse pass, the BVP estimator, the
Watchtower /fabric page) reads an edge as a mapping with `target` and `type`,
and skips anything else with `if not isinstance(dep, dict): continue`. So an
edge written as a plain string (`- tests/unit/x.bats`) or with other keys
(`- id: bin/fw` / `relationship: invokes`) is silently dropped by every
consumer: the card looks connected, the graph is not. The AEF-ontology-agent's
validator found 82 strings and 9 id/relationship edges against ~6,660 good
ones; no fabric check had an opinion about edge shape.

Those edges came from hand-written card edits (T-214, T-317/T-321/T-322,
T-1026/T-1044, T-1225); register.sh's template and enrich.py both emit
{target, type}. This module is the one predicate `fw fabric drift` and
`fw audit` share, so the two cannot disagree.

Usage:
    edge_shape.py <components-dir> [--json] [--limit N]
    edge_shape.py <components-dir> --fix      # normalise in place, text-level

--fix rewrites only the offending list items (the rest of each card is left
byte-for-byte) using these rules:
  - `- id: X` + `relationship: Y`  ->  `- target: X` + `type: Y` (values kept)
  - `- <path>` string               ->  `- target: <path>` + `type: <inferred>`
      depends_on:  `tests` when the card's own location is under tests/, else `imports`
      depended_by: `tested_by` when <path> is under tests/, else `imported_by`
      (T-5607: the T-5563 vocabulary; `uses` was always an import.)
  - a string whose target already has a proper edge under the same key is
    removed rather than duplicated.
Anything --fix cannot rewrite is reported and left in place.

T-5607: an edge may carry only target, type, note, contract and location
(T-5563 IW-4). Any other key is reported (`?` lines, ##EXTRA_EDGE_KEYS=N##)
and never rewritten; it does not count as malformed, so the existing
MALFORMED_EDGES verdict for fw audit / fw fabric drift is unchanged.
"""

import glob
import json
import os
import re
import sys

import yaml

_SafeLoader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

EDGE_KEYS = ("depends_on", "depended_by")
ALLOWED_EDGE_FIELDS = ("target", "type", "note", "contract", "location")


def edge_problem(edge):
    """Return None when `edge` is a well-formed {target, type} mapping, else a reason."""
    if isinstance(edge, str):
        return "plain string"
    if not isinstance(edge, dict):
        return f"{type(edge).__name__}, not a mapping"
    missing = [k for k in ("target", "type") if not edge.get(k)]
    if missing:
        keys = ",".join(sorted(str(k) for k in edge)) or "none"
        return f"keys {{{keys}}}, missing {'/'.join(missing)}"
    return None


def scan(components_dir):
    """Return (rows, counts). rows: [(card_file, key, edge_repr, reason)]."""
    rows = []
    counts = {"edges": 0, "malformed": 0, "cards": 0, "unreadable": 0}
    bad_cards = set()
    for card_path in sorted(glob.glob(os.path.join(components_dir, "*.yaml"))):
        try:
            with open(card_path) as fh:
                data = yaml.load(fh, Loader=_SafeLoader) or {}
        except Exception:
            counts["unreadable"] += 1
            continue
        if not isinstance(data, dict):
            continue
        for key in EDGE_KEYS:
            edges = data.get(key) or []
            if not isinstance(edges, list):
                rows.append((os.path.basename(card_path), key, repr(edges)[:80], "not a list"))
                bad_cards.add(card_path)
                continue
            for edge in edges:
                counts["edges"] += 1
                reason = edge_problem(edge)
                if reason:
                    rows.append((os.path.basename(card_path), key, repr(edge)[:80], reason))
                    bad_cards.add(card_path)
    counts["malformed"] = len(rows)
    counts["cards"] = len(bad_cards)
    return rows, counts


def extra_keys(edge):
    """Keys of a mapping edge outside ALLOWED_EDGE_FIELDS (T-5607), sorted."""
    if not isinstance(edge, dict):
        return []
    return sorted(str(k) for k in edge if k not in ALLOWED_EDGE_FIELDS)


def scan_extra_keys(components_dir):
    """Return (rows, counts) for edges carrying a key outside ALLOWED_EDGE_FIELDS.

    rows: [(card_file, key, edge_repr, reason)]. Report only: cards are never
    rewritten here (T-5563 slice 2 owns data changes).
    """
    rows = []
    for card_path in sorted(glob.glob(os.path.join(components_dir, "*.yaml"))):
        try:
            with open(card_path) as fh:
                data = yaml.load(fh, Loader=_SafeLoader) or {}
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        for key in EDGE_KEYS:
            edges = data.get(key) or []
            if not isinstance(edges, list):
                continue
            for edge in edges:
                extra = extra_keys(edge)
                if extra:
                    rows.append((os.path.basename(card_path), key, repr(edge)[:80],
                                 "undeclared key(s) " + ",".join(extra)))
    return rows, {"extra_keys": len(rows)}


_TOP_KEY = re.compile(r"^([A-Za-z_][\w-]*):")
_ITEM = re.compile(r"^(\s*)- (.*)$")


def _unquote(s):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
        return s[1:-1]
    return s


def fix_text(text, card_location):
    """Normalise malformed edge items in one card's text. Returns (new_text, n_fixed)."""
    try:
        data = yaml.load(text, Loader=_SafeLoader) or {}
    except Exception:
        return text, 0
    existing = {}
    for key in EDGE_KEYS:
        existing[key] = {
            e.get("target") for e in (data.get(key) or [])
            if isinstance(e, dict) and e.get("target") and e.get("type")
        }
    loc_is_test = str(card_location or data.get("location") or "").startswith("tests/")

    lines = text.split("\n")
    out = []
    key = None
    fixed = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        top = _TOP_KEY.match(line)
        if top:
            key = top.group(1) if top.group(1) in EDGE_KEYS else None
            out.append(line)
            i += 1
            continue
        m = _ITEM.match(line) if key else None
        if not m:
            out.append(line)
            i += 1
            continue
        indent, body = m.group(1), m.group(2)
        cont = indent + "  "
        if body.startswith("id:"):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if nxt.startswith(cont + "relationship:"):
                tgt = body[len("id:"):].strip()
                rel = nxt[len(cont + "relationship:"):].strip()
                out.append(f"{indent}- target: {tgt}")
                out.append(f"{cont}type: {rel}")
                fixed += 1
                i += 2
                continue
        elif ":" not in body or body[:1] in "'\"":
            target = _unquote(body)
            if target and not target.startswith(("[", "{", "#")):
                if target in existing[key]:
                    fixed += 1  # duplicate of a proper edge: drop it
                    i += 1
                    continue
                if key == "depends_on":
                    etype = "tests" if loc_is_test else "imports"
                else:
                    etype = "tested_by" if target.startswith("tests/") else "imported_by"
                out.append(f"{indent}- target: {target}")
                out.append(f"{cont}type: {etype}")
                existing[key].add(target)
                fixed += 1
                i += 1
                continue
        out.append(line)
        i += 1
    return "\n".join(out), fixed


def fix_dir(components_dir):
    total = 0
    for card_path in sorted(glob.glob(os.path.join(components_dir, "*.yaml"))):
        with open(card_path) as fh:
            text = fh.read()
        new, n = fix_text(text, None)
        if n and new != text:
            tmp = card_path + ".tmp"
            with open(tmp, "w") as fh:
                fh.write(new)
            os.replace(tmp, card_path)
            print(f"  fixed {n} edge(s): {os.path.basename(card_path)}")
            total += n
    return total


def main(argv):
    args = [a for a in argv[1:]]
    if not args or args[0].startswith("-"):
        print("usage: edge_shape.py <components-dir> [--json] [--limit N] [--fix]", file=sys.stderr)
        return 2
    cdir = args[0]
    limit = None
    if "--limit" in args:
        limit = int(args[args.index("--limit") + 1])
    if "--fix" in args:
        n = fix_dir(cdir)
        _, counts = scan(cdir)
        print(f"normalised {n} edge(s); {counts['malformed']} malformed remain")
        return 0 if counts["malformed"] == 0 else 1
    rows, counts = scan(cdir)
    xrows, xcounts = scan_extra_keys(cdir)
    counts.update(xcounts)
    shown = rows if limit is None else rows[:limit]
    xshown = xrows if limit is None else xrows[:limit]
    if "--json" in args:
        print(json.dumps({"counts": counts, "offenders": [
            {"card": c, "key": k, "edge": e, "reason": r} for c, k, e, r in shown],
            "extra_keys": [
            {"card": c, "key": k, "edge": e, "reason": r} for c, k, e, r in xshown]}))
        return 0
    for c, k, e, r in shown:
        print(f"  ! {c} {k}: {e} ({r})")
    for c, k, e, r in xshown:
        print(f"  ? {c} {k}: {e} ({r})")
    print(f"##MALFORMED_EDGES={counts['malformed']}##")
    print(f"##EXTRA_EDGE_KEYS={counts['extra_keys']}##")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
