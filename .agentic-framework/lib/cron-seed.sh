#!/usr/bin/env bash
# lib/cron-seed.sh — T-3673
#
# Framework-owned cron jobs every consumer needs, merged into a consumer's
# .context/cron-registry.yaml by `fw init` (fresh) and `fw upgrade` (existing).
#
# Rules: add a job ONLY when no job with that id exists. Never overwrite, reorder
# or rewrite an existing job — operator edits to a same-id job win. Commands use
# bare `fw`; `fw cron generate` resolves it to the consumer's own fw path. The
# flock name carries the project slug so two consumers on one host never share
# a lock (the AEF registry's slug-less lock names are single-project only).

# T-5962: this file also holds the ONE definition of the default consumer audit
# schedule (AUDIT_JOBS below) and the functions on it:
#   cron_defaults_restore   `fw cron restore-defaults`: add the missing ones
#   cron_defaults_any_audit doctor/audit: does the registry schedule any audit?
#   cron_import_crontab     `fw upgrade`: carry a pre-registry crontab into a new registry
#   cron_docs_into_vendored doctor: active `fw docs --all` jobs of a consumer (T-5985)
# Upgrade never adds AUDIT_JOBS on its own: an existing consumer's unattended
# automation is that consumer's operator's decision. `fw init` adds them to the
# registry it creates (T-5968, operator 2026-12-26); nothing runs until the new
# project's operator runs `fw cron install`.

# cron_seed_ensure_jobs <registry_path> <project_root>
# Prints one line per framework job: "ADDED <id>" or "PRESENT <id>" — only after
# the merged text parsed and was written (T-3680); on failure: ERROR to stderr, no ADDED.
# CRON_SEED_DRY_RUN=1 reports without writing.
# Exit 0 on success, 1 when the registry is missing/unparseable (nothing written).
cron_seed_ensure_jobs() {
    local registry="$1" project_root="$2"
    [ -f "$registry" ] || return 1
    _cron_seed_py seed "$registry" "$project_root"
}

# cron_defaults_restore <registry_path> <project_root>
# Adds the default audit jobs the registry lacks. Prints "ADDED <id>", "PRESENT <id>"
# or "COVERED <id> by <other-id>" (the same job under another id: not added twice).
# CRON_SEED_DRY_RUN=1 reports without writing. Same exit codes as cron_seed_ensure_jobs.
cron_defaults_restore() {
    [ -f "$1" ] || return 1
    _cron_seed_py restore "$1" "$2"
}

# cron_defaults_any_audit <registry_path> <project_root>
# Prints the default job ids when the registry schedules NONE of the audits, nothing
# when it has at least one. Exit 1 (nothing on stdout) when the registry cannot be read:
# the callers' drift checks report that state.
cron_defaults_any_audit() {
    [ -f "$1" ] || return 1
    _cron_seed_py any-audit "$1" "$2" 2>/dev/null
}

# cron_docs_into_vendored <registry_path> <project_root>
# T-5985: prints the ids of active jobs that regenerate the framework's component docs
# into the project's vendored .agentic-framework/. Nothing for the framework repo.
# Exit 1 when the registry cannot be read.
cron_docs_into_vendored() {
    [ -f "$1" ] || return 1
    _cron_seed_py docs-into-vendored "$1" "$2" 2>/dev/null
}

# cron_import_crontab <registry_path> <project_root>
# T-5962: merge the jobs of the project's older crontabs (.context/cron/*.crontab and
# its installed agentic-audit* files under ${FW_CRON_INSTALL_DIR:-/etc/cron.d}) into a
# registry being created. Prints "IMPORTED <id> from <file>" and "NOTE <text>".
# A <registry_path> that does not exist reports only (upgrade --dry-run).
# Non-zero: nothing written.
cron_import_crontab() {
    _cron_seed_py import "$1" "$2"
}

_cron_seed_py() {   # <mode> <registry> <project_root>
    python3 - "$@" <<'PYEOF'
import glob, os, re, sys
import yaml

mode, registry, project_root = sys.argv[1], sys.argv[2], sys.argv[3]
slug = re.sub(r'[^a-z0-9_-]', '-', os.path.basename(os.path.abspath(project_root)).lower())

JOBS = [
    {
        "id": "sidecar-sweep-5m",
        "block": f"""\
- id: sidecar-sweep-5m
  name: Sidecar ack-ledger sweep (5 min)
  schedule: '3,8,13,18,23,28,33,38,43,48,53,58 * * * *'
  command: flock -n /var/lock/agentic-cron-sidecar-sweep-5m-{slug}.lock -c 'fw sidecar sweep'
  source_file: agentic-audit.crontab
  origin_task: T-3673
  status: active
  description: "Walks the peer-consult ack ledger and escalates unacked consults (T-3418, T-3673). Without this job unacked consults never escalate."
""",
    },
    {
        "id": "index-reindex-hourly",
        "block": f"""\
- id: index-reindex-hourly
  name: Vector index incremental reindex (hourly)
  schedule: 20 * * * *
  command: flock -n /var/lock/agentic-cron-index-reindex-hourly-{slug}.lock -c 'fw index reindex'
  source_file: agentic-audit.crontab
  origin_task: T-3783
  status: active
  description: "Re-embeds changed corpus files every hour so semantic recall (fw recall, fw ask, Watchtower search) sees new learnings, decisions and reports. T-3783: this job lived only in AEF's own registry (T-3014); 47 of 49 projects on .107 never reindexed and their recall froze for months."
""",
    },
]

# ── T-5962: the default consumer audit schedule ───────────────────────────────
# Job set: the crontab `fw audit schedule install` wrote into consumers before the
# registry existed (agents/audit/audit.sh _cron_generate_source; T-184, T-196,
# T-240). Not docs-daily (T-387): it regenerates the framework's own docs, in a
# consumer into the tracked vendored tree (T-5985); only AEF's registry has it.
# Minutes: moved off that template's :00/:30 collisions on the
# shared audit lock, as T-3070 did for the framework's own registry. Retention
# goes by the date in the filename, not mtime, which git resets (T-658).
def _audit_job(jid, name, schedule, args, task, desc):
    return {"id": jid, "name": name, "schedule": schedule,
            "command": f"flock -n /var/lock/agentic-cron-{jid}-{slug}.lock -c 'fw {args}'",
            "source_file": "agentic-audit.crontab", "origin_task": task,
            "status": "active", "description": desc}

AUDIT_JOBS = [
    _audit_job("structural-30m", "Structural audits (30 min)", "5,35 * * * *",
               "audit --section structure,compliance,quality,discovery --cron", "T-184",
               "Task quality, project structure, compliance and discovery checks."),
    _audit_job("traceability-hourly", "Git traceability + episodic (hourly)", "0 * * * *",
               "audit --section traceability,episodic,discovery-trends --cron", "T-184",
               "Commit traceability, episodic completeness and trend discoveries."),
    _audit_job("observations-6h", "Observations + gaps (6 hourly)", "10 */6 * * *",
               "audit --section observations,gaps --cron", "T-184",
               "Observation inbox and gaps register review."),
    _audit_job("oe-fast-30m", "OE fast checks (30 min)", "15,45 * * * *",
               "audit --section oe-fast,oe-research --cron", "T-196",
               "Fast operational-effectiveness and research controls."),
    _audit_job("oe-hourly", "OE hourly checks", "30 * * * *",
               "audit --section oe-hourly --cron", "T-196",
               "Hourly operational-effectiveness controls."),
    _audit_job("oe-daily", "OE daily checks", "12 7 * * *",
               "audit --section oe-daily --cron", "T-196",
               "Daily operational-effectiveness controls."),
    _audit_job("oe-weekly", "OE weekly checks", "12 9 * * 1",
               "audit --section oe-weekly --cron", "T-196",
               "Weekly operational-effectiveness controls (Monday)."),
    _audit_job("full-daily", "Full audit (daily)", "2 8 * * *",
               "audit --cron", "T-184", "All audit sections."),
    {"id": "retention-daily", "name": "Cron audit file retention (daily)",
     "schedule": "0 9 * * *",
     "command": "python3 -c \"import os,datetime; "
                "cutoff=str(datetime.date.today()-datetime.timedelta(days=7)); "
                "d='.context/audits/cron'; [os.remove(os.path.join(d,f)) for f in os.listdir(d) "
                "if f.endswith('.yaml') and len(f)>=15 and f[4]=='-' and f[:10]<cutoff]\"",
     "source_file": "agentic-audit.crontab", "origin_task": "T-658", "status": "active",
     "description": "Prunes cron audit reports older than 7 days, by filename date."},
]
SECTION_ID = {"structure": "structural-30m", "traceability": "traceability-hourly",
              "observations": "observations-6h", "oe-fast": "oe-fast-30m",
              "oe-hourly": "oe-hourly", "oe-daily": "oe-daily", "oe-weekly": "oe-weekly"}
NOT_AUDIT = {"retention-daily"}


def framework_id(command):
    """The framework job id a command (bare `fw`) amounts to, or None. Audit
    sections changed between releases, so the first section names the job."""
    m = re.search(r"\bfw\s+audit\b(?!\s+schedule)([^|;&'\"]*)", command)
    if m:
        sec = re.search(r"--section[=\s]+([\w-]+)", m.group(1))
        return SECTION_ID.get(sec.group(1)) if sec else "full-daily"
    for pat, jid in ((r"\bfw[\"']?\s+docs\s+--all\b", "docs-daily"),
                     (r"\bfw\s+sidecar\s+sweep\b", "sidecar-sweep-5m"),
                     (r"\bfw\s+index\s+reindex\b", "index-reindex-hourly"),
                     (r"\bfw\s+pickup\s+process\b", "pickup-process")):
        if re.search(pat, command):
            return jid
    if "audits/cron" in command and re.search(r"-delete\b|os\.remove|\brm\b", command):
        return "retention-daily"
    return None


def docs_into_vendored(command):
    """T-5985: does this command write the framework's component docs into the
    project's vendored copy? Same project test as cron_fw_path (cron-registry.sh)."""
    if framework_id(command) != "docs-daily":
        return False
    if all(os.path.isfile(os.path.join(project_root, f)) for f in ("FRAMEWORK.md", "bin/fw")):
        return False  # the framework repo: its cron runs bin/fw on its own docs
    if not os.path.isfile(os.path.join(project_root, ".agentic-framework", "bin", "fw")):
        return False
    out = re.search(r"\bDOCGEN_OUTPUT_DIR=(\S+)", command)
    return not out or ".agentic-framework" in out.group(1)


def dump_block(job):
    # one physical line per command: doctor's flock-parity check greps for it
    return yaml.safe_dump([job], sort_keys=False, allow_unicode=True, width=float("inf"))


# ── T-5962: read a crontab written before the registry existed ────────────────
def crontab_jobs(path, roots):
    """(jobs, notes) from a system crontab (`<schedule> <user> <command>`), with
    each command put back in registry form: what the renderer adds is removed."""
    text = open(path, errors="replace").read()
    header = re.search(r"^# Project: (.+)$", text, re.M)
    roots = roots | ({header.group(1).strip()} if header else set())
    jobs, notes, comment = [], [], ""
    for raw in text.splitlines():
        line = raw.strip()
        paused = line.startswith("# PAUSED: ")
        if paused:
            line = line[len("# PAUSED: "):]
        elif line.startswith("#"):
            c = line.lstrip("# ").strip()
            comment = "" if c.startswith("===") else c
            continue
        if not line:
            comment = ""
            continue
        if re.match(r"^[A-Za-z_]\w*\s*=", line):
            if not re.match(r"^(SHELL=/bin/bash|PATH=/usr/local/bin:/usr/bin:/bin)$", line):
                notes.append(f"environment line not carried over: {line}")
            continue
        m = (re.match(r"^(@\w+)\s+(\S+)\s+(.+)$", line)
             or re.match(r"^((?:[\d*/,\-A-Za-z]+\s+){4}[\d*/,\-A-Za-z]+)\s+(\S+)\s+(.+)$", line))
        if not m:
            notes.append(f"line not understood, not carried over: {line}")
            continue
        schedule, user, cmd = " ".join(m.group(1).split()), m.group(2), m.group(3)
        cmd = re.sub(r";\s*exit \$\{PIPESTATUS\[0\]\}$", "", cmd)
        cmd = re.sub(r"\s*2>&1 \| logger -t agentic-cron$", "", cmd)
        for r in roots:
            for q in (f'"{r}"', r):
                if cmd.startswith(f"cd {q} && "):
                    cmd = cmd[len(f"cd {q} && "):]
        # fw by path -> bare fw, which generate resolves to the project's durable fw
        cmd = re.sub(r'"/[^"]*/bin/fw"', "fw", cmd)
        cmd = re.sub(r"(?<![\w\"./-])[\w./-]*\bbin/fw(?=[\s'\"]|$)", "fw", cmd)
        if "fw " in cmd:
            for r in roots:
                for q in (f'"{r}"', r):
                    if cmd.startswith(f"PROJECT_ROOT={q} "):
                        cmd = cmd[len(f"PROJECT_ROOT={q} "):]
        job = {"name": comment or cmd[:60], "schedule": schedule, "command": cmd,
               "source_file": "agentic-audit.crontab", "origin_task": "T-5962",
               "status": "paused" if paused else "active",
               "description": f"Imported by fw upgrade from {path}"}
        # The renderer writes every job as root and appends to the command. A line it
        # would change the meaning of is kept, paused, for the operator to look at.
        why = None
        if user != "root":
            why = f"ran as user {user}, the registry only renders root jobs"
        elif cmd.endswith(("&", ";")):
            why = "its command ends in a shell operator the renderer cannot append to"
        elif not paused and docs_into_vendored(cmd):
            why = "it writes the framework's own docs into the vendored .agentic-framework/"
        if why:
            job["status"] = "paused"
            job["description"] += f"; paused: {why}"
            notes.append(f"imported PAUSED, {why}: {line}")
        jobs.append(job)
        comment = ""
    return jobs, notes


def import_sources(roots):
    """Tracked crontabs first, then what this project has installed."""
    srcs = sorted(glob.glob(os.path.join(project_root, ".context", "cron", "*.crontab")),
                  key=lambda p: (os.path.basename(p) != "agentic-audit.crontab", p))
    d = os.environ.get("FW_CRON_INSTALL_DIR") or "/etc/cron.d"
    for p in sorted(glob.glob(os.path.join(d, "agentic-audit*"))):
        # another project's file (a shared prefix, or the pre-T-602 single name) is not ours
        try:
            text = open(p, errors="replace").read()
        except OSError as e:
            print(f"NOTE cannot read {p}, not checked for jobs: {e.strerror}")
            continue
        if any(re.search(rf'^# Project: {re.escape(r)}$|PROJECT_ROOT="?{re.escape(r)}"?\s', text, re.M)
               for r in roots):
            srcs.append(p)
    return srcs


def import_crontabs():
    roots = {project_root, os.path.abspath(project_root), os.path.realpath(project_root)}
    if os.environ.get("CRON_IMPORT_MAIN_ROOT"):
        roots.add(os.environ["CRON_IMPORT_MAIN_ROOT"])
    # reserved ids change how Watchtower reads "last run"; only the real job gets one
    reserved = {"docs-daily", "retention-daily", "pickup-process", "liveness-1m"}
    out, ids, commands = [], set(), set()
    for src in import_sources(roots):
        jobs, notes = crontab_jobs(src, roots)
        for n in notes:
            print(f"NOTE {src}: {n}")
        seen_before = set(commands)
        for job in jobs:
            # same command in an earlier file: one job, the tracked file's schedule wins
            if job["command"] in seen_before:
                continue
            commands.add(job["command"])
            base = framework_id(job["command"])
            if base is None or base in ids:
                base = re.sub(r"[^a-z0-9]+", "-", job["name"].lower()).strip("-")[:40].strip("-") or "job"
                if base in reserved:
                    base += "-imported"
            jid, n = base, 2
            while jid in ids:
                jid, n = f"{base}-{n}", n + 1
            ids.add(jid)
            out.append({"id": jid, **job})
            print(f"IMPORTED {jid} from {src}")
    return out


if mode == "import":
    wanted = import_crontabs()
    JOBS = [{"id": j["id"], "block": dump_block(j)} for j in wanted]
elif mode in ("restore", "any-audit"):
    JOBS = [{"id": j["id"], "block": dump_block(j)} for j in AUDIT_JOBS]

if not os.path.isfile(registry):  # upgrade's dry-run: nothing written yet
    sys.exit(0 if mode == "import" else 1)
text = open(registry).read()
try:
    data = yaml.safe_load(text) or {}
except Exception as e:
    print(f"ERROR cannot parse {registry}: {e}", file=sys.stderr)
    sys.exit(1)
if not isinstance(data, dict) or not isinstance(data.get("jobs", []) or [], list):
    print(f"ERROR {registry}: 'jobs' is not a list", file=sys.stderr)
    sys.exit(1)
registered = [j for j in (data.get("jobs") or []) if isinstance(j, dict)]
if mode == "docs-into-vendored":
    print(" ".join(str(j.get("id")) for j in registered if j.get("status", "active") != "paused"
                   and docs_into_vendored(str(j.get("command") or ""))))
    sys.exit(0)
present = {j.get("id") for j in registered}
# T-5962: a default job re-entered by hand under another id still counts
covered = {framework_id(str(j.get("command") or "")): j.get("id") for j in registered}
if mode == "any-audit":
    wanted = {j["id"] for j in AUDIT_JOBS} - NOT_AUDIT
    have = wanted & (present | set(covered))
    if not have:
        print(" ".join(j["id"] for j in AUDIT_JOBS))
    sys.exit(0)

lines = text.splitlines(keepends=True)
report = []  # T-3680: printed only after the merge parsed (and was written)
for job in JOBS:
    if job["id"] in present:
        report.append(f"PRESENT {job['id']}")
        continue
    if mode == "restore" and job["id"] in covered:
        report.append(f"COVERED {job['id']} by {covered[job['id']]}")
        continue
    idx = next((i for i, l in enumerate(lines) if re.match(r'^jobs:', l)), None)
    if idx is None:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines += ["jobs:\n", job["block"]]
    elif re.match(r'^jobs:\s*(\[\s*\])?\s*(#.*)?$', lines[idx]):
        lines[idx] = "jobs:\n"
        # insert before the next top-level key (or at EOF)
        end = next((i for i in range(idx + 1, len(lines))
                    if re.match(r'^[A-Za-z_]', lines[i])), len(lines))
        if end > idx + 1 and not lines[end - 1].endswith("\n"):
            lines[end - 1] += "\n"
        # T-3676: match the registry's own list-item indent (832 indents 2).
        ind = next((m.group(1) for m in (re.match(r'^(\s*)- ', l) for l in lines[idx + 1:end]) if m), "")
        blk = "".join((ind + l if l.strip() else l) for l in job["block"].splitlines(keepends=True))
        lines[end:end] = [blk]
    else:
        print(f"ERROR {registry}: unsupported 'jobs:' form", file=sys.stderr)
        sys.exit(1)
    present.add(job["id"])
    report.append(f"ADDED {job['id']}")

new = "".join(lines)
if new != text:
    try:
        yaml.safe_load(new)  # never report or write something that does not parse
    except Exception as e:
        print(f"ERROR merged {registry} does not parse, nothing written: {e}", file=sys.stderr)
        sys.exit(1)
    if not os.environ.get("CRON_SEED_DRY_RUN"):
        tmp = registry + ".tmp-seed"
        open(tmp, "w").write(new)
        os.replace(tmp, registry)
if mode != "import":  # import printed its own lines, with the source file
    for r in report:
        print(r)
PYEOF
}
