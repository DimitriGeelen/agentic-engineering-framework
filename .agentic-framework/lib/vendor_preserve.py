#!/usr/bin/env python3
r"""Consumer-local protection for `fw vendor` (T-3850).

do_vendor mirrors every include dir with `rsync --delete --delete-excluded`
(or rm -rf + cp). Anything a consumer put under .agentic-framework/ that the
framework source does not carry was deleted, and every in-place patch was
overwritten -- silently. ring20-manager lost 7 Watchtower blueprints, 6
templates, lib/approval_channel.py and ~40 in-file patches on v1.8.0 and had
to roll back. Second incident of the class (first: ring20 T-2019).

Two halves, called from do_vendor around the copy:

  pre   Before anything is written. Reads the project's preserve manifest
        (.fwvendor-preserve.yaml at the project root), classifies every file
        under the include dirs of the existing vendored copy, snapshots what
        must survive or might be lost into a backup dir, and prints a report.
        Exit 3 = refuse: uncovered local files would be lost and
        --allow-delete-locals was not given. Nothing has been written then.

  post  After the copy. Restores `files:` entries, reports upstream changes to
        them, checks every `in_file:` marker, and writes the vendor stamp
        (.fw-vendor-stamp.json: sha256 of every file the vendor wrote) so the
        NEXT vendor can tell a local edit from an upstream one.
        Exit 4 = in_file markers missing (on_missing: warn, the default);
        5 = the same with `on_missing: fail`. Either prints ACTION REQUIRED.

  report  Re-print the last vendor's ACTION REQUIRED block (T-4870).
  check   Check declared in_file markers against the vendored tree now;
          exit 0 present / 1 missing / 2 nothing declared (fw doctor).

"Local" is decided against the stamp when there is one. Without a stamp (the
first vendor after this shipped), a file the source lacks is local only if its
path never existed in the source's git history -- an upstream-deleted file is
not a consumer's work. Local *modifications* cannot be detected without a
stamp; the first vendor writes one so the next can.

Manifest shape (paths relative to .agentic-framework/; a leading
`.agentic-framework/` is accepted and stripped; `files:` entries may be globs):

    files:
      - web/blueprints/approvals.py
      - path: web/templates/ring20_*.html
        reason: ring20 approval UI
    in_file:
      - file: web/app.py
        marker: "ring20-local: register approvals blueprint"
      - file: lib/notify.sh
        markers: ["ring20-local: ntfy topic", "ring20-local: retry"]
      - file: web/blueprints/core.py
        marker: 're:register_blueprint\(approvals_bp\)'
    on_missing: warn        # or fail: vendor/upgrade exits non-zero (T-4870)

Marker semantics (T-4679): a marker is a LITERAL substring by default -- no
escaping, `(` and `.` mean themselves. Prefix it with `re:` to make it a Python
regular expression (re.search, MULTILINE, so ^/$ anchor lines). Write a regex
marker in single quotes or unquoted: YAML double quotes reject `\(`. A missing
marker is reported with the semantics used, a literal one that looks like a
regex gets a `did you mean "re:..."?` hint, and an invalid regex is reported as
MARKER INVALID (and counted missing) rather than crashing the vendor.
"""

import argparse
import datetime
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

MANIFEST = ".fwvendor-preserve.yaml"
STAMP = ".fw-vendor-stamp.json"
VENDOR_DIR = ".agentic-framework"
REFUSE = 3


# ---------------------------------------------------------------- manifest

def _strip_prefix(p):
    p = str(p).strip().strip('"').strip("'")
    while p.startswith("./"):
        p = p[2:]
    if p.startswith(VENDOR_DIR + "/"):
        p = p[len(VENDOR_DIR) + 1:]
    return p.rstrip("/")


def _mini_yaml(text):
    """Fallback for hosts without PyYAML: the manifest's two-list shape only."""
    data, section, cur, cur_indent, open_key = {}, None, None, 0, None
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        line = raw.rstrip()
        indent = len(line) - len(line.lstrip())
        s = line.strip()
        if indent == 0:
            if s.endswith(":"):
                section, cur, open_key = s[:-1], None, None
                data[section] = []
            elif ":" in s:  # top-level scalar (on_missing:, T-4870)
                k, v = s.split(":", 1)
                data[k.strip()], section = _scalar(v.split(" #", 1)[0]), None
            continue
        if section is None:
            continue
        if s.startswith("- "):
            body = s[2:].strip()
            if open_key is not None and cur is not None and indent > cur_indent:
                cur[open_key].append(_scalar(body))  # item of a nested list (markers:)
                continue
            open_key = None
            if ":" in body and body[0] not in "'\"":
                k, v = body.split(":", 1)
                cur, cur_indent = {}, indent
                data[section].append(cur)
                if v.strip():
                    cur[k.strip()] = _scalar(v)
                else:
                    cur[k.strip()], open_key = [], k.strip()
            else:
                cur = None
                data[section].append(_scalar(body))
        elif cur is not None and ":" in s:
            k, v = s.split(":", 1)
            if v.strip():
                cur[k.strip()], open_key = _scalar(v), None
            else:
                cur[k.strip()], open_key = [], k.strip()
    return data


def _scalar(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [_scalar(x) for x in v[1:-1].split(",") if x.strip()]
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    return v


def load_manifest(target):
    path = os.path.join(target, MANIFEST)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    try:
        import yaml  # noqa: WPS433
        data = yaml.safe_load(text) or {}
    except ImportError:
        data = _mini_yaml(text)
    except Exception as exc:  # malformed manifest must not mean "protect nothing"
        raise SystemExit(f"ERROR  {MANIFEST} does not parse: {exc}")
    if not isinstance(data, dict):
        raise SystemExit(f"ERROR  {MANIFEST} must be a mapping with files:/in_file:")
    files = []
    for it in data.get("files") or []:
        p = it.get("path") if isinstance(it, dict) else it
        if p:
            files.append(_strip_prefix(p))
    in_file = {}
    for it in data.get("in_file") or []:
        if not isinstance(it, dict):
            continue
        f = it.get("file") or it.get("path")
        if not f:
            continue
        marks = it.get("markers")
        if marks is None:
            marks = [it.get("marker")] if it.get("marker") else []
        if isinstance(marks, str):
            marks = [marks]
        in_file.setdefault(_strip_prefix(f), []).extend(str(m) for m in marks if m)
    # T-4870: what a missing in_file marker after vendoring means for the exit code.
    # `warn` (default) keeps vendor/upgrade green — for consumers that re-apply their
    # patches after `fw upgrade` (ring20: 18, ring20-dashboard: 29) — but prints an
    # ACTION REQUIRED block, and `fw doctor` WARNs until the patch is back. `fail` makes the
    # vendor exit non-zero once it has completed (1409 asked for this).
    on_missing = str(data.get("on_missing") or "warn").strip().lower()
    if on_missing not in ("warn", "fail"):
        raise SystemExit(f"ERROR  {MANIFEST}: on_missing must be 'warn' or 'fail', got {on_missing!r}")
    return {"files": files, "in_file": in_file, "on_missing": on_missing}


def preserved(rel, manifest):
    return bool(manifest) and any(
        rel == pat or fnmatch.fnmatchcase(rel, pat) or rel.startswith(pat + "/")
        for pat in manifest["files"])


# ---------------------------------------------------------------- trees

def excluded(rel, excludes):
    parts = rel.split("/")
    for pat in excludes:
        if "/" not in pat:
            if any(fnmatch.fnmatchcase(p, pat) for p in parts):
                return True
            continue
        for i in range(1, len(parts) + 1):
            if fnmatch.fnmatchcase("/".join(parts[:i]), pat):
                return True
    return False


def walk(root, includes, excludes):
    """rel -> abs for every file/symlink under root's includes, minus excludes."""
    out = {}
    for inc in includes:
        base = os.path.join(root, inc)
        if os.path.islink(base) or os.path.isfile(base):
            if not excluded(inc, excludes):
                out[inc] = base
            continue
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            reldir = os.path.relpath(dirpath, root)
            keep = []
            for d in dirnames:
                full = os.path.join(dirpath, d)
                rel = os.path.normpath(os.path.join(reldir, d))
                if os.path.islink(full):
                    if not excluded(rel, excludes):
                        out[rel] = full
                elif not excluded(rel, excludes):
                    keep.append(d)
            dirnames[:] = keep
            for f in filenames:
                rel = os.path.normpath(os.path.join(reldir, f))
                if not excluded(rel, excludes):
                    out[rel] = os.path.join(dirpath, f)
    return out


def digest(path):
    if os.path.islink(path):
        return "link:" + os.readlink(path)
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def ever_in_source_history(source, includes):
    try:
        out = subprocess.run(
            ["git", "-C", source, "log", "--all", "--no-renames", "--diff-filter=A",
             "--format=", "--name-only", "--"] + list(includes),
            capture_output=True, text=True, timeout=120, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return {l for l in out.splitlines() if l}


def released_match(source, rel, path, cache):
    """Release tag whose copy of `rel` has exactly these bytes, or None (T-4554).

    The stamp is rewritten only by a full vendor, so a file copied from a
    release tag during a hotfix matches neither the stamp nor the current
    source -- ring20 had two such files called local edits on v1.8.12. Bytes
    that some release shipped at this path are the framework's, not the
    consumer's. Every v* tag in the source repo counts; no git, no tags -> None.
    """
    if os.path.islink(path):
        return None
    if "tags" not in cache:
        try:
            out = subprocess.run(["git", "-C", source, "tag", "--list", "v*",
                                  "--sort=-version:refname"],
                                 capture_output=True, text=True, timeout=60, check=True).stdout
            cache["tags"] = [t for t in out.split() if t]
        except (OSError, subprocess.SubprocessError):
            cache["tags"] = []
    tags = cache["tags"]
    if not tags:
        return None
    try:
        blob = subprocess.run(["git", "hash-object", "--no-filters", path],
                              capture_output=True, text=True, timeout=30, check=True).stdout.strip()
        out = subprocess.run(["git", "-C", source, "cat-file", "--batch-check"],
                             input="".join(f"{t}:{rel}\n" for t in tags),
                             capture_output=True, text=True, timeout=120, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    for tag, line in zip(tags, out.splitlines()):
        if line.split(" ", 1)[0] == blob:
            return tag
    return None


def source_commit(source):
    """Full sha of the source checkout's HEAD, or None (T-3136)."""
    if not os.path.exists(os.path.join(source, ".git")):
        return None
    try:
        out = subprocess.run(["git", "-C", source, "rev-parse", "--verify", "HEAD"],
                             capture_output=True, text=True, timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    out = out.strip()
    return out if len(out) in (40, 64) and all(c in "0123456789abcdef" for c in out) else None


def read_lines(path):
    with open(path, encoding="utf-8") as fh:
        return [l.rstrip("\n") for l in fh if l.strip() and not l.lstrip().startswith("#")]


def copy_into(src, dst_root, rel):
    dst = os.path.join(dst_root, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.islink(src):
        if os.path.lexists(dst):
            os.unlink(dst)
        os.symlink(os.readlink(src), dst)
    else:
        shutil.copy2(src, dst)


def log_bypass(target, detail):
    logdir = os.path.join(target, ".context", "working")
    try:
        os.makedirs(logdir, exist_ok=True)
        ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(os.path.join(logdir, ".gate-bypass-log.yaml"), "a", encoding="utf-8") as fh:
            fh.write(f"- ts: '{ts}'\n  gate: vendor-delete-locals\n  tier: 2\n"
                     f"  mechanism: --allow-delete-locals\n"
                     f"  detail: '{detail.replace(chr(39), chr(39) * 2)}'\n")
    except OSError as exc:
        print(f"  WARN  could not write bypass log: {exc}", file=sys.stderr)


# ---------------------------------------------------------------- pre

def cmd_pre(a):
    includes = read_lines(a.includes)
    excludes = read_lines(a.excludes)
    dest = os.path.join(a.target, VENDOR_DIR)
    manifest = load_manifest(a.target)
    plan = {"backup": None, "restore": [], "in_file": {}, "manifest": bool(manifest),
            "on_missing": (manifest or {}).get("on_missing", "warn")}

    if not os.path.isdir(dest):
        json.dump(plan, open(a.plan, "w"))
        return 0

    stamp = None
    sp = os.path.join(dest, STAMP)
    if os.path.isfile(sp):
        try:
            stamp = json.load(open(sp)).get("files") or {}
        except (OSError, ValueError):
            print(f"  WARN  {VENDOR_DIR}/{STAMP} unreadable — treating as absent")
    src = walk(a.source, includes, excludes)
    dst = walk(dest, includes, excludes)
    history = None
    tag_cache = {}

    keep, at_risk, in_file_hits, released = [], [], [], []
    both = []   # T-5337: listed under files: AND in_file:
    for rel in sorted(dst):
        if manifest and rel in manifest["in_file"] and rel in src:
            if preserved(rel, manifest):
                # T-5337 (1023): in_file: used to win silently and take upstream, dropping
                # the lines the consumer wanted kept. files: now wins (the copy is kept) and
                # the in_file: markers are still checked against that kept copy.
                keep.append(rel)
                both.append(rel)
                continue
            in_file_hits.append(rel)
            continue
        if preserved(rel, manifest) or (manifest and rel in manifest["in_file"]):
            keep.append(rel)
            continue
        dhash = None
        if rel not in src:
            if stamp is not None:
                if rel not in stamp:
                    at_risk.append((rel, "local-only — would be DELETED"))
                elif digest(dst[rel]) != stamp[rel]:
                    tag = released_match(a.source, rel, dst[rel], tag_cache)
                    if tag:
                        released.append((rel, tag))
                    else:
                        at_risk.append((rel, "removed upstream, but edited locally — would be DELETED"))
            else:
                if history is None:
                    history = ever_in_source_history(a.source, includes)
                    if history is None:
                        history = set()
                if rel not in history:
                    at_risk.append((rel, "local-only — would be DELETED"))
            continue
        if stamp is not None and rel in stamp:
            dhash = digest(dst[rel])
            if dhash != stamp[rel] and dhash != digest(src[rel]):
                tag = released_match(a.source, rel, dst[rel], tag_cache)
                if tag:
                    released.append((rel, tag))
                else:
                    at_risk.append((rel, "edited locally — would be OVERWRITTEN"))

    if stamp is None:
        print(f"  NOTE  no vendor stamp yet ({VENDOR_DIR}/{STAMP}) — local EDITS to framework "
              "files cannot be detected this run; this vendor writes one so the next run can.")

    for rel in keep:
        tag = "local-only" if rel not in src else "kept local over upstream"
        print(f"  PRESERVE  {rel}  ({tag}; {MANIFEST})")
    for rel, tag in released:
        print(f"  RELEASED  {rel}  — matches {tag}, not the vendor stamp; framework-owned, "
              "takes upstream (not a local edit)")
    for rel in in_file_hits:
        print(f"  IN-FILE   {rel}  (takes upstream; {len((manifest or {}).get('in_file', {}).get(rel, []))} marker(s) "
              "checked after the copy)")
    for rel in both:
        print(f"  WARN      {rel}  is listed under BOTH files: and in_file: in {MANIFEST}; "
              f"files: wins (your copy is kept) and its {len(manifest['in_file'][rel])} in_file: "
              "marker(s) are checked against the kept copy. List it under one key to silence this.")
    if at_risk:
        print(f"  {len(at_risk)} file(s) under {VENDOR_DIR}/ are not the framework's and are "
              f"not covered by {MANIFEST}:")
        for rel, why in at_risk:
            print(f"    LOCAL  {rel}  — {why}")

    if a.dry_run:
        # T-3907: predict the real run's verdict from the SAME condition it
        # uses below. 832 (1.8.3): the dry-run listed "would be OVERWRITTEN"
        # and said nothing about the refusal the real run then hit.
        if at_risk and not a.allow:
            print(f"  REAL RUN WOULD REFUSE (exit {REFUSE}) without --allow-delete-locals — "
                  f"keep them via {MANIFEST}, or pass the flag to lose them (copies kept)")
        elif at_risk:
            print(f"  REAL RUN WOULD PROCEED with --allow-delete-locals: {len(at_risk)} local "
                  "file(s) lost (logged Tier-2; copies kept in .context/working/vendor-backup/)")
        return 0

    if at_risk and not a.allow:
        print("", file=sys.stderr)
        print("  REFUSED  fw vendor would lose the local file(s) listed above. Nothing was "
              "written.", file=sys.stderr)
        print(f"    Keep them:  list them in {MANIFEST} at the project root "
              "(files: for whole files, in_file: + marker for patches), then re-run.",
              file=sys.stderr)
        print("    Lose them:  re-run with --allow-delete-locals (logged Tier-2; a copy is kept "
              "in .context/working/vendor-backup/).", file=sys.stderr)
        if any("edited locally" in why for _, why in at_risk):
            # T-5516: a local patch to a framework file that upstream now carries
            # is neither kept nor lost; it is reversed (aef-greenfield-test, T-5507).
            print("    Reverse it: if the edited files carry a local patch that upstream now "
                  "includes, undo the patch (git checkout -- <file>, or git revert <patch "
                  "commit>), then re-run.", file=sys.stderr)
        return REFUSE

    to_backup = keep + in_file_hits + [r for r, _ in at_risk]
    if to_backup:
        ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = os.path.join(a.target, ".context", "working", "vendor-backup", ts)
        for rel in to_backup:
            copy_into(dst[rel], backup, rel)
        plan["backup"] = backup
    plan["restore"] = [{"rel": r, "local": digest(dst[r]),
                        "upstream": digest(src[r]) if r in src else None,
                        "stamp": (stamp or {}).get(r)} for r in keep]
    plan["in_file"] = ({r: manifest["in_file"][r] for r in in_file_hits + both}
                       if manifest else {})
    if at_risk:
        log_bypass(a.target, f"{len(at_risk)} local file(s) lost: "
                   + ", ".join(r for r, _ in at_risk[:20]))
        print(f"  BYPASS  --allow-delete-locals: {len(at_risk)} local file(s) will be lost "
              f"(logged Tier-2; copies in {os.path.relpath(plan['backup'], a.target)}/)")
    json.dump(plan, open(a.plan, "w"))
    return 0


# ---------------------------------------------------------------- post

REGEX_PREFIX = "re:"
_REGEX_ESCAPE = re.compile(r"\\[.()\[\]{}*+?|^$dswbDSWB]")


def marker_check(marker, body):
    """(found, semantics, error) for one in_file marker against a file body.

    Literal substring by default; `re:` prefix = regex (T-4679)."""
    if marker.startswith(REGEX_PREFIX):
        try:
            rx = re.compile(marker[len(REGEX_PREFIX):], re.MULTILINE)
        except re.error as exc:
            return False, "regex", str(exc)
        return body is not None and rx.search(body) is not None, "regex", None
    return body is not None and marker in body, "literal", None


def cmd_post(a):
    includes = read_lines(a.includes)
    excludes = read_lines(a.excludes)
    plan = json.load(open(a.plan))
    dest = os.path.join(a.target, VENDOR_DIR)
    backup = plan.get("backup")
    rc = 0

    for ent in plan.get("restore", []):
        rel = ent["rel"]
        copy_into(os.path.join(backup, rel), dest, rel)
        up = ent.get("upstream")
        if up and up != ent["local"]:
            changed = ent.get("stamp") is None or up != ent.get("stamp")
            what = "UPSTREAM CHANGED it" if changed else "differs from upstream"
            print(f"  KEPT-LOCAL  {rel}  — {what}; local copy kept. Compare: "
                  f"diff {os.path.relpath(os.path.join(backup, rel), a.target)} "
                  f"<framework>/{rel}")
        else:
            print(f"  KEPT-LOCAL  {rel}")

    missing = 0
    lost = []   # T-4870: (file, marker, pre-vendor copy) for the ACTION REQUIRED block
    for rel, marks in sorted(plan.get("in_file", {}).items()):
        path = os.path.join(dest, rel)
        try:
            body = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            body = None
        copy = os.path.relpath(os.path.join(backup, rel), a.target)
        for m in marks:
            found, how, err = marker_check(m, body)
            if found:
                continue
            missing += 1
            lost.append({"file": f"{VENDOR_DIR}/{rel}", "marker": m, "copy": copy})
            if err:
                print(f"  MARKER INVALID  {rel}: \"{m}\" — invalid regex: {err}; fix the "
                      f"pattern in {MANIFEST}; pre-vendor copy: {copy}")
                continue
            print(f"  MARKER MISSING  {rel}: \"{m}\" ({how})  — local patch not in the new "
                  f"upstream file; pre-vendor copy: {copy}")
            if how == "literal" and _REGEX_ESCAPE.search(m):
                print(f"                  hint: matched as literal text, but it contains regex "
                      f"escapes -- did you mean \"{REGEX_PREFIX}{m}\"?")
    if plan.get("in_file"):
        total = sum(len(v) for v in plan["in_file"].values())
        print(f"  IN-FILE   {total - missing}/{total} marker(s) present after vendor")
        if missing:
            print(f"  WARN  {missing} in-file patch(es) must be re-applied — see MARKER MISSING "
                  "above.")
            rc = 5 if plan.get("on_missing") == "fail" else 4
    _write_missing_record(a.target, lost, plan.get("on_missing", "warn"))
    if lost:
        print_action_required(lost, plan.get("on_missing", "warn"))

    src = walk(a.source, includes, excludes)
    files = {rel: digest(p) for rel, p in sorted(src.items())}
    for extra in read_lines(a.written) if a.written else []:
        p = os.path.join(dest, extra)
        if os.path.isfile(p) and extra not in files:
            files[extra] = digest(p)
    stamp = {"schema": 1, "source": "fw vendor (T-3850)",
             "written_at": datetime.datetime.now(datetime.timezone.utc)
             .strftime("%Y-%m-%dT%H:%M:%SZ"),
             "files": files}
    # T-3136: the base commit this copy was vendored from, so a consumer can
    # diff its copy against pristine (`git diff <source_commit>`) instead of
    # re-deriving the base. Absent when the source is not a git checkout.
    commit = source_commit(a.source)
    if commit:
        stamp["source_commit"] = commit
    # T-4740: a stamp that differs from the one on disk only in written_at is
    # not rewritten, so a no-op re-vendor leaves it (and its mtime) alone.
    # written_at then records the last vendor that changed something; nothing
    # reads it (lib/update.sh reads source_commit, the rest read files).
    sp = os.path.join(dest, STAMP)
    try:
        old = json.load(open(sp, encoding="utf-8"))
    except (OSError, ValueError):
        old = None
    if isinstance(old, dict) and {k: v for k, v in old.items() if k != "written_at"} == \
            {k: v for k, v in stamp.items() if k != "written_at"}:
        print(f"  ✓ {STAMP} ({len(files)} files, unchanged)")
        return rc
    tmp = f"{sp}.fw-vendor-tmp.{os.getpid()}-{os.urandom(4).hex()}"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(stamp, fh, indent=0, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, sp)
    print(f"  ✓ {STAMP} ({len(files)} files)")
    return rc


# ------------------------------------------------- lost in-file patches (T-4870)
MISSING_RECORD = os.path.join(".context", "working", "vendor-missing-markers.json")


def _write_missing_record(target, lost, on_missing):
    """Leave the lost-marker list where `report` can re-print it at the end of
    a long vendor/upgrade log; remove a stale record when nothing is lost."""
    path = os.path.join(target, MISSING_RECORD)
    if not lost:
        try:
            os.remove(path)
        except OSError:
            pass
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        rec = {"schema": 1, "on_missing": on_missing, "lost": lost,
               "written_at": datetime.datetime.now(datetime.timezone.utc)
               .strftime("%Y-%m-%dT%H:%M:%SZ")}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, indent=1)
            fh.write("\n")
    except OSError as exc:  # the block on stdout still carries the message
        print(f"  NOTE  could not write {MISSING_RECORD}: {exc}")


def print_action_required(lost, on_missing):
    print("")
    print("  " + "=" * 68)
    print(f"  ACTION REQUIRED: {len(lost)} local in-file patch(es) were REMOVED by this vendor")
    print("  " + "=" * 68)
    print("  The framework copy of these files replaced your patched copy. Your code")
    print(f"  is no longer in them. Declared in {MANIFEST} (in_file:).")
    for ent in lost:
        print(f"    - {ent['file']}")
        print(f"        marker:          {ent['marker']}")
        print(f"        pre-vendor copy: {ent['copy']}")
    print("  Re-apply each patch from its pre-vendor copy, for example:")
    first = lost[0]
    print(f"    diff {first['copy']} {first['file']}")
    print("  Then check:  .agentic-framework/bin/fw doctor   (WARNs until every marker is back)")
    if on_missing == "fail":
        print(f"  on_missing: fail is set in {MANIFEST}, so this vendor exits non-zero.")
        print("  The vendor itself completed; nothing was rolled back.")
    else:
        print(f"  To make vendor/upgrade exit non-zero on this, set `on_missing: fail` in {MANIFEST}.")
    print("  " + "=" * 68)


def cmd_report(a):
    """Re-print the ACTION REQUIRED block from the last vendor's record. Exit 0 when
    there is nothing to report, 1 when a block was printed."""
    try:
        rec = json.load(open(os.path.join(a.target, MISSING_RECORD), encoding="utf-8"))
        lost = rec.get("lost") or []
    except (OSError, ValueError, AttributeError):
        return 0
    if not lost:
        return 0
    print_action_required(lost, rec.get("on_missing", "warn"))
    return 1


def cmd_check(a):
    """Check every declared in_file marker against the vendored tree now.
    Exit 0 all present, 1 some missing (one line each), 2 nothing declared.
    All present also clears a stale record, so a re-applied patch is noticed."""
    try:
        manifest = load_manifest(a.target)
    except SystemExit as exc:
        print(str(exc))
        return 1
    if not manifest or not manifest["in_file"]:
        return 2
    missing = []
    for rel, marks in sorted(manifest["in_file"].items()):
        try:
            body = open(os.path.join(a.target, VENDOR_DIR, rel),
                        encoding="utf-8", errors="replace").read()
        except OSError:
            body = None
        for m in marks:
            found, _how, err = marker_check(m, body)
            if not found:
                missing.append((rel, m, err))
    if not missing:
        _write_missing_record(a.target, [], manifest["on_missing"])
        return 0
    for rel, m, err in missing:
        why = f"invalid regex: {err}" if err else "missing"
        print(f"{VENDOR_DIR}/{rel}: \"{m}\" {why}")
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="fw vendor consumer-local protection (T-3850)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("pre", "post"):
        p = sub.add_parser(name)
        p.add_argument("--source", required=True)
        p.add_argument("--target", required=True)
        p.add_argument("--includes", required=True)
        p.add_argument("--excludes", required=True)
        p.add_argument("--plan", required=True)
        p.add_argument("--allow", action="store_true")  # pre only; post accepts the shared argv
        if name == "pre":
            p.add_argument("--dry-run", action="store_true")
        else:
            p.add_argument("--written")
    for name in ("report", "check"):
        sub.add_parser(name).add_argument("--target", required=True)
    a = ap.parse_args(argv)
    return {"pre": cmd_pre, "post": cmd_post, "report": cmd_report,
            "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
