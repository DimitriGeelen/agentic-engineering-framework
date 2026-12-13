#!/usr/bin/env python3
"""T-5795 offline replay (read-only): how well do three predictors say which other
files a task changes, given one file it changes?

Predictors, all built only from information before the test window where possible:
  map      component-map neighbours (cards at HEAD; look-ahead caveat: HEAD cards
           post-date the test tasks), split by all kinds vs the declared IMPACT kinds
  history  cleaned co-change from tasks before --cut: tasks touching more than --bulk
           files skipped, each pair weighted 1/(n-1), support >= --k distinct tasks,
           ranked by confidence P(B changed | A changed)
  cli      groups by `fw` command: files named in one arm of bin/fw's `case "$cmd" in`
           plus their direct calls/imports (from cards); a file predicts the other
           members of every group it belongs to

Universe: files that have a fabric card. Test set: tasks >= --cut whose commits change
2..--max-test carded files. Per (task, start file): recall over the task's other changed
files, precision of the top 5, and how many files were predicted.

Also writes --pairs N missed pairs (co-changed in a test task, no map link either way)
with task names, for the hand check.

Usage: python3 docs/reports/T-5795-replay.py [--cut 5000] [--k 3] [--bulk 20]
       [--max-test 30] [--pairs 30] [--seed 5795] [--json OUT]
Reads git and .fabric/components only; writes only --json if given.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import random
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "agents/fabric/lib"))
import yaml  # noqa: E402
from vocabulary import IMPACT_KINDS, REVERSE_EDGE_TYPE  # noqa: E402

INV = {v: k for k, v in REVERSE_EDGE_TYPE.items()}
TASK_RE = re.compile(r"^(T-\d+)\b")


def load_cards():
    cards = {}
    for p in glob.glob(os.path.join(ROOT, ".fabric/components/*.yaml")):
        try:
            d = yaml.safe_load(open(p)) or {}
        except Exception:
            continue
        if d.get("location"):
            cards[d.get("id")] = d
    loc_of = {cid: d["location"] for cid, d in cards.items()}
    for d in cards.values():  # targets may name a location or an id
        loc_of.setdefault(d["location"], d["location"])
    return cards, loc_of


def map_neighbours(cards, loc_of, kinds):
    nb = collections.defaultdict(set)
    for d in cards.values():
        a = d["location"]
        for side in ("depends_on", "depended_by"):
            for e in d.get(side) or []:
                if not isinstance(e, dict):
                    continue
                k = e.get("type", "")
                k = INV.get(k, k)
                if kinds is not None and k not in kinds:
                    continue
                b = loc_of.get(e.get("target"))
                if b and b != a:
                    nb[a].add(b)
                    nb[b].add(a)
    return nb


def task_files(universe):
    out = subprocess.run(["git", "-C", ROOT, "log", "--no-merges", "--name-only",
                          "--format=@@%s"], capture_output=True, text=True, check=True).stdout
    files = collections.defaultdict(set)
    tid = None
    for line in out.splitlines():
        if line.startswith("@@"):
            m = TASK_RE.match(line[2:])
            tid = m.group(1) if m else None
        elif line and tid and line in universe:
            files[tid].add(line)
    return files


def tnum(t):
    return int(t.split("-")[1])


def in_series(t):
    """The T-100xxx ids are a separate, older series: neither train nor test."""
    return tnum(t) < 100000


def cochange(files, cut, bulk):
    w_a = collections.Counter()
    w_ab = collections.Counter()
    sup = collections.Counter()
    for t, fs in files.items():
        if not in_series(t) or tnum(t) >= cut or len(fs) < 2 or len(fs) > bulk:
            continue
        w = 1.0 / (len(fs) - 1)
        for a in fs:
            w_a[a] += 1
            for b in fs:
                if a != b:
                    w_ab[(a, b)] += w
                    sup[(a, b)] += 1
    return w_a, w_ab, sup


def history_pred(w_a, w_ab, sup, k):
    pred = collections.defaultdict(list)
    for (a, b), s in sup.items():
        if s >= k:
            pred[a].append((w_ab[(a, b)] / w_a[a], b))
    return {a: [b for _, b in sorted(v, reverse=True)] for a, v in pred.items()}


def cli_groups(cards, loc_of):
    text = open(os.path.join(ROOT, "bin/fw")).read().split("\n")
    start = next(i for i, l in enumerate(text) if l.startswith('case "$cmd" in'))
    arms, cur, name = {}, [], None
    for l in text[start + 1:]:
        m = re.match(r"^    ([a-z][a-z0-9|_-]*)\)\s*$", l)
        if m:
            if name:
                arms[name] = "\n".join(cur)
            name, cur = m.group(1), []
        elif l.startswith("esac"):
            break
        else:
            cur.append(l)
    if name:
        arms[name] = "\n".join(cur)
    locs = [d["location"] for d in cards.values()]
    by_tail = collections.defaultdict(list)
    for loc in locs:
        by_tail[loc.split("/", 1)[-1]].append(loc)
        by_tail[loc].append(loc)
    calls = collections.defaultdict(set)
    for d in cards.values():
        for e in d.get("depends_on") or []:
            if isinstance(e, dict) and e.get("type") in ("calls", "imports"):
                b = loc_of.get(e.get("target"))
                if b:
                    calls[d["location"]].add(b)
    groups = {}
    for cmd, body in arms.items():
        named = set()
        for tok in set(re.findall(r"[\w./-]+\.(?:sh|py)", body)):
            for loc in by_tail.get(tok, []) + by_tail.get(tok.split("/", 1)[-1], []):
                if loc.endswith(tok):
                    named.add(loc)
        g = set(named)
        for f in named:
            g |= calls[f]
        if g:
            groups[cmd] = g
    member = collections.defaultdict(set)
    for cmd, g in groups.items():
        for f in g:
            member[f].add(cmd)
    pred = {}
    for f, cmds in member.items():
        s = set()
        for c in cmds:
            s |= groups[c]
        s.discard(f)
        pred[f] = sorted(s)
    return pred, groups


def score(name, predict, tests):
    rec, p5, size, n = 0.0, 0.0, 0, 0
    p5_n = 0
    for t, fs in tests:
        for a in fs:
            others = fs - {a}
            pred = predict(a)
            n += 1
            size += len(pred)
            rec += len(set(pred) & others) / len(others)
            if pred:
                top = pred[:5]
                p5 += len(set(top) & others) / len(top)
                p5_n += 1
    return {"predictor": name, "starts": n, "recall": round(rec / n, 3),
            "precision_top5": round(p5 / p5_n, 3) if p5_n else None,
            "starts_with_prediction": p5_n, "mean_predicted": round(size / n, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cut", type=int, default=5000)
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--bulk", type=int, default=20)
    ap.add_argument("--max-test", type=int, default=30)
    ap.add_argument("--pairs", type=int, default=30)
    ap.add_argument("--seed", type=int, default=5795)
    ap.add_argument("--json")
    ap.add_argument("--no-tests", action="store_true",
                    help="leave files under tests/ out of the universe")
    a = ap.parse_args()

    cards, loc_of = load_cards()
    universe = {d["location"] for d in cards.values()
                if not (a.no_tests and d["location"].startswith("tests/"))}
    files = task_files(universe)
    tests = sorted((t, fs) for t, fs in files.items()
                   if in_series(t) and tnum(t) >= a.cut and 2 <= len(fs) <= a.max_test)
    nb_all = map_neighbours(cards, loc_of, None)
    nb_imp = map_neighbours(cards, loc_of, IMPACT_KINDS)
    w_a, w_ab, sup = cochange(files, a.cut, a.bulk)
    hist = history_pred(w_a, w_ab, sup, a.k)
    cli, groups = cli_groups(cards, loc_of)

    results = [
        score("map (all kinds)", lambda f: sorted(nb_all.get(f, ())), tests),
        score("map (impact kinds)", lambda f: sorted(nb_imp.get(f, ())), tests),
        score(f"history (k>={a.k}, all qualified)", lambda f: hist.get(f, []), tests),
        score(f"history (k>={a.k}, top 5)", lambda f: hist.get(f, [])[:5], tests),
        score(f"history (k>={a.k}, top 10)", lambda f: hist.get(f, [])[:10], tests),
        score("cli groups", lambda f: cli.get(f, []), tests),
        score("map (impact) + history top 5",
              lambda f: hist.get(f, [])[:5] + [x for x in sorted(nb_imp.get(f, ()))
                                               if x not in hist.get(f, [])[:5]], tests),
    ]
    print(f"test tasks: {len(tests)} (T-{a.cut}+, 2..{a.max_test} carded files); "
          f"train tasks: {sum(1 for t in files if in_series(t) and tnum(t) < a.cut)}; "
          f"cli groups: {len(groups)}")
    print(f"{'predictor':38} {'starts':>6} {'recall':>7} {'prec@5':>7} {'n pred':>7}")
    for r in results:
        print(f"{r['predictor']:38} {r['starts']:>6} {r['recall']:>7} "
              f"{r['precision_top5'] if r['precision_top5'] is not None else '-':>7} "
              f"{r['mean_predicted']:>7}")

    missed = []
    for t, fs in tests:
        for x in sorted(fs):
            for y in sorted(fs):
                if x < y and y not in nb_all.get(x, ()):
                    missed.append((t, x, y))
    random.Random(a.seed).shuffle(missed)
    sample = missed[:a.pairs]
    print(f"\nmissed pairs (co-changed in a test task, no map link either way): "
          f"{len(missed)}; sample of {len(sample)} for the hand check:")
    for t, x, y in sample:
        h = "history-hit" if y in hist.get(x, []) or x in hist.get(y, []) else "-"
        print(f"  {t}  {x}  <->  {y}  [{h}]")
    if a.json:
        json.dump({"results": results, "sample": sample}, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
