#!/usr/bin/env python3
"""fw fabric validate — run the fabric card checks and exit non-zero on a problem.

T-5614. `fw fabric validate` used to print "checking..." per card, run nothing
and return 0 (832 be.101 field report). It now runs the checks that exist:

  - card readability: a card that is not a YAML mapping is a finding, not a skip
  - edge shape:       edge_shape.edge_problem / extra_keys (T-5532, T-5607)
  - vocabulary:       normalize.lint (T-5608, same as fw fabric vocab-check)
  - required fields:  every card has a non-empty id, name and location (T-5627)
  - unique ids:       no two cards share an id; the finding names both files (T-5627)

The vocabulary lint always reads the whole corpus (depended_by is compared
with what the other cards generate); with a component named, only that card's
findings are reported.

Usage: validate.py <components-dir> [component]
  component: card id, location, or card file stem.
Exit: 0 no findings, 1 findings, 2 cannot judge (usage, unknown component,
no components directory, zero cards, PyYAML not importable). T-5627: a
corpus this script cannot read is never a pass.
"""

import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import yaml
    from edge_shape import EDGE_KEYS, edge_problem, extra_keys  # noqa: E402
    from normalize import (UNBACKED_REMEDY, lint, unbacked_inverse,  # noqa: E402
                           unbacked_line)
except ImportError as _exc:  # T-5627: abstain, do not crash with rc 1
    print(f"fabric validate: cannot judge: PyYAML not importable ({_exc})",
          file=sys.stderr)
    sys.exit(2)

REQUIRED = ("id", "name", "location")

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
        # T-5840 (010-termlink T-4049): `depends_on:` with no value parses as None. Reading
        # it as [] hid the card until a page that iterated it raised TypeError (HTTP 500).
        if key in data and data[key] is None:
            out.append((path, f"{key}: empty (null) — write [] or remove the key"))
            continue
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


def required_findings(path, data):
    out = []
    for key in REQUIRED:
        value = data.get(key)
        if value is None or not str(value).strip():
            out.append((path, f"missing required field '{key}'"))
    return out


def duplicate_findings(cards):
    """One finding per card whose id another card also uses, naming the others."""
    by_id = {}
    for path, data in cards.items():
        cid = data.get("id")
        if cid is not None and str(cid).strip():
            by_id.setdefault(str(cid), []).append(path)
    out = []
    for cid, paths in by_id.items():
        if len(paths) < 2:
            continue
        for path in sorted(paths):
            others = ", ".join(os.path.basename(p) for p in sorted(paths) if p != path)
            out.append((path, f"duplicate id '{cid}' (also in {others})"))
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
    if not cards and not unreadable:
        print(f"fabric validate: cannot judge: no cards in {cdir}", file=sys.stderr)
        print("##FABRIC_VALIDATE_FINDINGS=unknown##")
        return 2

    if name:
        scope = set(select(cards, unreadable, name))
        if not scope:
            print(f"fabric validate: no component '{name}' (id, location or card name)")
            return 2
    else:
        scope = set(cards) | {p for p, _ in unreadable}

    findings = [f for f in unreadable if f[0] in scope]
    for path in sorted(scope & set(cards)):
        findings += required_findings(path, cards[path])
        findings += edge_findings(path, cards[path])
    findings += [f for f in duplicate_findings(cards) if f[0] in scope]
    findings += [f for f in lint(cards) if f[0] in scope]

    # T-5626: informational, never counted as a finding, never changes the exit
    unbacked = [u for u in unbacked_inverse(cards) if u[0] in scope]

    for path, msg in findings:
        print(f"  ! {os.path.basename(path)}: {msg}")
    for path, tgt, kind in unbacked:
        print(f"  i {os.path.basename(path)}: {unbacked_line(kind, tgt)}")
    if unbacked:
        print(f"  {len(unbacked)} depended_by entr{'y' if len(unbacked) == 1 else 'ies'} "
              f"with no card behind the source (info, not a finding): {UNBACKED_REMEDY}")
    checks = "readability, required fields, unique ids, edge shape, vocabulary"
    print(f"Validated {len(scope)} card(s) ({checks}): {len(findings)} finding(s)")
    print(f"##FABRIC_VALIDATE_FINDINGS={len(findings)}##")
    print(f"##FABRIC_VALIDATE_UNBACKED={len(unbacked)}##")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
