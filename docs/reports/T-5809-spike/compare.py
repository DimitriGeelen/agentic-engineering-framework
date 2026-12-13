#!/usr/bin/env python3
"""T-5809 spike: installed-only failures, each named by the changed file(s) its test drives.
Changed paths come from a diff of the two trees (no consumer register needed)."""
import filecmp, os, sys
import yaml

W = sys.argv[1]
P, I = os.path.join(W, "pristine"), os.path.join(W, "installed")


def failed(tree):
    rep = yaml.safe_load(open(os.path.join(tree, ".context/audits/unit-suite/LATEST.yaml")))
    legs = rep.get("legs") or {}
    out = set()
    for leg in legs.values():
        for n in (leg or {}).get("failed") or []:
            out.add(n)
    tos = []
    for leg in legs.values():
        tos += (leg or {}).get("timed_out") or []
    return out, rep, tos


def changed_paths():
    out = []
    for root, dirs, files in os.walk(I):
        rel = os.path.relpath(root, I)
        dirs[:] = [d for d in dirs if not (rel == "." and d in ("tests", ".context"))]
        dirs[:] = [d for d in dirs if d != '__pycache__']
        for f in files:
            if f.endswith('.pyc'):
                continue
            a, b = os.path.join(root, f), os.path.join(P, rel, f)
            if not os.path.exists(b) or not filecmp.cmp(a, b, shallow=False):
                out.append(os.path.normpath(os.path.join(rel, f)))
    return sorted(out)


fp, rp, tp = failed(P)
fi, ri, ti = failed(I)
only_i, only_p, both = sorted(fi - fp), sorted(fp - fi), fi & fp
changed = changed_paths()
print(f"pristine failed {len(fp)}, installed failed {len(fi)}, both {len(both)}, "
      f"installed-only {len(only_i)}, pristine-only {len(only_p)}")
print(f"timed out: pristine {len(tp)}, installed {len(ti)}")
print(f"changed paths (installed vs pristine): {changed}")
for name in only_i:
    # bats reports "file.bats: test name"; pytest "tests/unit/file.py::test_name"
    if "::" in name:
        tfile = name.split("::", 1)[0].strip()
        path = os.path.join(I, tfile)
    else:
        tfile = name.split(":", 1)[0].strip()
        path = os.path.join(I, "tests/unit", tfile)
    hits = []
    try:
        text = open(path, errors="replace").read()
        import re
        def drives(c):
            if c in text or os.path.basename(c) in text:
                return True
            stem = os.path.splitext(os.path.basename(c))[0]
            return c.endswith(".py") and re.search(r"\b(?:import|from)\s+[\w.]*\b" + re.escape(stem) + r"\b", text) is not None
        hits = [c for c in changed if drives(c)]
    except OSError:
        hits = ["(test file not found)"]
    print(f"  {name}\n      -> {', '.join(hits) or 'NO changed path named in the test'}")
for name in only_p:
    print(f"  PRISTINE-ONLY: {name}")
