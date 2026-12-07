#!/usr/bin/env python3
"""fw fabric validate — run the fabric card checks and exit non-zero on a problem.

T-5614. `fw fabric validate` used to print "checking..." per card, run nothing
and return 0 (832 be.101 field report). It now runs the checks that exist:

  - card readability: a card that is not a YAML mapping is a finding, not a skip
  - edge shape:       edge_shape.edge_problem / extra_keys (T-5532, T-5607)
  - vocabulary:       normalize.lint (T-5608, same as fw fabric vocab-check)

The vocabulary lint always reads the whole corpus (depended_by is compared
with what the other cards generate); with a component named, only that card's
findings are reported.

Usage: validate.py <components-dir> [component]
  component: card id, location, or card file stem.
Exit: 0 no findings, 1 findings, 2 usage / unknown component.
"""

import glob
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from edge_shape import EDGE_KEYS, edge_problem, extra_keys  # noqa: E402
from normalize import lint  # noqa: E402

_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def load(components_dir):
    """Return (cards {path: dict}, unreadable [(path, reason)])."""
    cards, bad = {}, []
    for path in sorted(glob.glob(os.path.join(components_dir, "*.yaml"))):
        try:
            with open(path) as fh:
                data = yaml.load(fh, Loader=_Loader)
        except Exception as exc:  # noqa: BLE001 — any parse error is a finding
            bad.append((path, f"unreadable YAML ({type(exc).__name__})"))
            continue
        if not isinstance(data, dict):
            bad.append((path, "not a YAML mapping"))
            continue
        cards[path] = data
    return cards, bad


def edge_findings(path, data):
    out = []
    for key in EDGE_KEYS:
        edges = data.get(key) or []
        if not isinstance(edges, list):
            out.append((path, f"{key}: not a list"))
            continue
        for edge in edges:
            reason = edge_problem(edge)
            if reason:
                out.append((path, f"{key}: {repr(edge)[:80]} ({reason})"))
            extra = extra_keys(edge)
            if extra:
                out.append((path, f"{key}: {repr(edge)[:80]} (undeclared key(s) {','.join(extra)})"))
    return out


def select(cards, unreadable, name):
    """Paths matching `name` by id, location or file stem."""
    hits = [p for p, d in cards.items()
            if name in (d.get("id"), d.get("location"))]
    stem_hits = [p for p in list(cards) + [p for p, _ in unreadable]
                 if os.path.splitext(os.path.basename(p))[0] == name]
    return sorted(set(hits + stem_hits))


def main(argv):
    if len(argv) < 2 or argv[1].startswith("-"):
        print("usage: validate.py <components-dir> [component]", file=sys.stderr)
        return 2
    cdir = argv[1]
    name = argv[2] if len(argv) > 2 else None
    if not os.path.isdir(cdir):
        print(f"fabric validate: no components directory at {cdir}", file=sys.stderr)
        return 2
    cards, unreadable = load(cdir)

    if name:
        scope = set(select(cards, unreadable, name))
        if not scope:
            print(f"fabric validate: no component '{name}' (id, location or card name)")
            return 2
    else:
        scope = set(cards) | {p for p, _ in unreadable}

    findings = [f for f in unreadable if f[0] in scope]
    for path in sorted(scope & set(cards)):
        findings += edge_findings(path, cards[path])
    findings += [f for f in lint(cards) if f[0] in scope]

    for path, msg in findings:
        print(f"  ! {os.path.basename(path)}: {msg}")
    checks = "readability, edge shape, vocabulary"
    print(f"Validated {len(scope)} card(s) ({checks}): {len(findings)} finding(s)")
    print(f"##FABRIC_VALIDATE_FINDINGS={len(findings)}##")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
