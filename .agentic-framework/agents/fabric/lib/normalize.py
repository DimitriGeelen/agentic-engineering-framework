#!/usr/bin/env python3
"""fw fabric normalize / vocab-check — bring cards onto the declared vocabulary (T-5608).

T-5563 GO, slice 2. One pass over every card in a components directory:

  * forward kinds are renamed (`uses` -> `imports`, one-offs per
    vocabulary.FORWARD_ALIASES); an inverse-looking forward kind is flipped onto
    the OTHER card with the forward kind ("A wrapped_by B" -> B wraps A);
  * each `depended_by` entry is read as the relation "target -> this card"; when
    a forward edge already carries that relation the entry is dropped, otherwise
    it becomes a forward edge on the source card (or, when the source has no
    card, stays in depended_by under the declared inverse name);
  * an inverse-looking forward kind can also be written on both ends ("C
    depends_on S tested_by" and "S depended_by C tested_by"). The second entry is
    the mirror of the first, so it is read as the same relation, never as its
    reverse (T-6000);
  * `description` on an edge is folded into `note`;
  * node types are mapped (vocabulary.NODE_TYPE_ALIASES);
  * every card's `depended_by` is regenerated from all forward edges.

Plain-string edges (`depends_on: [b.py]`) carry no kind. They are reported and
left alone unless --convert-plain-edges is given (T-5620): then each becomes
`{target, type: references}` (in depended_by, `referenced_by`) before the pass,
and every converted edge is listed. The relation invariant is checked between
the converted cards and the result.

It adds no relation and drops none: the number of relations (unordered pairs of
components, directed source->target pairs, and (source, target, kind) triples) is
counted before and after and printed; if any differs, or any triple present
before is missing after, nothing is written (T-5619: two kinds between the same
two cards are two relations). Only edges with the same target and the same mapped
kind are merged into one; each such merge is listed by card, and differing extra
fields of the merged edges are kept in `note`. A kind or node type it cannot map is
listed, left untouched, and the command exits 1. An edge whose `type:` is missing
or not a string has no kind (T-5978): nothing is generated from it and its text is
kept as written; when the card also has a typed edge to the same target, the
report and --lint name both, so the owner can resolve them. Dry run by default; --apply
writes. A second run changes nothing.

`--lint` (fw fabric vocab-check, fw audit) reports an undeclared edge kind or
node type, an edge whose `type:` is missing or not a string (T-5977), and a depended_by that differs from the generated one; exit 1 on any.
"""

from __future__ import annotations

import argparse
import copy
import glob
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vocabulary import (  # noqa: E402
    EDGE_EXTRA_KEYS, EDGE_KINDS, EDGE_OVERRIDES, FORWARD_ALIASES, INVERSE_ALIASES,
    NODE_TYPE_ALIASES, NODE_TYPES, REVERSE_EDGE_TYPE,
)


def _fwc(args):
    """Printed fw command, `cd <root> && <fw path> <args>` (T-5302, lib/fw_command.py)."""
    base = os.path.abspath(__file__)
    for _ in range(4):
        base = os.path.dirname(base)
    if base not in sys.path:
        sys.path.insert(0, base)
    try:
        from lib.fw_command import user_command
    except ImportError:
        return f"fw {args}"
    return user_command(args)


EDGE_SIDES = ("depends_on", "depended_by")


# ── card IO ──────────────────────────────────────────────────────────────────

def load_cards(components_dir):
    cards = {}
    for path in sorted(glob.glob(os.path.join(components_dir, "*.yaml"))):
        with open(path) as f:
            data = yaml.safe_load(f)
        if isinstance(data, dict):
            cards[path] = data
    return cards


def _dump(data):
    return yaml.dump(data, default_flow_style=False, sort_keys=False,
                     allow_unicode=True, width=120)


def save_card(path, data, original=None):
    """Same format and atomic write as enrich.save_card (T-2457).

    With `original` (the card as loaded from `path`), edges without a kind keep
    the text they have in the file (T-5978).
    """
    text = _dump(data) if original is None else _dump_keeping_untyped(path, data, original)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def _edge_texts(path):
    """{(side, position): source text of that edge, as a `- ` item at column 0}."""
    with open(path) as f:
        text = f.read()
    out = {}
    for key, val in yaml.compose(text, Loader=yaml.SafeLoader).value:
        if key.value not in EDGE_SIDES or not isinstance(val, yaml.SequenceNode):
            continue
        for i, item in enumerate(val.value):
            col = item.start_mark.column
            first, *rest = text[item.start_mark.index:item.end_mark.index].split("\n")
            if item.flow_style is False:    # a block edge's end mark is the next token
                while rest and (not rest[-1].strip() or rest[-1].lstrip().startswith("#")):
                    rest.pop()
            rest = ["  " + (ln[col:] if not ln[:col].strip() else ln.lstrip()) if ln.strip() else ln
                    for ln in rest]
            out[(key.value, i)] = "\n".join([first, *rest])
    return out


def _dump_keeping_untyped(path, data, original):
    where = {id(e): (side, i) for side in EDGE_SIDES if isinstance(original.get(side), list)
             for i, e in enumerate(original[side]) if isinstance(e, dict) and not _is_kind(e.get("type"))}
    plain = _dump(data)
    if not where:
        return plain
    texts, shell, kept = _edge_texts(path), dict(data), {}
    for side in EDGE_SIDES:
        if isinstance(data.get(side), list):
            shell[side] = list(data[side])
            for i, e in enumerate(shell[side]):
                if id(e) in where:
                    mark = f"__fw_kept_edge_{len(kept)}__"
                    kept[mark], shell[side][i] = texts[where[id(e)]], mark
    text = _dump(shell)
    for mark, src in kept.items():
        text = text.replace(f"- {mark}\n", f"- {src}\n")
    try:        # e.g. an edge using an anchor defined elsewhere: keep the data, not the text
        return text if yaml.safe_load(text) == data else plain
    except yaml.YAMLError:
        return plain


# ── helpers ──────────────────────────────────────────────────────────────────

class Index:
    def __init__(self, cards):
        self.by_id, self.by_loc = {}, {}
        for path, d in cards.items():
            cid, loc = d.get("id"), d.get("location")
            if cid and cid not in self.by_id:
                self.by_id[cid] = path
            if loc and loc not in self.by_loc:
                self.by_loc[loc] = path
        self.cards = cards

    def resolve(self, ref):
        if not isinstance(ref, str):
            return None
        return self.by_id.get(ref) or self.by_loc.get(ref)

    def node(self, ref):
        """Identity of an edge end: its card path, else the raw string."""
        return self.resolve(ref) or f"?{ref}"

    def ref_of(self, path):
        return self.cards[path].get("id") or self.cards[path].get("location")


def _extras(edge):
    """Optional keys of an edge in canonical order; description folded into note."""
    out = {}
    note = edge.get("note")
    desc = edge.get("description")
    if note and desc and desc != note:
        out["note"] = f"{note}; {desc}"
    elif note or desc:
        out["note"] = note or desc
    for k in EDGE_EXTRA_KEYS[1:]:
        if k in edge:
            out[k] = edge[k]
    others = {k: v for k, v in edge.items()
              if k not in ("target", "type", "description") and k not in EDGE_EXTRA_KEYS}
    out.update(others)  # unknown keys are kept as they are (edge_shape reports them)
    return out


def _is_kind(k):
    """False for a missing, empty or non-string `type:` (T-5977): no kind at all."""
    return isinstance(k, str) and bool(k.strip())


def _no_kind(edge):
    """Why an edge has no kind, for a report line."""
    return f"type {edge['type']!r} is not a kind name" if "type" in edge else "no type:"


def _forward_mapping(kind):
    return FORWARD_ALIASES.get(kind)


def _inverse_mapping(kind):
    """depended_by kind on C (target S) -> (declared kind, flip) of 'S -> C'.

    flip=True means the relation is really 'C -> S'.
    """
    if kind in INVERSE_ALIASES:
        return INVERSE_ALIASES[kind], False
    if kind in EDGE_KINDS:          # forward name written into depended_by: "S kind C"
        return kind, False
    if isinstance(kind, str) and kind.endswith("_by") and kind[:-3] in FORWARD_ALIASES:
        return FORWARD_ALIASES[kind[:-3]]   # writer-made inverse of "S <old> C"
    return None


# ── relation reading ─────────────────────────────────────────────────────────

def _depends_on_kinds(cards, idx):
    """(authored, flipped): sets of (card_path, other node, declared kind).

    authored: "card kind other", as written. flipped: the card names the relation
    "other kind card" with an inverse kind ("C tested_by S").
    """
    authored, flipped = set(), set()
    for path, d in cards.items():
        edges = d.get("depends_on")
        for e in edges if isinstance(edges, list) else []:
            if not isinstance(e, dict) or "target" not in e or not _is_kind(e.get("type")):
                continue
            m = _forward_mapping(e["type"])
            if m:
                (flipped if m[1] else authored).add((path, idx.node(e["target"]), m[0]))
    return authored, flipped


def read_relations(cards, idx):
    """Every dict edge on every card as a relation.

    Returns (relations, unmapped) where relation = dict(src, tgt, kind, extras,
    origin=(side, card_path, position), authored=bool) with src/tgt as edge refs
    (strings), and unmapped = list of (side, card_path, edge) left untouched.

    A depended_by entry on S naming C reads "C kind S". When C has no such forward
    edge but does name S with the inverse of that kind, the entry is the mirror of
    C's edge and is read as "S kind C", with mirror=True (T-6000).
    """
    rels, unmapped = [], []
    authored, flipped = _depends_on_kinds(cards, idx)
    for path, d in cards.items():
        me = idx.ref_of(path)
        for side in ("depends_on", "depended_by"):
            edges = d.get(side) or []
            if not isinstance(edges, list):
                continue
            for e in edges:
                mirror = False
                if not isinstance(e, dict) or "target" not in e:
                    unmapped.append((side, path, e, "not a {target, type} edge"))
                    continue
                t, k = e.get("target"), e.get("type")
                if not _is_kind(k):
                    unmapped.append((side, path, e, _no_kind(e)))
                    continue
                ov_key = (side, me, t, k)  # type: ignore[assignment]
                if ov_key in EDGE_OVERRIDES:
                    ov = EDGE_OVERRIDES[ov_key]
                    if ov is None:
                        continue
                    src, tgt, kind = ov
                elif side == "depends_on":
                    m = _forward_mapping(k)
                    if m is None:
                        unmapped.append((side, path, e, f"undeclared kind '{k}'"))
                        continue
                    kind, flip = m
                    src, tgt = (t, me) if flip else (me, t)
                else:
                    m = _inverse_mapping(k)
                    if m is None:
                        unmapped.append((side, path, e, f"undeclared inverse kind '{k}'"))
                        continue
                    kind, flip = m
                    key = (idx.node(t), path, kind)
                    mirror = not flip and key in flipped and key not in authored
                    src, tgt = (me, t) if flip or mirror else (t, me)
                rels.append({
                    "src": src, "tgt": tgt, "kind": kind, "extras": _extras(e),
                    "side": side, "card": path, "raw_target": t, "mirror": mirror,
                    "verbatim": side == "depends_on" and src == me and tgt == t,
                })
    return rels, unmapped


def typed_beside(cards, idx):
    """{(card_path, side, node): [kinds]} of the declared typed edges (T-5978).

    For depended_by these are the generated names, read off the forward edges.
    """
    out = {}
    for path, d in cards.items():
        for e in d.get("depends_on") or []:
            if not isinstance(e, dict) or not _is_kind(e.get("type")) or e["type"] not in EDGE_KINDS:
                continue
            tgt = idx.node(e.get("target"))
            out.setdefault((path, "depends_on", tgt), []).append(e["type"])
            out.setdefault((tgt, "depended_by", path), []).append(REVERSE_EDGE_TYPE[e["type"]])
    return out


def _beside_note(beside, idx, path, side, target):
    """'; beside ...' when the card also has a typed edge to `target`, else ''."""
    kinds = beside.get((path, side, idx.node(target)))
    if not kinds:
        return ""
    what = "generated" if side == "depended_by" else "typed"
    return f"; beside the {what} {', '.join(sorted(set(kinds)))} for the same target"


def relation_counts(cards, idx, rels, unmapped):
    """(unordered pairs, directed pairs) over mapped relations + untouched edges."""
    directed, unordered = set(), set()
    for r in rels:
        a, b = idx.node(r["src"]), idx.node(r["tgt"])
        directed.add((a, b))
        unordered.add(frozenset((a, b)))
    for side, path, e, _why in unmapped:
        if not isinstance(e, dict):
            continue
        me, other = path, idx.node(e.get("target"))
        pair = (me, other) if side == "depends_on" else (other, me)
        directed.add(pair)
        unordered.add(frozenset(pair))
    return len(unordered), len(directed)


def relation_triples(idx, rels, unmapped):
    """(source, target, kind) of every mapped relation and untouched edge (T-5619)."""
    out = set()
    for r in rels:
        out.add((idx.node(r["src"]), idx.node(r["tgt"]), r["kind"]))
    for side, path, e, _why in unmapped:
        if not isinstance(e, dict):
            continue
        other = idx.node(e.get("target"))
        a, b = (path, other) if side == "depends_on" else (other, path)
        out.add((a, b, f"?{side}:{e.get('type')}"))
    return out


def invariants(before_cards, after_cards):
    """Relation counts before and after; `lost` = triples present before only."""
    bidx, aidx = Index(before_cards), Index(after_cards)
    brels, bun = read_relations(before_cards, bidx)
    arels, aun = read_relations(after_cards, aidx)
    tb, ta = relation_triples(bidx, brels, bun), relation_triples(aidx, arels, aun)
    return {
        "before": relation_counts(before_cards, bidx, brels, bun),
        "after": relation_counts(after_cards, aidx, arels, aun),
        "raw_pairs_before": raw_pair_count(before_cards, bidx),
        "raw_pairs_after": raw_pair_count(after_cards, aidx),
        "triples_before": len(tb),
        "triples_after": len(ta),
        "lost": sorted(tb - ta),
    }


def raw_pair_count(cards, idx):
    """Unordered pairs straight off the cards, no interpretation at all."""
    pairs = set()
    for path, d in cards.items():
        for side in ("depends_on", "depended_by"):
            for e in d.get(side) or []:
                if isinstance(e, dict) and "target" in e:
                    pairs.add(frozenset((path, idx.node(e["target"]))))
    return len(pairs)


# ── plain-string edges (T-5620) ──────────────────────────────────────────────

PLAIN_EDGE_KIND = "references"


def convert_plain_edges(cards):
    """Return (new_cards, converted). Opt-in; `cards` is not modified.

    Each plain-string entry becomes {target, type: references} in depends_on, or
    {target, type: referenced_by} in depended_by. converted = list of
    (card_path, side, target), one per edge.
    """
    out = copy.deepcopy(cards)
    converted = []
    for path, d in out.items():
        for side in ("depends_on", "depended_by"):
            edges = d.get(side)
            if not isinstance(edges, list):
                continue
            kind = PLAIN_EDGE_KIND if side == "depends_on" else REVERSE_EDGE_TYPE[PLAIN_EDGE_KIND]
            for i, e in enumerate(edges):
                if isinstance(e, str) and e.strip():
                    edges[i] = {"target": e, "type": kind}
                    converted.append((path, side, e))
    return out, converted


# ── normalize ────────────────────────────────────────────────────────────────

def normalize(cards):
    """Return (new_cards, report). Pure: `cards` is not modified."""
    idx = Index(cards)
    rels, unmapped = read_relations(cards, idx)
    out = {p: copy.deepcopy(d) for p, d in cards.items()}
    report = {"node_types": [], "unmapped": [], "moved": [], "external": [],
              "renamed": {}, "dropped_duplicates": 0, "merged": [],
              "mirrors": [(r["card"], r["kind"], r["raw_target"]) for r in rels if r["mirror"]],
              "external_flipped": []}

    # node types
    for path, d in out.items():
        t = d.get("type")
        if t in NODE_TYPE_ALIASES:
            if NODE_TYPE_ALIASES[t] != t:
                d["type"] = NODE_TYPE_ALIASES[t]
                report["node_types"].append((path, t, d["type"]))
        else:
            report["unmapped"].append(("type", path, t, f"undeclared node type '{t}'"))

    # forward edges: authored verbatim first (original order), then relations
    # that only existed as inverses or as flipped forward edges.
    forward = {p: [] for p in out}          # card -> list of edge dicts
    fkeys = {p: {} for p in out}            # card -> {(node(target), kind): edge}
    external = {p: [] for p in out}         # card -> kept depended_by entries

    def add_forward(src_path, target_ref, kind, extras, authored=False):
        """Add an edge, or merge into the one with the same target and kind.

        Only identical (target, kind) merge. A differing extra value is never
        dropped: it is appended to `note` (T-5619). A merge of an authored
        forward edge is reported by card, with the conflicts it resolved.
        """
        key = (idx.node(target_ref), kind)
        if key in fkeys[src_path]:
            edge = fkeys[src_path][key]
            conflicts = []
            for k, v in extras.items():
                if k not in edge:
                    edge[k] = v
                elif edge[k] != v:
                    conflicts.append(f"{k}: {edge[k]!r} / {v!r}")
                    extra = v if k == "note" else f"{k}: {v}"
                    if extra not in str(edge.get("note") or ""):
                        edge["note"] = f"{edge['note']}; {extra}" if edge.get("note") else extra
            if "note" in edge:          # keep canonical key order: note first
                note = edge.pop("note")
                rest = {k: edge.pop(k) for k in list(edge) if k not in ("target", "type")}
                edge["note"] = note
                edge.update(rest)
            if authored:
                report["merged"].append((src_path, kind, target_ref, conflicts))
            return False
        edge = {"target": target_ref, "type": kind, **extras}
        forward[src_path].append(edge)
        fkeys[src_path][key] = edge
        return True

    ordered = sorted(rels, key=lambda r: (not r["verbatim"], r["side"] != "depends_on"))
    pair_kinds = {}
    for r in ordered:
        a, b = idx.node(r["src"]), idx.node(r["tgt"])
        pair_kinds.setdefault((a, b), set())
        src_path = idx.resolve(r["src"])
        if r["verbatim"]:
            add_forward(r["card"], r["raw_target"], r["kind"], r["extras"], authored=True)
            pair_kinds[(a, b)].add(r["kind"])
            continue
        # inverse-derived or flipped: drop only when the same relation (same
        # directed pair AND same kind) is already carried. Another kind between
        # the same two cards is another relation and is kept (T-5619).
        if r["kind"] in pair_kinds[(a, b)]:
            report["dropped_duplicates"] += 1
            # keep its notes on the existing edge of the same kind
            if src_path and (b, r["kind"]) in fkeys[src_path]:
                add_forward(src_path, r["tgt"], r["kind"], r["extras"])
            continue
        if src_path:
            tgt_path = idx.resolve(r["tgt"])
            tref = idx.ref_of(tgt_path) if tgt_path else r["tgt"]
            add_forward(src_path, tref, r["kind"], r["extras"])
            pair_kinds[(a, b)].add(r["kind"])
            report["moved"].append((src_path, r["kind"], tref, r["side"], r["card"]))
        else:
            tgt_path = idx.resolve(r["tgt"])
            if tgt_path is None:
                report["unmapped"].append((r["side"], r["card"], r["raw_target"],
                                           "neither end has a card"))
                continue
            entry = {"target": r["src"], "type": REVERSE_EDGE_TYPE[r["kind"]], **r["extras"]}
            if (entry["target"], entry["type"]) not in {(x["target"], x["type"]) for x in external[tgt_path]}:
                external[tgt_path].append(entry)
            pair_kinds[(a, b)].add(r["kind"])
            report["external"].append((tgt_path, entry["type"], entry["target"]))
            if r["side"] == "depends_on":
                report["external_flipped"].append((tgt_path, entry["type"], entry["target"]))

    # unmapped edges stay on their card and side as they were, after the mapped ones
    kept_unmapped = {p: {"depends_on": [], "depended_by": []} for p in out}
    for side, path, e, why in unmapped:
        kept_unmapped[path][side].append(e)

    # regenerate depended_by
    generated = {p: [] for p in out}
    for src_path, edges in forward.items():
        src_ref = idx.ref_of(src_path)
        for e in edges:
            tgt_path = idx.resolve(e["target"])
            if tgt_path is None:
                continue
            generated[tgt_path].append({"target": src_ref, "type": REVERSE_EDGE_TYPE[e["type"]]})

    for path, d in out.items():
        new_fwd = forward[path] + kept_unmapped[path]["depends_on"]
        seen, gen = set(), []
        for g in sorted(generated[path], key=lambda x: (x["type"], x["target"])):
            key = (g["target"], g["type"])
            if key not in seen:
                seen.add(key)
                gen.append(g)
        new_by = gen + [x for x in external[path] if (x["target"], x["type"]) not in seen] \
            + kept_unmapped[path]["depended_by"]
        _set_list(d, "depends_on", new_fwd, cards[path])
        _set_list(d, "depended_by", new_by, cards[path])

    # an edge without a kind is named by its target, and with the typed edge
    # to the same target when the normalized card has one (T-5978)
    beside = typed_beside(out, idx)
    for side, path, e, why in unmapped:
        if isinstance(e, str):
            what, target = e, e
        elif isinstance(e, dict) and "target" in e and not _is_kind(e.get("type")):
            target = e["target"]
            what = f"{'->' if side == 'depends_on' else '<-'} {target}"
        else:
            report["unmapped"].append((side, path, e.get("type") if isinstance(e, dict) else e, why))
            continue
        report["unmapped"].append((side, path, what, why + _beside_note(beside, idx, path, side, target)))

    # renamed-kind tally (old forward kinds)
    for path, d in cards.items():
        for e in d.get("depends_on") or []:
            if isinstance(e, dict) and _is_kind(e.get("type")) and e["type"] not in EDGE_KINDS:
                report["renamed"][e.get("type")] = report["renamed"].get(e.get("type"), 0) + 1

    report.update(invariants(cards, out))
    report["changed"] = sorted(p for p in out if out[p] != cards[p])
    return out, report


def _set_list(d, key, value, original):
    """Write a list field; keep an absent/empty field absent/empty as it was."""
    if value:
        d[key] = value
    elif key in original:
        d[key] = [] if original.get(key) is not None else None


# ── lint ─────────────────────────────────────────────────────────────────────

def lint(cards):
    """Vocabulary findings: list of (card_path, message)."""
    idx = Index(cards)
    findings = []
    expected = {p: set() for p in cards}
    beside = typed_beside(cards, idx)
    for path, d in cards.items():
        t = d.get("type")
        if t not in NODE_TYPES:
            findings.append((path, f"node type '{t}' is not declared"))
        src_ref = idx.ref_of(path)
        for e in d.get("depends_on") or []:
            if not isinstance(e, dict):
                continue
            k = e.get("type")
            if not _is_kind(k):
                findings.append((path, f"depends_on edge (-> {e.get('target')}) has {_no_kind(e)}"
                                 + _beside_note(beside, idx, path, "depends_on", e.get("target"))))
                continue
            if k not in EDGE_KINDS:
                findings.append((path, f"edge kind '{k}' (-> {e.get('target')}) is not declared"))
                continue
            tgt = idx.resolve(e.get("target"))
            if tgt:
                expected[tgt].add((src_ref, REVERSE_EDGE_TYPE[k]))
    for path, d in cards.items():
        have = set()
        for e in d.get("depended_by") or []:
            if not isinstance(e, dict):
                continue
            k = e.get("type")
            if not _is_kind(k):     # reported; nothing to compare with the generated list
                findings.append((path, f"depended_by entry (<- {e.get('target')}) has {_no_kind(e)}"
                                 + _beside_note(beside, idx, path, "depended_by", e.get("target"))))
                continue
            if k not in REVERSE_EDGE_TYPE.values():
                findings.append((path, f"depended_by kind '{k}' (<- {e.get('target')}) is not declared"))
            if idx.resolve(e.get("target")) is None:
                continue        # source has no card: kept by hand, cannot be generated
            have.add((e.get("target"), k))
        if have != expected[path]:
            extra = sorted(have - expected[path])
            missing = sorted(expected[path] - have)
            parts = []
            if extra:
                parts.append("not generated: " + ", ".join(f"{k} <- {t}" for t, k in extra[:3]))
            if missing:
                parts.append("missing: " + ", ".join(f"{k} <- {t}" for t, k in missing[:3]))
            findings.append((path, "depended_by differs from the generated one ("
                             + "; ".join(parts) + ")"))
    return findings


# T-5626: a depended_by entry whose source is no card has no forward edge behind
# it, so normalize keeps it by hand and cannot regenerate it. Listed as its own
# informational class, never a finding: forward edges to non-card targets are
# legitimate and are not looked at here.
UNBACKED_REMEDY = (f"register the source card ({_fwc('fabric register <path>')}; normalize "
                   "then regenerates the entry) or drop the entry")


def unbacked_inverse(cards):
    """depended_by entries whose target resolves to no card: [(path, target, kind)]."""
    idx = Index(cards)
    out = []
    for path in sorted(cards):
        for e in cards[path].get("depended_by") or []:
            if isinstance(e, dict) and idx.resolve(e.get("target")) is None:
                out.append((path, e.get("target"), e.get("type")))
    return out


def unbacked_line(kind, target):
    return f"depended_by {kind} <- {target}: source has no card"


# ── CLI ──────────────────────────────────────────────────────────────────────

def _rel(path, root):
    return os.path.relpath(path, root) if root else path


def main(argv=None):
    ap = argparse.ArgumentParser(prog="fw fabric normalize",
                                 description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("components_dir", nargs="?", default=".fabric/components")
    ap.add_argument("--apply", action="store_true", help="write the cards (default: dry run)")
    ap.add_argument("--lint", action="store_true", help="vocabulary lint only (vocab-check)")
    ap.add_argument("--limit", type=int, default=20, help="lines per listing")
    ap.add_argument("--convert-plain-edges", action="store_true",
                    help="turn plain-string edges into {target, type: references}, listing each (T-5620)")
    a = ap.parse_args(argv)

    if not os.path.isdir(a.components_dir):
        print(f"fabric normalize: no components directory at {a.components_dir}", file=sys.stderr)
        return 2
    cards = load_cards(a.components_dir)
    root = os.path.dirname(os.path.dirname(os.path.abspath(a.components_dir)))

    if a.lint:
        findings = lint(cards)
        for path, msg in findings[: a.limit]:
            print(f"  ! {_rel(path, root)}: {msg}")
        if len(findings) > a.limit:
            print(f"  ... {len(findings) - a.limit} more")
        print(f"##VOCAB_FINDINGS={len(findings)}##")
        if findings:
            print(f"Fix: {_fwc('fabric normalize')}   (dry run), then add --apply")
        unbacked = unbacked_inverse(cards)
        for path, tgt, kind in unbacked[: a.limit]:
            print(f"  i {_rel(path, root)}: {unbacked_line(kind, tgt)}")
        if len(unbacked) > a.limit:
            print(f"  ... {len(unbacked) - a.limit} more")
        if unbacked:
            print(f"  {len(unbacked)} depended_by entr{'y' if len(unbacked) == 1 else 'ies'} "
                  f"with no card behind the source (info, not a finding): {UNBACKED_REMEDY}")
        print(f"##VOCAB_UNBACKED={len(unbacked)}##")
        return 1 if findings else 0

    converted = []
    if a.convert_plain_edges:
        cards, converted = convert_plain_edges(cards)
    out, rep = normalize(cards)
    if converted:   # the converted cards differ from disk even where normalize changes nothing
        rep["changed"] = sorted(set(rep["changed"]) | {p for p, _s, _t in converted})
    mode = "apply" if a.apply else "dry run"
    print(f"fabric normalize ({mode}) — {len(cards)} cards in {a.components_dir}")
    print(f"  relations (unordered pairs): before {rep['before'][0]}, after {rep['after'][0]}")
    print(f"  relations (directed pairs):  before {rep['before'][1]}, after {rep['after'][1]}")
    print(f"  raw component pairs:         before {rep['raw_pairs_before']}, after {rep['raw_pairs_after']}")
    print(f"  relations (source, target, kind): before {rep['triples_before']}, after {rep['triples_after']}")
    if rep["renamed"]:
        print("  forward kinds renamed: " + ", ".join(
            f"{k} x{n}" for k, n in sorted(rep["renamed"].items(), key=lambda x: -x[1])))
    print(f"  node types mapped: {len(rep['node_types'])}")
    for path, old, new in rep["node_types"][: a.limit]:
        print(f"    {_rel(path, root)}: {old} -> {new}")
    print(f"  edges moved onto their source card: {len(rep['moved'])}")
    for src, kind, tref, side, card in rep["moved"][: a.limit]:
        print(f"    {_rel(src, root)} {kind} {tref}  (from {side} of {_rel(card, root)})")
    print(f"  identical edges merged: {len(rep['merged'])}")
    for src, kind, tref, conflicts in rep["merged"][: a.limit]:
        extra = f"  (kept in note: {'; '.join(conflicts)})" if conflicts else ""
        print(f"    {_rel(src, root)} {kind} {tref}{extra}")
    print(f"  inverse entries already carried by a forward edge (dropped): {rep['dropped_duplicates']}")
    if rep["mirrors"]:
        print(f"  depended_by entries read as the mirror of an inverse kind in the other card's "
              f"depends_on: {len(rep['mirrors'])}")
        for path, kind, tgt in rep["mirrors"][: a.limit]:
            print(f"    {_rel(path, root)} {kind} {tgt}")
    print(f"  depended_by entries kept (source has no card): {len(rep['external'])}")
    for path, kind, tgt in rep["external_flipped"][: a.limit]:
        print(f"    {_rel(path, root)}: {kind} <- {tgt}  (moved from its depends_on)")
    if a.convert_plain_edges:
        print(f"  plain-string edges converted: {len(converted)}")
        for path, side, tgt in converted[: a.limit]:
            me = cards[path].get("id") or cards[path].get("location")
            line = f"{me} {PLAIN_EDGE_KIND} {tgt}" if side == "depends_on" \
                else f"{tgt} {PLAIN_EDGE_KIND} {me}"
            print(f"    {line}  (from {side} of {_rel(path, root)})")
        if len(converted) > a.limit:
            print(f"    ... {len(converted) - a.limit} more")
    print(f"  cards changed: {len(rep['changed'])}")
    plain = 0
    for side, path, what, why in rep["unmapped"]:
        print(f"  ? unmapped {side} {_rel(path, root)}: {what} ({why})")
        plain += why.startswith("not a {target, type} edge")
    if plain:
        print(f"  {plain} plain-string edge(s) left as they are; to turn each into "
              f"{{target, type: {PLAIN_EDGE_KIND}}}: {_fwc('fabric normalize --convert-plain-edges')}")
    print(f"##UNMAPPED={len(rep['unmapped'])}## ##CHANGED={len(rep['changed'])}##")

    if (rep["before"] != rep["after"] or rep["raw_pairs_before"] != rep["raw_pairs_after"]
            or rep["triples_before"] != rep["triples_after"] or rep["lost"]):
        print("REFUSED: relation count changed; nothing written", file=sys.stderr)
        for s, t, k in rep["lost"][: a.limit]:
            print(f"  lost: {_rel(s, root)} {k} {_rel(t, root)}", file=sys.stderr)
        return 2
    if a.apply:
        for path in rep["changed"]:
            save_card(path, out[path], cards[path])
        print(f"  wrote {len(rep['changed'])} card(s)")
    elif rep["changed"]:
        print("  dry run: nothing written; re-run with --apply")
    return 1 if rep["unmapped"] else 0


if __name__ == "__main__":
    sys.exit(main())
