# Consumer Project Setup

How to add the Agentic Engineering Framework to an existing project.

## Prerequisites

- The framework repo is cloned (e.g., `/opt/999-Agentic-Engineering-Framework`)
- `bin/fw` is on your PATH (the installer adds a symlink to `~/.local/bin/fw`)
- Git is initialized in your project directory

## Step 1: Initialize

From your project directory:

```bash
cd /path/to/your-project
fw init --provider claude
```

This creates:
- `.tasks/active/` and `.tasks/completed/` — task file directories
- `.context/` — working memory, handovers, episodic memory
- `.framework.yaml` — project config (version pin, upstream_repo)
- `CLAUDE.md` — governance rules (if `--provider claude`)
- `.claude/settings.json` — hook configuration
- Git hooks (commit-msg, post-commit, pre-push)

## Step 2: Upgrade (sync with framework)

After the framework evolves, sync improvements to your project:

```bash
fw upgrade /path/to/your-project
# Or from inside the project:
fw upgrade
```

**What gets upgraded:**
- CLAUDE.md governance sections (project-specific sections preserved)
- Task templates and seed files
- Git hooks and `.claude/settings.json` hook config
- `bin/fw` CLI shim and lib/*.sh subcommands
- Agent scripts (task-create, handover, git, healing, fabric, etc.)

**What does NOT happen:**
- Framework source code is NOT copied into your project
- Agents and libraries remain in the framework repo, accessed via the shim
- Your project-specific CLAUDE.md sections are preserved
- Your tasks, context, and episodic memory are untouched

Use `fw upgrade --dry-run` to preview changes before applying.

## .framework.yaml fields

| Field | Purpose |
|-------|---------|
| `version` | Pinned framework version (set by `fw upgrade`) |
| `upstream_repo` | Path or URL to the framework repo (used by `fw update` for re-vendoring) |
| `upgraded_from` | Previous version before last upgrade |
| `last_upgrade` | Timestamp of last `fw upgrade` run |

Example:
```yaml
version: 1.5.291
upstream_repo: /opt/999-Agentic-Engineering-Framework
upgraded_from: 1.5.246
last_upgrade: 2026-04-12T07:00:00Z
```

### `mail_hub` — which TermLink hub carries this project's mail (optional, T-5102)

| Field | Format |
|-------|--------|
| `mail_hub.id` | Hub id: exactly 16 lowercase hex characters (quote it, so an all-digit id stays a string) |
| `mail_hub.address` | `host:port`, port 1–65535; an IPv6 host goes in brackets (`[::1]:4001`) |

```yaml
mail_hub:
  id: "0123456789abcdef"
  address: hub.local:4001
```

- **Format:** TermLink format V-7 (DR-7 A, R-54). **Reader:** TermLink P-11 — AEF owns
  the key and its documentation, TermLink reads it.
- **AEF checks the shape only** — no network, no hub lookup. Absent is fine; `fw doctor`
  WARNs and `fw audit --section structure` FAILs on a malformed value, naming the field
  (not a map, missing or unknown field, bad id, address without a port or with a port out
  of range). The one decision point is `lib/mail_hub.py`.
- **Set:** `bin/fw config set-mail-hub --id <hex> --address <host:port>` (consumer:
  `.agentic-framework/bin/fw …`). It refuses a malformed value with the same message and
  changes only the `mail_hub` lines. `fw config set mail_hub…` is refused and points here.
- **Read:** `bin/fw config get mail_hub` prints it as JSON (exit 1 when not set);
  `bin/fw config get mail_hub.id` prints one field.

## Trusted read-only scripts (optional, T-5855)

With no task focused, the Bash gate admits only commands it knows are reads. A script written
with a path (`scripts/session-start-alerts.sh`) is refused, because its name proves nothing
about what it does. If your project has read-only scripts that must run without a task, list
them in `.trusted-read-scripts` at the project root and commit it:

```
# read-only scripts the no-task gate may run (paths relative to the project root)
scripts/session-start-alerts.sh
```

- **List a script only if it reads, whatever arguments and environment it is given.** The gate
  does not inspect the script, nor the files it sources or calls.
- **The gate reads the list at HEAD.** An uncommitted edit to it has no effect.
- **Each script must be tracked and identical to HEAD.** While it is edited, staged, untracked or
  missing it is refused; once committed it runs without a task again.
- **Type the real path** (`scripts/x.sh`, `./scripts/x.sh` or absolute). A symlink to a listed
  script, a quoted path, and `bash scripts/x.sh` are refused. After a `cd` into a subdirectory in
  the same command, use the absolute path.
- **The rest of the command is judged as usual:** a redirect to a file, a write after `&&` or a
  substitution that is not a read is still refused.
- `fw doctor` lists the declared scripts and WARNs for any the gate will refuse. `fw upgrade`
  does not touch the file.

## Architecture: shim model

The framework uses a **shim model**, not vendoring:

- `bin/fw` in your project is a thin shim that resolves the framework
  install path (from `.framework.yaml` or symlink) and delegates to it
- All agents, libraries, and hooks live in the framework repo
- Your project stores only tasks, context, and project-specific config
- `fw upgrade` refreshes the shim and hook config, not the framework code

This means multiple projects can share one framework install. When you
upgrade the framework repo (git pull), all projects get the new agents
and libraries immediately — `fw upgrade` only needs to sync config files.

## TermLink (optional, machine-wide)

TermLink is intentionally machine-wide, NOT per-project. It uses Unix
sockets at system paths for cross-session discovery — per-project
vendoring would defeat this.

Install once:
```bash
# macOS
brew install DimitriGeelen/termlink/termlink

# From source
cargo install --path crates/termlink-cli
```

Verify: `fw termlink check` (also shown in `fw doctor` output).

## Health check

After setup, verify everything works:

```bash
fw doctor
```

This checks: framework installation, .framework.yaml, task directories,
context directories, git hooks, version pin drift, TermLink availability,
and consumer project fleet health.

## Quick reference

| Action | Command |
|--------|---------|
| Initialize project | `fw init --provider claude` |
| Upgrade project | `fw upgrade` |
| Check health | `fw doctor` |
| Create first task | `fw work-on "my first task" --type build` |
| Run audit | `fw audit` |
