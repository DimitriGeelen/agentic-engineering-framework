#!/usr/bin/env bash
# lib/cron-registry.sh — T-2844
#
# How many jobs does a cron registry actually declare?
#
# The registry → generated → deployed drift checks in `fw doctor` and `fw audit`
# were gated on the registry FILE EXISTING, never on it declaring any work. But
# `fw init` seeds `.context/cron-registry.yaml` with `jobs: []`, and an empty
# registry has no generated form — `fw cron generate` correctly produces nothing.
# So both surfaces reported "registry present but not generated" on a project
# seconds old, which is the framework complaining about a state it created and
# which is in fact correct.
#
# The distinction that was missing: "nothing to generate" and "something to
# generate that was not generated" are different states. Only the second is drift.

# cron_registry_job_count <registry_path>
#
# Echoes the number of declared jobs.
#   0   → registry declares no work; nothing to generate
#   N>0 → registry declares work
#   -1  → missing, unreadable, or malformed
#
# -1 is deliberately NOT folded into 0. Callers skip drift checks on 0 only; an
# unparseable registry must keep warning, because "we could not tell" must not
# read the same as "we checked and it was fine".
cron_registry_job_count() {
    local path="$1"
    [ -f "$path" ] || { echo "-1"; return 0; }

    python3 -c '
import sys
try:
    import yaml
    with open(sys.argv[1]) as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        print(-1); sys.exit(0)
    jobs = data.get("jobs")
    if jobs is None:
        print(0); sys.exit(0)
    if not isinstance(jobs, list):
        print(-1); sys.exit(0)
    print(len(jobs))
except Exception:
    print(-1)
' "$path" 2>/dev/null || echo "-1"
}

# cron_target_has_registry_marker <target_path>
#
# T-3161: a deployed crontab this framework generated always carries the
# header line `fw cron generate` writes ("managed by cron-registry.yaml").
# A target that exists but lacks it was not produced by the registry-driven
# lane — most commonly the legacy heredoc lane `fw cron install` used to
# share the target with (T-3070) — and is not safe for `fw cron install` to
# overwrite unconditionally: with `jobs: []` that overwrite replaces a live,
# populated crontab with a header-only file.
#
# Exit 0  → marker present (target is ours; safe to overwrite)
# Exit 1  → target missing OR present without the marker (unmigrated / foreign)
#
# Single source of truth for the predicate `fw cron install`, `fw doctor`, and
# `agents/audit/audit.sh` all need — same discipline as cron_registry_job_count
# above and lib/cron_dry_run.py (L-332/L-408: shared logic lives in one file).
cron_target_has_registry_marker() {
    local path="$1"
    [ -f "$path" ] || return 1
    grep -q "managed by cron-registry.yaml" "$path" 2>/dev/null
}

# cron_install_target <project_root>
#
# T-4390: the deployed crontab path for a project — "$FW_CRON_INSTALL_DIR"
# (default /etc/cron.d) + "agentic-audit-<slug>", slug = basename lowercased,
# anything outside [a-z0-9_-] → '-'. ONE definition for `fw cron install`,
# `fw cron status`, `fw doctor` and lib/vector_index_health.py, so a check
# that asks "is it deployed?" looks at the same file install writes.
#
# T-5987: the slug comes from cron_project_root, not from the root given. Named
# from a linked worktree, `fw cron install` wrote a SECOND crontab beside the
# project's own and every job in it ran twice (010-termlink, 4.5 months).
cron_install_target() {
    local slug
    slug=$(basename "$(cron_project_root "$1")" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9_-]/-/g')
    echo "${FW_CRON_INSTALL_DIR:-/etc/cron.d}/agentic-audit-${slug}"
}

# cron_project_root <project_root>
#
# T-4822: the project root a generated crontab NAMES. The source file is
# git-tracked, so a linked worktree that regenerates it must render the main
# checkout's path (parent of the git common dir) — otherwise the worktree's
# paths ride the merge into the main checkout and every cron line cds into a
# directory that is torn down with the worktree (055, be.21 item 2). Not a
# linked worktree, or a main repo that is bare (common dir not named .git):
# the project root unchanged. ONE definition for `fw cron generate` and the
# doctor/audit registry→generated dry-runs, like cron_fw_path below.
#
# T-5987: a project in a SUBDIRECTORY of the repo maps to the same subdirectory of
# the main checkout, not to the repo root — the deployed file is named from this
# answer, and the root's name can belong to another project. If the main checkout
# has no such directory, the project exists only in the worktree: unchanged.
cron_project_root() {
    local pr="$1" gd gcd main prefix
    gd=$(git -C "$pr" rev-parse --git-dir 2>/dev/null) || { echo "$pr"; return 0; }
    gcd=$(git -C "$pr" rev-parse --git-common-dir 2>/dev/null) || { echo "$pr"; return 0; }
    case "$gd" in /*) ;; *) gd="$pr/$gd" ;; esac
    case "$gcd" in /*) ;; *) gcd="$pr/$gcd" ;; esac
    gd=$(readlink -f "$gd" 2>/dev/null || echo "$gd")
    gcd=$(readlink -f "$gcd" 2>/dev/null || echo "$gcd")
    if [ "$gd" != "$gcd" ] && [ "$(basename "$gcd")" = ".git" ] && [ -d "$(dirname "$gcd")" ]; then
        main=$(dirname "$gcd")
        prefix=$(git -C "$pr" rev-parse --show-prefix 2>/dev/null) || prefix=""
        prefix="${prefix%/}"
        if [ -z "$prefix" ]; then
            echo "$main"
        elif [ -d "$main/$prefix" ]; then
            echo "$main/$prefix"
        else
            echo "$pr"
        fi
    else
        echo "$pr"
    fi
}

# cron_fw_path <framework_root> <project_root>
#
# T-4259: the fw path a generated cron line names. T-3835: it must outlive the
# process — a consumer's vendored copy is its durable fw; the framework repo
# itself (FRAMEWORK_ROOT == PROJECT_ROOT) keeps bin/fw. ONE definition for
# `fw cron generate` and the doctor/audit registry→generated dry-runs: when the
# dry-runs rendered with "$FRAMEWORK_ROOT/bin/fw" instead, any FRAMEWORK_ROOT
# other than the vendored copy (inherited from the shell, or the framework
# repo's fw run against a consumer) reported "edited but not generated" on a
# registry nobody edited.
#
# T-4822: a path inside a linked worktree is rebased onto the main checkout
# (cron_project_root), so the line survives the worktree and does not change
# with the checkout that regenerated it.
#
# T-5434: the framework repo keeps bin/fw whichever copy is running. It carries a
# vendored self-copy (.agentic-framework/, `fw vendor self`), so its fw run from
# that copy (FRAMEWORK_ROOT=<repo>/.agentic-framework) used to render
# .agentic-framework/bin/fw and report the repo's own registry as "edited but not
# generated". Framework repo = FRAMEWORK.md + bin/fw at the root (lib/fw-command.sh).
cron_fw_path() {
    local fr="$1" pr="$2" fw main
    if [ -f "$pr/FRAMEWORK.md" ] && [ -f "$pr/bin/fw" ]; then
        fw="$pr/bin/fw"
    elif [ "$(cd "$fr" 2>/dev/null && pwd -P)" != "$(cd "$pr" 2>/dev/null && pwd -P)" ] \
        && [ -x "$pr/.agentic-framework/bin/fw" ]; then
        fw="$pr/.agentic-framework/bin/fw"
    else
        fw="$fr/bin/fw"
    fi
    main=$(cron_project_root "$pr")
    case "$fw" in
        "$pr"/*) [ "$main" != "$pr" ] && fw="$main/${fw#"$pr"/}" ;;
    esac
    echo "$fw"
}
