#!/usr/bin/env python3
"""Validate every workflow map and measure what it declares (T-5914, inception T-5912).

`fw audit --section workflow-maps` is the caller. For the newest version of each map in
<root>/.context/designer/projects/ this runs 832's pinned validator (policy/designer-pin.yaml,
sha256-checked) with the project's field catalog, then counts what the map declares:

  io      steps with an <aef:io> that holds at least one aef:input/aef:output, of all steps
  gw      deciding exclusive/inclusive gateways (two or more outgoing flows) whose every branch
          has a non-empty conditionExpression or is the gateway's default, of all such gateways
  status  steps with an aef:expect on a status field

The validator judges what is present, so a map that declares nothing passes it. The counts make
that absence visible. AEF adds no validation rules here: every finding is 832's.

Output: one tab-separated record per line, for audit.sh:
  VALIDATOR <path>
  CATALOG   used|none|unusable  <path or reason>
  ERROR|WARN  <map@vN>  <rule>  <location>  <message>
  STALE     <map@vN>  <meta latest>             no reason recorded (lib/designer_store.py)
  HELD      <map@vN>  <meta latest>  <reason>
  COVER     full|gap  <map@vN>  <io> <steps> <gw full> <gateways> <status>
  MAPS      <count>
Exit 0 = ran (whatever it found), 3 = could not run (reason on stderr).
"""

import argparse
import hashlib
import importlib.util
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import designer_store  # noqa: E402

BPMN = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
AEF = "{http://anchorpoint.framework/aef/extensions}"
STATUS_NAMES = {"status", "state"}


class CannotRun(Exception):
    pass


def load_validator(root, framework):
    """The pinned validator module. Same lookup order and sha rule as /api/validate (T-4830)."""
    import yaml
    try:
        pin = yaml.safe_load((framework / "policy" / "designer-pin.yaml").read_text()) or {}
    except (OSError, yaml.YAMLError) as e:
        raise CannotRun(f"designer pin unreadable: {e}")
    rel, want = pin.get("validator_path"), pin.get("validator_sha256")
    if not rel or not want:
        raise CannotRun("validator not pinned (policy/designer-pin.yaml has no validator_*)")
    path = next((p for p in (root / rel, framework / rel) if p.is_file()), None)
    if path is None:
        raise CannotRun(f"pinned validator not installed: {rel} (run: fw designer install)")
    if hashlib.sha256(path.read_bytes()).hexdigest() != want:
        raise CannotRun(f"pinned validator sha256 mismatch: {rel} (run: fw designer sync --from-tag)")
    spec = importlib.util.spec_from_file_location("aef_pinned_validate_workflow", path)
    mod = importlib.util.module_from_spec(spec)
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # vendor/ is a delivered tree
    try:
        spec.loader.exec_module(mod)
    except (Exception, SystemExit) as e:  # it sys.exits when PyYAML is missing
        raise CannotRun(f"pinned validator failed to import: {e}")
    finally:
        sys.dont_write_bytecode = saved
    return mod, rel


def load_catalog(mod, root, rel):
    """(catalog or None, state, detail). A configured catalog that cannot be used is never skipped silently."""
    if not rel:
        return None, "none", "DESIGNER_FIELD_CATALOG is not set"
    path = (root / rel).resolve()
    if root.resolve() not in path.parents:
        return None, "unusable", f"{rel} is outside the project root"
    try:
        return mod.load_field_catalog(str(path)), "used", rel
    except Exception as e:
        return None, "unusable", f"{rel}: {e}"


def newest_version(project):
    """(N, path) of the highest vN.bpmn on disk, or None. Not meta.json `latest`, which can lag."""
    n = designer_store.newest_file(project)
    return None if n is None else (n, project / f"v{n}.bpmn")


def _is_status(ref, catalog):
    names = [ref or ""]
    row = (catalog or {}).get("rows", {}).get(ref)
    if row and isinstance(row.get("notation"), str):
        names.append(row["notation"])
    return any(re.split(r"[.:#/]", n)[-1].strip().lower() in STATUS_NAMES for n in names)


def coverage(xml_root, step_types, catalog=None):
    """{steps, io, gateways, conditioned, status} for one parsed map."""
    steps = [e for e in xml_root.iter() if isinstance(e.tag, str)
             and e.tag.startswith(BPMN) and e.tag[len(BPMN):] in step_types]
    io = status = 0
    for step in steps:
        ext = step.find(BPMN + "extensionElements")
        items = [] if ext is None else [i for w in ext.iter(AEF + "io") for i in w
                                        if i.tag in (AEF + "input", AEF + "output")]
        io += bool(items)
        # an expect names its own field, or judges the field of the input/output it sits in
        status += any(_is_status(x.get("fieldRef") or x.get("path") or i.get("fieldRef"), catalog)
                      for i in items for x in i.iter(AEF + "expect"))
    branches = {}
    for flow in xml_root.iter(BPMN + "sequenceFlow"):
        branches.setdefault(flow.get("sourceRef"), []).append(flow)
    gateways = conditioned = 0
    for kind in ("exclusiveGateway", "inclusiveGateway"):
        for gw in xml_root.iter(BPMN + kind):
            out = branches.get(gw.get("id"), [])
            if len(out) < 2:
                continue  # a merge decides nothing
            gateways += 1
            conditioned += all(
                (f.get("id") and f.get("id") == gw.get("default"))
                or (f.findtext(BPMN + "conditionExpression") or "").strip() for f in out)
    return {"steps": len(steps), "io": io, "gateways": gateways,
            "conditioned": conditioned, "status": status}


def is_full(c):
    """No steps, or no state change declared anywhere, is a gap: absence is never a pass.
    Not every step changes a state, so `status` has no per-step target."""
    return (c["steps"] > 0 and c["io"] == c["steps"]
            and c["conditioned"] == c["gateways"] and c["status"] > 0)


def emit(*cells):
    print("\t".join(" ".join(str(c).split()) or "-" for c in cells))


def run(root, framework, catalog_rel):
    store = root / ".context" / "designer" / "projects"
    mod, rel = load_validator(root, framework)
    emit("VALIDATOR", rel)
    catalog, state, detail = load_catalog(mod, root, catalog_rel)
    emit("CATALOG", state, detail)
    count = 0
    for project in sorted(p for p in store.iterdir() if p.is_dir()):
        count += 1
        newest = newest_version(project)
        if newest is None:
            emit("ERROR", project.name, "no-version", "-", "the map folder holds no vN.bpmn file")
            continue
        n, path = newest
        name = f"{project.name}@v{n}"
        try:
            meta = designer_store.read_meta(project)
        except (OSError, ValueError):
            meta = {"latest": "unreadable"}
        if meta.get("latest") != n:
            reason = designer_store.held_reason(meta, n)
            emit(*(("HELD", name, meta["latest"], reason) if reason else ("STALE", name, meta.get("latest"))))
        try:
            text = path.read_text(encoding="utf-8")
            findings = mod.run_xml(text, catalog=catalog)
        except Exception as e:  # one bad map must not hide the others
            emit("ERROR", name, "validator-crash", "-", f"{type(e).__name__}: {e}")
            continue
        for f in findings:
            if f.severity in ("ERROR", "WARN"):
                emit(f.severity, name, f.rule, f.location, f.message)
        try:
            c = coverage(ET.fromstring(text), mod.TYPE_PERFORMER, catalog)
        except ET.ParseError:
            continue  # already an E-XML-PARSE error above
        emit("COVER", "full" if is_full(c) else "gap", name,
             c["io"], c["steps"], c["conditioned"], c["gateways"], c["status"])
    emit("MAPS", count)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", required=True)
    ap.add_argument("--framework", required=True)
    ap.add_argument("--catalog", default="", help="DESIGNER_FIELD_CATALOG, relative to --root")
    a = ap.parse_args(argv)
    try:
        run(Path(a.root), Path(a.framework), a.catalog)
    except (CannotRun, OSError, ImportError) as e:
        print(e, file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
